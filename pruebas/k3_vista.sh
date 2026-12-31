#!/bin/bash
# K3: vista previa de la composición sin tocar lo que se ve: genera el paso 23 (el de las fotos) de un monitor y de la
# panorámica en pruebas/salidas/tmp_k3/frames_ETIQUETA{,p} y saca las fotos (mediodía y atardecer, sin nubes) en
# pruebas/salidas/k3/ETIQUETA/{uno,pano}_HHMM.png.   Uso: pruebas/k3_vista.sh ETIQUETA [HORAS…]
set -e
cd "$(dirname "$0")/.."
et=$1; shift
horas=${*:-13:30 17:25}
base=$PWD/pruebas/salidas/tmp_k3
fu=$base/frames_$et; fp=$base/frames_${et}p; sal=pruebas/salidas/k3/$et
mkdir -p "$fu" "$fp" "$sal"
OUTER_FRAMES=$fu nice -n 19 ionice -c 3 python3 src/generate.py --solo 23 --monitor eDP-1 > "$sal/gen_uno.log" 2>&1
OUTER_FRAMES=$fp nice -n 19 ionice -c 3 python3 src/generate.py --panoramica --solo 23 > "$sal/gen_pano.log" 2>&1
for m in eDP-1 HDMI-A-1; do [ -e "$fp/$m" ] || ln -sfn "pano/$m" "$fp/$m"; done
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so
XDG_STATE_HOME=$(mktemp -d -p "$base") OUTER_FRAMES=$fu python3 pruebas/foto.py "$sal/uno.png" --fecha 2026-12-09 \
    --hora $horas --tiempo "0 0 0 5 250" 2>&1 | grep -E "png|rror" &
XDG_STATE_HOME=$(mktemp -d -p "$base") OUTER_FRAMES=$fp python3 pruebas/foto.py "$sal/pano.png" --mesa --fecha 2026-12-09 \
    --hora $horas --tiempo "0 0 0 5 250" 2>&1 | grep -E "png|rror"
wait
