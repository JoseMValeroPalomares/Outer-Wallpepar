#!/usr/bin/env bash
# Verificación final (PLAN.md): un día entero hora a hora en la panorámica como se ve en la mesa, recortes a tamaño real del
# terreno y de la unión entre pantallas, y la muestra de eventos y de días señalados. Con los fotogramas reales y un
# estado temporal: no toca la capa en marcha. Carga el equipo: no lanzarla mientras se mide.
#   pruebas/final.sh [dia|eventos|fechas …]   (sin nada, todo)   → pruebas/salidas/final/
set -u
cd "$(dirname "$0")/.." || exit 1
SAL=pruebas/salidas/final; mkdir -p "$SAL"
FECHA=${FECHA:-2026-12-20}; TIEMPO=${TIEMPO:-25 20 25 12 250}
XDG_STATE_HOME=$(mktemp -d); export XDG_STATE_HOME
trap 'command rm -r "$XDG_STATE_HOME"' EXIT
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so
py() { nice -n 19 ionice -c 3 python3 "$@" 2> >(grep -v Warn >&2); }
[[ $# -eq 0 ]] && set -- dia eventos fechas
fallos=0
for parte in "$@"; do
	case $parte in
	dia)
		mkdir -p "$SAL/dia"
		py pruebas/foto.py "$SAL/dia/h.png" --fecha "$FECHA" --hora {00..23}:00 --tiempo "$TIEMPO" --mesa &&
			py pruebas/final_hojas.py "$SAL/dia" "$FECHA" || fallos=1 ;;
	eventos) py pruebas/hoja_eventos.py "$SAL/eventos" noche nubes lluvia dia || fallos=1 ;;
	fechas) py pruebas/g_hoja.py "$SAL/fechas" || fallos=1 ;;
	*) echo "no conozco «$parte»" >&2; exit 2 ;;
	esac
done
exit $fallos
