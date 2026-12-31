#!/usr/bin/env python3
"""(M) ¿Sale lo mismo, píxel a píxel? Lo que pinta cada pieza de la GPU y cada sprite de la escena, con dos árboles del código, a las
mismas horas y con el mismo azar. Guarda (o compara con) un resumen: python3 pruebas/m_iguales.py guardar|comparar CARPETA [caso…]
(OUTER_ARBOL=ruta: el código de ese árbol). Sin GTK: los lienzos se leen de la gráfica en el fotograma en que se pintan."""
import datetime as dt
import os
import random
import sys
import time
from pathlib import Path

QUE, CARPETA, *PIDE = sys.argv[1:]
sys.argv = ["cielo_vivo.py"]
ARBOL = os.environ.get("OUTER_ARBOL") or str(Path(__file__).resolve().parent.parent)
sys.path[:0] = [ARBOL + "/src", ARBOL + "/pruebas"]
import numpy as np  # noqa: E402

CASOS = {  # fecha y hora, tiempo, segundo del ciclo
    "dia": ("2027-07-20 13:00", "34 10 5 11 46 rachas=30 temp=11", 700), "tarde": ("2027-07-20 20:50", "30 20 20 15 250 temp=25", 700),
    "noche": ("2027-07-20 23:30", "20 0 10 20 250 rachas=45 temp=20", 700), "alba": ("2027-01-12 08:20", "10 0 10 8 270 temp=1", 300),
    "despejado": ("2027-04-20 12:00", "0 0 0 5 270 temp=15", 100), "lluvia": ("2027-03-03 11:00", "95 70 20 25 250 lluvia=4 precipitacion=4 visib=4000 codigo=63", 700),
    "lluvia_noche": ("2027-03-03 22:00", "95 70 20 25 250 lluvia=4 precipitacion=4 visib=4000 codigo=63", 700),
    "nieve": ("2027-02-03 12:00", "95 70 20 12 250 nieve=2 temp=-2 visib=3000 codigo=73", 700), "niebla": ("2027-01-12 09:00", "90 50 20 3 270 visib=250 codigo=45", 700),
    "polvo": ("2027-07-20 17:00", "10 0 10 20 180 polvo=0.8 temp=35", 700), "navidad": ("2026-12-24 21:00", "10 10 10 8 270 temp=5", 700),
    "gigante": ("2027-01-20 23:00", "0 0 0 5 270 temp=3", 1250), "supernova": ("2027-01-20 23:00", "0 0 0 5 270 temp=3", 1296),
    "nebulosa": ("2027-01-20 14:00", "0 0 0 5 270 temp=3", 60), "proto": ("2027-01-20 21:00", "0 0 0 5 270 temp=3", 188), "ignicion": ("2027-01-20 21:00", "0 0 0 5 270 temp=3", 201),
    "octubre": ("2027-10-20 21:00", "20 10 10 10 270 temp=14", 900),
}
import cielo_vivo as cv  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import gpu  # noqa: E402
import tiempo as tiempo_  # noqa: E402
from gi.repository import Gdk  # noqa: E402

cf.EN_HILO = False
MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
_rng = np.random.default_rng
np.random.default_rng = lambda semilla=None: _rng(5 if semilla is None else semilla)  # (la roca cuántica, que cae donde quiere)
Z0 = 1830000000 // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO


class CapaFalsa:
    nodos = []

    def queue_draw(self):
        pass


def componer(nodos, W, H):
    """La escena entera a 1/1 en float: cada nodo (textura, x, y, w, h, opacidad, franjas, mosaico), como la capa, sin franjas del viento."""
    out = np.zeros((H, W, 4), np.float32)
    for n in nodos:
        tex, x, y, w, h, op = n[:6]
        if op <= 0:
            continue
        a = LEIDAS.get(id(tex))
        if a is None:
            d = Gdk.TextureDownloader.new(tex)  # (tex.download() no vale: PyGObject le da una copia y el búfer se queda a cero)
            d.set_format(Gdk.MemoryFormat.R8G8B8A8_PREMULTIPLIED)
            b, fila = d.download_bytes()
            a = np.frombuffer(b.get_data(), np.uint8).reshape(tex.get_height(), fila, )[:, : tex.get_width() * 4].reshape(tex.get_height(), tex.get_width(), 4)
            assert a.any() or tex.get_width() < 400, "una textura grande sale vacía"
        fx, fy = max(1, round(w / a.shape[1])), max(1, round(h / a.shape[0]))
        if fx > 1 or fy > 1:
            a = a.repeat(fy, 0).repeat(fx, 1)
        xi, yi = round(x), round(y)
        x0, y0, x1, y1 = max(0, xi), max(0, yi), min(W, xi + a.shape[1]), min(H, yi + a.shape[0])
        if x1 <= x0 or y1 <= y0:
            continue
        s = a[y0 - yi : y1 - yi, x0 - xi : x1 - xi].astype(np.float32) * (op / 255)
        z = out[y0:y1, x0:x1]
        z *= 1 - s[..., 3:]
        z += s
    return out


