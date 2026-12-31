#!/bin/bash
# Pasar uno o pano y, opcionalmente, un momento.
set -eu
cd "$(dirname "$0")/.."
S=$PWD/pruebas/salidas/k8
mkdir -p "$S"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so TMPDIR=$S
for modo in ${1:-uno pano}; do
    for momento in ${2:-dia crepusculo noche nieve}; do
        XDG_STATE_HOME=$(mktemp -d -p "$S")
        export XDG_STATE_HOME OUTER_FRAMES=$PWD/cache/frames/$modo
        nice -n 19 ionice -c 3 python3 pruebas/k8_vista.py "$modo" "$momento"
    done
done
