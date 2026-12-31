#!/usr/bin/env python3
"""(L4) Boceto sobre fotos de verdad: lo que hace quien vive en el campamento según la hora y los animales, a su tamaño.
  python3 pruebas/boceto_l4.py CARPETA   (con b_dia.png, b_tarde.png y b_noche.png de pruebas/foto.py, en la panorámica)"""
import math
import sys
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

S = Path(sys.argv[1])
z = np.load(Path(__file__).resolve().parent.parent / "cache/frames/pano/cielo.npz", allow_pickle=True)
FX, FY, PERFIL = float(z["fx"]), float(z["fy"]), z["perfil"].astype(float)
TAU, N = 2 * math.pi, 4
suelo = lambda x: float(PERFIL[int(x)])  # noqa: E731
fotos = {n: np.asarray(Image.open(S / f"b_{n}.png").convert("RGB")).astype(np.float32) / 255 for n in ("dia", "tarde", "noche")}
# cuánta luz le da a cada cosa: (color del ambiente, luz de la hoguera)
LUZ = {"dia": ((0.60, 0.66, 0.78), 0.10), "tarde": ((0.42, 0.36, 0.40), 0.45), "noche": ((0.07, 0.08, 0.13), 1.0)}


def linea(c, pts, ancho, col):
    c.set_source_rgb(*col)
    c.set_line_width(ancho)
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.stroke()


def curva(c, p, ancho, col):
    c.set_source_rgb(*col)
    c.set_line_width(ancho)
    c.move_to(*p[0])
    c.curve_to(*p[1], *p[2], *p[3])
    c.stroke()


def ovalo(c, x, y, a, b, giro, col):
    c.save()
    c.translate(x, y)
    c.rotate(giro)
    c.scale(a, b)
    c.arc(0, 0, 1, 0, TAU)
    c.restore()
    c.set_source_rgb(*col)
    c.fill()


