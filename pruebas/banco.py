#!/usr/bin/env python3
"""Banco de pruebas del consumo de la capa en vivo: 60 s simulados a 12 fps, siempre en el mismo momento del ciclo de
22 min (la estrella y los planetas cuestan distinto en cada fase: si no, las medidas no son comparables).

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) python3 pruebas/banco.py [--tiempo "B M A V D …"]

--tiempo: un tiempo de prueba (como outer-evento --tiempo; p. ej. «0 0 0 40 270 rachas=65» para el viento). Mide también
lo que cuesta en Python dibujar los nodos en GTK (Capa.do_snapshot con un Gtk.Snapshot de verdad), a 12 fps.
"""
import datetime as dt
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
TIEMPO = sys.argv[sys.argv.index("--tiempo") + 1] if "--tiempo" in sys.argv else None
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(AQUI / "src"))
import avisos  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import generate as g  # noqa: E402

cv.estado_monitores = lambda: {"eDP-1": (False, False)}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {"eDP-1": []}


class CapaFalsa:
    nodos = []

    def queue_draw(self):
        pass


def rss():
    return int([l_ for l_ in open("/proc/self/status") if l_.startswith("VmRSS")][0].split()[1]) // 1024


def anonima():
    """La memoria propia del proceso (sin las bibliotecas mapeadas, que se comparten: Mesa son ~110 MB de RssFile)."""
    return int([l_ for l_ in open("/proc/self/status") if l_.startswith("RssAnon")][0].split()[1]) // 1024


if TIEMPO:
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(TIEMPO)
    print(f"tiempo de prueba: {TIEMPO}")
v = cv.CieloVivo(None)
c, real = v.cielo_de("eDP-1")
v.ventanas = {"eDP-1": (None, CapaFalsa(), real)}
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
v.leer_pruebas_mundo = lambda t: None
v.programar = lambda s: None  # el bucle lo llevo yo
v.gestor.cumple_hoy = lambda t: []
T = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
for nombre, hh, mm, ajuste in (("noche 00:30", 0, 30, {}), ("amanecer 08:05", 8, 5, {}), ("mediodía 13:00", 13, 0, {}),
                                ("mediodía, siempre de noche", 13, 0, {"dia_noche": False})):
    cfg = dict(avisos.config().get("mundo", {}), **ajuste)
    for mu in v.mundos.values():
        mu.cfg = cfg
    v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today(), dt.time(hh, mm)).timestamp(), T
    for i in range(30):
        t = T + i / 12
        cv.time.time = lambda t=t: t
        v.tic()
    for mu in v.mundos.values():  # las nubes se rehacen cada ~8 min en otro hilo: medir entre medias (aparte, abajo)
        h = getattr(getattr(mu, "nubes_r", None), "hilo", None)
        if h is not None:
            h.join()
    a = time.process_time()
    for i in range(720):
        t = T + 3 + i / 12
        cv.time.time = lambda t=t: t
        v.tic()
    cpu = (time.process_time() - a) / 60 * 100
    capa = v.ventanas["eDP-1"][1]
    dib = cv.Capa()
    dib.nodos, dib.escala = capa.nodos, 1.0
    a = time.process_time()
    for i in range(120):
        sn = cv.Gtk.Snapshot.new()
        dib.do_snapshot(sn)
        sn.to_node()
    gtk = (time.process_time() - a) / 120 * 12 * 100
    import ctypes
    ctypes.CDLL("libc.so.6").malloc_trim(0)  # como la capa de verdad cada 5 min: lo que queda de verdad
    franjas = sum(len(n[6]) for n in capa.nodos if len(n) > 6 and n[6])
    print(f"{nombre:<30} {cpu:5.1f} % de un núcleo · memoria {rss()} MB (propia {anonima()}) · dibujar en GTK {gtk:.2f} % "
          f"({len(capa.nodos)} nodos, {franjas} franjas)", flush=True)
    T += 2 * g.SEGUNDOS_CICLO  # el mismo momento del ciclo

# lo que cuesta rehacer las nubes (cada ~8 min, en otro hilo): una vez, cronometrado
for mu in v.mundos.values():
    n = mu.nubes_r
    if n.campos is not None:
        a = time.process_time()
        n._trabajar(n.Xoff, n.Yoff, n.campos[2], n.fase + 0.1, dict(h=30, xs=900, ys=400, B=0.3, luna=None, clave=0), True)
        b = time.process_time() - a
        print(f"rehacer las nubes: {b:.2f} s de CPU (cada ~8 min ≈ {b / 480 * 100:.2f} % de media)", flush=True)
