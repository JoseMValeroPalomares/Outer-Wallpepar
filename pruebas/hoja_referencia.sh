#!/usr/bin/env bash
# Hoja de contacto como la referencia (2×2: día, hora azul / atardecer, anochecer) con tres coberturas de nubes.
#   pruebas/hoja_referencia.sh SALIDA_DIR [AAAA-MM-DD]
set -e
cd "$(dirname "$0")/.."
SAL=${1:?carpeta de salida}; FECHA=${2:-$(date +%F)}
mkdir -p "$SAL"
EST=$(mktemp -d -p "$SAL"); mkdir -p "$EST/outer-wallpaper"
HORAS=$(python3 - "$FECHA" <<'PY'
import sys, datetime as dt
sys.path.insert(0, "recursos/vendor"); sys.path.insert(0, "src")
from zoneinfo import ZoneInfo
import numpy as np, astro
A = astro.Astro(); Z = ZoneInfo("Europe/Madrid"); d = dt.date.fromisoformat(sys.argv[1])
ts = [dt.datetime.combine(d, dt.time(0), Z).timestamp() + m * 60 for m in range(12 * 60, 22 * 60)]
alt = np.array([A.sol(t)[0] for t in ts])
def cuando(h):  # la tarde: primera vez que el Sol baja de h
    i = int(np.argmax(alt < h)); return dt.datetime.fromtimestamp(ts[i], Z).strftime("%H:%M")
mediodia = dt.datetime.fromtimestamp(ts[int(alt.argmax())], Z).strftime("%H:%M")
print(mediodia, cuando(-4.5), cuando(1.0), cuando(-9.0))
PY
)
echo "momentos (día, hora azul, atardecer, anochecer): $HORAS"
for nombre in "despejado:0 0 0 10 250" "a_medias:35 40 30 15 250" "cubierto:100 90 60 20 250"; do
  n=${nombre%%:*}; tmp=${nombre#*:}
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$EST nice -n 5 python3 pruebas/foto.py "$SAL/$n.png" --fecha "$FECHA" --hora $HORAS --tiempo "$tmp" 2>&1 | grep -v Warn | tail -1
done
python3 - "$SAL" $HORAS <<'PY'
import sys
from pathlib import Path
from PIL import Image, ImageDraw
sal, horas = Path(sys.argv[1]), sys.argv[2:]
ref = Image.open("pruebas/referencia/dia.png").convert("RGB")
W, H = 836, 470  # cada cuadro, como en la referencia
def rejilla(fotos, titulo):
    h = Image.new("RGB", (2 * W, 2 * H + 30), (20, 20, 24))
    for i, f in enumerate(fotos):
        h.paste(f.resize((W, H)), ((i % 2) * W, 30 + (i // 2) * H))
    ImageDraw.Draw(h).text((8, 8), titulo, fill=(230, 230, 230))
    return h
partes = [rejilla([ref.crop(((i % 2) * 836, (i // 2) * 470, (i % 2) * 836 + 836, (i // 2) * 470 + 470)) for i in range(4)], "referencia")]
for n in ("despejado", "a_medias", "cubierto"):
    fs = [Image.open(sal / f"{n}_{h.replace(':', '')}.png").convert("RGB") for h in horas]
    partes.append(rejilla(fs, f"{n} · {' / '.join(horas)}"))
for i, p in enumerate(partes[1:], 1):  # lado a lado con la referencia
    par = Image.new("RGB", (partes[0].width * 2 + 10, partes[0].height), (0, 0, 0))
    par.paste(partes[0], (0, 0)); par.paste(p, (partes[0].width + 10, 0))
    par.save(sal / f"comparar_{i}.png")
print("→", *sorted(str(x) for x in sal.glob("comparar_*.png")))
PY
command rm -rf "$EST"
