#!/usr/bin/env python3
"""R5, a7: no mandar a GTK lo que cae fuera de cada monitor no cambia nada. Los nodos de verdad de la escena, pintados por GTK
(Gsk, fuera de pantalla) para cada monitor de la panorámica, con el recorte y sin él.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/r5_recorte.py"""
import datetime as dt
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "src")]
import numpy as np  # noqa: E402
import cielo_vivo as cv  # noqa: E402
textura = cv.textura
import restos  # noqa: E402 (cambia textura por una falsa)
import cielofisico as cf  # noqa: E402
cv.textura = textura
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

cf.EN_HILO = False
v, c, real = restos.nueva()
W, H = 1920, 1080
VISTAS = dict(v.vistas)
VISTAS.update({"a la derecha del todo": (float(c.W - W), float(c.H - H), 1.0), "en medio, con zoom": (c.W * 0.31, c.H * 0.2, 1.31)})
render = Gsk.CairoRenderer.new()
render.realize(None)


def pinta(nodos, vista, recorta):
    capa = cv.Capa()
    capa.vista = vista
    capa.get_width, capa.get_height = (lambda: W if recorta else 0), (lambda: H if recorta else 0)
    nodos = [n for n in nodos if not (len(n) > 7 and n[7])]  # (los mosaicos llenan el monitor: no se recortan)
    snap = Gtk.Snapshot()
    cuenta = [0]
    tal = snap.append_scaled_texture

    class Cuenta:
        def __getattr__(self, n):
            if n == "append_scaled_texture":
                cuenta[0] += 1
                return tal
            return getattr(snap, n)
    capa._dibujar(Cuenta(), nodos)
    nodo = Gtk.Snapshot.to_node(snap)
    tex = render.render_texture(nodo, Graphene.Rect().init(0, 0, W, H))
    datos, paso = Gdk.TextureDownloader.new(tex).download_bytes()  # (download(búfer) llena una copia)
    return np.frombuffer(datos.get_data(), np.uint8).reshape(H, paso // 4, 4)[:, :W].astype(int), cuenta[0]


mal = 0
for hh in (0, 8, 13):
    v.prueba_hora, v.t_prueba_hora = dt.datetime(2027, 1, 27, hh, 0).timestamp(), time.time()
    for _ in range(4):
        v.tic()
    nodos = next(iter(v.ventanas.values()))[1].nodos
    for nombre, vista in VISTAS.items():
        (a, na), (b, nb) = pinta(nodos, vista, False), pinta(nodos, vista, True)
        d = int(np.abs(a - b).max())
        bien = d == 0 and nb > 0 and a.max() > 0
        mal += not bien
        print("  bien " if bien else "  MAL  ", f"{hh:02d} h, {nombre}: {na} → {nb} texturas, diferencia máxima {d}")
render.unrealize()  # (si no, GTK aborta al salir)
print("FALLOS:", mal, flush=True)
import os  # noqa: E402
os._exit(mal > 0)
