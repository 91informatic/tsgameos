"""Motore di lancio TS GameOS per PS3 e Xbox 360.

Ordine di scelta per ogni gioco:
  1. port nativo ricompilato (se presente nel registro)  -> il più leggero
  2. emulatore + profilo per fascia + patch "lite"
  3. emulatore standard (fascia non supportata: parte comunque, con avviso)

Uso (da EmulationStation, vedi es_systems_tsgame.cfg):
  tsgame-launch --system ps3 --rom "%ROM%" -- <argomenti originali di emulatorlauncher>
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

from . import configgen, controllers, gameid, hwdetect, patches

DATA = configgen.DATA


def load_paths() -> dict:
    with open(os.path.join(DATA, "paths.json"), encoding="utf-8") as f:
        p = json.load(f)
    return {k: os.environ.get(f"TSGAME_{k.upper()}", v) for k, v in p.items() if not k.startswith("_")}


def log(paths: dict, msg: str) -> None:
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, file=sys.stderr)
    try:
        os.makedirs(os.path.dirname(paths["log_file"]), exist_ok=True)
        with open(paths["log_file"], "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def get_tier(paths: dict, game_key: str | None) -> tuple[str, hwdetect.Hardware]:
    hw = hwdetect.detect()
    tier = hw.tier
    # override manuale: <state_dir>/overrides.json  {"global": "low", "BLES00932": "minimal"}
    ov_path = os.path.join(paths["state_dir"], "overrides.json")
    if os.path.isfile(ov_path):
        with open(ov_path, encoding="utf-8") as f:
            ov = json.load(f)
        tier = ov.get(game_key or "", ov.get("global", tier))
    return tier, hw


def find_recomp(system: str, game_key: str | None) -> dict | None:
    if not game_key:
        return None
    with open(os.path.join(DATA, "recomp_registry.json"), encoding="utf-8") as f:
        reg = json.load(f)
    for g in reg.get("games", []):
        if g["system"] == system and g["id"].upper() == game_key.upper() and os.path.isfile(g["exec"]):
            return g
    return None


def plan(system: str, rom: str, paths: dict) -> dict:
    """Decide cosa fare, senza eseguire nulla (usato anche da --dry-run e dai test)."""
    if system == "ps3":
        info = gameid.ps3_info(rom)
        key = info.get("TITLE_ID")
    elif system == "xbox360":
        info, key = {}, gameid.x360_title_id(rom)
    else:
        raise SystemExit(f"Sistema non gestito: {system}")

    tier, hw = get_tier(paths, key)
    recomp = find_recomp(system, key)
    mode = "recomp" if recomp else ("lite" if tier in ("minimal", "low", "mid", "high") and key else "standard")
    return {"system": system, "rom": rom, "game_id": key, "title": info.get("TITLE"),
            "tier": tier, "mode": mode, "recomp": recomp, "vulkan": hw.vulkan, "hw_notes": hw.notes}


def prepare(p: dict, paths: dict) -> dict:
    """Scrive configurazioni e patch per la modalità 'lite'."""
    profiles = configgen.load_profiles()
    done: dict = {}
    if p["mode"] != "lite":
        return done
    if p["system"] == "ps3":
        done["config"] = configgen.write_rpcs3(paths["rpcs3_dir"], p["game_id"], p["tier"], profiles, p.get("vulkan", True))
        done["patches"] = patches.apply_rpcs3(paths["rpcs3_dir"], p["game_id"], profiles, p["tier"])
    else:
        done["config"] = configgen.write_xenia(paths["xenia_dir"], p["game_id"], p["tier"], profiles)
        done["patches"] = patches.apply_xenia(paths["xenia_patches_dir"], p["game_id"], profiles, p["tier"])
    return done


def command(p: dict, paths: dict, passthrough: list[str]) -> list[str]:
    if p["mode"] == "recomp":
        r = p["recomp"]
        return [r["exec"], *r.get("args", [])]
    if os.path.isfile(paths["emulatorlauncher"]) and passthrough:
        return [paths["emulatorlauncher"], *passthrough]   # Batocera gestisce controller, schermo, ecc.
    if p["system"] == "ps3":
        return [paths["rpcs3_bin"], "--no-gui", p["rom"]]
    return [paths["xenia_bin"], p["rom"]]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    passthrough: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, passthrough = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="tsgame-launch")
    ap.add_argument("--system", required=True, choices=["ps3", "xbox360"])
    ap.add_argument("--rom", required=True)
    ap.add_argument("--dry-run", action="store_true", help="mostra il piano senza avviare il gioco")
    a = ap.parse_args(argv)

    paths = load_paths()
    p = plan(a.system, a.rom, paths)
    log(paths, f"{p['system']} {p['game_id'] or '?'} fascia={p['tier']} modo={p['mode']}")
    for n in p["hw_notes"]:
        log(paths, "  nota: " + n)
    if p["mode"] == "standard" and not p["game_id"]:
        log(paths, "  ID del gioco non trovato: profilo lite non applicabile (vedi README, 'Title ID').")

    if a.dry_run:
        print(json.dumps({**p, "command": command(p, paths, passthrough)}, indent=2, ensure_ascii=False))
        return 0

    done = prepare(p, paths)
    if done.get("patches"):
        log(paths, "  patch lite attive: " + ", ".join(done["patches"]))
    cmd = command(p, paths, passthrough)
    if p["mode"] == "recomp":
        # i port partono senza emulatorlauncher: passiamo i controller configurati in Batocera
        env = controllers.sdl_env(paths.get("es_input", controllers.DEFAULT_ES_INPUT))
        os.environ.update(env)
        if env:
            log(paths, f"  controller passati al port: {env['SDL_GAMECONTROLLERCONFIG'].count(chr(10)) + 1}")
        if p["recomp"].get("workdir"):
            os.chdir(p["recomp"]["workdir"])
    os.execvp(cmd[0], cmd)
    return 0  # non raggiunto


if __name__ == "__main__":
    raise SystemExit(main())
