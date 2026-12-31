#!/usr/bin/env bash
# «Párate a mirar» (v2): pone con awww el paso del ciclo que toca según la hora.
#
#   rotar.sh             en marcha (lo lanza el servicio outer-wallpaper)
#   rotar.sh --simular   dice qué haría, sin cambiar el fondo
#   MODO=animado|fijo|auto (por defecto auto: fijo con batería, animado enchufado)
#
# Animado: cada paso es un bucle WebP de 5 s. awww congela la animación mientras dura un fundido,
# así que se cambia en seco y justo en la frontera de 30 s (múltiplo del bucle): el fuego y el humo
# siguen en la misma fase y entre un paso y el siguiente solo cambia 1/42 de la estrella.
# Fijo: una imagen por paso con un fundido lento de 9 s.
# Al arrancar guarda el fondo que hubiera y al parar lo devuelve. Si eliges otro fondo a mano, ese
# monitor se deja en paz hasta que vuelva a mostrar uno de aquí o se reinicie el servicio.
set -u

DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"  # bin/
RAIZ="$(dirname "$DIR")"
FRAMES="${OUTER_FRAMES:-$RAIZ/cache/frames}"
ESTADO="${XDG_STATE_HOME:-$HOME/.local/state}/outer-wallpaper"
MODO="${MODO:-auto}"
FUNDIDO="${FUNDIDO:-9}"
CURVA="${CURVA:-.45,0,.55,1}"
SIMULAR=0
[[ ${1:-} == --simular ]] && SIMULAR=1

# ciclo.json, de una vez (un solo python): pasos, segundos, supernova y los monitores
ciclo=$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["pasos"], d["segundos"], d["supernova"], *d["monitores"])' \
	"$FRAMES/ciclo.json") || { echo "Faltan los fotogramas: nice -n 19 ionice -c 3 python3 $RAIZ/src/generate.py" >&2; exit 1; }
read -r N SEGUNDOS SUPERNOVA MONS <<<"$ciclo"
INTERVALO=$(( SEGUNDOS / N ))
ANTICIPO="${ANTICIPO:-20}"  # s mínimos: sin caché, awww tarda ~19 s en preparar la supernova (se ajusta solo)

