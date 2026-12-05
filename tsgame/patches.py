"""Attivazione automatica delle patch "lite" della community.

Non scriviamo patch nostre: usiamo quelle già pubblicate dalla community
(patch.yml di RPCS3, cartella patches/ di Xenia Canary) e accendiamo solo
quelle che alleggeriscono il gioco, in base alla fascia hardware.
I file del gioco non vengono mai modificati: le patch agiscono in memoria.
"""
from __future__ import annotations

import glob
import os
import re


def _rules(profiles: dict, tier: str) -> tuple[list[re.Pattern], list[re.Pattern]]:
    r = profiles["lite_patches"].get(tier, {"enable": [], "exclude": []})
    comp = lambda xs: [re.compile(x, re.I) for x in xs]
    return comp(r["enable"]), comp(r["exclude"])


def wanted(name: str, enable, exclude) -> bool:
    return any(p.search(name) for p in enable) and not any(p.search(name) for p in exclude)


# ---------------------------------------------------------------- Xenia
def apply_xenia(patches_dir: str, title_id: str, profiles: dict, tier: str) -> list[str]:
    """Imposta is_enabled nei file '<TITLEID> - Nome.patch.toml'. Ritorna le patch accese."""
    enable, exclude = _rules(profiles, tier)
    turned_on: list[str] = []
    for path in glob.glob(os.path.join(patches_dir, f"{title_id}*.patch.toml")):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        current = None
        for i, line in enumerate(lines):
            s = line.strip()
            if s == "[[patch]]":
                current = None
            m = re.match(r'name\s*=\s*"(.*)"', s)
            if m:
                current = m.group(1)
            if s.startswith("is_enabled") and current is not None:
                on = wanted(current, enable, exclude)
                indent = line[: len(line) - len(line.lstrip())]
                lines[i] = f"{indent}is_enabled = {'true' if on else 'false'}"
                if on:
                    turned_on.append(current)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    return turned_on


# ---------------------------------------------------------------- RPCS3
def parse_rpcs3_patch_yml(text: str) -> list[dict]:
    """Parser essenziale di patch.yml (senza dipendenze).

    Restituisce voci: {hash, name, title, serial, versions}
    Struttura attesa:
      PPU-<hash>:
        "Nome patch":
          Games:
            "Titolo":
              BLES00000: [ 01.00, 01.01 ]
    """
    out, h, name, in_games, title = [], None, None, False, None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        ind = len(raw) - len(raw.lstrip(" "))
        s = raw.strip()
        if ind == 0:
            h = s[:-1] if s.endswith(":") and s.startswith(("PPU-", "SPU-")) else None
            name, in_games = None, False
        elif h and ind == 2 and s.endswith(":"):
            name, in_games = s[:-1].strip().strip('"').strip("'"), False
        elif h and name and ind == 4:
            in_games = s == "Games:"
        elif h and name and in_games and ind == 6 and s.endswith(":"):
            title = s[:-1].strip().strip('"').strip("'")
        elif h and name and in_games and ind == 8 and ":" in s:
            serial, vers = s.split(":", 1)
            versions = [v.strip() for v in vers.strip().strip("[]").split(",") if v.strip()]
            out.append({"hash": h, "name": name, "title": title, "serial": serial.strip(), "versions": versions})
    return out


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def apply_rpcs3(rpcs3_dir: str, serial: str, profiles: dict, tier: str) -> list[str]:
    """Scrive <rpcs3>/patch_config.yml con le patch lite del gioco attivate.

    Le voci di altri giochi già presenti vengono conservate.
    """
    src = os.path.join(rpcs3_dir, "patches", "patch.yml")
    if not os.path.isfile(src):
        return []
    with open(src, encoding="utf-8") as f:
        entries = parse_rpcs3_patch_yml(f.read())
    enable, exclude = _rules(profiles, tier)
    mine = [e for e in entries if e["serial"] == serial]

    cfg_path = os.path.join(rpcs3_dir, "patch_config.yml")
    kept_blocks: list[str] = []
    if os.path.isfile(cfg_path):  # conserva i blocchi non generati da noi
        with open(cfg_path, encoding="utf-8") as f:
            text = f.read()
        kept_blocks = [b for b in re.split(r"(?m)^(?=# TSGAME )", text) if b.strip()
                       and not b.startswith(f"# TSGAME {serial}")]

    # raggruppa: hash -> patch -> titolo -> seriale -> versioni (niente chiavi duplicate)
    tree: dict = {}
    on: list[str] = []
    for e in mine:
        state = wanted(e["name"], enable, exclude)
        if state and e["name"] not in on:
            on.append(e["name"])
        vers = tree.setdefault(e["hash"], {}).setdefault(e["name"], {}) \
                   .setdefault(e["title"] or "", {}).setdefault(e["serial"], {})
        for ver in e["versions"] or ["All"]:
            vers[ver] = state
    lines = [f"# TSGAME {serial}"]
    for h, names in tree.items():
        lines.append(f"{h}:")
        for n, titles in names.items():
            lines.append(f"  {_q(n)}:")
            for t, serials in titles.items():
                lines.append(f"    {_q(t)}:")
                for s, vers in serials.items():
                    lines.append(f"      {s}:")
                    for v, st in vers.items():
                        lines += [f"        {_q(v)}:", f"          Enabled: {'true' if st else 'false'}"]
    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write("".join(kept_blocks) + ("\n".join(lines) + "\n" if mine else ""))
    return on
