#!/usr/bin/env bash
# (L3) Fotos de la laguna: pruebas/l3_fotos.sh NOMBRE [opciones de foto.py…]; deja pruebas/salidas/laguna/v_NOMBRE.png (escena
# entera) y r_NOMBRE.png (lo que ve el monitor grande, a su tamaño).
cd "$(dirname "$0")/.." || exit 1
S=$PWD/pruebas/salidas/laguna; n=$1; shift; mkdir -p "$S/e_$n"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so AMBIENTE_MUDO=1
XDG_STATE_HOME=$S/e_$n timeout 110 nice -n 19 python3 pruebas/foto.py "$S/v_$n.png" --contemplar "$@" >"$S/$n.log" 2>&1 || echo "falla $n"
grep -v '^$\|gpu: Mesa\|v_' "$S/$n.log" | head -8
python3 - "$S" "$n" <<'P'
import sys; from PIL import Image
S,n=sys.argv[1:]; im=Image.open(f"{S}/v_{n}.png")
if im.width>4000: im=im.resize((1920,1080),Image.LANCZOS,box=(2031.63,.14,2031.63+1920*1.5814,.14+1080*1.5814))
im.save(f"{S}/r_{n}.png")
P
command rm -r "$S/e_$n"
