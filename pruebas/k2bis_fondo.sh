#!/bin/bash
# K2 bis: los cuatro tipos de nube, en fotos fijas, puestos de fondo de verdad para elegir (pruebas/salidas/k2bis/fondo,
# con el nombre de cada uno arriba a la izquierda del portátil). Pone «Párate a mirar» en pausa (outer-fondo pausa:
# no apaga ni olvida nada) y va pasando: K2, volumétricas, falso volumen, híbrido; a mediodía y en la hora dorada.
#   pruebas/k2bis_fondo.sh [SEGUNDOS]      pasa cada SEGUNDOS (20)
#   pruebas/k2bis_fondo.sh fijo TIPO HORA  deja uno quieto (TIPO: k2 vol falso hibrido; HORA: 1330 1715)
#   pruebas/k2bis_fondo.sh fin             vuelve el fondo de siempre (outer-fondo on)
cd "$(dirname "$0")/salidas/k2bis/fondo" || exit 1
poner() {  # poner TIPO HORA
	local m
	for m in eDP-1 HDMI-A-1; do
		[[ -f ${1}_${2}_$m.png ]] && awww img -o "$m" "$PWD/${1}_${2}_$m.png" --transition-type fade --transition-duration 0.8 >/dev/null 2>&1
	done
}
case ${1:-} in
	fin) pkill -f "k2bis_fondo.sh [0-9]*$" 2>/dev/null; outer-fondo on; exit ;;
	fijo) pkill -f "k2bis_fondo.sh( [0-9]+)?$" 2>/dev/null; outer-fondo pausa; poner "$2" "$3"; exit ;;
esac
cada=${1:-20}
outer-fondo pausa
while :; do
	for h in 1330 1715; do
		for t in k2 vol falso hibrido; do
			poner "$t" "$h"
			sleep "$cada"
		done
	done
done
