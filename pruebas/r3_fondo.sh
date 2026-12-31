#!/usr/bin/env bash
# Fase R (f11–f14, f16): outer-fondo y rotar.sh con awww, hyprctl, systemctl y pgrep de mentira. No toca los servicios,
# ni el fondo, ni el estado de verdad.   pruebas/r3_fondo.sh
cd "$(dirname "$0")/.." || exit 1
RAIZ=$PWD; T=$(mktemp -d); export XDG_STATE_HOME=$T/estado; ESTADO=$XDG_STATE_HOME/outer-wallpaper; mkdir -p "$T/bin" "$ESTADO"
trap 'command rm -rf "$T"' EXIT
fallos=0
mira() { if eval "$2"; then echo "  bien  $1"; else echo "  MAL   $1"; fallos=$((fallos + 1)); fi; }
falso() { printf '#!/bin/bash\n%s\n' "$2" >"$T/bin/$1"; chmod +x "$T/bin/$1"; }
funcion() { sed -n "/^$2() {/,/^}/p" "$1"; }  # una función suelta de un guion
falso awww 'cat '"$T"'/query; echo "$*" >>'"$T"'/awww.log'
falso hyprctl 'cat '"$T"'/hypr 2>/dev/null || exit 1'
falso systemctl 'exit 0'; falso notify-send 'exit 0'; falso journalctl 'exit 0'
NUESTRA="image: $RAIZ/cache/frames/pano/eDP-1/paso_03.webp"

echo "outer-fondo"
eval "$(funcion bin/outer-fondo restos)"
exec -a "vim" sleep 30 2>/dev/null & :  # (nada)
bash -c "exec -a 'vim $RAIZ/bin/rotar.sh' sleep 20" & editor=$!
bash -c "exec -a 'bash $RAIZ/bin/rotar.sh --de-mentira' sleep 20" & suelto=$!
sleep 0.5
mira "un editor con rotar.sh abierto no se cierra" '! restos | grep -qx $editor'
mira "un rotar.sh suelto, sí" 'restos | grep -qx $suelto'
kill $editor $suelto %1 2>/dev/null
export PATH="$T/bin:$PATH"
falso pgrep 'exit 1'  # (desde aquí, que nada pueda parar lo de verdad)
echo "HDMI-A-1" >"$ESTADO/solo"
printf 'eDP-1: 1920x1080, scale: 1, currently displaying: image: /otro/fondo.jpg\nHDMI-A-1: 1920x1080, scale: 1, currently displaying: image: %s\n' "$RAIZ/cache/frames/uno/eDP-1/paso_03.webp" >"$T/query"
timeout 60 bin/outer-fondo on >/dev/null 2>&1; r=$?
mira "«solo en un monitor»: se enciende" '[[ $r == 0 && ! -e $ESTADO/apagado ]]'
command rm -f "$ESTADO/solo"
eval "$(funcion bin/outer-fondo nuestro_en_pantalla)"
mira "sin «solo», con uno ajeno: aún no" '! nuestro_en_pantalla'
printf 'eDP-1: 1920x1080, scale: 1, currently displaying: %s\n' "$NUESTRA" >"$T/query"
mira "el nuestro: sí" 'nuestro_en_pantalla'
printf 'eDP-1: 1920x1080, scale: 1, currently displaying: color: 0x000000\n' >"$T/query"
mira "un color liso: aún no" '! nuestro_en_pantalla'

