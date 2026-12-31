#!/bin/bash
# K6.2: fotos de los tres mensajes (la roca grabada, la constelación «Párate a mirar» y las luciérnagas que escriben)
# con la capa en vivo y fotogramas de prueba en pruebas/salidas/tmp_k6/frames_k62 (sin tocar lo que se ve).
#   pruebas/k62_vista.sh ETIQUETA [NOMBRE…]   → pruebas/salidas/k62/ETIQUETA/NOMBRE.png
# Los fotogramas de prueba: OUTER_FRAMES=…/frames_k62 python3 src/generate.py --solo 23 --monitor eDP-1
# (la panorámica: K6_FRAMES=… y --panoramica; las fotos, con --mesa: K62_MESA=1)
set -u
cd "$(dirname "$0")/.."
et=$1; shift
B=$PWD/pruebas/salidas/tmp_k6; S=pruebas/salidas/k62/$et; F=${K6_FRAMES:-$B/frames_k62}
mkdir -p "$S"
N="--fecha 2026-12-09 --hora 22:30 --paso-ciclo 700"
declare -A M=(
	[dia]="--fecha 2026-12-09 --hora 13:30 --paso-ciclo 700"
	[crepusculo]="--fecha 2026-12-09 --hora 18:05 --paso-ciclo 700"
	[noche]="$N"
	[noche_con_luna]="--fecha 2026-12-22 --hora 22:30 --paso-ciclo 700"
	[roca_contemplando]="$N --contemplar"
	[roca_contemplando_dia]="--fecha 2026-12-09 --hora 13:30 --paso-ciclo 700 --contemplar"
	[estrellas_empiezan]="$N --contemplar-s 255"
	[estrellas_a_medias]="$N --contemplar-s 270"
	[estrellas]="$N --contemplar-s 330"
	[estrellas_con_luna]="--fecha 2026-12-22 --hora 22:30 --paso-ciclo 700 --contemplar-s 330"
	[luciernagas_llegan]="$N --luciernagas 4"
	[luciernagas_frase]="$N --luciernagas 11"
	[luciernagas_se_van]="$N --luciernagas 18.5"
	[noche_tarde]="--fecha 2026-12-10 --hora 02:30 --paso-ciclo 700"
	[noche_verano]="--fecha 2027-07-12 --hora 23:45 --paso-ciclo 700"
	[zodiacal_primavera]="--fecha 2027-03-08 --hora 21:15 --paso-ciclo 700"
	[zodiacal_otono]="--fecha 2027-10-29 --hora 06:00 --paso-ciclo 700"
	[noche_otono]="--fecha 2027-10-05 --hora 23:30 --paso-ciclo 700"
)
nombres=("$@")
((${#nombres[@]})) || nombres=(dia crepusculo noche noche_con_luna roca_contemplando roca_contemplando_dia estrellas_empiezan
	estrellas_a_medias estrellas estrellas_con_luna luciernagas_llegan luciernagas_frase luciernagas_se_van)
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_FRAMES=$F
mesa=""; [[ ${K62_MESA:-0} == 1 ]] && mesa="--mesa"
n=0
for nom in "${nombres[@]}"; do
	# shellcheck disable=SC2086
	XDG_STATE_HOME=$(mktemp -d -p "$B") python3 pruebas/foto.py "$S/$nom.png" --tiempo "0 0 0 5 250" ${M[$nom]} $mesa 2>&1 \
		| grep -E "png|rror|Trace" &
	((++n % 3 == 0)) && wait
done
wait
