#!/usr/bin/env python3
"""Nieve con eventos encima (2026-12-13): la nave, el borde iluminado y la onda, iguales con un árbol de código de antes y con
este, y la nieve y la lluvia por monitor frente a la escena entera.
  … python3 pruebas/evento_nieve.py guardar ÁRBOL SALIDA.pkl   ·   … comparar ANTES.pkl AHORA.pkl   ·   … monitores CARPETA"""
import pickle
import sys
import time
from pathlib import Path

import numpy as np

orden = sys.argv[1]
if orden == "comparar":
    a, b = (pickle.loads(Path(p).read_bytes()) for p in sys.argv[2:4])
    for n in a:
        (xs, tx), (ys, ty) = a[n], b[n]
        d = [np.abs(x.astype(int) - y.astype(int)) for x, y in zip(xs, ys)]
        print(f"{n:<26} máx {max(int(v.max()) for v in d)} niveles · píxeles con más de 1: {sum(int((v > 1).sum()) for v in d)} · "
              f"pintado hasta {max(int(x.max()) for x in xs)} · {np.median(tx):.1f} → {np.median(ty):.1f} ms")
    sys.exit()
arbol = Path(sys.argv[2] if orden == "guardar" else Path(__file__).resolve().parent.parent)
sys.argv = ["cielo_vivo.py"] + sys.argv[2:]
sys.path.insert(0, str(arbol / "src"))
import cielo as cl  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import guinos  # noqa: E402

cv.estado_monitores = lambda: {m: (False, False) for m in ("eDP-1", "HDMI-A-1")}
v = cv.CieloVivo(None)
c, real = v.cielo_de("eDP-1")
v.cielo_de("HDMI-A-1")


def lienzo(spr):
    """Los sprites, sumados en 8 bits como sus texturas (el tramado incluido), en la escena entera."""
    out = np.zeros((c.H + 800, c.W + 800, 4), np.uint8)
    for s in spr:
        if s is None:
            continue
        a = s.arr
        a = a if a.dtype == np.uint8 else cl.en_8bits(a)
        if s.escala != 1:
            a = a.repeat(s.escala, 0).repeat(s.escala, 1)
        y, x = int(s.y) + 400, int(s.x) + 400
        z = out[y : y + a.shape[0], x : x + a.shape[1]]
        z[:] = np.maximum(z, a[: z.shape[0], : z.shape[1]])
    return out[400:-400, 400:-400]


if orden == "guardar":
    R, T = {}, 1.8e9

    def caso(n, hacer, veces):
        ims, ts = [], []
        for t in veces:
            a = time.perf_counter()
            s = hacer(t)
            ts.append((time.perf_counter() - a) * 1000)
            ims.append(lienzo(s))
        R[n] = (ims, ts)
    for modo in ("despega", "aterriza", "cruza", "curiosea"):
        for sem in (1, 2):
            n = cl.Nave(c, np.random.default_rng(sem), T, modo=modo)
            caso(f"nave {modo} {sem}", lambda t, n=n: n.sprites(t), [T + n.dur * f for f in (0.05, 0.15, 0.3, 0.5, 0.8)])
    caso("borde iluminado", lambda x: [cl.luz_borde(c, x, float(c.perfil[int(min(x, c.W - 1))]) - 40, (1.0, 0.6, 0.3), 0.16)],
         [60.0, 900.0, 2400.0, 3700.0, 5000.0])
    o = guinos.Onda(c, np.random.default_rng(1), T)
    caso("onda", lambda t: o.sprites(t), [T + e for e in (0.5, 1, 2, 4, 7, 10, 13)])
    Path(sys.argv[2]).write_bytes(pickle.dumps(R))
else:
    import cielofisico as cf
    from PIL import Image
    cf.EN_HILO = False
    import clima
    sal = Path(sys.argv[1])
    sal.mkdir(parents=True, exist_ok=True)
    g_ = np.array((0.16, 0.18, 0.25))  # un fondo oscuro
    for nombre, hacer in (("nieve", lambda t, vi: clima.Copos(c).sprites(t, 1.0, 5.0, 0.8, 0.3, vi)),
                          ("lluvia", lambda t, vi: clima.Lluvia(c).sprites(t, 1.0, 5.0, 0.8, 0.8, 0.3, 0.0, vi))):
        entera = hacer(1234.5, None)[0].arr
        for con, vi in v.rects.items():
            x, y, z, w, h = vi
            ahora = hacer(1234.5, vi)[0].arr
            # la entera, como la enseña GTK en ese monitor (filtro lineal)
            xs, ys = x + (np.arange(w) + 0.5) * z - 0.5, y + (np.arange(h) + 0.5) * z - 0.5
            x0, y0 = np.clip(np.floor(xs).astype(int), 0, c.W - 2), np.clip(np.floor(ys).astype(int), 0, c.H - 2)
            fx, fy = np.clip(xs - x0, 0, 1)[None, :, None], np.clip(ys - y0, 0, 1)[:, None, None]
            E = lambda a, b: entera[y0 + a][:, x0 + b]  # noqa: E731
            antes = (E(0, 0) * (1 - fx) + E(0, 1) * fx) * (1 - fy) + (E(1, 0) * (1 - fx) + E(1, 1) * fx) * fy
            d = np.abs(antes - ahora).max(-1) * 255
            print(f"{nombre} en {con}: máx {d.max():.0f} niveles · media {d.mean():.2f} · con más de 8: {(d > 8).mean() * 100:.2f} % · "
                  f"luz media {antes[..., :3].mean() * 255:.3f} → {ahora[..., :3].mean() * 255:.3f}")
            f = lambda a: (np.clip(g_ * (1 - a[..., 3:]) + a[..., :3], 0, 1) * 255).astype(np.uint8)  # noqa: E731
            A, B = f(antes), f(ahora)
            Image.fromarray(np.concatenate([A[300:700, 600:1100], np.full((400, 8, 3), 255, np.uint8), B[300:700, 600:1100]], 1)).resize((2016, 800), 0).save(sal / f"{nombre}_{con}.png")
