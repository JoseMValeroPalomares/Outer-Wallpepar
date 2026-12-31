#!/bin/bash
# K5: escucha los candidatos de un sonido uno tras otro (el de hoy primero), diciendo cuál suena.
#   pruebas/k5_oir.sh lluvia_suave        (sin argumento: la lista de sonidos)
# Ctrl+C salta al siguiente; Ctrl+C dos veces seguidas, sale.
cd "$(dirname "$0")/salidas/k5/escuchar" || exit 1
if [[ -z ${1:-} ]]; then ls *.ogg | sed 's/_[0-9]\(_hoy\)\?\.ogg$//' | sort -u; exit; fi
for f in "$1"_*.ogg; do
	echo "▶ ${f%.ogg}"
	pw-play "$f" || { sleep 0.7 || exit; }
done
