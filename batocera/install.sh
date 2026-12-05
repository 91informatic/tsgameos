#!/bin/sh
# Installa TS GameOS su un Batocera già funzionante (x86_64), senza ricompilare il sistema.
# Uso: copia la cartella tsgameos sul PC Batocera, poi via SSH:  sh tsgameos/batocera/install.sh
set -e
SET_THEME=0; RESTART_ES=0
for a in "$@"; do
  case "$a" in
    --set-theme) SET_THEME=1 ;;
    --restart-es) RESTART_ES=1 ;;
  esac
done
SRC="$(cd "$(dirname "$0")/.." && pwd)"
U="${TSGAME_USERDATA:-/userdata}"
DEST="$U/system/tsgame/app"
ESDIR="$U/system/configs/emulationstation"
STOCK="${TSGAME_STOCK_ES:-/usr/share/emulationstation/es_systems.cfg}"

mkdir -p "$DEST" "$ESDIR" "$U/system/tsgame"
cp -r "$SRC/tsgame" "$SRC/data" "$SRC/bin" "$DEST/"
chmod +x "$DEST"/bin/*

# tema TS: i file del tema si aggiornano, la grafica già scaricata in systems/ resta
mkdir -p "$U/themes/ts-gameos"
cp "$SRC/theme/ts-gameos/theme.xml" "$U/themes/ts-gameos/"
cp -r "$SRC/theme/ts-gameos/art" "$U/themes/ts-gameos/"
TSGAME_THEME_DIR="$U/themes/ts-gameos" TSGAME_STATE_DIR="$U/system/tsgame" "$DEST/bin/tsgame-assets" init

python3 - "$STOCK" "$SRC/batocera/es_systems_tsgame.cfg" "$ESDIR/es_systems_tsgame.cfg" "$DEST" <<'PY'
import re, sys
stock, template, out, dest = sys.argv[1:5]
def from_stock():
    xml = open(stock, encoding="utf-8").read()
    blocks = []
    for name in ("ps3", "xbox360"):
        m = re.search(r"<system>(?:(?!</system>).)*?<name>%s</name>.*?</system>" % name, xml, re.S)
        if not m:
            return None
        b = m.group(0)
        b = re.sub(r"<command>\s*emulatorlauncher\s+(.*?)</command>",
                   lambda c: "<command>%s/bin/tsgame-launch --system %s --rom %%ROM%% -- %s</command>" % (dest, name, c.group(1).strip()),
                   b, flags=re.S)
        if "tsgame-launch" not in b:
            return None
        blocks.append("  " + b)
    return '<?xml version="1.0"?>\n<systemList>\n' + "\n".join(blocks) + "\n</systemList>\n"
try:
    res = from_stock()
except OSError:
    res = None
if res is None:
    print("Copia dal file originale non riuscita: uso il modello incluso.")
    res = open(template, encoding="utf-8").read().replace("@TSGAME@", dest)
open(out, "w", encoding="utf-8").write(res)
print("Scritto", out)
PY

ES_INIT=/etc/init.d/S31emulationstation
if [ "$RESTART_ES" = 1 ] && [ -x "$ES_INIT" ]; then
  # EmulationStation salva le sue impostazioni quando si chiude: va fermato prima di cambiare il tema
  "$ES_INIT" stop || true
fi

if [ "$SET_THEME" = 1 ]; then
  python3 - "$ESDIR/es_settings.cfg" <<'PY'
import os, re, sys
p = sys.argv[1]
line = '\t<string name="ThemeSet" value="ts-gameos" />'
txt = open(p, encoding="utf-8").read() if os.path.isfile(p) else '<?xml version="1.0"?>\n<config>\n</config>\n'
if re.search(r'<string name="ThemeSet"[^>]*/>', txt):
    txt = re.sub(r'<string name="ThemeSet"[^>]*/>', line.strip(), txt)
elif "</config>" in txt:
    txt = txt.replace("</config>", line + "\n</config>")
else:
    txt = txt.rstrip() + "\n" + line + "\n"
open(p, "w", encoding="utf-8").write(txt)
print("Tema impostato: ts-gameos")
PY
fi

if [ "$RESTART_ES" = 1 ] && [ -x "$ES_INIT" ]; then
  "$ES_INIT" start || true
fi

echo "Installato in $DEST"
echo "Riavvia EmulationStation (o il PC) per attivarlo."
echo "Tema: Menu > Impostazioni interfaccia > Tema > ts-gameos"
echo "Grafica console:  $DEST/bin/tsgame-assets install <pacchetto|URL|chiavetta>"
echo "Controllo BIOS:   $DEST/bin/tsgame-bios check"
echo "Hardware/fascia:  $DEST/bin/tsgame-hw"
