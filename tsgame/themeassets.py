"""Gestore della grafica delle console (loghi, video, sfondi) per il tema TS GameOS.

TS GameOS non contiene loghi o video delle console: sono marchi e opere dei
rispettivi proprietari. Questo strumento li scarica da un pacchetto grafico
scelto dall'utente (per esempio un tema della community con una licenza
adatta) o li legge da una chiavetta, riconosce a quale console appartiene
ogni file e lo installa negli spazi del tema TS:

    <theme_dir>/systems/<sistema>/logo.svg|png   logo della console
    <theme_dir>/systems/<sistema>/video.mp4      breve video del menu
    <theme_dir>/systems/<sistema>/art.png|jpg    immagine di sfondo

Per ogni file installato registra provenienza e licenza in systems/credits.json.

Comandi:
    tsgame-assets sources                               pacchetti registrati
    tsgame-assets add-source NOME URL [--license L]     registra un pacchetto (.zip)
    tsgame-assets remove-source NOME
    tsgame-assets install NOME|URL|CARTELLA|FILE.zip [--systems ps3,xbox360] [--force] [--dry-run]
    tsgame-assets status [--json]                       cosa c'è per ogni console
    tsgame-assets remove SISTEMA                        torna alla grafica TS di ripiego
    tsgame-assets init                                  prepara il tema (dopo l'installazione)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

from .launcher import DATA, load_paths

IMG = {".svg": 0, ".png": 1, ".webp": 2, ".jpg": 3, ".jpeg": 3}   # ordine di preferenza per i loghi
VID = {".mp4": 0, ".webm": 1, ".mkv": 2}
ROLE_LOGO = {"logo", "logos", "wheel", "marquee", "emblem"}
ROLE_ART = {"background", "backgrounds", "bg", "fanart", "art", "artwork", "screenshot", "image", "images", "console", "controller"}
ROLE_VIDEO = {"video", "videos", "intro", "preview"}
ROLE_WORDS = ROLE_LOGO | ROLE_ART | ROLE_VIDEO | {"system", "systems", "dark", "light", "white", "black", "color", "colour", "small", "big"}
MAX_DOWNLOAD = 2 * 1024 ** 3          # 2 GB
MAX_FILE = {"logo": 5 * 1024 ** 2, "art": 30 * 1024 ** 2, "video": 80 * 1024 ** 2}


# ------------------------------------------------------------------ dati
def load_systems() -> dict:
    with open(os.path.join(DATA, "systems.json"), encoding="utf-8") as f:
        return json.load(f)["systems"]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def alias_index(systems: dict) -> dict[str, str]:
    idx = {}
    for key, s in systems.items():
        for a in [key, s["name"], *s["aliases"]]:
            idx.setdefault(_norm(a), key)
    return idx


def sources_path(paths: dict) -> str:
    return os.path.join(paths["state_dir"], "asset_sources.json")


def load_sources(paths: dict) -> list[dict]:
    out = []
    for p in (os.path.join(DATA, "asset_sources.json"), sources_path(paths)):
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                for s in json.load(f).get("sources", []):
                    out = [o for o in out if o["name"] != s["name"]] + [s]
    return out


def save_user_sources(paths: dict, sources: list[dict]) -> None:
    os.makedirs(paths["state_dir"], exist_ok=True)
    with open(sources_path(paths), "w", encoding="utf-8") as f:
        json.dump({"sources": sources}, f, indent=2, ensure_ascii=False)


# ------------------------------------------------------------------ riconoscimento
def classify(relpath: str, idx: dict[str, str]) -> tuple[str, str] | None:
    """Da un percorso dentro il pacchetto ricava (sistema, tipo). None se non è grafica di una console."""
    rel = relpath.replace("\\", "/")
    parts = [p for p in rel.split("/") if p]
    if not parts:
        return None
    stem, ext = os.path.splitext(parts[-1])
    ext = ext.lower()
    if ext not in IMG and ext not in VID:
        return None
    words = set()
    for seg in parts[:-1] + [stem]:
        words |= set(re.split(r"[^a-z0-9]+", seg.lower()))

    # sistema: dal nome del file ripulito dalle parole di ruolo, poi dalle cartelle (la più vicina vince)
    system = None
    toks = [t for t in re.split(r"[^a-z0-9]+", stem.lower()) if t and t not in ROLE_WORDS]
    for cand in ("".join(toks), *toks):
        if cand and cand in idx:
            system = idx[cand]
            break
    if not system:
        for seg in reversed(parts[:-1]):
            if _norm(seg) in idx:
                system = idx[_norm(seg)]
                break
    if not system:
        return None

    if ext in VID:
        kind = "video"
    elif words & ROLE_LOGO:
        kind = "logo"
    elif words & ROLE_ART:
        kind = "art"
    else:
        kind = "logo" if ext == ".svg" else "art"
    return system, kind


def _score(kind: str, relpath: str, size: int) -> tuple:
    ext = os.path.splitext(relpath)[1].lower()
    low = relpath.lower()
    if kind == "logo":   # svg prima, poi file con "logo" nel percorso, poi percorso più corto
        return (IMG.get(ext, 9), 0 if "logo" in low else 1, "dark" in low, len(low))
    if kind == "video":
        return (VID.get(ext, 9), -size)
    return (0 if ext in (".png", ".webp") else 1, -size)


def pick(entries: list[tuple[str, int]], idx: dict[str, str], only: set[str] | None) -> dict:
    """entries: [(percorso, dimensione)] -> {sistema: {tipo: percorso}} scegliendo il file migliore."""
    best: dict[tuple[str, str], tuple] = {}
    for rel, size in entries:
        c = classify(rel, idx)
        if not c:
            continue
        system, kind = c
        if only and system not in only:
            continue
        if size > MAX_FILE[kind] or size == 0:
            continue
        sc = _score(kind, rel, size)
        if (system, kind) not in best or sc < best[(system, kind)][0]:
            best[(system, kind)] = (sc, rel)
    out: dict = {}
    for (system, kind), (_sc, rel) in best.items():
        out.setdefault(system, {})[kind] = rel
    return out


# ------------------------------------------------------------------ origine dei file
def download(url: str, cache_dir: str, progress=None) -> str:
    """Scarica un .zip via HTTPS nella cache. Restituisce il percorso locale."""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https":
        raise ValueError("Sono accettati solo indirizzi https://")
    os.makedirs(cache_dir, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]", "_", (u.netloc + u.path).strip("/"))[-120:] or "pacchetto"
    dest = os.path.join(cache_dir, name if name.endswith(".zip") else name + ".zip")
    req = urllib.request.Request(url, headers={"User-Agent": "TS-GameOS/0.1"})
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        if total > MAX_DOWNLOAD:
            raise ValueError("Pacchetto troppo grande")
        done = 0
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            done += len(chunk)
            if done > MAX_DOWNLOAD:
                raise ValueError("Pacchetto troppo grande")
            f.write(chunk)
            if progress:
                progress(done, total)
    if not zipfile.is_zipfile(tmp):
        os.remove(tmp)
        raise ValueError("Il file scaricato non è un archivio .zip")
    os.replace(tmp, dest)
    return dest


class Source:
    """Accesso uniforme a un .zip o a una cartella (es. chiavetta USB)."""

    def __init__(self, path: str):
        self.path = path
        self.zip = zipfile.ZipFile(path) if os.path.isfile(path) else None

    def entries(self) -> list[tuple[str, int]]:
        if self.zip:
            return [(i.filename, i.file_size) for i in self.zip.infolist()
                    if not i.is_dir() and not i.filename.startswith("/") and ".." not in i.filename.split("/")]
        out = []
        for root, _d, files in os.walk(self.path):
            for n in files:
                full = os.path.join(root, n)
                if not os.path.islink(full):
                    out.append((os.path.relpath(full, self.path), os.path.getsize(full)))
        return out

    def copy_to(self, rel: str, dest: str) -> None:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + ".part"
        if self.zip:
            with self.zip.open(rel) as src, open(tmp, "wb") as out:
                shutil.copyfileobj(src, out)
        else:
            shutil.copyfile(os.path.join(self.path, rel), tmp)
        os.replace(tmp, dest)

    def close(self):
        if self.zip:
            self.zip.close()


# ------------------------------------------------------------------ installazione
def _credits_path(theme_dir: str) -> str:
    return os.path.join(theme_dir, "systems", "credits.json")


def load_credits(theme_dir: str) -> dict:
    p = _credits_path(theme_dir)
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_credits(theme_dir: str, credits: dict) -> None:
    p = _credits_path(theme_dir)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(credits, f, indent=2, ensure_ascii=False)


def install(src_path: str, theme_dir: str, source_name: str, license_: str,
            only: set[str] | None = None, force: bool = False, dry_run: bool = False) -> list[dict]:
    idx = alias_index(load_systems())
    src = Source(src_path)
    try:
        chosen = pick(src.entries(), idx, only)
        credits = load_credits(theme_dir)
        report = []
        for system, kinds in sorted(chosen.items()):
            folder = os.path.join(theme_dir, "systems", system)
            for kind, rel in sorted(kinds.items()):
                ext = os.path.splitext(rel)[1].lower().replace(".jpeg", ".jpg")
                existing = [n for n in (os.listdir(folder) if os.path.isdir(folder) else [])
                            if os.path.splitext(n)[0] == kind]
                user_file = existing and credits.get(system, {}).get(kind) is None \
                    and not credits.get(system, {}).get(f"{kind}_fallback")
                if os.path.exists(os.path.join(folder, ".keep")) or (user_file and not force):
                    report.append({"system": system, "kind": kind, "file": rel, "action": "saltato (file tuo)"})
                    continue
                report.append({"system": system, "kind": kind, "file": rel, "action": "installato"})
                if dry_run:
                    continue
                for n in existing:
                    os.remove(os.path.join(folder, n))
                src.copy_to(rel, os.path.join(folder, kind + ext))
                c = credits.setdefault(system, {})
                c.pop(f"{kind}_fallback", None)
                c[kind] = {"source": source_name, "license": license_, "original": rel,
                           "installed": dt.datetime.now().isoformat(timespec="seconds")}
        if not dry_run:
            _save_credits(theme_dir, credits)
        return report
    finally:
        src.close()




def ensure_fallbacks(theme_dir: str) -> list[str]:
    """Ogni console senza video riceve l'animazione TS: il menu non resta mai vuoto."""
    credits = load_credits(theme_dir)
    added = []
    for system in load_systems():
        folder = os.path.join(theme_dir, "systems", system)
        os.makedirs(folder, exist_ok=True)
        # senza logo EmulationStation scrive il nome della console nel carosello:
        # meglio di un pittogramma uguale per tutte, quindi niente logo di ripiego.
        vid = os.path.join(DATA, "fallback_video.mp4")
        if os.path.isfile(vid) and not any(os.path.splitext(n)[0] == "video" for n in os.listdir(folder)):
            shutil.copyfile(vid, os.path.join(folder, "video.mp4"))
            credits.setdefault(system, {})["video_fallback"] = True
            added.append(system)
    _save_credits(theme_dir, credits)
    write_system_themes(theme_dir)
    return added


