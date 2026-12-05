import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tsgame import controllers  # noqa: E402

ES_INPUT = """<?xml version="1.0"?>
<inputList>
  <inputConfig type="keyboard" deviceName="Keyboard" deviceGUID="-1">
    <input name="a" type="key" id="13" value="1"/>
  </inputConfig>
  <inputConfig type="joystick" deviceName="Pad, di prova" deviceGUID="030000005e0400008e02000014010000">
    <input name="a" type="button" id="1" value="1"/>
    <input name="b" type="button" id="0" value="1"/>
    <input name="x" type="button" id="3" value="1"/>
    <input name="y" type="button" id="2" value="1"/>
    <input name="start" type="button" id="7" value="1"/>
    <input name="select" type="button" id="6" value="1"/>
    <input name="hotkey" type="button" id="8" value="1"/>
    <input name="up" type="hat" id="0" value="1"/>
    <input name="left" type="hat" id="0" value="8"/>
    <input name="l2" type="axis" id="2" value="1"/>
    <input name="joystick1left" type="axis" id="0" value="-1"/>
    <input name="joystick1up" type="axis" id="1" value="-1"/>
    <input name="joystick2up" type="axis" id="4" value="1"/>
  </inputConfig>
</inputList>"""


class T(unittest.TestCase):
    def test_convert(self):
        (line,) = controllers.es_input_to_sdl(ES_INPUT)
        self.assertTrue(line.startswith("030000005e0400008e02000014010000,Pad  di prova,"))
        for frag in ("a:b0", "b:b1", "x:b2", "y:b3", "start:b7", "back:b6", "guide:b8",
                     "dpup:h0.1", "dpleft:h0.8", "lefttrigger:a2", "leftx:a0", "lefty:a1", "righty:a4~"):
            self.assertIn(frag + ",", line)
        self.assertTrue(line.endswith("platform:Linux,"))

    def test_env(self):
        with tempfile.NamedTemporaryFile("w", suffix=".cfg", delete=False) as f:
            f.write(ES_INPUT)
        try:
            env = controllers.sdl_env(f.name)
            self.assertIn("SDL_GAMECONTROLLERCONFIG", env)
        finally:
            os.remove(f.name)
        self.assertEqual(controllers.sdl_env("/non/esiste.cfg"), {})


if __name__ == "__main__":
    unittest.main()
