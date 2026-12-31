#!/usr/bin/env bash
# Cada 30 s, de un proceso: CPU (media del tramo), RSS, memoria de la GPU (i915) y, si va en su propio cgroup, la del cgroup.
#   pruebas/k9_vigilar.sh PID [TRAMOS]
pid=$1; n=${2:-20}
hz=$(getconf CLK_TCK)
cg=/sys/fs/cgroup$(cut -d: -f3 /proc/$pid/cgroup)
cpu() { awk '{print $14+$15}' /proc/$pid/stat; }
gpu() {
  for f in /proc/$pid/fdinfo/*; do grep -s -E "drm-client-id|drm-resident-system0" "$f" | tr '\n' ' '; echo; done |
    awk '/drm-client-id/ { if (!($2 in v)) { v[$2]=1; s+=$4 } } END { printf "%.0f", s/1024 }'
}
c0=$(cpu); t0=$(date +%s.%N)
for ((i = 1; i <= n; i++)); do
  sleep 30
  [ -d /proc/$pid ] || { echo "el proceso terminó"; exit; }
  c1=$(cpu); t1=$(date +%s.%N)
  rss=$(awk '/VmRSS/ {printf "%.0f", $2/1024}' /proc/$pid/status)
  mem=$( [ -r $cg/memory.current ] && awk '{printf "%.0f", $1/1048576}' $cg/memory.current || echo "?")
  printf "%s · %4d s · CPU %5.1f %% · RSS %5s MB · GPU %5s MB · cgroup %5s MB\n" "$(date +%T)" $((i * 30)) \
    "$(echo "($c1-$c0)/$hz/($t1-$t0)*100" | bc -l)" "$rss" "$(gpu)" "$mem"
  c0=$c1; t0=$t1
done
