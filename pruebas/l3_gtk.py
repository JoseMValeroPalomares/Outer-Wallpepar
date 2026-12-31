#!/usr/bin/env python3
"""(L3) La laguna tal como llega a la pantalla: la capa entera a ritmo real, compuesta por el GTK de verdad (Vulkan) fuera de
pantalla, con su hilo de fondo. Dice cuánto cambia cada fotograma y si vuelve a uno de antes (un bucle).

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/l3_gtk.py SALIDA.png "HH:MM MM-DD" "tiempo" [segundos]
"""
import sys
import time
from pathlib import Path

salida, cuando, tmp = sys.argv[1:4]
SEG = float(sys.argv[4]) if len(sys.argv) > 4 else 10
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import cielo_vivo as cv  # noqa: E402
import manual  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk, Graphene, Gsk, Gtk  # noqa: E402

MON = ["HDMI-A-1"]
ASIENTA = 20  # al arrancar, las nubes y la luz llegan de sus hilos y cambia la escena entera: se mide después
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
Gtk.init()
render = Gsk.VulkanRenderer.new()
render.realize_for_display(Gdk.Display.get_default())
ZONA = Graphene.Rect().init(1000, 760, 920, 230)


class Falsa(cv.Capa):
    def get_width(self): return 1920  # noqa: E704
    def get_height(self): return 1080  # noqa: E704
    def queue_draw(self): self.sucia = True  # noqa: E704


tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo_.PRUEBA.write_text(tmp)
hh, mmdd = cuando.split()
manual.poner_hora(hora=hh, fecha=mmdd, modo="corre")
v = cv.CieloVivo(None)
paso = [0.1]
v.programar = lambda s: paso.__setitem__(0, max(s, 0.015))
v.gestor.cumple_hoy = lambda t: []
v.constelaciones_solas = lambda *a, **k: None
capa = Falsa()
_, real = v.cielo_de(MON[0])
v.ventanas[MON[0]] = (None, capa, real)
for p in v.plan.values():
    p.actualizar = lambda *a, **k: []
fotos, tiempos = [], []
ini = sig = time.time()
while time.time() < ini + ASIENTA + SEG:
    if time.time() >= sig:
        sig = time.time() + paso[0]
        v.tic()
        sig = max(sig, time.time() + 0.01)
    if getattr(capa, "sucia", False):
        capa.sucia = False
        s = Gtk.Snapshot()
        capa._dibujar(s, capa.nodos)
        tex = render.render_texture(s.to_node(), ZONA)
        if time.time() > ini + ASIENTA:
            d = Gdk.TextureDownloader.new(tex)
            d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
            b, st = d.download_bytes()
            fotos.append(np.frombuffer(b.get_data(), np.uint8).reshape(tex.get_height(), st // 4, 4)[:, : tex.get_width(), :3].astype(np.int16))
            tiempos.append(time.time() - ini)
        capa.ultima = tex
    time.sleep(0.003)
print(f"{len(fotos)} fotogramas en {SEG:.0f} s; laguna puesta: {v.mundos[real].laguna.dest is not None}")
dif = lambda a, b: float(np.abs(a - b).mean())  # noqa: E731
saltos = [dif(a, b) for a, b in zip(fotos, fotos[1:])]
puesta = v.mundos[real].laguna.dest is not None
# un salto suelto muy por encima de lo normal es el fallo del 23-dic (un relámpago también lo da: con tormenta, mirar la hoja)
bien = puesta and len(saltos) > 20 and max(saltos) < max(2.0, 8 * float(np.median(saltos)))
print(f"{'ok   ' if bien else 'FALLO'} el agua no salta: mediana {np.median(saltos):.2f}, el peor {max(saltos):.2f}, por encima de 2: {sum(x > 2 for x in saltos)}")
for n in (2, 3, 4, 8, 16, 32):
    x = [dif(a, b) for a, b in zip(fotos, fotos[n:])]
    if x:
        print(f"con el de {n} antes: media {np.mean(x):.2f}")
for i in [i for i, x in enumerate(saltos) if x > 2]:  # dónde: el cielo (arriba) o el agua (abajo a la derecha)
    d = np.abs(fotos[i + 1] - fotos[i]).mean(axis=2)
    print(f"  salto a los {tiempos[i + 1]:.2f} s: cielo {d[:90, :330].mean():.1f}, montaña {d[20:90, 400:].mean():.1f}, agua {d[130:165, 520:].mean():.1f}, prado {d[180:, :400].mean():.1f}")
    Image.fromarray(np.concatenate([fotos[i], fotos[i + 1]]).astype(np.uint8)).save(salida.replace(".png", f"_salto{i}.png"))
paso_ = max(1, len(fotos) // 8)
Image.fromarray(np.concatenate(fotos[::paso_][:8]).astype(np.uint8)).save(salida)
import os  # noqa: E402
sys.stdout.flush()
os._exit(0 if bien else 1)
