#!/bin/bash
# Las escenas reales de K7 con las texturas de cada monitor. Sin red ni estado del escritorio.
set -eu
cd "$(dirname "$0")/.."
S=$PWD/pruebas/salidas/k7
mkdir -p "$S"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so TMPDIR=$S
foto() {
    local nombre=$1 fecha=$2 hora=$3 tiempo=${4:-"0 0 0 5 250"}
    if [[ -n ${SOLO:-} && " $SOLO " != *" $nombre "* ]]; then return; fi
    for modo in ${MODOS:-uno pano}; do
        XDG_STATE_HOME=$(mktemp -d -p "$S")
        export XDG_STATE_HOME
        export OUTER_FRAMES=$PWD/cache/frames/$modo
        local opciones=()
        if [[ $modo = pano ]]; then opciones+=(--mesa); fi
        nice -n 19 ionice -c 3 python3 pruebas/foto.py "$S/${modo}_$nombre.png" --fecha "$fecha" --hora "$hora" --tiempo "$tiempo" "${opciones[@]}"
    done
}
foto dia 2027-05-28 09:30
foto crepusculo 2027-12-03 18:20
foto noche 2027-03-22 23:00
foto roja 2029-06-26 05:22
foto orto 2027-03-23 21:40
