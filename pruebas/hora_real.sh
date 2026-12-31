#!/usr/bin/env bash
# Una hora de la capa real (cielo-vivo): espera a que la pantalla esté encendida y desbloqueada, pasa medir.sh (60 s)
# y luego apunta cada 10 s la CPU, la RSS (y su pico), la memoria del cgroup y su swap y la memoria usada del
# sistema. Al final, un resumen y los fotogramas lentos del registro. Solo lee: no toca la capa ni el estado.
#   pruebas/hora_real.sh [minutos=60] > pruebas/salidas/hora_real.txt
set -u
MIN=${1:-60}
AQUI=$(cd "$(dirname "$0")/.." && pwd)
visible() { ! pgrep -x hyprlock >/dev/null && hyprctl monitors -j | grep -q '"dpmsStatus": true'; }
until visible; do sleep 10; done
echo "== $(date '+%F %T') pantalla visible; medir.sh =="
bash "$AQUI/pruebas/medir.sh"
pid() { systemctl --user show cielo-vivo -p MainPID --value; }
cpu() { systemctl --user show cielo-vivo -p CPUUsageNSec --value; }
prop() { systemctl --user show cielo-vivo -p "$1" --value; }
usada() { awk '/MemTotal/{t=$2}/MemAvailable/{a=$2}END{printf "%.0f", (t-a)/1024}' /proc/meminfo; }
desde=$(date '+%F %T'); t0=$(date +%s); c0=$(cpu); oculta=0; ant=$t0; cant=$c0
printf "%-8s %6s %7s %7s %7s %7s %8s %s\n" hora "cpu%" "rss" "hwm" "cgroup" "swap" "sistema" visible
while (( $(date +%s) - t0 < MIN * 60 )); do
  sleep 10
  p=$(pid); ahora=$(date +%s); c=$(cpu)
  v=sí; visible || { v=no; oculta=$(( oculta + ahora - ant )); }
  rss=$(awk '/VmRSS/{print int($2/1024)}' /proc/"$p"/status 2>/dev/null)
  hwm=$(awk '/VmHWM/{print int($2/1024)}' /proc/"$p"/status 2>/dev/null)
  printf "%-8s %6.1f %7s %7s %7s %7s %8s %s\n" "$(date +%T)" \
    "$(awk "BEGIN{print ($c-$cant)/1e9/($ahora-$ant)*100}")" "${rss:-?}" "${hwm:-?}" \
    "$(( $(prop MemoryCurrent) / 1048576 ))" "$(( $(prop MemorySwapCurrent) / 1048576 ))" "$(usada)" "$v"
  ant=$ahora; cant=$c
done
t1=$(date +%s); c1=$(cpu)
echo "== resumen =="
echo "  $(( (t1 - t0) / 60 )) min ($(( oculta / 60 )) con la pantalla oculta); CPU media $(awk "BEGIN{printf \"%.1f\", ($c1-$c0)/1e9/($t1-$t0)*100}") % de un núcleo"
echo "  pico del cgroup: $(( $(prop MemoryPeak) / 1048576 )) MB · reinicios: $(prop NRestarts)"
echo "  fotogramas lentos y errores en el registro:"
journalctl --user -u cielo-vivo -u cielo-vivo-lluvia --since "$desde" --no-pager -o cat | grep -iE "lento|error|traceback|vuelve a numpy" | sed 's/^/    /'
