#!/bin/bash
# TS GameOS - installazione automatica.
# Batocera esegue /boot/postshare.sh appena la partizione dei dati (/userdata)
# è montata, prima di avviare EmulationStation. Alla prima accensione, e ogni
# volta che sulla chiavetta c'è una versione nuova, installa TS GameOS dalla
# cartella /boot/tsgameos e imposta il tema TS.
# Developed by Tommaso Anello - TS Software

# eventuale script originale, conservato dal costruttore dell'immagine
[ -f /boot/postshare.orig.sh ] && bash /boot/postshare.orig.sh "$@"

[ "$1" = "start" ] || exit 0
SRC=/boot/tsgameos
[ -d "$SRC" ] && [ -d /userdata ] || exit 0

VER="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
MARK="/userdata/system/tsgame/.installato-$VER"
[ -f "$MARK" ] && exit 0

mkdir -p /userdata/system/logs /userdata/system/tsgame
if sh "$SRC/batocera/install.sh" --set-theme > /userdata/system/logs/tsgame-install.log 2>&1; then
  touch "$MARK"
fi
exit 0
