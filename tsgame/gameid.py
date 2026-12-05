"""Identificazione del gioco: seriale PS3 (es. BLES00932) o Title ID Xbox 360 (8 cifre esadecimali)."""
from __future__ import annotations

import os
import re
import struct

SECTOR = 2048


# ---------------------------------------------------------------- PARAM.SFO
def parse_sfo(data: bytes) -> dict[str, object]:
    """Legge un PARAM.SFO PS3 e restituisce le chiavi (TITLE_ID, TITLE, APP_VER, ...)."""
    if data[:4] != b"\x00PSF":
        raise ValueError("non è un PARAM.SFO")
    key_start, data_start, count = struct.unpack_from("<III", data, 8)
    out: dict[str, object] = {}
    for i in range(count):
        k_off, fmt, length, _max, d_off = struct.unpack_from("<HHIII", data, 20 + i * 16)
        end = data.index(b"\x00", key_start + k_off)
        key = data[key_start + k_off:end].decode("utf-8", "ignore")
        raw = data[data_start + d_off:data_start + d_off + length]
        if fmt == 0x0404:
            out[key] = struct.unpack("<I", raw[:4])[0]
        else:
            out[key] = raw.rstrip(b"\x00").decode("utf-8", "ignore")
    return out


# ---------------------------------------------------------------- ISO9660
def _iso_find(f, path_parts: list[str]) -> bytes | None:
    f.seek(16 * SECTOR)
    pvd = f.read(SECTOR)
    if pvd[1:6] != b"CD001":
        return None
    rec = pvd[156:156 + 34]
    lba, size = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
    for depth, part in enumerate(path_parts):
        f.seek(lba * SECTOR)
        block = f.read(size)
        pos, found = 0, None
        while pos < len(block):
            ln = block[pos]
            if ln == 0:  # padding fino al settore successivo
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            name_len = block[pos + 32]
            name = block[pos + 33:pos + 33 + name_len].decode("ascii", "ignore").split(";")[0]
            if name.upper() == part.upper():
                found = (struct.unpack_from("<I", block, pos + 2)[0],
                         struct.unpack_from("<I", block, pos + 10)[0])
                break
            pos += ln
        if not found:
            return None
        lba, size = found
    f.seek(lba * SECTOR)
    return f.read(size)


def ps3_info(rom: str) -> dict[str, object]:
    """Funziona con cartelle (giochi .ps3 / JB folder) e con ISO."""
    if os.path.isdir(rom):
        for rel in ("PS3_GAME/PARAM.SFO", "PARAM.SFO"):
            p = os.path.join(rom, rel)
            if os.path.isfile(p):
                with open(p, "rb") as f:
                    return parse_sfo(f.read())
    elif rom.lower().endswith(".iso"):
        with open(rom, "rb") as f:
            data = _iso_find(f, ["PS3_GAME", "PARAM.SFO"])
        if data:
            return parse_sfo(data)
    m = re.search(r"\b([BN][CL][AEJUK][SDMT]\d{5})\b", os.path.basename(rom).upper())
    return {"TITLE_ID": m.group(1)} if m else {}


# ---------------------------------------------------------------- Xbox 360
def x360_title_id(rom: str) -> str | None:
    """Title ID da: file accanto '<rom>.titleid', oppure tag '[XXXXXXXX]' nel nome file."""
    side = rom + ".titleid"
    if os.path.isfile(side):
        with open(side, encoding="utf-8") as f:
            tid = f.read().strip().upper()
            if re.fullmatch(r"[0-9A-F]{8}", tid):
                return tid
    m = re.search(r"\[([0-9A-Fa-f]{8})\]", os.path.basename(rom))
    return m.group(1).upper() if m else None
