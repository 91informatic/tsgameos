#!/bin/bash
# TS GameOS - installazione automatica e diagnostica.
# Batocera esegue /boot/postshare.sh appena la partizione dei dati (/userdata)
# è montata, prima di avviare EmulationStation.
#
#  - Ad ogni avvio copia i registri dell'avvio precedente nella cartella
#    "tsgame-registri" della chiavetta (unità BATOCERA, leggibile da Windows).
#  - Se sulla chiavetta c'è un file chiamato "tsgame-off" (anche .txt), TS GameOS
#    viene disattivato: Batocera torna al suo menu e al suo tema originali.
#  - Altrimenti, alla prima accensione e ad ogni nuova versione, installa TS GameOS.
# Developed by Tommaso Anello - TS Software

BOOT="${TSGAME_BOOT:-/boot}"
UD="${TSGAME_USERDATA:-/userdata}"

# eventuale script originale, conservato dal costruttore dell'immagine
[ -f "$BOOT/postshare.orig.sh" ] && bash "$BOOT/postshare.orig.sh" "$@"

[ "$1" = "start" ] || exit 0
[ -d "$UD" ] || exit 0

ESCFG="$UD/system/configs/emulationstation"
LOGS="$UD/system/logs"
OUT="$BOOT/tsgame-registri"

# ------------------------------------------------ 1. registri sulla chiavetta
copy_logs() {
  mkdir -p "$OUT" 2>/dev/null || return 0
  {
    echo "TS GameOS - registri copiati il $(date '+%Y-%m-%d %H:%M:%S')"
    echo "Batocera: $(cat /usr/share/batocera/batocera.version 2>/dev/null)"
    echo "Kernel: $(uname -a)"
    echo
    echo "== Schede video"
    lspci 2>/dev/null | grep -Ei 'vga|3d|display'
    echo
    echo "== Driver caricati"
    lsmod 2>/dev/null | grep -Ei 'nvidia|nouveau|amdgpu|radeon|i915|xe '
    echo
    echo "== Processore"
    grep -m1 'model name' /proc/cpuinfo 2>/dev/null
    echo
    echo "== File di TS GameOS"
    ls -la "$ESCFG"/es_systems_tsgame.cfg "$UD/system/tsgame" 2>&1
    grep -o '<string name="ThemeSet"[^>]*>' "$ESCFG/es_settings.cfg" 2>/dev/null
  } > "$OUT/sistema.txt" 2>&1
  [ -d "$LOGS" ] && for f in "$LOGS"/*; do
    [ -f "$f" ] && tail -c 400000 "$f" > "$OUT/$(basename "$f").txt" 2>/dev/null
  done
  find "$UD/system" -maxdepth 4 -name 'es_log*.txt' 2>/dev/null | while read -r f; do
    tail -c 400000 "$f" > "$OUT/$(basename "$f")" 2>/dev/null
  done
  [ -f /var/log/messages ] && tail -c 400000 /var/log/messages > "$OUT/messages.txt" 2>/dev/null
  dmesg 2>/dev/null | tail -n 400 > "$OUT/dmesg.txt"
  sync
}
copy_logs

# ------------------------------------------------ 2. interruttore di sicurezza
if ls "$BOOT"/tsgame-off* >/dev/null 2>&1; then
  rm -f "$ESCFG/es_systems_tsgame.cfg"
  if [ -f "$ESCFG/es_settings.cfg" ]; then
    # torna al tema predefinito di Batocera togliendo la scelta del tema TS
    sed -i '/<string name="ThemeSet" value="ts-gameos"/d' "$ESCFG/es_settings.cfg"
  fi
  rm -f "$UD/system/tsgame"/.installato-*
  echo "TS GameOS disattivato il $(date '+%Y-%m-%d %H:%M:%S') (file tsgame-off presente)" > "$OUT/stato.txt"
  sync
  exit 0
fi

# ------------------------------------------------ 3. installazione
SRC="$BOOT/tsgameos"
[ -d "$SRC" ] || exit 0
VER="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
MARK="$UD/system/tsgame/.installato-$VER"
[ -f "$MARK" ] && { echo "TS GameOS $VER attivo" > "$OUT/stato.txt"; sync; exit 0; }

mkdir -p "$LOGS" "$UD/system/tsgame"
if TSGAME_USERDATA="$UD" sh "$SRC/batocera/install.sh" --set-theme > "$LOGS/tsgame-install.log" 2>&1; then
  touch "$MARK"
  echo "TS GameOS $VER installato il $(date '+%Y-%m-%d %H:%M:%S')" > "$OUT/stato.txt"
else
  echo "Installazione di TS GameOS $VER NON riuscita: vedi tsgame-install.log.txt" > "$OUT/stato.txt"
fi
cp "$LOGS/tsgame-install.log" "$OUT/tsgame-install.log.txt" 2>/dev/null
sync
exit 0
