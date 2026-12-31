#!/usr/bin/env bash
# R8: la capa real (cielo-vivo) en cada clima, hora y evento. Cada caso: se pone con outer-evento, el cambio (20 s) y SEG segundos de medida. Al acabar (o al cortarlo) vuelve a la hora y el tiempo
# de verdad. Los eventos se suman si el anterior sigue (la aurora dura 6 min y el cometa 8: van los últimos); cada uno solo, en
# pruebas/r8_perfil.py. La estrella del ciclo cambia lo que se mide (la gigante, los últimos 6 min de cada 22, y la supernova): los casos
# que caerían ahí esperan al ciclo siguiente; columna «tc», el segundo del ciclo en que empieza cada medida. Los fotogramas lentos: el registro detalla uno cada 10 min y resume los demás.  pruebas/r8_capa.sh [SEG=60] > pruebas/salidas/r8/capa.txt
# pruebas/r8_capa.sh 40 encima > pruebas/salidas/r8/encima.txt: solo lo que la lista larga no toca, un evento encima del mal tiempo y la
# gigante roja (~20 min). «pico%»: lo más alto de la CPU de la capa en 2 s seguidos.
set -u
SEG=${1:-60}; QUE=${2:-todo}
AQUI=$(cd "$(dirname "$0")/.." && pwd); EV="$AQUI/bin/outer-evento"
ESTADO="${XDG_STATE_HOME:-$HOME/.local/state}/outer-wallpaper"
APARTE="$ESTADO/aparte_r8" # lo manual del usuario (hora, fecha y clima del menú), mientras dura la medida
if compgen -G "$ESTADO/prueba_*" >/dev/null || [[ -e $ESTADO/claro || -e $APARTE ]]; then
	echo "Hay pruebas puestas (o un aparte_r8 de una medida cortada) en $ESTADO: no lo piso" >&2; exit 1