read -ra MONITORES <<<"$MONS"  # frames/<monitor> apunta a uno/ o a pano/ (outer-disposicion)
(( ${#MONITORES[@]} )) || { echo "No hay monitores en $FRAMES/ciclo.json" >&2; exit 1; }
mkdir -p "$ESTADO"

consulta() { awww query 2>/dev/null; }
conectados() { grep -oE '[A-Za-z0-9._-]+: [0-9]+x[0-9]+' <<<"$1" | cut -d: -f1; }
imagen_de() { grep -E "(^|[: ])$2: [0-9]+x[0-9]+" <<<"$1" | sed -nE 's/.*image: //p'; }
es_nuestra() { [[ $1 == "$RAIZ"/* ]]; }
apagadas() {  # (si hyprctl no contesta, no: alguien puede estar mirando)
	local e
	e=$(hyprctl -j monitors 2>/dev/null) || return 1
	[[ $e == *'"dpmsStatus":'* && $e != *'"dpmsStatus": true'* ]]
}
ajeno() { [[ -n ${solo:-} && $1 != "$solo" || -n ${pausado[$1]:-} ]]; }  # «solo en un monitor», o con un fondo elegido a mano
anotar_supernova() { printf '%s' "${EPOCHREALTIME}" >"$ESTADO/supernova_inicio"; }  # la capa en vivo se alinea
anticipo() {  # lo que tardó la última vez sin caché, con margen (nunca menos de ANTICIPO)
	local ms
	ms=$(cat "$ESTADO/supernova_carga_ms" 2>/dev/null || echo 0)
	echo $(( ms * 13 / 10000 + 3 > ANTICIPO ? ms * 13 / 10000 + 3 : ANTICIPO ))
}
precargar() {  # con las pantallas apagadas nadie lo ve: llena la caché de awww con un paso que no la tenga
	local m f idx                 # (cada monitor con sus archivos: en la panorámica, cada uno tiene su mitad)
	idx=$(( ($(date +%s) / INTERVALO) % N ))
	for m in $(conectados "$(consulta)"); do
		[[ -d $FRAMES/$m ]] && ! ajeno "$m" || continue
		for f in "$FRAMES/$m"/paso_*.webp; do
			f=$(readlink -f "$f")
			[[ $f == */quieto.png ]] && continue  # (no es una animación: awww no la guarda)
			en_cache "$f" && continue
			echo "$(date +%T) precargando $m/$(basename "$f") (pantallas apagadas)"
			poner "$f" "$m" seco
			poner "$(readlink -f "$FRAMES/$m/$(printf 'paso_%02d.webp' "$idx")")" "$m" seco  # y vuelve a lo que toca
			return 0
		done
	done
}
en_cache() { compgen -G "$HOME/.cache/awww/*/${1//\//_}__*" >/dev/null; }

con_bateria() {  # hay cargador y ninguno conectado
	local f hay=0
	for f in /sys/class/power_supply/*; do
		[[ -r $f/type && $(<"$f/type") == Mains ]] || continue
		hay=1
		[[ $(<"$f/online") == 1 ]] && return 1
	done
	(( hay ))
}
modo_actual() {
	local m=$MODO
	[[ -s $ESTADO/modo ]] && m=$(<"$ESTADO/modo")  # el menú: Modo → estático
	case $m in
		animado | fijo) echo "$m" ;;
		*) if con_bateria; then echo fijo; else echo animado; fi ;;
	esac
}

poner() {  # poner <imagen> <monitor,monitor…> <seco|fundido>
	local args=(img -o "$2")
	if [[ $3 == seco ]]; then
		args+=(--transition-type none)
	else
		args+=(--transition-type fade --transition-duration "$FUNDIDO" --transition-fps 30 --transition-bezier "$CURVA")
	fi
	if (( SIMULAR )); then echo "awww ${args[*]} $1"; return; fi
	local t0=${EPOCHREALTIME/./} r
	awww "${args[@]}" "$1" >/dev/null 2>&1
	r=$?
	local ms=$(( (${EPOCHREALTIME/./} - t0) / 1000 ))
	(( ms > 700 )) && echo "$(date +%T) awww tardó ${ms} ms en cargar $(basename "$1")"
	return $r
}

restaurar() {
	(( SIMULAR )) && exit 0
	local q mon f
	q=$(consulta)
	for mon in "${MONITORES[@]}"; do
		f="$ESTADO/anterior-$mon"
		[[ -f $f ]] || continue
		if [[ -f $(<"$f") ]] && conectados "$q" | grep -qx "$mon" && poner "$(<"$f")" "$mon" fundido; then
			rm -f "$f"
		fi
	done
	exit 0
}
if [[ -e $ESTADO/apagado ]] && (( ! SIMULAR )); then  # elegiste otro fondo en SUPER+U: no tapar
	echo "apagado con outer-fondo off (otro fondo elegido); para volver: outer-fondo on"
	exit 0
fi
trap restaurar TERM INT
trap 'ultimo=()' USR1  # outer-disposicion: la disposición ha cambiado, ponerlo todo de nuevo ya

dormir_hasta() {  # dormir_hasta <microsegundos de época>
	local ahora=${EPOCHREALTIME/./} resto
	resto=$(( $1 - ahora ))
	(( resto > 0 )) || return 0
	sleep "$(printf '%d.%06d' $((resto / 1000000)) $((resto % 1000000)))" &
	local p=$!
	wait "$p" || kill "$p" 2>/dev/null  # (un USR1 corta la espera: que no quede el sleep suelto)
	(( ${EPOCHREALTIME/./} >= $1 ))
}

until consulta | grep -q 'x[0-9]'; do sleep 1; done  # espera a awww-daemon

q=$(consulta)
for mon in "${MONITORES[@]}"; do
	actual=$(imagen_de "$q" "$mon")
	if [[ -n $actual ]] && ! es_nuestra "$actual" && (( ! SIMULAR )); then
		printf '%s' "$actual" >"$ESTADO/anterior-$mon"
	fi
done

declare -A ultimo=() pausado=()
vueltas=0
INT_US=$(( INTERVALO * 1000000 ))
while :; do
	us=${EPOCHREALTIME/./}
	frontera=$(( us / INT_US * INT_US ))
	idx=$(( (us / INT_US) % N ))
	modo=$(modo_actual)
	q=$(consulta)
	if (( ! SIMULAR )) && [[ -x $DIR/outer-disposicion ]]; then  # ¿falta un monitor de la panorámica? (o ha vuelto)
		"$DIR/outer-disposicion" revisar $(conectados "$q") && ultimo=()
	fi
	declare -A grupos=()
	solo=$(cat "$ESTADO/solo" 2>/dev/null)
	for mon in $(conectados "$q"); do
		[[ -d $FRAMES/$mon ]] || continue
		actual=$(imagen_de "$q" "$mon")
		if [[ -n $solo && $mon != "$solo" ]]; then  # «solo en un monitor»: este vuelve a su fondo de antes
			if (( ! SIMULAR )) && [[ -n $actual ]] && es_nuestra "$actual"; then
				f="$ESTADO/anterior-$mon"; [[ -f $f && -f $(<"$f") ]] || f="$ESTADO/ultimo-estatico"
				[[ -f $f && -f $(<"$f") ]] && poner "$(<"$f")" "$mon" fundido
			fi
			unset 'ultimo[$mon]'
			continue
		fi
		if (( ! SIMULAR )) && [[ -n ${ultimo[$mon]:-} && -n $actual ]] && ! es_nuestra "$actual"; then
			[[ -z ${pausado[$mon]:-} ]] && echo "$mon: fondo elegido a mano; lo dejo hasta que vuelva uno de aquí"
			pausado[$mon]=1
			continue
		fi
		unset 'pausado[$mon]'
		marca="$idx:$modo$([[ -e $ESTADO/brasas ]] && echo :brasas)"
		[[ ${ultimo[$mon]:-} == "$marca" && $actual == "$FRAMES"/* ]] && continue
		if [[ -e $ESTADO/brasas && -f $FRAMES/$mon/$(printf 'brasas_%02d.png' "$idx") ]]; then
			nombre=$(printf 'brasas_%02d.png' "$idx")  # batería muy baja: la hoguera en brasas (lo decide la capa)
		elif [[ $modo == fijo ]]; then
			nombre=$(printf 'paso_%02d.png' "$idx")
		else
			nombre=$(printf 'paso_%02d.webp' "$idx")
		fi
		img=$(readlink -f "$FRAMES/$mon/$nombre")
		[[ -f $img ]] || continue
		if [[ -n ${ultimo[$mon]:-} && $actual == "$img" ]]; then  # ya está puesta (donde no se mueve nada, siempre la misma)
			ultimo[$mon]=$marca
			continue
		fi
		grupos[$img]+="${grupos[$img]:+,}$mon"  # mismos archivos → una sola llamada, sincronizados
	done
	for img in "${!grupos[@]}"; do
		if poner "$img" "${grupos[$img]}" "$([[ $modo == fijo ]] && echo fundido || echo seco)"; then
			[[ $idx == "$SUPERNOVA" ]] && anotar_supernova
			IFS=, read -ra puestos <<<"${grupos[$img]}"
			for mon in "${puestos[@]}"; do ultimo[$mon]="$idx:$modo$([[ -e $ESTADO/brasas ]] && echo :brasas)"; done
		fi
	done
	espera=$(( frontera + INT_US ))
	if [[ $modo == animado && $idx == "$SUPERNOVA" ]] && (( ${#grupos[@]} && ! SIMULAR )); then
		# puesta tarde (arranque o reinicio a mitad de la supernova): se ve entera y se acorta el paso siguiente
		tarde=$(( ${EPOCHREALTIME/./} - frontera ))
		(( tarde > 2000000 )) && espera=$(( frontera + tarde + INT_US )) && echo "supernova puesta $(( tarde / 1000000 )) s tarde: se ve entera"
	fi
	unset grupos
	sig=$(( (idx + 1) % N ))
	sn=$(readlink -f "$FRAMES/${MONITORES[0]}/$(printf 'paso_%02d.webp' "$sig")")
	if [[ $modo == animado && $sig == "$SUPERNOVA" && -f $sn ]] && ! en_cache "$sn" && (( ! SIMULAR )); then
		# la primera vez awww tarda en decodificarla: se empieza antes para que salga a su hora
		dormir_hasta $(( frontera + INT_US - $(anticipo) * 1000000 )) || { unset sn; continue; }  # (cortada: aún no es la hora)
		q=$(consulta)
		declare -A gsn=()  # cada monitor, su archivo (en la panorámica son mitades distintas)
		for mon in $(conectados "$q"); do
			[[ -d $FRAMES/$mon ]] && ! ajeno "$mon" || continue
			f=$(readlink -f "$FRAMES/$mon/$(printf 'paso_%02d.webp' "$sig")")
			[[ -f $f ]] && gsn[$f]+="${gsn[$f]:+,}$mon"
		done
		t0=${EPOCHREALTIME/./}
		for f in "${!gsn[@]}"; do
			if poner "$f" "${gsn[$f]}" seco; then
				IFS=, read -ra puestos <<<"${gsn[$f]}"
				for mon in "${puestos[@]}"; do ultimo[$mon]="$sig:animado"; done
			fi
		done
		if (( ${#gsn[@]} )); then
			anotar_supernova
			echo $(( (${EPOCHREALTIME/./} - t0) / 1000 )) >"$ESTADO/supernova_carga_ms"
		fi
		unset gsn
	fi
	for mon in "${!ultimo[@]}"; do  # monitor desconectado: al volver se pone de nuevo
		conectados "$q" | grep -qx "$mon" || unset 'ultimo[$mon]'
	done
	if (( SIMULAR )); then (( ++vueltas >= 2 )) && exit 0; sleep 1; continue; fi
	[[ $modo == animado ]] && apagadas && precargar
	dormir_hasta "$espera"
done
