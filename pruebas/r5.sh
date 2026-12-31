#!/bin/bash
# R5: guarda los casos con el árbol de antes ($1) y el de ahora, y los compara. Lo demás: los casos (por un trozo del nombre).
# Fotogramas con estrellas reales: pruebas/salidas/tmp_r5/frames_r5p (generate.py --panoramica --solo 23)
cd "$(dirname "$0")/.." || exit 1
antes=$1; shift
S=$PWD/pruebas/salidas/tmp_r5; mkdir -p "$S"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_FRAMES=${OUTER_FRAMES:-$S/frames_r5p} OUTER_SHADERS=0
for x in "antes $antes" "ahora $PWD"; do
	set -- "${@}"; read -r n arbol <<<"$x"
	e=$(mktemp -d -p "$S"); XDG_STATE_HOME=$e python3 pruebas/r5_iguales.py guardar "$arbol" "$S/$n.pkl" "$@" || exit 1
	command rm -rf "$e"
done
python3 pruebas/r5_iguales.py comparar "$S/antes.pkl" "$S/ahora.pkl"