fi
apartar() {
	compgen -G "$ESTADO/manual_*" >/dev/null || return 0
	mkdir "$APARTE" && mv "$ESTADO"/manual_* "$APARTE"/
}
devolver() { # tal cual (si entretanto ha elegido otra cosa en el menú, manda lo nuevo)
	[[ -d $APARTE ]] || return 0
	local f
	for f in "$APARTE"/manual_*; do [[ -e $ESTADO/${f##*/} ]] || mv "$f" "$ESTADO"/; done
	command rm -rf "$APARTE"
}
volver() { "$EV" --tiempo real; "$EV" --hora real; } >/dev/null
trap 'volver; devolver' EXIT; trap 'exit 130' INT TERM
visible() { ! pgrep -x hyprlock >/dev/null && hyprctl monitors -j | grep -q '"dpmsStatus": true'; }
prop() { systemctl --user show cielo-vivo -p "$1" --value; }
tic() { awk '{print $14+$15}' "/proc/$1/stat"; }
# ns de la GPU (motor de render) de un proceso, por cliente DRM (cada uno sale en varios descriptores)
gpu() { cat /proc/"$1"/fdinfo/* 2>/dev/null | awk '/^drm-client-id/{id=$2} /^drm-engine-render/{g[id]=$2} END{for(i in g)s+=g[i]; printf "%.0f", s}'; }
apartar; sleep 8
uso() { awk '/^usage_usec/{print $2}' "/sys/fs/cgroup$(prop ControlGroup)/cpu.stat"; }
INICIO=$(date +%s); P=$(prop MainPID); H=$(pgrep -x Hyprland | head -1); A=$(pgrep -x awww-daemon | head -1)
printf '%-22s %6s %6s %6s %6s %6s %6s %6s %5s %6s\n' caso capa% gpu% hypr% hgpu% awww% rssMB cgrMB tc pico%
fase() { # antes de lanzar nada: si la medida ($1 s desde ahora) llegaría a la gigante (960 s del ciclo), al ciclo siguiente
	local tc=$(($(date +%s) % 1320))
	((tc + $1 <= 960)) || sleep $((1320 - tc + 60))
}
medir() {
	local n=$1 espera=$2 c0 c1 g0 g1 h0 h1 k0 k1 a0 a1
	sleep "$espera"
	local tc=$(($(date +%s) % 1320))
	until visible; do sleep 5; done
	c0=$(prop CPUUsageNSec); g0=$(gpu "$P"); h0=$(tic "$H"); k0=$(gpu "$H"); a0=$(tic "$A"); local r0; r0=$(date +%s%N)
	local pico=0 u0 u1 t0_ t1_
	u0=$(uso); t0_=$r0
	while (($(date +%s%N) - r0 < SEG * 1000000000)); do
		sleep 2; u1=$(uso); t1_=$(date +%s%N)
		((((u1 - u0) * 100000 / (t1_ - t0_ + 1)) > pico)) && pico=$(((u1 - u0) * 100000 / (t1_ - t0_ + 1)))
		u0=$u1; t0_=$t1_
	done
	local r1; r1=$(date +%s%N); c1=$(prop CPUUsageNSec); g1=$(gpu "$P"); h1=$(tic "$H"); k1=$(gpu "$H"); a1=$(tic "$A")
	visible || n="$n(oculta)"
	printf '%-22s %s %6d %6d %5d %6d\n' "$n" \
		"$(LC_ALL=C awk "BEGIN{d=($r1-$r0); printf \"%6.1f %6.1f %6.1f %6.1f %6.1f\", ($c1-$c0)/d*100, ($g1-$g0)/d*100, ($h1-$h0)*1e7/d*100, ($k1-$k0)/d*100, ($a1-$a0)*1e7/d*100}")" \
		"$(awk '/VmRSS/{print int($2/1024)}' "/proc/$P/status")" "$(($(prop MemoryCurrent) / 1048576))" "$tc" "$pico"
}
caso() { local n=$1 h=$2; shift 2; fase $((SEG + 22)); "$EV" --hora "$h" >/dev/null; "$EV" --tiempo "$@" >/dev/null; medir "$n" 20; }
echo "== $(date '+%F %T') · ${SEG} s por caso · $(cat /sys/class/power_supply/A*/online 2>/dev/null | head -1 | sed 's/1/enchufado/;s/0/batería/') =="
encima() { # un evento con mal tiempo: caso, hora, orden del evento (con |), tiempo…
	local n=$1 h=$2 e=$3; shift 3
	fase $((SEG + 25)); "$EV" --hora "$h" >/dev/null; "$EV" --tiempo "$@" >/dev/null; sleep 22
	local -a o; IFS='|' read -ra o <<<"$e"; "$EV" "${o[@]}" >/dev/null; medir "$n" 2; sleep 15
}
gigante() { # caso, hora, segundo del ciclo en que empieza a medir, tiempo…
	local n=$1 h=$2 tc=$3 q; shift 3
	"$EV" --hora "$h" >/dev/null; "$EV" --tiempo "$@" >/dev/null
	q=$((tc - $(date +%s) % 1320)); ((q >= 0)) || q=$((q + 1320)); medir "$n" "$q"
}
final() {
	volver; medir "real al volver" 20
	echo "pico del cgroup: $(($(prop MemoryPeak) / 1048576)) MB · swap $(($(prop MemorySwapCurrent) / 1048576)) MB · reinicios $(prop NRestarts)"
	echo "fotogramas lentos y errores en el registro:"
	journalctl --user -u cielo-vivo --since "@$INICIO" --no-pager -o cat | grep -iE "lento|error|traceback|vuelve a numpy" | sed 's/^/  /'
}
if [[ $QUE == encima ]]; then
	TORMENTA=(95 90 40 35 250 lluvia=8 codigo=95 rachas=60); NIEVE=(90 80 10 10 300 nieve=2 codigo=73 temp=-1)
	encima "tormenta+dragón" 23:30 "--temporada-evento|dragon" "${TORMENTA[@]}"
	encima "tormenta+Papá Noel" 23:30 "--temporada-evento|papa_noel" "${TORMENTA[@]}"
	encima "tormenta+aniversario" 23:30 "--aniversario" "${TORMENTA[@]}"
	encima "nieve+dragón" 23:30 "--temporada-evento|dragon" "${NIEVE[@]}"
	encima "nieve+Papá Noel" 23:30 "--temporada-evento|papa_noel" "${NIEVE[@]}"
	encima "nieve+aniversario" 23:30 "--aniversario" "${NIEVE[@]}"
	gigante "gigante despejado" 23:30 1010 0 0 0 5 270
	gigante "gigante tormenta" 23:30 1100 "${TORMENTA[@]}"
	gigante "gigante 13:00" 13:00 1190 0 0 0 5 270
	final; exit 0
fi
fase $((SEG + 2)); medir "real ahora" 1
caso "despejado 13:00" 13:00 0 0 0 5 270
caso "despejado 07:50" 07:50 0 0 0 5 270
caso "despejado 18:20" 18:20 0 0 0 5 270
caso "despejado 23:30" 23:30 0 0 0 5 270
caso "nubes 13:00" 13:00 45 30 20 15 260
caso "nubes 23:30" 23:30 45 30 20 15 260
caso "cubierto viento 13:00" 13:00 95 60 20 45 270 rachas=75
caso "lluvia 13:00" 13:00 90 80 20 20 250 lluvia=3 codigo=63
caso "lluvia 23:30" 23:30 90 80 20 20 250 lluvia=3 codigo=63
caso "tormenta 23:30" 23:30 95 90 40 35 250 lluvia=8 codigo=95 rachas=60
caso "nieve 13:00" 13:00 90 80 10 10 300 nieve=2 codigo=73 temp=-1
caso "nieve 23:30" 23:30 90 80 10 10 300 nieve=2 codigo=73 temp=-1
caso "niebla 08:30" 08:30 100 0 0 3 200 visib=200 codigo=45
echo "-- eventos (noche despejada, 23:30; la medida empieza a los 3 s)"
"$EV" --hora 23:30 >/dev/null; "$EV" --tiempo 0 0 0 5 270 >/dev/null; sleep 25
for e in bolido constelacion disrupcion; do fase $((SEG + 5)); "$EV" "$e" >/dev/null; medir "$e" 3; sleep 20; done
for e in dragon arbol_vida; do fase $((SEG + 5)); "$EV" --temporada-evento "$e" >/dev/null; medir "$e" 3; sleep 20; done
for e in lluvia aurora cometa; do fase $((SEG + 5)); "$EV" "$e" >/dev/null; medir "$e" 3; [[ $e == lluvia ]] && sleep 180; [[ $e == aurora ]] && sleep 310; done
final