def forma(c, pts, col):
    """Un contorno suave que pasa por esos puntos (Catmull-Rom cerrada)."""
    n = len(pts)
    c.move_to(*pts[0])
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c.curve_to(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    c.set_source_rgb(*col)
    c.fill()


ROPA, PANT, PIEL, PELO, MADERA = (0.30, 0.36, 0.52), (0.24, 0.22, 0.24), (0.62, 0.46, 0.36), (0.20, 0.14, 0.10), (0.62, 0.38, 0.18)


def cabeza(c, x, y, giro=0.0, mira=1):
    ovalo(c, x, y, 4.3, 4.8, giro, PIEL)
    ovalo(c, x - 1.3 * mira, y - 1.9, 4.5, 3.5, giro - 0.3 * mira, PELO)


def musico(c, x, y):
    """Sentado en el tronco, de cara al fuego (a la derecha), con una guitarra."""
    linea(c, [(x, y - 3), (x + 13, y - 4.5), (x + 15, y + 11), (x + 19, y + 11)], 4.6, PANT)
    linea(c, [(x - 1, y - 3), (x + 9, y - 2), (x + 9, y + 12), (x + 13, y + 12)], 4.6, PANT)
    linea(c, [(x - 1, y - 4), (x + 1.5, y - 19)], 9.5, ROPA)
    cabeza(c, x + 4.5, y - 29.5, 0.2)
    ovalo(c, x + 5, y - 9, 6.4, 5.8, -0.4, MADERA)
    ovalo(c, x + 11.2, y - 11.8, 4.6, 4.3, -0.4, MADERA)
    ovalo(c, x + 9, y - 10.6, 1.7, 1.7, 0, (0.12, 0.07, 0.04))
    linea(c, [(x + 13, y - 12.6), (x + 31, y - 20.6)], 1.9, (0.30, 0.18, 0.10))
    linea(c, [(x + 30, y - 20.2), (x + 34.5, y - 22.2)], 3.1, (0.30, 0.18, 0.10))
    linea(c, [(x + 2, y - 20), (x - 3, y - 11), (x + 8, y - 9.5)], 3.0, ROPA)
    linea(c, [(x + 4, y - 20), (x + 13, y - 11.5), (x + 23.5, y - 18)], 3.0, ROPA)
    ovalo(c, x + 8.4, y - 9.6, 1.8, 1.6, 0, PIEL)
    ovalo(c, x + 23.8, y - 18, 1.8, 1.6, 0, PIEL)


def trebede(c, x, y):
    """Tres palos sobre la hoguera y la olla colgada."""
    for d in (-27, 27, 4):
        linea(c, [(x + d, y + (6 if d != 4 else -3)), (x + d * -0.10, y - 56)], 1.5, (0.34, 0.25, 0.17))
    linea(c, [(x, y - 52), (x, y - 38)], 0.7, (0.4, 0.4, 0.42))
    curva(c, [(x - 7.5, y - 32), (x - 6, y - 41), (x + 6, y - 41), (x + 7.5, y - 32)], 0.9, (0.4, 0.4, 0.42))
    forma(c, [(x - 8.5, y - 32), (x + 8.5, y - 32), (x + 8.8, y - 25), (x + 5, y - 20.5), (x - 5, y - 20.5), (x - 8.8, y - 25)], (0.20, 0.20, 0.22))
    linea(c, [(x - 9.4, y - 32), (x + 9.4, y - 32)], 1.6, (0.34, 0.34, 0.37))


def cocinero(c, x, y):
    """De rodillas a la derecha del fuego, removiendo la olla con un cucharón."""
    linea(c, [(x + 6, y - 13), (x - 5, y - 11), (x - 4, y), (x - 8, y)], 4.8, PANT)
    linea(c, [(x + 6, y - 12), (x + 3, y - 1), (x + 15, y - 0.5)], 4.8, PANT)
    linea(c, [(x + 6, y - 14), (x + 1, y - 29)], 9.5, ROPA)
    cabeza(c, x - 2.5, y - 39, -0.15, -1)
    linea(c, [(x + 0.5, y - 29), (x - 6, y - 23), (x - 14, y - 32)], 3.0, ROPA)
    ovalo(c, x - 14.4, y - 32.4, 1.8, 1.6, 0, PIEL)
    linea(c, [(x - 13, y - 36), (x - 25, y - 31)], 1.1, (0.55, 0.40, 0.25))
    linea(c, [(x + 2, y - 27), (x + 1, y - 19), (x - 5, y - 13)], 3.0, ROPA)


def observador(c, x, y, ox, oy):
    """De pie, inclinado sobre el ocular (ox, oy), con las manos en las rodillas y en el tubo."""
    cx, cy = ox - 5.6, oy + 0.6
    linea(c, [(x, y - 30), (x + 2, y - 15), (x - 1, y), (x + 3.5, y)], 4.6, PANT)
    linea(c, [(x - 1, y - 30), (x - 5, y - 15), (x - 9, y), (x - 5, y)], 4.6, PANT)
    linea(c, [(x, y - 31), (cx - 3.5, cy + 6.5)], 9.0, ROPA)
    cabeza(c, cx, cy, 0.35)
    linea(c, [(cx - 3, cy + 7.5), (cx + 3, cy + 12), (ox + 5, oy + 1.5)], 2.9, ROPA)
    ovalo(c, ox + 5.2, oy + 1.2, 1.7, 1.5, 0, PIEL)
    linea(c, [(cx - 4, cy + 8), (cx - 1, cy + 17), (x + 2, y - 17)], 2.9, ROPA)


def lector(c):
    """El de la hamaca, con un libro abierto en alto."""
    hx, hy = 837.6, 1253.5
    linea(c, [(hx + 10, hy + 3), (hx + 17, hy - 6), (hx + 20, hy - 14)], 2.7, ROPA)
    linea(c, [(hx + 15, hy + 5), (hx + 24, hy - 3), (hx + 24, hy - 12)], 2.7, ROPA)
    for d, col in ((0, (0.55, 0.20, 0.16)), (1.3, (0.93, 0.90, 0.80))):
        c.set_source_rgb(*col)
        c.move_to(hx + 13.5 - d * .2, hy - 21 + d)
        c.line_to(hx + 21, hy - 17.4 + d * .4)
        c.line_to(hx + 28.5 + d * .1, hy - 22.5 + d)
        c.line_to(hx + 29.5, hy - 12.5 - d * .4)
        c.line_to(hx + 21.6, hy - 8 - d)
        c.line_to(hx + 14.5, hy - 11.5 - d * .4)
        c.close_path()
        c.fill()
    linea(c, [(hx + 21, hy - 17), (hx + 21.6, hy - 9)], 0.6, (0.5, 0.45, 0.38))
    cabeza(c, hx, hy, 0.35)


def hamaca_vacia(c, tela=(0.42, 0.23, 0.17)):
    p1, p2 = (820.8, 1251.4), (919.8, 1250.1)
    b = lambda t, q: (p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t + 4 * q * t * (1 - t))  # noqa: E731
    pts = [b(t, 6) for t in np.linspace(0, 1, 40)] + [b(t, 17) for t in np.linspace(1, 0, 40)]
    c.set_source_rgb(*tela)
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.fill()


# ── animales: el origen, el suelo bajo el centro; miran a la derecha ──
def zorro(c, x, y, e=1.0, quieto=False):
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    R, B, N_ = (0.72, 0.34, 0.13), (0.92, 0.86, 0.78), (0.16, 0.10, 0.08)
    forma(c, [(-13, -13), (-21, -11), (-31, -5), (-36, -4.5), (-30, -10), (-20, -16)], R)  # la cola
    ovalo(c, -34, -5, 3.6, 1.8, 0.15, B)
    for px, pie in (((-9), -12), ((-7), -5), ((9), 7), ((11), 13)):
        linea(c, [(px, -10), (px + (pie - px) * .3, -5), (pie, 0)], 2.1, N_ if pie in (-5, 7) else (0.45, 0.20, 0.09))
    forma(c, [(-14, -12.5), (-10, -17), (0, -16.5), (9, -17.5), (14, -14), (11, -9), (0, -8.5), (-10, -8)], R)
    forma(c, [(9, -16), (14, -22), (19, -23.5), (23, -20), (29, -17.8), (23, -15.8), (17, -14), (12, -11)], R)
    forma(c, [(13, -13), (18, -16), (23, -16.8), (28, -17.2), (22, -15), (15, -10)], B)
    for ox in (15.5, 19):
        c.set_source_rgb(*N_)
        c.move_to(ox - 1.8, -22)
        c.line_to(ox + 0.4, -28.5)
        c.line_to(ox + 2.6, -22)
        c.fill()
    ovalo(c, 29, -17.9, 0.9, 0.8, 0, N_)
    ovalo(c, 21.6, -19.6, 0.7, 0.7, 0, N_)
    c.restore()


def conejo(c, x, y, e=1.0, alerta=False):
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    G, B = (0.74, 0.60, 0.46), (1.0, 0.98, 0.94)
    ovalo(c, -7.4, -4.2, 2.1, 1.9, 0, B)
    if alerta:
        forma(c, [(-6, 0), (-7, -5), (-2, -12), (2, -14), (4.5, -9), (4, 0)], G)
        cx, cy = 2.4, -15.5
    else:
        forma(c, [(-7, 0), (-7.5, -5), (-3, -9.2), (3, -8), (6.5, -4), (6.5, 0)], G)
        cx, cy = 7, -8
    ovalo(c, cx, cy, 3.4, 2.7, 0.25, G)
    for g in (-0.55, -0.2):
        ovalo(c, cx - 1.6 + 5 * math.sin(g), cy - 5.4, 1.1, 4.2, g, (0.42, 0.34, 0.27))
    ovalo(c, cx + 1.3, cy - 0.6, 0.55, 0.55, 0, (0.08, 0.05, 0.04))
    linea(c, [(-5, -0.8), (1, -0.8)], 1.7, G)
    c.restore()


def erizo(c, x, y, e=1.0):
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    P, L = (0.34, 0.27, 0.21), (0.66, 0.54, 0.40)
    for i in range(34):
        a = math.pi + math.pi * i / 33
        r = 1.15 + 0.10 * (i % 2)
        linea(c, [(5.5 * math.cos(a), -1.6 + 5 * math.sin(a)), (6.8 * r * math.cos(a) - 0.7, -1.4 + 6 * r * math.sin(a))], 0.65, L if i % 3 == 0 else P)
    forma(c, [(-7, -1), (-6, -5.2), (0, -7.4), (5, -5), (6.6, -1)], P)
    forma(c, [(4.6, -4.6), (8, -3.4), (11.4, -1.7), (8, -0.6), (4.4, -0.7)], L)
    ovalo(c, 11.4, -1.8, 0.75, 0.75, 0, (0.06, 0.04, 0.03))
    ovalo(c, 7.8, -3, 0.5, 0.5, 0, (0.06, 0.04, 0.03))
    for p in (-3.5, 3.6):
        linea(c, [(p, -1), (p + 0.6, 0.2)], 1.3, L)
    c.restore()


def ciervo(c, x, y, e=1.0, cuernos=True, bebe=False):
    c.save()
    c.translate(x, y)
    c.scale(e, e)
    M, O, B = (0.46, 0.29, 0.17), (0.32, 0.20, 0.12), (0.88, 0.82, 0.72)
    for px, rod, pie in ((-19, -23, -20), (-15, -17, -13), (13, 12, 11), (17, 19, 18)):
        linea(c, [(px, -30), (rod, -15), (pie, 0)], 2.8, O if pie in (-13, 11) else M)
    forma(c, [(-25, -39), (-18, -45), (-4, -43), (10, -45), (20, -42), (20, -32), (8, -28), (-8, -29), (-20, -28), (-26, -33)], M)
    ovalo(c, -25, -36, 2.4, 4.2, 0.2, B)
    if bebe:
        forma(c, [(13, -44), (21, -38), (31, -15), (34, -7), (29, -6), (24, -14), (14, -31)], M)
        cx, cy, g = 34, -4.5, 1.0
    else:
        forma(c, [(10, -43), (17, -54), (23, -65), (29, -64), (28, -53), (21, -36), (14, -33)], M)
        cx, cy, g = 30, -65, 0.25
    c.translate(cx, cy)
    c.rotate(g)
    forma(c, [(-5.5, -3.2), (0, -3.6), (8.5, 0.4), (8.5, 3), (0, 3.2), (-5, 3)], M)
    ovalo(c, 8.6, 1.4, 1.2, 1.4, 0, (0.1, 0.07, 0.05))
    ovalo(c, 0.4, -0.9, 0.7, 0.7, 0, (0.06, 0.04, 0.03))
    ovalo(c, -7.4, -3.6, 4.4, 1.7, 0.35, O)
    if cuernos:
        H = (0.72, 0.62, 0.46)
        for d, al in ((0, 1.0), (-3, 0.94)):
            curva(c, [(-2.5 + d, -3), (-13 + d, -10), (-12 + d, -22 * al), (-3 + d, -30 * al)], 1.7, H)
            for a, b in (((-7.5, -8.5), (2, -13)), ((-10.4, -15), (0, -19.5)), ((-9, -22.5), (-16, -28))):
                linea(c, [(a[0] + d, a[1] * al), (b[0] + d, b[1] * al)], 1.3, H)
    c.restore()


def espejo(f, x):
    """El mismo dibujo, mirando a la izquierda (x: su centro)."""
    def g(c):
        c.save()
        c.translate(2 * x, 0)
        c.scale(-1, 1)
        f(c)
        c.restore()
    return g


def poner(momento, zona, dibujos, vacia=False, lee=False):
    """El recorte (x, y, w, h) de la foto con los dibujos encima, con la luz de ese momento."""
    x0, y0, w, h = zona
    im = fotos[momento][y0:y0 + h, x0:x0 + w].copy()
    if vacia:  # la hamaca sin nadie: el cielo de encima y de debajo, y la tela
        a, b, u, v = 819 - x0, 922 - x0, 1230 - y0, 1278 - y0
        arr = np.median(im[u - 14:u, a:b], axis=(0, 1))[None].repeat(b - a, 0)  # (liso: sin las nubes de esa fila)
        aba = arr
        f = np.linspace(0, 1, v - u)[:, None, None]
        tapa = im[u:v, a:b].copy()
        pluma = np.clip(np.minimum(np.arange(b - a), np.arange(b - a)[::-1]) / 10, 0, 1)[None, :, None] * np.clip(np.arange(v - u) / 8, 0, 1)[:, None, None]
        im[u:v, a:b] = tapa * (1 - pluma) + (arr * (1 - f) + aba * f) * pluma
        g = max(0, int(min(suelo(x) for x in range(819, 922))) - 9 - 1230)
        im[u + g:v, a:b] = tapa[g:]
        dibujos = [hamaca_vacia] + dibujos
    if lee:  # el brazo que cuelga por debajo de la tela, fuera: ahora sujeta el libro
        for x in range(838, 856):
            y = 1251 + 4 * 24.5 * ((x - 820.8) / 99) * (1 - (x - 820.8) / 99) + 2
            for yy in range(int(y), 1281):
                im[yy - y0, x - x0] = im[yy - y0, x - x0 + 62]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * N, h * N)
    c = cairo.Context(s)
    c.scale(N, N)
    c.translate(-x0, -y0)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for d in dibujos:
        d(c)
    s.flush()
    a = np.ndarray((h * N, w * N, 4), np.uint8, s.get_data()).astype(np.float32) / 255
    a = a.reshape(h, N, w, N, 4).mean(axis=(1, 3))
    col, m = a[..., 2::-1], a[..., 3:]
    amb, fuego = LUZ[momento]
    X, Y = np.meshgrid(np.arange(w) + x0, np.arange(h) + y0)
    dist = np.hypot(X - FX, Y - (FY - 15))
    cerca = np.exp(-(dist / 150) ** 1.5)[..., None] * fuego
    gx = (np.roll(m, -2, 1) - np.roll(m, 2, 1)) * np.sign(X - FX)[..., None]  # el borde que mira al fuego
    borde = np.clip(gx, 0, 1)
    rgb = col * np.asarray(amb) * 0.62 + col * np.asarray((1.0, 0.52, 0.22)) * cerca * 0.55 + m * borde * np.asarray((1.0, 0.55, 0.22)) * cerca * 0.55
    if momento == "dia":  # el sol, arriba
        rgb += m * np.clip(m - np.roll(m, 2, 0), 0, 1) * 0.20
    return np.clip(im * (1 - m) + rgb, 0, 1)


