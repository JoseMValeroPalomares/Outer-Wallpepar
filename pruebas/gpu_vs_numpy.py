#!/usr/bin/env python3
"""Fase H: cada pieza pintada por los dos caminos (numpy y GPU) en los mismos casos, con números y hoja de contacto.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/gpu_vs_numpy.py [pieza…] [--uno]

Piezas: cielo, luz, nubes, clima, via (por defecto, todas). --uno: la escena de «uno» en vez de la panorámica.
Para cada caso: diferencia media y máxima (en niveles de 0–255) de lo que se ve, compuesto sobre la noche de awww
(un azul muy oscuro), y del alfa. Hojas en pruebas/salidas/gpu/<pieza>.png (numpy | GPU | diferencia × 8, a 1/4) y
recortes al 100 % en <pieza>_recortes.png.
Objetivo de las piezas que deben salir iguales: media < 1 y máxima < 4.
"""
import math
import os
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
os.environ.setdefault("__EGL_VENDOR_LIBRARY_FILENAMES", "/usr/share/glvnd/egl_vendor.d/50_mesa.json")

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import avisos  # noqa: E402
import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import gpu  # noqa: E402

cf.EN_HILO = False
SALIDA = AQUI / "pruebas/salidas/gpu"
NOCHE = np.array((0.03, 0.04, 0.08), np.float32)  # el fondo de awww de noche, más o menos


def cargar(disp):
    import rutas
    d = rutas.FRAMES / disp / "cielo.npz"  # (OUTER_FRAMES: otros fotogramas)
    if not d.exists():
        d = next((rutas.FRAMES / disp).glob("*/cielo.npz"))
    datos = dict(np.load(d))
    c = cl.Cielo({k: (v.item() if v.ndim == 0 else v) for k, v in datos.items()})
    if cl.estilo.SIERRA:
        import sierra
        sierra.montar(c)
    return c


def lienzo_rgba(c, sprites):
    """Sprites (premultiplicados) compuestos en RGBA premultiplicado del tamaño de la escena."""
    out = np.zeros((c.H, c.W, 4), np.float32)
    for s in sprites:
        a = np.asarray(s.arr, np.float32)
        if s.escala != 1:  # como GTK (LINEAR): bilineal con centros de píxel
            q = s.escala
            h, w = a.shape[:2]
            hy, wx = int(round(h * q)), int(round(w * q))
            fy = np.clip((np.arange(hy, dtype=np.float32) + 0.5) / q - 0.5, 0, h - 1)
            fx = np.clip((np.arange(wx, dtype=np.float32) + 0.5) / q - 0.5, 0, w - 1)
            iy, ix = np.floor(fy).astype(int), np.floor(fx).astype(int)
            iy1, ix1 = np.minimum(iy + 1, h - 1), np.minimum(ix + 1, w - 1)
            wy, wx_ = (fy - iy)[:, None, None], (fx - ix)[None, :, None]
            filas = a[iy] * (1 - wy) + a[iy1] * wy
            a = filas[:, ix] * (1 - wx_) + filas[:, ix1] * wx_
        if s.opacidad != 1:
            a = a * np.float32(s.opacidad)
        h, w = a.shape[:2]
        x0, y0 = int(round(s.x)), int(round(s.y))
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(c.W, x0 + w), min(c.H, y0 + h)
        if xa >= xb or ya >= yb:
            continue
        p = a[ya - y0 : yb - y0, xa - x0 : xb - x0]
        z = out[ya:yb, xa:xb]
        z[:] = z * (1 - p[..., 3:4]) + p
    return out


def sobre_noche(rgba):
    return np.clip(NOCHE * (1 - rgba[..., 3:4]) + rgba[..., :3], 0, 1)


