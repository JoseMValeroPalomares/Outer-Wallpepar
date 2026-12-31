#!/usr/bin/env bash
# Mide durante 60 s (con las pantallas encendidas) lo que cuesta el fondo animado.
set -u
until hyprctl monitors -j | grep -q '"dpmsStatus": true'; do sleep 5; done
P=$(pgrep -x awww-daemon); H=$(pgrep -x Hyprland)
c() { awk '{print $14+$15}' /proc/$1/stat; }
srv() { systemctl --user show outer-wallpaper -p CPUUsageNSec --value; }
viva() { systemctl --user show cielo-vivo -p CPUUsageNSec --value; }
d0=$(c "$P"); h0=$(c "$H"); s0=$(srv); v0=$(viva)
sleep 60
d1=$(c "$P"); h1=$(c "$H"); s1=$(srv); v1=$(viva)
echo "$(date '+%F %T') · 60 s con las pantallas encendidas"
echo "  awww-daemon: $(( d1 - d0 )) ticks = $(awk "BEGIN{printf \"%.1f\", ($d1-$d0)/60}") % de un núcleo"
echo "  Hyprland:    $(( h1 - h0 )) ticks = $(awk "BEGIN{printf \"%.1f\", ($h1-$h0)/60}") % de un núcleo"
echo "  servicio (rotar.sh + awww img): $(awk "BEGIN{printf \"%.2f\", ($s1-$s0)/1e9}") s de CPU"
echo "  capa en vivo (cielo_vivo.py): $(awk "BEGIN{printf \"%.1f\", ($v1-$v0)/1e9/60*100}") % de un núcleo; memoria $(( $(systemctl --user show cielo-vivo -p MemoryCurrent --value) / 1048576 )) MB"
awk '/^(Rss|Pss)/{printf "  awww-daemon %s %.0f MB\n", $1, $2/1024}' /proc/"$P"/smaps_rollup
echo "  caché de awww: $(du -sh ~/.cache/awww | cut -f1) · fotogramas: $(du -shL ~/Projects/outer-wallpaper/cache/frames/eDP-1 | cut -f1)"
