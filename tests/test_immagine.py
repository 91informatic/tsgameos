"""Test del riconoscimento della partizione di avvio nelle immagini disco."""
import os, struct, sys, tempfile, unittest, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "immagine"))
import trova_partizione as tp  # noqa: E402

S = 512


def fat32_bs(label: bytes) -> bytes:
    b = bytearray(S)
    b[71:82] = label.ljust(11, b" ")
    b[82:90] = b"FAT32   "
    b[510:512] = b"\x55\xaa"
    return bytes(b)


def mbr(parts):
    m = bytearray(S)
    for i, (ptype, lba, n) in enumerate(parts):
        e = 446 + i * 16
        m[e + 4] = ptype
        struct.pack_into("<II", m, e + 8, lba, n)
    m[510:512] = b"\x55\xaa"
    return m


class T(unittest.TestCase):
    def _img(self, data_by_lba: dict, total_sectors: int) -> str:
        f = tempfile.NamedTemporaryFile(delete=False, suffix=".img")
        f.truncate(total_sectors * S)
        for lba, data in data_by_lba.items():
            f.seek(lba * S)
            f.write(data)
        f.close()
        self.addCleanup(os.remove, f.name)
        return f.name

    def test_mbr(self):
        img = self._img({0: mbr([(0x0C, 2048, 4096), (0x83, 8192, 100)]), 2048: fat32_bs(b"BATOCERA")}, 9000)
        self.assertEqual(tp.find_boot(img), 2048 * S)

    def test_gpt_picks_batocera_label(self):
        ent = bytearray(128 * 4)
        def put(i, first):
            e = i * 128
            ent[e:e + 16] = b"\x11" * 16
            struct.pack_into("<QQ", ent, e + 32, first, first + 100)
        put(0, 2048); put(1, 4096)
        hdr = bytearray(S)
        hdr[:8] = b"EFI PART"
        struct.pack_into("<QII", hdr, 72, 2, 4, 128)
        img = self._img({0: mbr([(0xEE, 1, 0xFFFFFFFF)]), 1: bytes(hdr), 2: bytes(ent),
                         2048: fat32_bs(b"EFI"), 4096: fat32_bs(b"BATOCERA")}, 5000)
        self.assertEqual(tp.find_boot(img), 4096 * S)

    def test_not_a_disk(self):
        img = self._img({}, 10)
        with self.assertRaises(ValueError):
            tp.find_boot(img)


if __name__ == "__main__":
    unittest.main()
