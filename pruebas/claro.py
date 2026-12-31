#!/usr/bin/env python3
"""El claro de un evento (outer-evento --claro): con tormenta puesta, se abre, sale el evento, y al acabar vuelve la tormenta.
La capa de verdad, a ritmo real y sin pantalla, con un estado temporal.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/claro.py SALIDA [evento] [HH:MM]"""
import subprocess
import sys
import time
from pathlib import Path

sal = Path(sys.argv[1])
sal.mkdir(parents=True, exist_ok=True)
que, hora = (sys.argv[2:] + ["bolido", "22:30"][len(sys.argv) - 2:])[:2]
RAIZ = Path(__file__).resolve().parent.parent
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(RAIZ / "pruebas"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import restos  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import cielo as cl  # noqa: E402
import tiempo as tiempo_  # noqa: E402


def orden(*a):
    print("  ", (subprocess.run([str(RAIZ / "bin" / "outer-evento"), *a], capture_output=True, text=True).stdout.strip().splitlines() or [""])[-1], flush=True)


real_t = time.time
orden("--manual", "tiempo", "tormenta")
vv = restos.nueva()
v, c, real = vv
hh, mm = map(int, hora.split(":"))
h = time.mktime(time.struct_time((*time.localtime(real_t() + 86400)[:3], hh, mm, 0, 0, 0, -1)))
ini = real_t()
# (time.clock_gettime es el reloj de verdad y restos.foto pone time.time = t: aquí van iguales)
antes, hecho, pedido, cerrado = None, 0, False, None
while (s := real_t() - ini) < 150:
    img = restos.foto(vv, ini + s, h)
    v.leer_pruebas_mundo = lambda t: None
    mu = v.mundos[real]
    evs = [e.nombre for e in cl.activos_en(v.plan[real].eventos, ini + s)] + [type(e).__name__ for e in mu.eventos_t.eventos]
    linea = (tiempo_.CLARO.exists(), v.tiempo.ahora(ini + s).get("origen"), round(mu.nubes_r.cobertura(), 2), tuple(evs))
    if linea != antes:
        antes = linea
        print(f"{s:5.1f} s · claro {linea[0]} · tiempo {linea[1]} · cubierto {linea[2]} · {', '.join(evs) or '—'}", flush=True)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).resize((960, 540)).save(sal / f"{s:05.1f}.png")
    if s > 35 and not pedido:
        pedido = True
        orden("--claro", *que.split())
    if pedido and s > 60 and not tiempo_.CLARO.exists():
        cerrado = cerrado or s
        if s > cerrado + 32:
            break
    time.sleep(0.05)
Image.fromarray((img * 255 + 0.5).astype(np.uint8)).resize((960, 540)).save(sal / "final.png")
