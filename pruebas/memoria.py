#!/usr/bin/env python3
"""Inventario de la memoria de la capa: la panorámica con sus dos monitores, simulada a varias horas (con nubes), y al
final lo que sigue vivo agrupado por la línea del código que lo pidió (tracemalloc; numpy le avisa de sus arrays) y el
RSS del proceso. Lo que no es de Python (GTK, Vulkan, texturas) sale como «fuera de Python».

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d -p pruebas/salidas) python3 pruebas/memoria.py
      [--sin-traza] [--horas 13:00,20:30,00:30] [--fotogramas 240]

--sin-traza: sin tracemalloc (más rápido, solo el RSS; para comparar con el código de antes).
"""
import ctypes
import datetime as dt
import sys
import time
import tracemalloc
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
ARGS = sys.argv[1:]
TRAZA = "--sin-traza" not in ARGS
HORAS = ARGS[ARGS.index("--horas") + 1].split(",") if "--horas" in ARGS else ["13:00", "18:10", "00:30"]
FOTOGRAMAS = int(ARGS[ARGS.index("--fotogramas") + 1]) if "--fotogramas" in ARGS else 240
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(AQUI / "src"))
if TRAZA:
    tracemalloc.start(6)
import avisos  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import generate as g  # noqa: E402
import tiempo as tiempo_  # noqa: E402

MONS = ("eDP-1", "HDMI-A-1")
cv.estado_monitores = lambda: {m: (False, False) for m in MONS}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MONS}


class CapaFalsa:
    nodos = []

    def queue_draw(self):
        pass


def rss():
    st = {l_.split(":")[0]: int(l_.split()[1]) for l_ in open("/proc/self/status") if l_.startswith(("VmRSS", "VmHWM"))}
    return st["VmRSS"] // 1024, st["VmHWM"] // 1024


tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text("45 30 25 15 250")
v = cv.CieloVivo(None)
v.ventanas = {}
for m in MONS:
    c, real = v.cielo_de(m)
    v.ventanas[m] = (None, CapaFalsa(), real)
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
v.leer_pruebas_mundo = lambda t: None
v.programar = lambda s: None
v.gestor.cumple_hoy = lambda t: []
T = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700 + 86400  # mañana: la caché astronómica no tiene el pasado
a0 = time.process_time()
for hhmm in HORAS:
    hh, mm = map(int, hhmm.split(":"))
    v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=1), dt.time(hh, mm)).timestamp(), T
    for i in range(FOTOGRAMAS):
        t = T + i / 12
        cv.time.time = lambda t=t: t
        v.tic()
        if i == 30:
            for mu in v.mundos.values():  # las nubes, en su hilo: que terminen
                h = getattr(getattr(mu, "nubes_r", None), "hilo", None)
                if h is not None:
                    h.join()
    ctypes.CDLL("libc.so.6").malloc_trim(0)
    print(f"{hhmm}: RSS {rss()[0]} MB (pico {rss()[1]} MB)", flush=True)
    T += 2 * g.SEGUNDOS_CICLO
print(f"CPU total {time.process_time() - a0:.1f} s", flush=True)
if TRAZA:
    snap = tracemalloc.take_snapshot()
    AYUDAS = ("cielo.py:178", "temporada.py:170", "numeric.py", "_methods.py", "fromnumeric.py", "shape_base.py",
              "function_base.py", "_format_impl.py", "_npyio_impl.py", "stride_tricks.py", "cielo.py:153")
    tot, por = 0, {}
    for tr in snap.traces:
        tot += tr.size
        lin = [f"{Path(f.filename).name}:{f.lineno}" for f in tr.traceback][::-1]  # del más reciente al más antiguo
        quien = next((x for x in lin if not x.startswith(AYUDAS)), lin[-1])
        d = por.setdefault(quien, [0, 0])
        d[0] += tr.size
        d[1] += 1
    print(f"\nPython (tracemalloc): {tot / 2**20:.0f} MB vivos; RSS {rss()[0]} MB → fuera de Python ~{rss()[0] - tot / 2**20:.0f} MB")
    for quien, (b, n) in sorted(por.items(), key=lambda x: -x[1][0])[:45]:
        print(f"{b / 2**20:8.1f} MB {n:7d}  {quien}")

# los arrays vivos (> 1 MB) colgados de la capa, con su ruta (lo que tracemalloc no dice: de quién son)
import numpy as np  # noqa: E402
vistos, filas = set(), []


def andar(o, ruta, prof=0):
    if prof > 14 or id(o) in vistos:
        return
    vistos.add(id(o))
    if isinstance(o, np.ndarray):
        base = o if o.base is None else o.base
        if isinstance(base, np.ndarray) and base.nbytes >= 2**20 and (base is o or id(base) not in vistos):
            vistos.add(id(base))
            filas.append((base.nbytes, ruta, base.shape, base.dtype))
        return
    if isinstance(o, (str, bytes, int, float, type(None), type)) or callable(o) and not hasattr(o, "__dict__"):
        return
    if isinstance(o, dict):
        for k, x in list(o.items()):
            andar(x, f"{ruta}[{k!r}]"[:120], prof + 1)
    elif isinstance(o, (list, tuple, set, frozenset)):
        for i, x in enumerate(list(o)):
            andar(x, f"{ruta}[{i}]", prof + 1)
    elif hasattr(o, "__slots__") and not hasattr(o, "__dict__"):
        for k in o.__slots__:
            andar(getattr(o, k, None), f"{ruta}.{k}", prof + 1)
    elif hasattr(o, "__dict__") and not isinstance(o, type(sys)):
        for k, x in vars(o).items():
            andar(x, f"{ruta}.{k}", prof + 1)


andar(v, "v")
for nombre, mod in list(sys.modules.items()):  # cachés de módulo (globales)
    if getattr(mod, "__file__", "") and str(AQUI) in mod.__file__:
        andar(vars(mod), nombre)
tot = sum(f[0] for f in filas)
print(f"\narrays > 1 MB colgados de la capa: {tot / 2**20:.0f} MB")
for b, ruta, sh, dt_ in sorted(filas, key=lambda f: -f[0])[:90]:
    print(f"{b / 2**20:7.1f} MB {str(dt_):8} {str(sh):18} {ruta}")

# las texturas (bytes de 8 bits que GTK guarda en memoria)
tex = {}
for d in (v.texturas, v.tex_pequeñas, getattr(v, "tex_fuego", {})):
    for x in d.values():
        t_ = x[0]
        tex[id(t_)] = t_.get_width() * t_.get_height() * 4
print(f"texturas vivas: {len(tex)}, {sum(tex.values()) / 2**20:.0f} MB")
grandes = sorted(((x[1].shape, x[1].dtype) for x in v.texturas.values() if len(x) == 2 and hasattr(x[1], "shape") and x[1].size > 4e5), key=lambda s: -np.prod(s[0]))
print("arrays de las texturas grandes:", grandes)