def write_system_themes(theme_dir: str) -> list[str]:
    """Scrive <theme>/<sistema>/theme.xml con i file reali di systems/<sistema>/.

    EmulationStation cerca il tema di ogni console nella cartella col suo nome:
    generando questi file non serve sapere in anticipo se il logo sarà .svg o .png.
    """
    written = []
    for system in load_systems():
        folder = os.path.join(theme_dir, "systems", system)
        files = {os.path.splitext(n)[0]: n for n in (os.listdir(folder) if os.path.isdir(folder) else [])}
        parts = []
        if "logo" in files:
            parts.append(f'    <image name="logo"><path>./../systems/{system}/{files["logo"]}</path></image>')
        if "video" in files:
            parts.append(f'    <video name="sysvideo" extra="true"><path>./../systems/{system}/{files["video"]}</path></video>')
        if "art" in files:
            parts.append(f'    <image name="sysart" extra="true"><path>./../systems/{system}/{files["art"]}</path></image>')
        logo_list = (f'\n  <view name="basic, detailed, video, grid">\n    <image name="logo"><path>./../systems/{system}/{files["logo"]}</path></image>\n  </view>'
                     if "logo" in files else "")
        xml = ("<!-- generato da tsgame-assets: non modificare a mano -->\n<theme>\n  <formatVersion>7</formatVersion>\n"
               "  <include>./../theme.xml</include>\n  <view name=\"system\">\n" + "\n".join(parts) +
               "\n  </view>" + logo_list + "\n</theme>\n")
        os.makedirs(os.path.join(theme_dir, system), exist_ok=True)
        with open(os.path.join(theme_dir, system, "theme.xml"), "w", encoding="utf-8") as f:
            f.write(xml)
        written.append(system)
    return written


