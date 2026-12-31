#!/bin/sh
# Fase J: pruebas/hoja_eventos.py con los fotogramas del aspecto de K6 (sin regenerar los de verdad) y un estado temporal.
#   pruebas/j_hoja.sh CARPETA [condición…] [--otros] [--solo evento…]     → pruebas/salidas/j/CARPETA/
cd "$(dirname "$0")/.." || exit 1
XDG_STATE_HOME=$(mktemp -d); export XDG_STATE_HOME
export OUTER_FRAMES="$PWD/pruebas/salidas/tmp_k6/frames_k63" LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so
destino=$1; shift
nice -n 19 ionice -c 3 python3 "${GUION:-pruebas/hoja_eventos.py}" "pruebas/salidas/j/$destino" "$@"  # (para la de temporada, CARPETA = …/hoja.png)
r=$?
command rm -r "$XDG_STATE_HOME"
exit $r
