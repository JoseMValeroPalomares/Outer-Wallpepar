#!/bin/bash
# Pasar uno o pano y, opcionalmente, un momento.
set -eu
cd "$(dirname "$0")/.."
S=$PWD/pruebas/salidas/k9
mkdir -p "$S"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so TMPDIR=$S
for modo in ${1:-uno pano}; do
    for momento in ${2:-dia crepusculo noche}; do
        XDG_STATE_HOME=$(mktemp -d -p "$S")
        export XDG_STATE_HOME OUTER_FRAMES=$PWD/cache/frames/$modo
        nice -n 19 ionice -c 3 python3 pruebas/k9_vista.py "$modo" "$momento"
    done
done
