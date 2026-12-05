"""Gestore BIOS di TS GameOS.

  tsgame-bios check                 controlla cosa manca (come "Missing BIOS" di Batocera)
  tsgame-bios import /media/usb     copia nella cartella giusta i BIOS trovati su una chiavetta
  tsgame-bios ps3-firmware FILE.PUP installa il firmware PS3 ufficiale in RPCS3

Nessun BIOS è incluso nel sistema: vanno estratti dalle proprie console.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys

from .launcher import DATA, load_paths


def load_list() -> list[dict]:
    with open(os.path.join(DATA, "bios.json"), encoding="utf-8") as f:
        return json.load(f)["systems"]


def ps3_firmware_installed(rpcs3_dir: str) -> bool:
    return os.path.isfile(os.path.join(rpcs3_dir, "dev_flash", "vsh", "module", "vsh.self"))


def _status(bios_dir: str, spec: dict) -> tuple[str, str]:
    if "pattern" in spec:
        folder = os.path.join(bios_dir, os.path.dirname(spec["pattern"]))
        if os.path.isdir(folder):
            for n in os.listdir(folder):
                if fnmatch.fnmatch(n.lower(), os.path.basename(spec["pattern"]).lower()):
                    if spec.get("size") in (None, os.path.getsize(os.path.join(folder, n))):
                        return "ok", n
        return "mancante", spec["pattern"]
    path = os.path.join(bios_dir, spec["file"])
    if not os.path.isfile(path):
        return "mancante", spec["file"]
    if spec.get("size") is not None and os.path.getsize(path) != spec["size"]:
        return "dimensione errata", spec["file"]
    return "ok", spec["file"]


def check(paths: dict) -> list[dict]:
    report = []
    for s in load_list():
        results = []
        for spec in s["files"]:
            if spec.get("firmware") == "ps3":
                ok = ps3_firmware_installed(paths["rpcs3_dir"])
                results.append(("ok" if ok else "mancante", "firmware PS3"))
            else:
                results.append(_status(paths["bios_dir"], spec))
        if not s["files"]:
            state = "non serve"
        elif s.get("any_of"):
            state = "ok" if any(r[0] == "ok" for r in results) else "mancante"
        else:
            n_ok = sum(r[0] == "ok" for r in results)
            state = "ok" if n_ok == len(results) else ("incompleto" if n_ok else "mancante")
        if state != "ok" and state != "non serve" and s.get("alt"):
            state += " (gira con alternativa open source)"
        report.append({"system": s["system"], "name": s["name"], "state": state,
                       "files": results, "alt": s.get("alt")})
    return report


def import_from(src: str, paths: dict) -> list[str]:
    """Copia i BIOS riconosciuti (per nome e dimensione) da una cartella, es. una chiavetta USB."""
    wanted: dict[str, tuple[str, int | None]] = {}
    for s in load_list():
        for spec in s["files"]:
            if "file" in spec:
                wanted[os.path.basename(spec["file"]).lower()] = (spec["file"], spec.get("size"))
    copied = []
    for root, _dirs, files in os.walk(src):
        for n in files:
            full = os.path.join(root, n)
            size = os.path.getsize(full)
            dest_rel = None
            if n.lower() in wanted:
                rel, need = wanted[n.lower()]
                if need is None or need == size:
                    dest_rel = rel
            elif n.lower().endswith(".bin") and "scph" in n.lower() and size == 4194304:
                dest_rel = os.path.join("ps2", n)   # BIOS PS2 (4 MB)
            if dest_rel:
                dest = os.path.join(paths["bios_dir"], dest_rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                if not os.path.exists(dest):
                    shutil.copy2(full, dest)
                    copied.append(dest_rel)
    return copied


def install_ps3_firmware(pup: str, paths: dict) -> int:
    if not os.path.isfile(pup):
        print(f"File non trovato: {pup}", file=sys.stderr)
        return 1
    return subprocess.call([paths["rpcs3_bin"], "--installfw", pup])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tsgame-bios")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    i = sub.add_parser("import"); i.add_argument("folder")
    f = sub.add_parser("ps3-firmware"); f.add_argument("pup")
    sub.add_parser("json", help="report in JSON per il menu di EmulationStation")
    a = ap.parse_args(argv)
    paths = load_paths()

    if a.cmd == "check":
        for r in check(paths):
            print(f"{r['name']:<24} {r['state']}")
            for st, n in r["files"]:
                if st != "ok":
                    print(f"    - {n}: {st}")
        return 0
    if a.cmd == "json":
        print(json.dumps(check(paths), indent=2, ensure_ascii=False))
        return 0
    if a.cmd == "import":
        done = import_from(a.folder, paths)
        print("\n".join(f"copiato: {d}" for d in done) or "Nessun BIOS riconosciuto trovato.")
        return 0
    return install_ps3_firmware(a.pup, paths)


if __name__ == "__main__":
    raise SystemExit(main())