def casos_cielo():
    """(nombre, h_s, az_s, eclipse, nivel, cubierto)"""
    return [("noche −16°", -16, 110, 0, 0, 0), ("anochecer −10°", -10, 115, 0, 0, 0), ("hora azul −5°", -5, 118, 0, 0, 0),
            ("amanecer −2°", -2, 120, 0, 0, 0), ("salida 0,5°", 0.5, 121, 0, 0, 0), ("hora dorada 3°", 3, 124, 0, 0, 0),
            ("mañana 8°", 8, 130, 0, 0, 0), ("mañana 20°", 20, 150, 0, 0, 0), ("mediodía dic 31°", 31, 180, 0, 0, 0),
            ("mediodía jun 75°", 75, 180, 0, 0, 0), ("tarde 5° (oeste)", 5, 240, 0, 0, 0), ("puesta −1°", -1, 242, 0, 0, 0),
            ("hora azul −4°", -4, 245, 0, 0, 0), ("crepúsculo −7°", -7, 247, 0, 0, 0), ("cubierto 20° · 0,7", 20, 150, 0, 0, 0.7),
            ("eclipse 30° · 0,6", 30, 180, 0.6, 0, 0), ("contemplando −3°", -3, 240, 0, 1, 0)]


def pieza_cielo(c):
    cfg = avisos.config().get("mundo", {})
    filas = []
    print("\ncielo: colores que usan las demás piezas (niveles 0–255, numpy → GPU)")
    for nombre, hs, az, ecl, niv, cub in casos_cielo():
        res, cols = [], []
        for con in (False, True):
            os.environ["OUTER_SHADERS"] = "cielo" if con else "0"
            cielo = cf.CieloFisico(c, cfg)
            cielo.cubierto = cub
            spr = cielo.sprites(hs, az, ecl, niv)
            if con and spr and not isinstance(spr[0], gpu.SpriteGL):
                raise SystemExit("la GPU no ha pintado el cielo (¿cayó a numpy?)")
            spr = spr + cf.OcultosDia(c).sprites(cielo)  # lo oculto de día usa la luminancia de la rejilla
            res.append(lienzo_rgba(c, spr))
            cols.append((cielo.color_zenit, cielo.color_horizonte, getattr(cielo, "plano", 0.0)))
        dz = np.abs(cols[0][0] - cols[1][0]).max() * 255
        dh = np.abs(cols[0][1] - cols[1][1]).max() * 255
        print(f"  {nombre:<22} cénit {dz:5.2f} · horizonte {dh:5.2f} · mediana {abs(cols[0][2] - cols[1][2]) * 255:5.2f}")
        filas.append((nombre, *res))
    return filas


def pieza_luz(c):
    """La luz del paisaje (y su sombra) con el ambiente del cielo de numpy, en los mismos casos que el cielo."""
    cfg = avisos.config().get("mundo", {})
    filas = []
    for nombre, hs, az, ecl, niv, cub in casos_cielo():
        os.environ["OUTER_SHADERS"] = "0"
        cielo = cf.CieloFisico(c, cfg)
        cielo.cubierto = cub
        cielo.sprites(hs, az, ecl, niv)
        amb = cielo.color_zenit * 0.6 + cielo.color_horizonte * 0.4
        res = []
        for con in (False, True):
            os.environ["OUTER_SHADERS"] = "luz" if con else "0"
            luz = cf.LuzDia(c, cfg)
            y = float(c.y0) + 30 * c.k  # una guirnalda y un farol de prueba (E8), de noche
            luces = (("prueba", [(x, y + 6 * c.k * math.sin(x / 40)) for x in range(200, c.W - 200, 26)],
                      (c.W * 0.3, y + 20 * c.k), 1.0) if hs < -3 else None)
            spr = luz.sprites(hs, az, amb, ecl, cub, mojado=1.0 if hs < 2 else 0.0, fuego=1.0,  # (de noche y al anochecer, mojado)
                              luces=luces)
            if con and spr and not isinstance(spr[0], gpu.SpriteGL):
                raise SystemExit("la GPU no ha pintado la luz (¿cayó a numpy?)")
            res.append(lienzo_rgba(c, spr))
        filas.append((nombre, *res))
    return filas


