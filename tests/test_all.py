"""Test di base: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tsgame import bios, configgen, gameid, hwdetect, launcher, patches  # noqa: E402


def make_sfo(entries: dict) -> bytes:
    keys, datas, index = b"", b"", b""
    for k, v in entries.items():
        if isinstance(v, int):
            raw, fmt = struct.pack("<I", v), 0x0404
        else:
            raw, fmt = v.encode() + b"\x00", 0x0204
        index += struct.pack("<HHIII", len(keys), fmt, len(raw), len(raw), len(datas))
        keys += k.encode() + b"\x00"
        datas += raw
    key_start = 20 + len(index)
    while (key_start + len(keys)) % 4:
        keys += b"\x00"
    data_start = key_start + len(keys)
    header = b"\x00PSF" + struct.pack("<IIII", 0x101, key_start, data_start, len(entries))
    return header + index + keys + datas


XENIA_PATCH = '''title_name = "Gioco di prova"
title_id = "4D5307E6"
hash = "0000000000000000"

[[patch]]
    name = "60 FPS"
    author = "test"
    is_enabled = false
[[patch]]
    name = "Disable Motion Blur"
    author = "test"
    is_enabled = false
[[patch]]
    name = "Skip Intro Logos"
    author = "test"
    is_enabled = false
'''

RPCS3_PATCH = '''Version: 1.2

PPU-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:
  "Disable Motion Blur":
    Games:
      "Gioco di prova":
        BLES99999: [ 01.00, 01.01 ]
    Author: test
    Patch Version: 1.0
    Patch:
      - [ be32, 0x00000000, 0x60000000 ]
  "Unlock 60 FPS":
    Games:
      "Gioco di prova":
        BLES99999: [ 01.00 ]
    Author: test
    Patch Version: 1.0
    Patch:
      - [ be32, 0x00000000, 0x60000000 ]
PPU-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
  "Skip Intro":
    Games:
      "Altro gioco":
        BLUS11111: [ 01.00 ]
    Patch:
      - [ be32, 0x00000000, 0x60000000 ]
'''


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.profiles = configgen.load_profiles()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_tiers(self):
        H = hwdetect.Hardware
        self.assertEqual(hwdetect.classify(H(threads=2, avx=False, vulkan=False)).tier, "minimal")
        self.assertEqual(hwdetect.classify(H(threads=4, avx=True, vulkan=True, ram_gb=8)).tier, "low")
        self.assertEqual(hwdetect.classify(H(threads=8, avx=True, avx2=True, vulkan=True, ram_gb=16)).tier, "mid")
        self.assertEqual(hwdetect.classify(H(threads=16, avx=True, avx2=True, vulkan=True, ram_gb=32)).tier, "high")
        self.assertEqual(hwdetect.classify(H(threads=1)).tier, "unsupported")

    def test_sfo_folder(self):
        g = os.path.join(self.tmp, "Gioco.ps3", "PS3_GAME")
        os.makedirs(g)
        with open(os.path.join(g, "PARAM.SFO"), "wb") as f:
            f.write(make_sfo({"TITLE_ID": "BLES99999", "TITLE": "Gioco di prova", "APP_VER": "01.00", "ATTRIBUTE": 5}))
        info = gameid.ps3_info(os.path.dirname(g))
        self.assertEqual(info["TITLE_ID"], "BLES99999")
        self.assertEqual(info["ATTRIBUTE"], 5)

    def test_sfo_iso(self):
        # ISO9660 minimale costruita a mano: / -> PS3_GAME/ -> PARAM.SFO
        S = 2048
        sfo = make_sfo({"TITLE_ID": "BLUS12345"})

        def rec(name: bytes, lba: int, size: int, is_dir: bool) -> bytes:
            body = struct.pack("<I", lba) + struct.pack(">I", lba) + struct.pack("<I", size) + struct.pack(">I", size)
            r = bytes([0, 0]) + body + bytes(7) + bytes([2 if is_dir else 0, 0, 0]) + b"\x01\x00\x00\x01" + bytes([len(name)]) + name
            if len(r) % 2:
                r += b"\x00"
            return bytes([len(r)]) + r[1:]

        root = rec(b"\x00", 20, S, True) + rec(b"\x01", 20, S, True) + rec(b"PS3_GAME", 21, S, True)
        sub = rec(b"\x00", 21, S, True) + rec(b"\x01", 20, S, True) + rec(b"PARAM.SFO;1", 22, len(sfo), False)
        pvd = bytearray(S)
        pvd[0], pvd[1:6], pvd[6] = 1, b"CD001", 1
        r = rec(b"\x00", 20, S, True)
        pvd[156:156 + len(r)] = r
        img = bytearray(23 * S)
        img[16 * S:17 * S] = pvd
        img[20 * S:20 * S + len(root)] = root
        img[21 * S:21 * S + len(sub)] = sub
        img[22 * S:22 * S + len(sfo)] = sfo
        iso = os.path.join(self.tmp, "g.iso")
        open(iso, "wb").write(img)
        self.assertEqual(gameid.ps3_info(iso)["TITLE_ID"], "BLUS12345")

    def test_x360_id(self):
        self.assertEqual(gameid.x360_title_id("/r/Gioco [4d5307e6].iso"), "4D5307E6")
        self.assertIsNone(gameid.x360_title_id("/r/Gioco.iso"))

    def test_configgen(self):
        p = configgen.write_rpcs3(self.tmp, "BLES99999", "low", self.profiles)
        txt = open(p).read()
        self.assertIn("Resolution Scale: 75", txt)
        self.assertIn('Frame limit: 30', txt)
        self.assertIn("Renderer: Vulkan", txt)
        p = configgen.write_rpcs3(self.tmp, "BLES99999", "low", self.profiles, vulkan=False)
        self.assertIn("Renderer: OpenGL", open(p).read())
        p = configgen.write_xenia(self.tmp, "4D5307E6", "minimal", self.profiles)
        import tomllib
        cfg = tomllib.load(open(p, "rb"))
        self.assertEqual(cfg["GPU"]["framerate_limit"], 30)

    def test_xenia_patches(self):
        d = os.path.join(self.tmp, "patches")
        os.makedirs(d)
        with open(os.path.join(d, "4D5307E6 - Gioco.patch.toml"), "w") as f:
            f.write(XENIA_PATCH)
        on = patches.apply_xenia(d, "4D5307E6", self.profiles, "low")
        self.assertEqual(on, ["Disable Motion Blur", "Skip Intro Logos"])
        import tomllib
        data = tomllib.load(open(os.path.join(d, "4D5307E6 - Gioco.patch.toml"), "rb"))
        self.assertEqual([p["is_enabled"] for p in data["patch"]], [False, True, True])
        on = patches.apply_xenia(d, "4D5307E6", self.profiles, "high")
        self.assertEqual(on, [])

    def test_rpcs3_patches(self):
        os.makedirs(os.path.join(self.tmp, "patches"))
        with open(os.path.join(self.tmp, "patches", "patch.yml"), "w") as f:
            f.write(RPCS3_PATCH)
        on = patches.apply_rpcs3(self.tmp, "BLES99999", self.profiles, "low")
        self.assertEqual(on, ["Disable Motion Blur"])
        import yaml
        cfg = yaml.safe_load(open(os.path.join(self.tmp, "patch_config.yml")))
        node = cfg["PPU-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"]
        self.assertTrue(node["Disable Motion Blur"]["Gioco di prova"]["BLES99999"]["01.01"]["Enabled"])
        self.assertFalse(node["Unlock 60 FPS"]["Gioco di prova"]["BLES99999"]["01.00"]["Enabled"])
        # un secondo gioco non cancella il primo
        patches.apply_rpcs3(self.tmp, "BLUS11111", self.profiles, "low")
        cfg = yaml.safe_load(open(os.path.join(self.tmp, "patch_config.yml")))
        self.assertIn("PPU-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", cfg)
        self.assertTrue(cfg["PPU-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"]["Skip Intro"]["Altro gioco"]["BLUS11111"]["01.00"]["Enabled"])
        # rilancio dello stesso gioco: nessun duplicato
        patches.apply_rpcs3(self.tmp, "BLES99999", self.profiles, "low")
        self.assertEqual(open(os.path.join(self.tmp, "patch_config.yml")).read().count("# TSGAME BLES99999"), 1)

    def test_bios(self):
        paths = {"bios_dir": os.path.join(self.tmp, "bios"), "rpcs3_dir": self.tmp, "rpcs3_bin": "rpcs3"}
        usb = os.path.join(self.tmp, "usb", "sotto")
        os.makedirs(usb)
        open(os.path.join(usb, "SCPH5501.BIN"), "wb").write(b"\0" * 524288)
        open(os.path.join(usb, "gba_bios.bin"), "wb").write(b"\0" * 100)   # dimensione sbagliata
        open(os.path.join(usb, "scph39001.bin"), "wb").write(b"\0" * 4194304)
        copied = bios.import_from(os.path.dirname(usb), paths)
        self.assertIn("scph5501.bin", copied)
        self.assertIn(os.path.join("ps2", "scph39001.bin"), copied)
        self.assertNotIn("gba_bios.bin", copied)
        rep = {r["system"]: r["state"] for r in bios.check(paths)}
        self.assertEqual(rep["psx"], "ok")
        self.assertEqual(rep["ps2"], "ok")
        self.assertTrue(rep["gba"].startswith("mancante (gira con alternativa"))
        self.assertEqual(rep["ps3"], "mancante")
        self.assertEqual(rep["xbox360"], "non serve")

    def test_launcher_dry_run(self):
        g = os.path.join(self.tmp, "roms", "Gioco.ps3", "PS3_GAME")
        os.makedirs(g)
        open(os.path.join(g, "PARAM.SFO"), "wb").write(make_sfo({"TITLE_ID": "BLES99999", "TITLE": "Gioco di prova"}))
        paths = {"rpcs3_dir": self.tmp, "state_dir": self.tmp, "emulatorlauncher": "/nope",
                 "rpcs3_bin": "rpcs3", "xenia_bin": "xenia"}
        json.dump({"global": "low"}, open(os.path.join(self.tmp, "overrides.json"), "w"))
        p = launcher.plan("ps3", os.path.dirname(g), paths)
        self.assertEqual((p["game_id"], p["tier"], p["mode"]), ("BLES99999", "low", "lite"))
        self.assertEqual(launcher.command(p, paths, []), ["rpcs3", "--no-gui", os.path.dirname(g)])


if __name__ == "__main__":
    unittest.main()