echo "estrenar"
R=$T/raiz; mkdir -p "$R"/{bin,pruebas,cache} "$T/cache/awww/1" "$T/cache/awww/2"; cp bin/outer-fondo "$R/bin/"; cp pruebas/frames_enteros.py "$R/pruebas/"
printf 'import sys, pathlib\nprint("" if (pathlib.Path(sys.argv[1]) / "entero").exists() else "7", end="")\n' >"$R/pruebas/frames_enteros.py"
hacer() { mkdir -p "$1"/{uno,pano}/eDP-1; touch "$1"/{uno,pano}/eDP-1/entero "$1/uno/eDP-1/cielo.npz" "$1/pano/cielo.npz"; echo "$2" >"$1/ciclo.json"; ln -sfn "${3:-uno}/eDP-1" "$1/eDP-1"; }
hacer "$R/cache/frames" viejos pano; hacer "$R/cache/frames_nuevo" nuevos
P=$(realpath "$R/cache"); P=${P//\//_}; touch "$T/cache/awww/1/${P}_frames_eDP-1_paso_00.webp_x" "$T/cache/awww/2/_otro_fondo.jpg_x"
est() { XDG_CACHE_HOME=$T/cache timeout 60 "$R/bin/outer-fondo" estrenar "$@" 2>&1; }
falso systemctl 'echo "$*" >>'"$T"'/systemctl.log; [[ $* == *is-active* ]] && exit 3; exit 0'
command rm "$R/cache/frames_nuevo/pano/eDP-1/entero"; sal=$(est)
mira "con un paso cortado, no cambia nada" '[[ $sal == *"cortados los pasos: 7"* && $(<"$R/cache/frames/ciclo.json") == viejos ]]'
touch "$R/cache/frames_nuevo/pano/eDP-1/entero"; sal=$(est)
mira "enteros: cambiados" '[[ $(<"$R/cache/frames/ciclo.json") == nuevos && ! -e $R/cache/frames_nuevo ]]'
mira "con la misma disposición" '[[ $(readlink "$R/cache/frames/eDP-1") == pano/eDP-1 ]]'
mira "lo que awww guardaba de los viejos, fuera; lo demás, no" '[[ -z $(ls "$T/cache/awww/1") && -e $T/cache/awww/2/_otro_fondo.jpg_x ]]'
mira "apagado estaba y apagado sigue" '! grep -q " start " "$T/systemctl.log"'
viejo=$(ls -d "$R"/_papelera/frames_*); sleep 1; est "$viejo" >/dev/null
mira "y se puede volver" '[[ $(<"$R/cache/frames/ciclo.json") == viejos ]]'
sal=$(est "$R/cache/frames"); mira "los que ya se ven, no" '[[ $sal == *"ya se ven"* ]]'
falso systemctl 'exit 0'

echo "rotar.sh"
eval "$(sed -n '/^apagadas() {/{/}$/!{:a;N;/\n}/!ba};p}' bin/rotar.sh)"
echo '[{"dpmsStatus": true}]' >"$T/hypr"; mira "encendidas" '! apagadas'
echo '[{"dpmsStatus": false}]' >"$T/hypr"; mira "apagadas" 'apagadas'
command rm "$T/hypr"; mira "hyprctl no contesta: no se dan por apagadas" '! apagadas'
eval "$(grep -E '^(ajeno|conectados|consulta)\(\)' bin/rotar.sh)"; eval "$(funcion bin/rotar.sh precargar)"
FRAMES=$T/frames; mkdir -p "$FRAMES"/{A,B}; touch "$FRAMES"/{A,B}/paso_{00,01}.webp
printf 'A: 10x10, scale: 1, image: x\nB: 10x10, scale: 1, image: x\n' >"$T/query"
INTERVALO=30 N=2; en_cache() { return 1; }; poner() { puesto+=" $2"; }
declare -A pausado=()
solo=B puesto=""; precargar >/dev/null; mira "precargar con «solo en B» no toca A ($puesto )" '[[ $puesto == *B* && $puesto != *A* ]]'
solo="" pausado[A]=1 puesto=""; precargar >/dev/null; mira "ni un fondo elegido a mano en A ($puesto )" '[[ $puesto == *B* && $puesto != *A* ]]'
eval "$(funcion bin/rotar.sh dormir_hasta)"
trap : USR1; (sleep 0.4; kill -USR1 $$) & antes=${EPOCHREALTIME/./}
dormir_hasta $((antes + 5000000)); r=$?; tarda=$(((${EPOCHREALTIME/./} - antes) / 1000))
mira "un USR1 corta la espera (${tarda} ms) y lo dice" '((tarda < 2000)) && [[ $r != 0 ]]'
sleep 0.2  # (matarlo no es inmediato)
mira "sin sleep suelto" '! jobs -r | grep -q "sleep.*printf"'
dormir_hasta $((${EPOCHREALTIME/./} + 200000)); r=$?; mira "sin cortes, acaba a su hora" '[[ $r == 0 ]]'
dormir_hasta 5; r=$?; mira "una hora pasada no espera" '[[ $r == 0 ]]'
echo "FALLOS: $fallos"; exit $((fallos > 0))
