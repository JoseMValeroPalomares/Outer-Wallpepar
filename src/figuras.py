"""
(L4) Figuras que se mueven por el campamento (persona.py, fauna.py): se dibujan con cairo, con sus colores, y se iluminan
como los vivos de generate.py (viento.py): el color de silueta de la escena, la luz del Sol por la cara que da a él, la del
cielo, la Luna y los relámpagos, y la de la hoguera, que va aparte (parpadea sin rehacer nada).

Cada postura se dibuja una vez (Pintor las guarda por su clave) y se coloca donde toque: andar son ocho posturas que se
repiten, sin texturas nuevas en cada fotograma. Todas las funciones de dibujo ponen el origen en el suelo, bajo el cuerpo,
y miran a la derecha; en px a 1080p (k las escala).
"""
import math
from collections import OrderedDict

import cairo
import numpy as np

import cielo as cl
import generate as g
from generate import F32, TAU

S = 4  # sobremuestreo
CAPAS = ("este", "oeste", "arriba")


# ─── trazos ───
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
    """Un contorno suave que pasa por esos puntos (Catmull-Rom, cerrada)."""
    n = len(pts)
    c.move_to(*pts[0])
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c.curve_to(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
                   p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, *p2)
    c.set_source_rgb(*col)
    c.fill()


