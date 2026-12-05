#!/bin/sh
# Crea l'immagine TS GameOS da flashare con balenaEtcher, partendo dall'immagine
# ufficiale di Batocera per PC (x86_64) scaricata da batocera.org.
#
# Uso:   sh crea-immagine.sh batocera-x86_64-<versione>.img.gz
#        (lo stesso script viene usato dalla costruzione automatica su GitHub)
# Serve: Linux, macOS o Windows con WSL; python3, gzip e mtools
#        (Debian/Ubuntu/WSL: sudo apt install mtools   macOS: brew install mtools)
# Non serve essere amministratori: l'immagine viene modificata senza montarla.
set -e

IN="$1"
[ -n "$IN" ] && [ -f "$IN" ] || { echo "uso: sh crea-immagine.sh batocera-x86_64-<versione>.img.gz"; exit 1; }
for t in python3 gzip mcopy mdir; do
  command -v "$t" >/dev/null 2>&1 || { echo "Manca '$t'. Installa mtools/python3 e riprova."; exit 1; }
done

HERE="$(cd "$(dirname "$0")" && pwd)"
PROJ="$(cd "$HERE/.." && pwd)"
VER="$(cat "$PROJ/VERSION")"
OUT="TS-GameOS-$VER-x86_64.img.gz"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/tsgameos.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
IMG="$WORK/disco.img"

echo "1/5 Estraggo l'immagine di Batocera..."
case "$IN" in
  *.gz) gzip -dc "$IN" > "$IMG" ;;
  *.img) cp "$IN" "$IMG" ;;
  *) echo "Formato non riconosciuto: serve .img.gz o .img"; exit 1 ;;
esac

echo "2/5 Cerco la partizione di avvio BATOCERA..."
OFF="$(python3 "$HERE/trova_partizione.py" "$IMG")"
P="$IMG@@$OFF"
export MTOOLS_SKIP_CHECK=1
mdir -i "$P" ::/ >/dev/null

echo "3/5 Copio TS GameOS nella partizione di avvio..."
STAGE="$WORK/tsgameos"
mkdir -p "$STAGE"
cp -R "$PROJ/tsgame" "$PROJ/data" "$PROJ/bin" "$PROJ/batocera" "$PROJ/theme" "$PROJ/VERSION" "$PROJ/README.md" "$STAGE/"
find "$STAGE" -name '__pycache__' -prune -exec rm -rf {} +
mcopy -i "$P" -o -s "$STAGE" ::/

echo "4/5 Attivo l'installazione al primo avvio..."
if mdir -i "$P" ::/postshare.sh >/dev/null 2>&1 && ! mdir -i "$P" ::/postshare.orig.sh >/dev/null 2>&1; then
  # c'era già uno script: lo conserviamo e il nostro lo richiama
  mcopy -i "$P" ::/postshare.sh "$WORK/orig.sh"
  if ! grep -q "TS GameOS" "$WORK/orig.sh"; then
    mcopy -i "$P" -o "$WORK/orig.sh" ::/postshare.orig.sh
  fi
fi
mcopy -i "$P" -o "$HERE/postshare.sh" ::/postshare.sh

echo "5/5 Comprimo l'immagine finale..."
if command -v pigz >/dev/null 2>&1; then pigz -c "$IMG" > "$OUT"; else gzip -c "$IMG" > "$OUT"; fi
echo
echo "Pronta: $OUT"
echo "Aprila con balenaEtcher e scrivila sulla chiavetta o sul disco."
echo "Al primo avvio Batocera prepara il disco e TS GameOS si installa da solo prima che parta il menu."
