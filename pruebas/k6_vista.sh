#!/bin/bash
# K6: fotos del espacio con lo de ahora (capa en vivo y fotogramas de prueba en pruebas/salidas/tmp_k6/frames_k6, sin
# tocar lo que se ve), con los mismos momentos que las de antes (pruebas/k6_espacio.sh) y alguno más.
#   pruebas/k6_vista.sh ETIQUETA [NOMBRE…]   → pruebas/salidas/k6/ETIQUETA/NOMBRE.png
# Sin luna: 2026-12-09 22:30 (bajo el horizonte); con luna: 2026-12-22 22:30 (casi llena, alta).
# Los fotogramas de prueba: OUTER_FRAMES=…/frames_k6 python3 src/generate.py --solo 0,1,3,6,7,10,23,33,38,40,42,43 --monitor eDP-1
set -u
cd "$(dirname "$0")/.."
et=$1; shift
B=$PWD/pruebas/salidas/tmp_k6; S=pruebas/salidas/k6/$et; F=${K6_FRAMES:-$B/frames_k6}
mkdir -p "$S"
declare -A M=(
	[dia]="--fecha 2026-12-09 --hora 13:30 --paso-ciclo 700"
	[crepusculo]="--fecha 2026-12-09 --hora 18:05 --paso-ciclo 700"
	[noche_sin_luna]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 700"
	[noche_con_luna]="--fecha 2026-12-22 --hora 22:30 --paso-ciclo 700"
	[globulo]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 110"
	[protoestrella]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 192"
	[ignicion]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 203"
	[disco]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 300"
	[gigante_empieza]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1150"
	[gigante_final]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1285"
	[colapso]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1290.7"
	[destello]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1291.2"
	[onda]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1295"
	[nebulosa]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 1310"
	[resto]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 30"
	[contemplacion]="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 700 --contemplar"
	[supernova_dia]="--fecha 2026-12-09 --hora 13:30 --paso-ciclo 1293"
)
nombres=("$@")
((${#nombres[@]})) || nombres=(dia crepusculo noche_sin_luna noche_con_luna globulo protoestrella ignicion disco gigante_empieza
	gigante_final colapso destello onda nebulosa resto contemplacion supernova_dia)
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_FRAMES=$F
n=0
for nom in "${nombres[@]}"; do
	# shellcheck disable=SC2086
	XDG_STATE_HOME=$(mktemp -d -p "$B") python3 pruebas/foto.py "$S/$nom.png" --tiempo "0 0 0 5 250" ${M[$nom]} 2>&1 \
		| grep -E "png|rror|Trace" &
	((++n % 3 == 0)) && wait
done
wait