def afilado(c, p0, p1, p2, r0, r1, col, n=22):
    """Un miembro que se afila: la curva de p0 a p2 (p1, su control) con el radio de r0 a r1."""
    c.set_source_rgb(*col)
    for i in range(n + 1):
        u = i / n
        x, y = ((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * d for a, b, d in zip(p0, p1, p2))
        c.arc(x, y, r0 + (r1 - r0) * u ** 0.75, 0, TAU)
        c.fill()


def sombra(c, x, a, b=1.6, fuerza=0.30):
    """La sombra de contacto, en el suelo."""
    c.save()
    c.translate(x, 0)
    c.scale(a, b)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    gr.add_color_stop_rgba(0, 0, 0, 0, fuerza)
    gr.add_color_stop_rgba(0.55, 0, 0, 0, fuerza * 0.7)
    gr.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(gr)
    c.arc(0, 0, 1, 0, TAU)
    c.fill()  # (antes de restore: con él se va también el degradado)
    c.restore()


def entre(a, b, f):
    return a + (b - a) * f


class Luz:
    """La luz de ahora, tal como la usan los árboles (mundo.arboles): la pone la capa en cada fotograma."""

    def __init__(self, c, coef, cielo_rgb, aviva_rgb, fuego, guirnalda=0.0):
        """guirnalda 0…1: cuánto alumbran las bombillas que cuelgan sobre el campamento."""
        self.guirnalda = round(float(guirnalda), 1)
        self.c, self.coef, self.cielo, self.aviva, self.fuego = c, coef or {}, cielo_rgb, aviva_rgb, float(fuego)

    def hoguera(self, x, y):
        """(rgb) la que le llega a ese punto, con su caída con la distancia (generate.iluminar)."""
        c, k = self.c, float(self.c.k)
        d2 = (x - float(c.fx)) ** 2 + ((y - float(c.fy) + 16 * k) * 1.15) ** 2
        r = (g.ALCANCE_LUZ * k) ** 2
        return (np.asarray(g.LUZ_FUEGO, F32) * F32(g.LUZ_HOGUERA * self.fuego / (1 + d2 / r))
                + np.asarray(self.aviva, F32) * F32(g.LUZ_HOGUERA / (1 + d2 / (1.5 ** 2 * r))))


class Pintor:
    def __init__(self, c, guarda=96):
        self.c, self.guarda = c, guarda
        self.posturas = OrderedDict()  # clave → las capas de esa postura

    def _capas(self, dibujar, caja, e, mira, lado):
        """Lo que refleja de cada luz esa postura. caja: (x0, y0, x1, y1) alrededor del origen, sin escalar."""
        x0, y0, x1, y1 = (math.floor(v * e) for v in (caja if mira > 0 else (-caja[2], caja[1], -caja[0], caja[3])))
        w, h = x1 - x0 + 2, y1 - y0 + 2
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        ctx.translate(-x0, -y0)
        ctx.scale(e * mira, e)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        dibujar(ctx)
        surf.flush()
        px = np.ndarray((h * S, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, : w * S].astype(F32) / 255
        px = px.reshape(h, S, w, S, 4).mean(axis=(1, 3))
        a, rgb = px[..., 3], px[..., 2::-1].copy()
        # hacia dónde mira el borde (como generate.objeto, con un desenfoque barato)
        m = a
        for _ in range(2):
            p = np.pad(m, 1, mode="edge")
            m = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 2 * p[1:-1, 1:-1]) / 6
        gy, gx = np.gradient(m)
        mag = np.hypot(gx, gy) + 1e-6
        nx, ny, s = -gx / mag, -gy / mag, np.clip(mag * 4.5, 0, 1)

        def cara(dx, dy):
            return ((1 - s) * 0.42 + s * (0.08 + np.clip(nx * dx + ny * dy, 0, 1)))[..., None]
        out = {n: rgb * cara(*g.DIRECCIONES_SOL[n]) for n in CAPAS}
        out.update(x0=x0, y0=y0, a=a, ambiente=rgb * F32(0.55), cielo=rgb * cara(-0.5, -0.86), fuego=rgb * cara(lado * 0.97, -0.24),
                   pintada=None, encendida=None)
        return out

    def sprites(self, clave, dibujar, caja, x, y, luz, e=1.0, mira=1, ganancia=2.0, opacidad=1.0, tapa=None, silueta=None,
                ascuas=1.5, bombillas=0.0):
        """La postura `clave` con los pies en (x, y). mira: 1 derecha, −1 izquierda. ganancia: cuánta más luz del día recibe que
        una silueta; ascuas: y de la hoguera (así se distinguen de lo que tienen detrás); bombillas: de la guirnalda. tapa: una función (xs, ys) → 0…1, lo que se ve (lo que asoma por detrás de la loma)."""
        if opacidad < 0.01:
            return []
        c = self.c
        e = e * float(c.k)
        lado = 1 if float(c.fx) > x else -1  # de qué lado le da la hoguera
        cl_ = (clave, round(e, 3), mira, lado)
        p = self.posturas.get(cl_)
        if p is None:
            p = self.posturas[cl_] = self._capas(dibujar, caja, e, mira, lado)
            while len(self.posturas) > self.guarda:
                self.posturas.popitem(last=False)
        else:
            self.posturas.move_to_end(cl_)
        q = lambda v, paso=0.006: tuple(round(float(u) / paso) for u in np.ravel(v))  # noqa: E731
        # Sin tapa no se vuelven a tocar: ya como quedarán en su textura (la misma imagen, en la cuarta parte de memoria)
        listo = cl.en_8bits if tapa is None else (lambda v: v)
        k_luz = (tapa is None, q([luz.coef.get(n, (0, 0, 0)) for n in (*CAPAS, "ambiente")]), q(luz.cielo), ganancia, bombillas * luz.guirnalda)
        if p["pintada"] is None or p["pintada"][0] != k_luz:
            base = np.asarray(c.figura_color if silueta is None else silueta, F32) * p["a"][..., None]
            for n in (*CAPAS, "ambiente"):
                base = base + p[n] * np.asarray(luz.coef.get(n, (0, 0, 0)), F32) * F32(ganancia)
            if bombillas * luz.guirnalda > 0:
                base = base + p["arriba"] * np.array((1.0, 0.80, 0.52), F32) * F32(bombillas * luz.guirnalda)
            base = base + p["cielo"] * np.asarray(luz.cielo, F32) * F32(min(1.6, ganancia))
            p["pintada"] = (k_luz, listo(cl.rgba(np.minimum(base, p["a"][..., None]).astype(F32), p["a"])))
        self.alfa = p["a"]  # (la silueta de lo último pedido, sin redondear: lumbre.py)
        sx, sy = x + p["x0"], y + p["y0"]
        arr = p["pintada"][1]
        if tapa is not None:
            h, w = p["a"].shape
            ys, xs = np.mgrid[0:h, 0:w].astype(F32) + F32(0.5)
            ve = tapa(xs + F32(sx), ys + F32(sy))[..., None].astype(F32)
            arr = arr * ve
        out = [cl.Sprite(sx, sy, arr, opacidad=opacidad)]
        f = luz.hoguera(x, y - 25 * e)
        m = float(f.max()) * ascuas
        if m > 0.006:
            tono = (tapa is None, *(round(float(v) * ascuas / m, 1) for v in f))
            if p["encendida"] is None or p["encendida"][0] != tono:
                r = p["fuego"] * np.asarray(tono[1:], F32)
                p["encendida"] = (tono, listo(cl.rgba(r, np.zeros(r.shape[:2], F32))))
            arr = p["encendida"][1]
            out.append(cl.Sprite(sx, sy, arr if tapa is None else arr * ve, opacidad=min(1.0, m) * opacidad))
        return out
