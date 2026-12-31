#!/bin/bash
# Regenera todos los fotogramas (un monitor, panorámica y brasas) en otra carpeta, con pocos procesos: se salta los
# pasos ya hechos (se puede cortar y seguir) y, antes de cada paso, espera a que haya memoria libre. Lo que se ve no se toca.
# (R5: una sola llamada a generate.py por disposición; antes, una cada 6 pasos, que volvía a montar la escena.)
#   pruebas/regenerar_tandas.sh [CARPETA]   (por defecto cache/frames_nuevo)
# Ajustes: PROC_UNO (4), PROC_PANO (3), LIBRE_GB (memoria disponible mínima, 4),
#   SOLO_PANO=1 (solo la panorámica y sus brasas: un monitor no cambia)
set -u
cd "$(dirname "$0")/.."
N=$(realpath -m "${1:-cache/frames_nuevo}")
PROC_UNO=${PROC_UNO:-4}; PROC_PANO=${PROC_PANO:-3}; LIBRE_GB=${LIBRE_GB:-4}
LOG=${LOG:-pruebas/salidas/k3/tandas.log}
mkdir -p "$N" "$(dirname "$LOG")"
gen() { OUTER_FRAMES=$N nice -n 19 ionice -c 3 python3 src/generate.py "$@" >> "$LOG" 2>&1; }
esperar_memoria() {
	local libre
	while :; do
		libre=$(awk '/MemAvailable/ {print int($2/1048576)}' /proc/meminfo)
		((libre >= LIBRE_GB)) && return
		echo "  (esperando memoria: ${libre} GB libres)"; sleep 30
	done
}
faltan() {  # los pasos 0..43 que faltan o están cortados en $1 (cuenta los cuadros de cada WebP)
	python3 pruebas/frames_enteros.py "$1"
}
lo_que_falta() {  # lo_que_falta ETIQUETA CARPETA PROCESOS [args de generate.py]
	local et=$1 dir=$2 proc=$3 lista; shift 3
	lista=$(faltan "$dir" | paste -sd,)
	[[ -n $lista ]] || { echo "$et: completa"; return 0; }
	echo "$et: faltan $lista ($(date +%H:%M))"
	esperar_memoria
	OUTER_LIBRE_GB=$LIBRE_GB OUTER_PROCESOS=$proc gen "$@" --solo "$lista" || { echo "  $et: falló (ver $LOG)"; return 1; }
}
t0=$(date +%s)
[[ ${SOLO_PANO:-0} == 1 ]] || { lo_que_falta uno "$N/uno/eDP-1" "$PROC_UNO" || exit 1; }
lo_que_falta pano "$N/pano/eDP-1" "$PROC_PANO" --panoramica || exit 1
[[ -n $(faltan "$N/pano/HDMI-A-1") ]] && { echo "pano: faltan pasos del externo"; exit 1; }
esperar_memoria; echo "brasas ($(date +%H:%M))"; gen --brasas || { echo "brasas: falló"; exit 1; }
echo "Listo en $(( ($(date +%s) - t0) / 60 )) min: $N"