LEIDAS, VIVAS = {}, []


def espiar():
    pintar = gpu.Lienzo.pintar

    def nuevo(self, prog, poner, clave=None, **kw):
        antes = self.pintados
        t = pintar(self, prog, poner, clave, **kw)
        if self.pintados != antes:
            LEIDAS[id(t)] = self.ultimo[2].leer()
            VIVAS.append(t)  # (que su id no se vuelva a usar)
        return t
    gpu.Lienzo.pintar = nuevo


espiar()
Path(CARPETA).mkdir(parents=True, exist_ok=True)
malos = 0
for nombre in PIDE or CASOS:
    cuando, tmp, tc = CASOS[nombre]
    random.seed(5)
    np.random.seed(5)
    T = Z0 + tc
    reloj = time.time
    cv.time.time = lambda: T
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(tmp)
    v = cv.CieloVivo(None)
    v.programar = lambda s: None
    falsas = {m: CapaFalsa() for m in MON}
    lluvias = {m: CapaFalsa() for m in MON}
    v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = lluvias.get, lambda: None, True
    v.gestor.cumple_hoy = lambda t: []
    v.astro.revisar = lambda t: None  # (la hora del reloj de la prueba queda cerca del final de la caché: que no la rehaga)
    v.leer_pruebas_mundo = lambda t: None
    v.constelaciones_solas = lambda *a, **k: None
    for m in MON:
        ci, real = v.cielo_de(m)
        v.ventanas[m] = (None, falsas[m], real)
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
    v.prueba_hora, v.t_prueba_hora = dt.datetime.fromisoformat(cuando).timestamp(), T
    for i in range(14):
        T += 0.5 if i < 8 else 1 / 12
        random.seed(i)
        np.random.seed(i)
        v.tic()
        for mu in v.mundos.values():
            h = getattr(mu.nubes_r, "hilo", None)
            if h is not None:
                h.join()
            mu.nubes_r.t_fundido = 0.0
        vivos = {id(n[0]) for f in falsas.values() for n in f.nodos}
        for q in [q for q in LEIDAS if q not in vivos and i < 13]:
            if not any(id(t) == q for t in (z.ultimo[1] for z in gpu.puesta().lienzos.values() if z.ultimo)):
                LEIDAS.pop(q)
    img = componer(falsas[MON[0]].nodos, ci.W, ci.H)
    img = np.clip(img[..., :3] * 255 + 0.5, 0, 255).astype(np.uint8)
    f = Path(CARPETA) / f"{nombre}.npy"
    if QUE == "guardar":
        np.save(f, img)
        print(f"  guardado {nombre} · {len(falsas[MON[0]].nodos)} nodos", flush=True)
    else:
        b = np.load(f)
        rects = cv.disposicion() if hasattr(cv, "disposicion") else None
        d = np.abs(img.astype(np.int16) - b.astype(np.int16)).max(2)
        ve = np.zeros(d.shape, bool)
        for x, y, z, w, h in getattr(ci, "rects", None) or [(0, 0, 1, ci.W, ci.H)]:
            ve[int(y) : int(round(y + h * z)), int(x) : int(round(x + w * z))] = True
        d[~ve] = 0
        n1, n2 = int((d > 0).sum()), int((d > 2).sum())
        ys, xs = np.nonzero(d > 2)
        donde = f" · x {xs.min()}–{xs.max()}, y {ys.min()}–{ys.max()}" if n2 else ""
        malos += n2 > 0
        print(f"  {'igual ' if n1 == 0 else 'casi  ' if n2 == 0 else 'MIRA  '} {nombre:<13} distintos {n1} px · más de 2 niveles {n2} · máx {d.max()}{donde}", flush=True)
        if n2:
            from PIL import Image
            Image.fromarray(np.clip(d * 20, 0, 255).astype(np.uint8)).save(f.with_name(f"{nombre}_dif.png"))
    LEIDAS.clear()
    VIVAS.clear()
    cv.time.time = reloj
print("PARA MIRAR:", malos)
sys.stdout.flush()
os._exit(bool(malos))
