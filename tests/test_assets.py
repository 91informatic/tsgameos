"""Test del gestore grafica console."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tsgame import themeassets as ta  # noqa: E402


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.idx = ta.alias_index(ta.load_systems())
        self.theme = os.path.join(self.tmp, "theme")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_classify(self):
        c = lambda p: ta.classify(p, self.idx)
        self.assertEqual(c("pack-main/_inc/systems/logos/ps3.svg"), ("ps3", "logo"))
        self.assertEqual(c("pack/art/PlayStation3/logo.png"), ("ps3", "logo"))
        self.assertEqual(c("pack/videos/x360.mp4"), ("xbox360", "video"))
        self.assertEqual(c("pack/backgrounds/xbox-360.jpg"), ("xbox360", "art"))
        self.assertEqual(c("pack/ps2/ps2_logo_dark.svg"), ("ps2", "logo"))
        self.assertEqual(c("pack/megadrive/genesis-background.png"), ("megadrive", "art"))
        self.assertIsNone(c("pack/fonts/Inter.ttf"))
        self.assertIsNone(c("pack/images/unknown-thing.png"))
        self.assertIsNone(c("pack/theme.xml"))

    def test_pick_prefers_svg(self):
        entries = [("p/logos/ps3.png", 1000), ("p/logos/ps3.svg", 900), ("p/ps3/background.jpg", 5000),
                   ("p/ps3/background.png", 4000), ("p/videos/ps3.webm", 10), ("p/videos/ps3.mp4", 20)]
        got = ta.pick(entries, self.idx, None)["ps3"]
        self.assertEqual(got, {"logo": "p/logos/ps3.svg", "art": "p/ps3/background.png", "video": "p/videos/ps3.mp4"})
        self.assertEqual(ta.pick(entries, self.idx, {"xbox360"}), {})

    def _zip(self, files: dict) -> str:
        z = os.path.join(self.tmp, "pack.zip")
        with zipfile.ZipFile(z, "w") as f:
            for n, data in files.items():
                f.writestr(n, data)
        return z

    def test_install_zip_and_credits(self):
        z = self._zip({"pk/logos/ps3.svg": "<svg/>", "pk/videos/xbox360.mp4": b"\0" * 100,
                       "pk/../evil/ps3.svg": "<svg/>", "pk/readme.txt": "x"})
        rep = ta.install(z, self.theme, "PaccoTest", "CC-BY 4.0")
        self.assertEqual({(r["system"], r["kind"]) for r in rep}, {("ps3", "logo"), ("xbox360", "video")})
        self.assertTrue(os.path.isfile(os.path.join(self.theme, "systems", "ps3", "logo.svg")))
        self.assertTrue(os.path.isfile(os.path.join(self.theme, "systems", "xbox360", "video.mp4")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "evil")))
        cr = json.load(open(os.path.join(self.theme, "systems", "credits.json")))
        self.assertEqual(cr["ps3"]["logo"]["license"], "CC-BY 4.0")

    def test_fallback_and_user_files(self):
        added = ta.ensure_fallbacks(self.theme)
        self.assertIn("ps3", added)
        # il ripiego TS viene sostituito dal pacchetto
        z = self._zip({"pk/logos/ps3.png": b"\x89PNG" + b"\0" * 50, "pk/videos/ps3.mp4": b"\0" * 64})
        ta.install(z, self.theme, "P", "L")
        files = os.listdir(os.path.join(self.theme, "systems", "ps3"))
        self.assertIn("logo.png", files)
        self.assertEqual(os.path.getsize(os.path.join(self.theme, "systems", "ps3", "video.mp4")), 64)
        # un file messo a mano dall'utente non viene toccato senza --force
        user = os.path.join(self.theme, "systems", "psx")
        for n in os.listdir(user):
            os.remove(os.path.join(user, n))
        open(os.path.join(user, "logo.png"), "wb").write(b"mio")
        cr = json.load(open(os.path.join(self.theme, "systems", "credits.json")))
        cr.pop("psx", None)
        json.dump(cr, open(os.path.join(self.theme, "systems", "credits.json"), "w"))
        rep = ta.install(self._zip({"pk/logos/psx.svg": "<svg/>"}), self.theme, "P", "L")
        self.assertEqual(rep[0]["action"], "saltato (file tuo)")
        self.assertEqual(open(os.path.join(user, "logo.png"), "rb").read(), b"mio")

    def test_folder_source_and_status(self):
        usb = os.path.join(self.tmp, "usb", "Grafica", "dreamcast")
        os.makedirs(usb)
        open(os.path.join(usb, "logo.svg"), "w").write("<svg/>")
        ta.install(os.path.join(self.tmp, "usb"), self.theme, "chiavetta", "mia")
        ta.ensure_fallbacks(self.theme)
        st = {r["system"]: r for r in ta.status(self.theme)}
        self.assertEqual(st["dreamcast"]["logo"], "sì")
        self.assertEqual(st["ps3"]["logo"], "nome scritto")
        self.assertEqual(st["ps3"]["video"], "ripiego TS")
        import xml.etree.ElementTree as ET
        t = ET.parse(os.path.join(self.theme, "dreamcast", "theme.xml")).getroot()
        self.assertEqual(t.find("include").text, "./../theme.xml")
        self.assertEqual(t.find("view/image").find("path").text, "./../systems/dreamcast/logo.svg")
        self.assertEqual(t.find("view/video").find("path").text, "./../systems/dreamcast/video.mp4")
        ta.remove(self.theme, "dreamcast")
        st = {r["system"]: r for r in ta.status(self.theme)}["dreamcast"]
        self.assertEqual((st["logo"], st["video"]), ("nome scritto", "ripiego TS"))

    def test_download_mocked(self):
        import io
        from unittest import mock
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as f:
            f.writestr("p/logos/ps3.svg", "<svg/>")
        data = buf.getvalue()

        class Resp(io.BytesIO):
            headers = {"Content-Length": str(len(data))}
            def __enter__(self): return self
            def __exit__(self, *a): self.close()

        with mock.patch("urllib.request.urlopen", return_value=Resp(data)):
            path = ta.download("https://esempio.it/pacchetto/main.zip", self.tmp)
        self.assertTrue(zipfile.is_zipfile(path))
        with mock.patch("urllib.request.urlopen", return_value=Resp(b"non zip")):
            with self.assertRaises(ValueError):
                ta.download("https://esempio.it/altro.zip", self.tmp)

    def test_download_rejects_http(self):
        with self.assertRaises(ValueError):
            ta.download("http://esempio.it/pack.zip", self.tmp)


if __name__ == "__main__":
    unittest.main()