def rotulo(arr, txt, zoom):
    im = Image.fromarray((arr * 255).astype(np.uint8))
    im = im.resize((int(im.width * zoom), int(im.height * zoom)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/Adwaita/AdwaitaSans-Regular.ttf", 17)
    d.text((13, 11), txt, font=f, fill=(0, 0, 0))
    d.text((12, 10), txt, font=f, fill=(255, 255, 255))
    return im


def hoja(piezas, ancho, salida):
    filas = [piezas[i:i + ancho] for i in range(0, len(piezas), ancho)]
    W = max(sum(p.width + 6 for p in f) for f in filas) - 6
    o = Image.new("RGB", (W, sum(max(p.height for p in f) + 6 for f in filas) - 6), (12, 12, 14))
    y = 0
    for f in filas:
        x = 0
        for p in f:
            o.paste(p, (x, y))
            x += p.width + 6
        y += max(p.height for p in f) + 6
    o.save(S / salida)


CAMP = (560, 1150, 520, 240)
en = lambda dx, dy: (FX + dx, FY + dy)  # noqa: E731
oc = (float(z["telescopio"][0]) - 14, float(z["telescopio"][1]) + 5)
if __name__ == "__main__":
    hoja([rotulo(poner("tarde", CAMP, [lambda c: musico(c, *en(-66, -10))], True), "Toca la guitarra · al caer la tarde", 1.7),
          rotulo(poner("noche", CAMP, [lambda c: trebede(c, FX, FY), lambda c: cocinero(c, *en(38, 8))], True), "Cocina · a la hora de comer y de cenar", 1.7),
          rotulo(poner("dia", CAMP, [lector], lee=True), "Lee en la hamaca · por la tarde", 1.7),
          rotulo(poner("noche", CAMP, [lambda c: observador(c, oc[0] - 12, suelo(oc[0] - 12) + 6, *oc)], True), "Mira por el telescopio · noches despejadas", 1.7)], 2, "persona.png")
    b = lambda x, d=14: (x, suelo(x) + d)  # noqa: E731
    hoja([rotulo(poner("noche", (460, 1180, 520, 240), [espejo(lambda c: zorro(c, *b(742, 24)), 742)]), "Zorro · de noche, se acerca al fuego", 1.7),
          rotulo(poner("tarde", (1500, 1130, 520, 240), [lambda c: conejo(c, *b(1672, 24), 1.15), espejo(lambda c: conejo(c, *b(1716, 34), 1.2, alerta=True), 1716), lambda c: conejo(c, *b(1868, 20))]), "Conejos · al amanecer y al atardecer", 1.7),
          rotulo(poner("noche", (560, 1210, 520, 240), [lambda c: erizo(c, *en(62, 52), 1.15)]), "Erizo · noches de primavera a otoño", 1.7),
          rotulo(poner("tarde", (2560, 1150, 820, 379), [lambda c: ciervo(c, *b(2925, 6), 1.2), espejo(lambda c: ciervo(c, *b(2770, 14), 1.05, False, True), 2770)]), "Ciervos · en la loma de la derecha", 1.078)], 2, "animales.png")