def remove(theme_dir: str, system: str) -> None:
    folder = os.path.join(theme_dir, "systems", system)
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    credits = load_credits(theme_dir)
    credits.pop(system, None)
    _save_credits(theme_dir, credits)
    ensure_fallbacks(theme_dir)


def status(theme_dir: str) -> list[dict]:
    credits = load_credits(theme_dir)
    out = []
    for key, s in load_systems().items():
        folder = os.path.join(theme_dir, "systems", key)
        files = os.listdir(folder) if os.path.isdir(folder) else []
        have = {os.path.splitext(n)[0] for n in files}
        c = credits.get(key, {})
        out.append({
            "system": key, "name": s["name"],
            "logo": "sì" if "logo" in have else "nome scritto",
            "video": "ripiego TS" if c.get("video_fallback") else ("sì" if "video" in have else "no"),
            "art": "sì" if "art" in have else "no",
            "source": sorted({v["source"] for v in c.values() if isinstance(v, dict)}),
        })
    return out


# ------------------------------------------------------------------ CLI
def _resolve(target: str, paths: dict) -> tuple[str, str, str]:
    """-> (percorso locale, nome sorgente, licenza)"""
    for s in load_sources(paths):
        if s["name"] == target:
            return _resolve_url(s["url"], paths) , s["name"], s.get("license", "non indicata")
    if target.startswith("https://"):
        return _resolve_url(target, paths), target, "non indicata"
    if os.path.exists(target):
        return target, os.path.basename(target.rstrip("/")), "non indicata"
    raise SystemExit(f"Non trovo '{target}': né un pacchetto registrato, né un URL https, né un file/cartella.")


