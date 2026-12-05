"""Controller per i port nativi ricompilati.

Con RPCS3 e Xenia la configurazione dei joystick la fa Batocera (menu
"Configura controller" + emulatorlauncher). I port ricompilati invece partono
da soli: qui convertiamo le mappature salvate da Batocera in
es_input.cfg nel formato SDL (SDL_GAMECONTROLLERCONFIG), che quasi tutti i
port leggono. Così un pad configurato una volta in Batocera funziona ovunque.
"""
from __future__ import annotations

import os
import xml.etree.ElementTree as ET

# Batocera nomina i tasti come il pad SNES: "a" = destra, "b" = in basso.
# SDL li nomina come il pad Xbox: "a" = in basso, "b" = destra.
ES_TO_SDL = {
    "b": "a", "a": "b", "y": "x", "x": "y",
    "start": "start", "select": "back", "hotkey": "guide",
    "pageup": "leftshoulder", "pagedown": "rightshoulder",
    "l2": "lefttrigger", "r2": "righttrigger",
    "l3": "leftstick", "r3": "rightstick",
    "up": "dpup", "down": "dpdown", "left": "dpleft", "right": "dpright",
}
STICKS = {"joystick1left": "leftx", "joystick1up": "lefty",
          "joystick2left": "rightx", "joystick2up": "righty"}

DEFAULT_ES_INPUT = "/userdata/system/configs/emulationstation/es_input.cfg"


def _binding(inp: ET.Element) -> str | None:
    t, i, v = inp.get("type"), inp.get("id"), int(inp.get("value", "1"))
    if t == "button":
        return f"b{i}"
    if t == "hat":
        return f"h{i}.{v}"
    if t == "axis":
        return f"{'-' if v < 0 else '+'}a{i}"
    return None


def es_input_to_sdl(xml_text: str) -> list[str]:
    """Una riga SDL per ogni joystick configurato in es_input.cfg."""
    root = ET.fromstring(xml_text)
    lines = []
    for cfg in root.iter("inputConfig"):
        if cfg.get("type") != "joystick" or not cfg.get("deviceGUID"):
            continue
        fields: dict[str, str] = {}
        for inp in cfg.iter("input"):
            name = inp.get("name", "")
            if name in STICKS and inp.get("type") == "axis":
                # sinistra/su con valore -1 = asse normale; con +1 l'asse è invertito
                inv = "~" if int(inp.get("value", "-1")) > 0 else ""
                fields[STICKS[name]] = f"a{inp.get('id')}{inv}"
            elif name in ES_TO_SDL:
                b = _binding(inp)
                if b:
                    if ES_TO_SDL[name] in ("lefttrigger", "righttrigger") and b.startswith("+a"):
                        b = b[1:]   # i grilletti analogici usano l'asse intero
                    fields[ES_TO_SDL[name]] = b
        if not fields:
            continue
        name = (cfg.get("deviceName") or "Controller").replace(",", " ")
        body = ",".join(f"{k}:{v}" for k, v in sorted(fields.items()))
        lines.append(f"{cfg.get('deviceGUID')},{name},{body},platform:Linux,")
    return lines


def sdl_env(es_input_path: str = DEFAULT_ES_INPUT) -> dict[str, str]:
    """Variabili d'ambiente da passare al port. Vuoto se non c'è nulla da convertire."""
    if not os.path.isfile(es_input_path):
        return {}
    try:
        with open(es_input_path, encoding="utf-8") as f:
            lines = es_input_to_sdl(f.read())
    except (ET.ParseError, OSError, ValueError):
        return {}
    return {"SDL_GAMECONTROLLERCONFIG": "\n".join(lines)} if lines else {}