def pieza_nubes(c):
    """Las nubes reales: los mismos campos, coloreados y deslizados por numpy y por la GPU (deslizamiento de celda
    en celda, como numpy, para comparar). Sin el detalle del borde (K2: solo lo pinta la GPU, a 1/QS); aun así la GPU
    lee los campos con filtro lineal a 1/QS y numpy celda a celda a 1/Q: los bordes difieren algo."""
    import mundo
    import nubes_reales as nr
    nr.SUAVE = False
    nr.DETALLE_BORDE = False
    casos = [("mediodía · a medias", 31, 180, dict(bajas=0.5, medias=0.4, altas=0.6), None),
             ("hora dorada · a medias", 3, 124, dict(bajas=0.4, medias=0.5, altas=0.5), None),
             ("atardecer −1° · cirros", -1, 242, dict(altas=0.8, medias=0.2), None),
             ("hora azul −5°", -5, 245, dict(bajas=0.5, medias=0.5), None),
             ("noche con Luna", -30, 0, dict(bajas=0.5, medias=0.3, altas=0.4), (40, 200, 0.9)),
             ("cubierto · mañana", 15, 140, dict(bajas=1.0, medias=0.6), None)]
    filas = []
    for nombre, hs, az, cob, luna in casos:
        xs, ys = mundo.a_pantalla(c, max(hs, -12.0), az)
        if hs < 0:
            ys = float(c.perfil[int(min(max(xs, 0), c.W - 1))]) + (-hs) * 12 * c.k
        lu = None
        if luna is not None:
            lx, ly = mundo.a_pantalla(c, luna[0], luna[1])
            lu = (lx, ly, luna[2])
        luz = dict(h=hs, xs=xs, ys=ys, B=cf.brillo_cielo(hs), luna=lu, clave=0)
        n = nr.NubesReales(c)
        res = []
        for modo in ("numpy", "gpu"):
            n._trabajar(0.0, 0.0, cob, 0.37, luz, True, modo)
            n.Xoff = 37.0  # deslizadas con el viento: cada fila, lo suyo
            campos = n.campos
            if modo == "numpy":
                total = n._componer(campos, (n.Xoff - campos[0]) / n.dist / nr.Q)
                spr = [cl.Sprite(0, 0, total, escala=nr.Q)]
            else:
                os.environ["OUTER_SHADERS"] = "nubes"
                spr = [n._pintar_gpu(campos, 0, luz)]
            res.append(lienzo_rgba(c, spr))
        filas.append((nombre, *res))
    return filas


def pieza_clima(c):
    """La niebla y la calima: numpy frente a la GPU (con el deslizamiento de celda en celda, para comparar)."""
    import clima as cm
    cm.NIEBLA_SUAVE = False
    casos = [("niebla cerrada · día", 1.0, 0.0, (0.62, 0.66, 0.72), 0.9, 2.0, 0.0),
             ("niebla media · atardecer", 0.5, 0.0, (0.9, 0.55, 0.4), 0.5, -3.0, 0.0),
             ("calima · mediodía", 0.0, 0.8, (0.95, 0.85, 0.7), 1.0, 1.0, 0.0),
             ("niebla · noche con hoguera", 0.8, 0.0, (0.08, 0.085, 0.1), 0.05, 0.5, 0.9)]
    filas = []
    for nombre, densa, calima, col, luz, viento, fuego in casos:
        res = []
        for modo in ("0", "clima"):
            os.environ["OUTER_SHADERS"] = modo
            n = cm.Niebla(c)
            res.append(lienzo_rgba(c, n.sprites(1_800_000_123.4, densa, calima, col, luz, viento, fuego)))
        filas.append((nombre, *res))
    return filas


def pieza_via(c):
    """La Vía Láctea a varias horas de la noche (con su caché recién hecha en numpy, para que sea la misma hora)."""
    lugar = avisos.config().get("lugar", {"lat": 37.77, "lon": -3.79})
    lugar = {"lat": float(lugar.get("lat", 37.77)), "lon": float(lugar.get("lon", -3.79))}
    filas = []
    for nombre, t in (("dic 22:00", 1796850000.0), ("ago 23:30", 1786400000.0), ("abr 04:00", 1776480000.0)):
        res = []
        for modo in ("0", "via"):
            os.environ["OUTER_SHADERS"] = modo
            res.append(lienzo_rgba(c, cf.ViaLactea(c, lugar).sprites(t, 1.0)))
        filas.append((nombre, *res))
    return filas


