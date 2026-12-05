#!/usr/bin/env python3
"""Trova nell'immagine disco la partizione di avvio FAT di Batocera (etichetta BATOCERA).

Stampa l'offset in byte da usare con mtools (mcopy -i immagine.img@@OFFSET).
Gestisce tabelle MBR e GPT. Solo libreria standard.
"""
import struct
import sys

SECTOR = 512


def _fat_label(f, offset: int) -> str | None:
    f.seek(offset)
    bs = f.read(SECTOR)
    if len(bs) < SECTOR or bs[510:512] != b"\x55\xaa":
        return None
    if bs[82:87] == b"FAT32":
        return bs[71:82].decode("ascii", "ignore").strip()
    if bs[54:59] in (b"FAT16", b"FAT12"):
        return bs[43:54].decode("ascii", "ignore").strip()
    return None


def partitions(f) -> list[int]:
    """Offset in byte di ogni partizione (GPT se presente, altrimenti MBR)."""
    f.seek(0)
    mbr = f.read(SECTOR)
    if mbr[510:512] != b"\x55\xaa":
        raise ValueError("Non è un'immagine disco (manca la firma MBR)")
    entries = [mbr[446 + i * 16: 462 + i * 16] for i in range(4)]
    if any(e[4] == 0xEE for e in entries):       # disco GPT
        f.seek(SECTOR)
        hdr = f.read(SECTOR)
        if hdr[:8] != b"EFI PART":
            raise ValueError("Intestazione GPT non valida")
        lba, count, size = struct.unpack_from("<QII", hdr, 72)
        f.seek(lba * SECTOR)
        table = f.read(count * size)
        out = []
        for i in range(count):
            e = table[i * size:(i + 1) * size]
            if e[:16] == b"\x00" * 16:
                continue
            first = struct.unpack_from("<Q", e, 32)[0]
            out.append(first * SECTOR)
        return out
    return [struct.unpack_from("<I", e, 8)[0] * SECTOR for e in entries if e[4] != 0]


def find_boot(path: str) -> int:
    with open(path, "rb") as f:
        found = []
        for off in partitions(f):
            label = _fat_label(f, off)
            if label is not None:
                found.append((label, off))
    for label, off in found:
        if label.upper() == "BATOCERA":
            return off
    if found:
        return found[0][1]
    raise ValueError("Nessuna partizione FAT trovata: è davvero un'immagine di Batocera?")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("uso: trova_partizione.py immagine.img")
    try:
        print(find_boot(sys.argv[1]))
    except (OSError, ValueError) as e:
        sys.exit(str(e))
