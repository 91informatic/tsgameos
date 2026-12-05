"""Scrive le configurazioni per gioco di RPCS3 e Xenia in base alla fascia.

Si usano i file *per gioco* degli emulatori, così Batocera può continuare a
rigenerare la configurazione globale senza cancellare il nostro lavoro.
"""
from __future__ import annotations

import json
import os

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load_profiles(path: str | None = None) -> dict:
    with open(path or os.path.join(DATA, "profiles.json"), encoding="utf-8") as f:
        return json.load(f)


def _yaml_scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return str(v)


def _toml_scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_rpcs3(rpcs3_dir: str, serial: str, tier: str, profiles: dict, vulkan: bool = True) -> str:
    """RPCS3: <config>/custom_configs/config_<SERIAL>.yml"""
    prof = json.loads(json.dumps(profiles["rpcs3"][tier]))
    if not vulkan:  # GPU vecchie senza Vulkan: RPCS3 supporta anche OpenGL
        prof.setdefault("Video", {})["Renderer"] = "OpenGL"
    out_dir = os.path.join(rpcs3_dir, "custom_configs")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"config_{serial}.yml")
    lines = [f"# Generato da TS GameOS - fascia {tier}"]
    for section, keys in prof.items():
        lines.append(f"{section}:")
        lines += [f"  {k}: {_yaml_scalar(v)}" for k, v in keys.items()]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def write_xenia(xenia_dir: str, title_id: str, tier: str, profiles: dict) -> str:
    """Xenia Canary: <xenia>/config/<TITLEID>.config.toml (configurazione per gioco)."""
    prof = profiles["xenia"][tier]
    out_dir = os.path.join(xenia_dir, "config")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{title_id}.config.toml")
    lines = [f"# Generato da TS GameOS - fascia {tier}"]
    for section, keys in prof.items():
        lines.append(f"[{section}]")
        lines += [f"{k} = {_toml_scalar(v)}" for k, v in keys.items()]
        lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