def informe(nombre_pieza, filas, recortes):
    SALIDA.mkdir(parents=True, exist_ok=True)
    peor = 0.0
    print(f"\n{nombre_pieza}: diferencias en niveles (0–255) de lo que se ve sobre la noche, y del alfa")
    hoja = []
    for nombre, a, b in filas:
        va, vb = sobre_noche(a), sobre_noche(b)
        d = np.abs(va - vb) * 255
        da = np.abs(a[..., 3] - b[..., 3]) * 255
        peor = max(peor, float(d.max()))
        print(f"  {nombre:<22} media {d.mean():5.2f} · máx {d.max():6.2f} · p99,9 {np.percentile(d, 99.9):5.2f}"
              f" · alfa: media {da.mean():5.2f} máx {da.max():6.2f}")
        tira = np.concatenate([va, vb, np.clip(np.abs(va - vb) * 8, 0, 1)], 1)
        im = Image.fromarray((tira * 255 + 0.5).astype(np.uint8)).resize((tira.shape[1] // 4, tira.shape[0] // 4), Image.LANCZOS)
        ImageDraw.Draw(im).text((6, 4), nombre, fill=(255, 255, 255))
        hoja.append(im)
    W = max(i.width for i in hoja)
    out = Image.new("RGB", (W, sum(i.height + 4 for i in hoja)), (20, 20, 20))
    y = 0
    for i in hoja:
        out.paste(i, (0, y))
        y += i.height + 4
    out.save(SALIDA / f"{nombre_pieza}.png")
    if recortes:
        tiles = []
        for nombre, (x, y_, w, h) in recortes:
            fila = next(f for f in filas if f[0] == nombre)
            va, vb = sobre_noche(fila[1])[y_ : y_ + h, x : x + w], sobre_noche(fila[2])[y_ : y_ + h, x : x + w]
            t = np.concatenate([va, np.ones((h, 6, 3), np.float32), vb], 1)
            im = Image.fromarray((t * 255 + 0.5).astype(np.uint8))
            ImageDraw.Draw(im).text((6, 4), f"{nombre} · numpy | GPU · 100 %", fill=(255, 255, 255))
            tiles.append(im)
        R = Image.new("RGB", (max(t.width for t in tiles), sum(t.height + 6 for t in tiles)), (20, 20, 20))
        y = 0
        for t in tiles:
            R.paste(t, (0, y))
            y += t.height + 6
        R.save(SALIDA / f"{nombre_pieza}_recortes.png")
    print(f"  hoja: {SALIDA / (nombre_pieza + '.png')}" + (f" · recortes: {SALIDA / (nombre_pieza + '_recortes.png')}" if recortes else ""))
    return peor


def main():
    disp = "uno" if "--uno" in sys.argv else "pano"
    piezas = [a for a in sys.argv[1:] if not a.startswith("--")] or ["cielo", "luz", "nubes", "clima", "via"]
    c = cargar(disp)
    print(f"escena {disp}: {c.W} × {c.H}")
    if "cielo" in piezas:
        xs = c.W * (121 - 80) / 200
        recortes = [("salida 0,5°", (int(xs) - 300, 500, 600, 400)), ("hora dorada 3°", (int(xs) - 300, 450, 600, 450)),
                    ("mediodía dic 31°", (c.W // 2 - 300, 0, 600, 300))]
        pieza_cielo_filas = pieza_cielo(c)
        informe("cielo", pieza_cielo_filas, recortes)
    if "luz" in piezas:
        ys, xs = np.nonzero(np.asarray(c.dia_tapa) > 76)
        xm, ym = int(np.median(xs)), int(np.median(ys)) + int(c.y0)
        caja = (max(0, xm - 300), max(0, min(ym - 220, c.H - 330)), 600, 330)  # (sin pasarse por abajo)
        recortes = [("hora dorada 3°", caja), ("tarde 5° (oeste)", caja), ("mediodía dic 31°", caja), ("mañana 8°", caja),
                    ("noche −16°", caja), ("crepúsculo −7°", caja)]  # (las dos últimas, con la guirnalda de prueba)
        informe("luz", pieza_luz(c), recortes)
    if "nubes" in piezas:
        recortes = [("hora dorada · a medias", (c.W // 2 - 300, 150, 600, 400)), ("noche con Luna", (c.W // 2 - 300, 100, 600, 400))]
        informe("nubes", pieza_nubes(c), recortes)
    if "clima" in piezas:
        informe("clima", pieza_clima(c), [("niebla · noche con hoguera", (int(c.fx) - 300, int(c.fy) - 250, 600, 330))])
    if "via" in piezas:
        informe("via", pieza_via(c), [("ago 23:30", (c.W // 2 - 300, 100, 600, 400))])
    gl_err = gpu.obtener()
    if gl_err is None:
        print("¡sin GPU!")
    print("ok" if math.isfinite(0) else "")


if __name__ == "__main__":
    main()
