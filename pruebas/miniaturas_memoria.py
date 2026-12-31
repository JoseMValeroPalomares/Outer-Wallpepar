#!/usr/bin/env python3
"""Las miniaturas de los eventos del menú (menu_escenas.py --eventos): cuánto tarda cada una y cuánta memoria queda después (la de la
gráfica es memoria del sistema). Cada fecha monta una escena nueva: la anterior tiene que irse.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/miniaturas_memoria.py SALIDA a,b,c"""
import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sal, cuales = Path(sys.argv[1]), sys.argv[2]
sal.mkdir(parents=True, exist_ok=True)
sys.argv = ["menu_escenas.py", "--eventos", f"--solo={cuales}", str(sal)]
sys.path.insert(0, str(RAIZ / "src"))
import menu_escenas as me  # noqa: E402

reloj = time.perf_counter


def memoria():
    """(MB de la gráfica, MB propios y en swap)"""
    gpu = {}
    for f in Path("/proc/self/fdinfo").iterdir():
        try:
            s = f.read_text()
        except OSError:
            continue
        if (i := re.search(r"drm-client-id:\s*(\d+)", s)) and (m := re.search(r"drm-total-system0:\s*(\d+)", s)):
            gpu[i[1]] = int(m[1]) / 1024
    e = Path("/proc/self/status").read_text()
    return sum(gpu.values()), sum(int(re.search(k + r":\s*(\d+)", e)[1]) for k in ("RssAnon", "VmSwap")) / 1024


t0, guardar = [reloj()], me.guardar


def medida(im, nombre):
    guardar(im, nombre)
    g, p = memoria()
    print(f"{nombre:28} {reloj() - t0[0]:6.1f} s · gráfica {g:6.0f} MB · propia {p:6.0f} MB", flush=True)
    t0[0] = reloj()


me.guardar = medida
me.main()
