"""Fotograma real con la hora y el clima fijados. No cambia el escritorio.

LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so OUTER_ESTILO=sierra python3 pruebas/sierra_vista.py salida.png
"""
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

salida = Path(sys.argv[1])
cuando = sys.argv[2] if len(sys.argv) > 2 else "2027-06-20 21:24"
clima = sys.argv[3] if len(sys.argv) > 3 else "22 12 18 5 270 temp=28"
monitor = int(sys.argv[4]) if len(sys.argv) > 4 else -1
sys.argv = sys.argv[:1]
tmp = tempfile.TemporaryDirectory()
os.environ.update(XDG_STATE_HOME=tmp.name, AMBIENTE_MUDO="1")
import restos
import tiempo
import numpy as np
from PIL import Image

tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text(clima)
(tiempo.ESTADO / "prueba_fecha").write_text(cuando[5:10])
vv = restos.nueva()
v, c, real = vv
if c.rects:
    # La ventana de prueba es única. La capa de precipitación usa su propio recorte.
    v.rects["eDP-1"] = tuple(c.rects[monitor])
v.prueba_estacion = None  # restos.nueva fija la primavera. Aquí cuenta la fecha de la vista.
v.nivel_contemplacion = lambda t: 1.
h = dt.datetime.fromisoformat(cuando).replace(tzinfo=ZoneInfo("Europe/Madrid")).timestamp()
t = h // 1320 * 1320 + 700
componer = restos.componer
restos.componer = lambda nodos, bg: bg
for i in range(4):
    if i == 3:
        restos.componer = componer
    v.plan[real].eventos = []
    img = restos.foto(vv, t + i * .4, h)
    mu = v.mundos[real]
    if mu.nubes_r.hilo is not None:
        mu.nubes_r.hilo.join()
    mu.nubes_r.t_fundido = 0.
im = Image.fromarray((img * 255 + .5).astype(np.uint8))
if c.rects:
    x, y, z, w, a = c.rects[monitor]
    im = im.resize((w, a), Image.Resampling.LANCZOS, box=(x, y, min(c.W, x + z*w), min(c.H, y + z*a)))
im.save(salida)
print(f"{salida} · Sol {mu.sa:.1f}° · sierra {hasattr(c, 'sierra')} · laguna {bool(mu.laguna.geo)}", flush=True)