def _resolve_url(url: str, paths: dict) -> str:
    def bar(done, total):
        if total:
            print(f"\r  scaricamento {done * 100 // total}%", end="", file=sys.stderr)
    path = download(url, os.path.join(paths["state_dir"], "cache"), bar)
    print(file=sys.stderr)
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tsgame-assets", description="Grafica delle console per il tema TS GameOS")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sources")
    a = sub.add_parser("add-source"); a.add_argument("name"); a.add_argument("url"); a.add_argument("--license", default="non indicata")
    r = sub.add_parser("remove-source"); r.add_argument("name")
    i = sub.add_parser("install"); i.add_argument("target")
    i.add_argument("--systems"); i.add_argument("--force", action="store_true"); i.add_argument("--dry-run", action="store_true")
    st = sub.add_parser("status"); st.add_argument("--json", action="store_true")
    rm = sub.add_parser("remove"); rm.add_argument("system")
    sub.add_parser("init", help="prepara il tema: grafica TS di ripiego per ogni console")
    args = ap.parse_args(argv)
    paths = load_paths()
    theme = paths["theme_dir"]

    if args.cmd == "sources":
        srcs = load_sources(paths)
        print("\n".join(f"{s['name']:<20} {s['url']}  (licenza: {s.get('license', 'non indicata')})" for s in srcs)
              or "Nessun pacchetto registrato. Aggiungine uno con: tsgame-assets add-source NOME URL")
        return 0
    if args.cmd == "add-source":
        if not args.url.startswith("https://"):
            raise SystemExit("L'indirizzo deve iniziare con https://")
        user = [s for s in load_sources(paths) if s["name"] != args.name]
        save_user_sources(paths, user + [{"name": args.name, "url": args.url, "license": args.license}])
        print(f"Registrato '{args.name}'. Installa con: tsgame-assets install {args.name}")
        return 0
    if args.cmd == "remove-source":
        save_user_sources(paths, [s for s in load_sources(paths) if s["name"] != args.name])
        return 0
    if args.cmd == "install":
        local, name, lic = _resolve(args.target, paths)
        only = set(args.systems.split(",")) if args.systems else None
        rep = install(local, theme, name, lic, only, args.force, args.dry_run)
        for x in rep:
            print(f"{x['system']:<13} {x['kind']:<6} {x['action']:<20} {x['file']}")
        if not rep:
            print("Nessun logo o video di console riconosciuto nel pacchetto.")
        if not args.dry_run:
            ensure_fallbacks(theme)
            print("Fatto. Riavvia EmulationStation per vedere la nuova grafica.")
        return 0
    if args.cmd == "status":
        rows = status(theme)
        if args.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        else:
            for x in rows:
                print(f"{x['name']:<22} logo: {x['logo']:<11} video: {x['video']:<3} sfondo: {x['art']:<3} {', '.join(x['source'])}")
        return 0
    if args.cmd == "remove":
        remove(theme, args.system)
        return 0
    if args.cmd == "init":
        added = ensure_fallbacks(theme)
        print(f"Tema pronto in {theme} ({len(added)} console con grafica TS di ripiego).")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
