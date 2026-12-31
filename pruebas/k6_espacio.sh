#!/bin/bash
# K6: las capturas de cómo se ve hoy el espacio (docs/espacio_actual.md), en un monitor, sin tocar nada real.
# Salida: pruebas/salidas/k6/*.png. Despejado, 2026-12-09 (Luna creciente).
set -e
cd "$(dirname "$0")/.."
B=$PWD/pruebas/salidas/tmp_k6; S=pruebas/salidas/k6
mkdir -p "$B/frames_uno" "$S"
ln -sfn "$PWD/cache/frames/uno/eDP-1" "$B/frames_uno/eDP-1"
ln -sfn "$PWD/cache/frames/ciclo.json" "$B/frames_uno/ciclo.json"
export LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_FRAMES=$B/frames_uno
foto() { local sal=$1; shift; XDG_STATE_HOME=$(mktemp -d -p "$B") python3 pruebas/foto.py "$S/$sal.png" --fecha 2026-12-09 \
	--tiempo "0 0 0 5 250" "$@" 2>&1 | grep -E "png|rror|Trace" || true; }
foto dia --hora 13:30
foto crepusculo --hora 18:05
foto noche_ciclo_nace --hora 22:30 --paso-ciclo 40
foto noche_ciclo_medio --hora 22:30 --paso-ciclo 700
foto noche_ciclo_gigante --hora 22:30 --paso-ciclo 1230
foto supernova_estalla --hora 22:30 --paso-ciclo 1296
foto supernova_onda --hora 22:30 --paso-ciclo 1302
foto supernova_resto --hora 22:30 --paso-ciclo 15
foto contemplacion --hora 22:30 --paso-ciclo 700 --contemplar
foto contemplacion_dia --hora 13:30 --paso-ciclo 700 --contemplar
XDG_STATE_HOME=$(mktemp -d -p "$B") OUTER_FRAMES=$PWD/cache/frames python3 pruebas/foto.py "$S/panoramica_noche.png" \
	--mesa --fecha 2026-12-09 --tiempo "0 0 0 5 250" --hora 22:30 --paso-ciclo 700 2>&1 | grep -E "png|rror" || true
