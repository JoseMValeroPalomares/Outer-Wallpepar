#!/bin/bash
# La letra a cada momento del día y con nubes: una hoja con los recortes (pruebas/salidas/k9/colores.png). Cuatro a la vez.
set -eu
cd "$(dirname "$0")/.."
S=$PWD/pruebas/salidas/k9
M=(amanecer dia tarde crepusculo azul noche nublado nieve)
printf '%s\n' "${M[@]}" | K9_SITIOS=alto xargs -P 4 -I{} sh -c "pruebas/k9_vista.sh uno {} > '$S/colores_{}.log' 2>&1 || { tail -5 '$S/colores_{}.log'; exit 1; }"
grep -h contraste "$S"/colores_*.log
python3 - "$S" "${M[@]}" <<'P'
import sys
from PIL import Image
s, *m = sys.argv[1:]
hoja = Image.new("RGB", (1800, (len(m)+1)//2*330))
for i, n in enumerate(m):
    hoja.paste(Image.open(f"{s}/uno_{n}_alto.png").crop((60, 20, 960, 350)), (i % 2*900, i//2*330))
hoja.save(f"{s}/colores.png")
P
