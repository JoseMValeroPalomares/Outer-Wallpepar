"""
(L4) Quien vive en el campamento hace cosas según la hora: cocina, lee en la hamaca, toca la guitarra junto al fuego y, las
noches despejadas, mira por el telescopio. El resto del tiempo, en la hamaca, como siempre (cielo.figura_hamaca); de
madrugada duerme y con mal tiempo no se levanta. Para ir de un sitio a otro, anda.

La hora es la del cielo que se ve (la manual, si la hay). Elegido por el usuario sobre un boceto (pruebas/boceto_l4.py).
Interruptor: [mundo] persona (Ajustes → «Quien vive en el campamento»). La hamaca sin nadie, en hamaca.npz
(generate.py --hamaca); si no está, no se levanta (pero lee).
"""
import math
import time

import numpy as np

import cielo as cl
from figuras import Pintor, curva, forma, linea, ovalo, sombra
from generate import TAU, ss

# (desde, hasta, qué), en horas; de más de 24, la madrugada siguiente
HORARIO = ((14.0, 15.0, "cocina"), (16.5, 19.0, "lee"), (19.5, 21.0, "toca"), (21.0, 22.0, "cocina"), (23.0, 25.0, "mira"))
QUE = {"cocina": "cocina en la hoguera", "lee": "lee en la hamaca", "toca": "toca la guitarra junto al fuego",
       "mira": "mira por el telescopio"}
VELOCIDAD = 36.0  # px/s al andar
ROPA, PANT, PIEL, PELO, MADERA = (0.30, 0.36, 0.52), (0.24, 0.22, 0.24), (0.62, 0.46, 0.36), (0.20, 0.14, 0.10), (0.62, 0.38, 0.18)
HIERRO, OSCURA = (0.22, 0.22, 0.24), (0.30, 0.18, 0.10)


def toca(ta, tiempo, sueño=0.0):
    """Qué hace a esa hora (None: en la hamaca). tiempo: Mundo.tiempo_eventos()."""
    tp = tiempo or {}
    if sueño > 0.05 or max(tp.get("lluvia", 0.0), tp.get("nieve", 0.0)) > 0.04 or tp.get("tormenta") or tp.get("granizo") \
            or abs(tp.get("viento", 0.0)) > 15:
        return None
    lt = time.localtime(ta)
    h = lt.tm_hour + lt.tm_min / 60 + lt.tm_sec / 3600
    for a, b, que in HORARIO:
        if a <= h < b or a <= h + 24 < b:
            if que == "mira" and (tp.get("cubierto", 0.0) > 0.45 or max(tp.get("niebla", 0.0), tp.get("polvo", 0.0)) > 0.25):
                return None  # sin estrellas no hay nada que mirar
            return que
    return None


# ─── las posturas (origen: el suelo; miran a la derecha) ───
def cabeza(c, x, y, giro=0.0):
    ovalo(c, x, y, 4.3, 4.8, giro, PIEL)
    ovalo(c, x - 1.3, y - 1.9, 4.5, 3.5, giro - 0.3, PELO)


def brazo_arriba(c, hx, hy, b):
    """El brazo del brindis, por encima de la cabeza."""
    linea(c, [(hx, hy), (hx + 5 * b, hy - 6 * b), (hx + 3.5 * b, hy - 16 * b)], 3.0, ROPA)
    ovalo(c, hx + 3.5 * b, hy - 17 * b, 1.8, 1.7, 0, PIEL)


def andando(c, f):
    """Un paso: f 0…1 (8 posturas)."""
    sombra(c, 0, 11)
    bote = abs(math.sin(TAU * f)) * 1.1
    cad, hom = (0.0, -31 - bote), (1.6, -51 - bote)

    def pierna(fa, col):
        a = 0.46 * math.sin(TAU * fa)
        dobla = max(0.0, math.cos(TAU * fa)) * 0.50 + 0.07  # la rodilla, al adelantar la pierna
        r = (cad[0] + 15.5 * math.sin(a + dobla * 0.35), cad[1] + 15.5 * math.cos(a + dobla * 0.35))
        p = (r[0] + 15.5 * math.sin(a - dobla), min(-0.6, r[1] + 15.8 * math.cos(a - dobla)))
        linea(c, [cad, r, p, (p[0] + 3.6, p[1])], 4.4, col)

    def brazo(fa, col):
        a = 0.42 * math.sin(TAU * fa)
        co = (hom[0] + 10 * math.sin(a), hom[1] + 1.5 + 10 * math.cos(a))
        ma = (co[0] + 9 * math.sin(a + 0.35), co[1] + 9 * math.cos(a + 0.35))
        linea(c, [(hom[0], hom[1] + 1.5), co, ma], 2.9, col)
        ovalo(c, *ma, 1.6, 1.6, 0, PIEL)
    brazo(f, tuple(v * 0.8 for v in ROPA))
    pierna(f + 0.5, tuple(v * 0.8 for v in PANT))
    pierna(f, PANT)
    linea(c, [(cad[0], cad[1] - 1), hom], 9.0, ROPA)
    cabeza(c, hom[0] + 1.4, hom[1] - 9.8, 0.05)
    brazo(f + 0.5, ROPA)


def musico(c, f, brinda=0.0):
    """Sentado en el tronco (el origen, el asiento), de cara al fuego. f: por dónde va el rasgueo, 0…1; el pie lleva el compás."""
    pie = 1.5 * max(0.0, math.sin(TAU * f))
    linea(c, [(0, -3), (13, -4.5), (15, 11), (19, 11 - pie)], 4.6, tuple(v * 0.8 for v in PANT))
    linea(c, [(-1, -3), (9, -2), (9, 12), (13, 12)], 4.6, PANT)
    linea(c, [(-1, -4), (1.5, -19)], 9.5, ROPA)
    cabeza(c, 4.5 + 0.4 * math.sin(TAU * f), -29.5 + 0.5 * math.cos(TAU * f), 0.22 + 0.05 * math.sin(TAU * f))
    ovalo(c, 5, -9, 6.4, 5.8, -0.4, MADERA)
    ovalo(c, 11.2, -11.8, 4.6, 4.3, -0.4, MADERA)
    ovalo(c, 9, -10.6, 1.7, 1.7, 0, (0.12, 0.07, 0.04))
    linea(c, [(13, -12.6), (31, -20.6)], 1.9, OSCURA)
    linea(c, [(30, -20.2), (34.5, -22.2)], 3.1, OSCURA)
    linea(c, [(4, -20), (13, -11.5), (23.5, -18)], 3.0, ROPA)
    ovalo(c, 23.8, -18, 1.8, 1.6, 0, PIEL)
    if brinda > 0.02:
        brazo_arriba(c, 1.5, -20, brinda)
        return
    m = (8.2 + 1.0 * math.sin(TAU * f), -10.2 + 2.6 * math.sin(TAU * f))
    linea(c, [(2, -20), (-3, -11), m], 3.0, ROPA)
    ovalo(c, *m, 1.8, 1.6, 0, PIEL)


def trebede(c):
    """Tres palos sobre la hoguera (el origen, su centro) y la olla colgada."""
    for d in (-27, 27, 4):
        linea(c, [(d, 6 if d != 4 else -3), (d * -0.10, -56)], 1.5, (0.34, 0.25, 0.17))
    linea(c, [(0, -52), (0, -39)], 0.7, (0.4, 0.4, 0.42))
    curva(c, [(-7.5, -32), (-6, -41), (6, -41), (7.5, -32)], 0.9, (0.4, 0.4, 0.42))
    forma(c, [(-8.5, -32), (8.5, -32), (8.8, -25), (5, -20.5), (-5, -20.5), (-8.8, -25)], HIERRO)
    linea(c, [(-9.4, -32), (9.4, -32)], 1.6, (0.36, 0.36, 0.40))


def cocinero(c, f, brinda=0.0):
    """De rodillas, removiendo la olla (que le queda a la derecha, a 38 px). f: la vuelta del cucharón, 0…1."""
    sombra(c, 0, 15)
    linea(c, [(-6, -13), (5, -11), (4, 0), (8, 0)], 4.8, tuple(v * 0.8 for v in PANT))
    linea(c, [(-6, -12), (-3, -1), (-15, -0.5)], 4.8, PANT)
    linea(c, [(-6, -14), (-1, -29)], 9.5, ROPA)
    cabeza(c, 2.5, -39, 0.15)
    linea(c, [(-2, -27), (-1, -19), (5, -13)], 3.0, tuple(v * 0.85 for v in ROPA))
    if brinda > 0.02:
        brazo_arriba(c, -0.5, -29, brinda)
        return
    m = (13.6 + 2.2 * math.cos(TAU * f), -36.5 + 0.9 * math.sin(TAU * f))
    linea(c, [m, (31 + 3.2 * math.cos(TAU * f), -40.5 + 0.8 * math.sin(TAU * f))], 1.2, (0.55, 0.40, 0.25))
    linea(c, [(-0.5, -29), (6, -25), m], 3.0, ROPA)
    ovalo(c, *m, 1.8, 1.6, 0, PIEL)


def vapor(c, f):
    """El vapor de la olla: tres volutas que suben y se deshacen (el origen, la boca de la olla)."""
    import cairo
    for i in range(3):
        u = (f + i / 3) % 1
        x, y, r = 3.4 * math.sin(TAU * (0.8 * u + i * 0.37)), -3 - 25 * u, 2.4 + 5.5 * u
        gr = cairo.RadialGradient(x, y, 0, x, y, r)
        op = 0.20 * math.sin(math.pi * u) ** 0.8
        gr.add_color_stop_rgba(0, 0.75, 0.76, 0.80, op)
        gr.add_color_stop_rgba(1, 0.75, 0.76, 0.80, 0)
        c.set_source(gr)
        c.arc(x, y, r, 0, TAU)
        c.fill()


def observador(c, ox, oy, f, mira_cielo=0.0, brinda=0.0):
    """De pie junto al telescopio, inclinado hasta el ocular (ox, oy; el origen, entre los pies). mira_cielo 0…1: se endereza y
    levanta la vista. f: respira."""
    sombra(c, -1, 12)
    e = mira_cielo
    cx, cy = ox - 5.4, oy + 0.4
    baja = max(0.0, cy + 47)  # si el ocular está bajo, dobla las rodillas
    cad = (-1 - 0.25 * baja * (1 - e), -31 + 0.28 * baja * (1 - e))
    hom = (cx - 3.4, cy + 7.2)
    d = max(1.0, math.hypot(hom[0] - cad[0], hom[1] - cad[1]))
    if d > 25:  # no llega: se acerca un poco más
        cad = (hom[0] + (cad[0] - hom[0]) * 25 / d, hom[1] + (cad[1] - hom[1]) * 25 / d)
        cad = (cad[0], max(cad[1], -31.0))
    hom = (hom[0] + (cad[0] + 0.5 - hom[0]) * e, hom[1] + (-51.5 - hom[1]) * e + 0.35 * math.sin(TAU * f))
    cab = (cx + (cad[0] + 1.0 - cx) * e, cy + (-62 - cy) * e + 0.3 * math.sin(TAU * f))
    linea(c, [cad, (cad[0] + 5 - 3 * e, -15.5), (2.5, -0.6), (6.5, -0.6)], 4.5, tuple(v * 0.8 for v in PANT))
    linea(c, [cad, (cad[0] + 1, -15.5), (-5, -0.6), (-1, -0.6)], 4.5, PANT)
    linea(c, [(cad[0], cad[1] - 1), hom], 9.0, ROPA)
    cabeza(c, *cab, 0.30 - 0.85 * e)
    if brinda > 0.02:
        brazo_arriba(c, hom[0], hom[1], brinda)
    else:
        ma = (ox + 5.2 + (hom[0] + 5 - ox - 5.2) * e, oy + 1.4 + (cad[1] + 1 - oy - 1.4) * e)
        linea(c, [(hom[0] + 0.5, hom[1] + 1), ((hom[0] + ma[0]) / 2 + 2.5 * (1 - e) - 1.5 * e, (hom[1] + ma[1]) / 2 + 4 * (1 - e)), ma], 2.9, ROPA)
        ovalo(c, *ma, 1.7, 1.6, 0, PIEL)
    ro = (cad[0] + 3, cad[1] + 8 + 1.5 * e)
    linea(c, [(hom[0] - 0.5, hom[1] + 2), ((hom[0] + ro[0]) / 2 - 3.5, (hom[1] + ro[1]) / 2), ro], 2.9, ROPA)


def lector(c, pagina, brinda=0.0):
    """En la hamaca, con el libro en alto (el origen, la cabeza). pagina 0…1: la hoja que pasa."""
    linea(c, [(-2, -3.4), (-9.5, -6.5), (-1.5, -2.5)], 2.5, ROPA)  # un brazo, bajo la cabeza
    if brinda > 0.02:
        brazo_arriba(c, 14, 4, brinda)
    linea(c, [(10, 3), (17, -5), (20, -13)], 2.7, tuple(v * 0.85 for v in ROPA))
    if brinda <= 0.02:
        linea(c, [(15, 5), (24, -3), (24, -12)], 2.7, ROPA)
    for d, col in ((0, (0.55, 0.20, 0.16)), (1.3, (0.93, 0.90, 0.80))):
        c.set_source_rgb(*col)
        c.move_to(13.5 - d * .2, -21 + d)
        for p in ((21, -17.4 + d * .4), (28.5 + d * .1, -22.5 + d), (29.5, -12.5 - d * .4), (21.6, -8 - d), (14.5, -11.5 - d * .4)):
            c.line_to(*p)
        c.close_path()
        c.fill()
    linea(c, [(21, -17), (21.6, -9)], 0.6, (0.5, 0.45, 0.38))
    if 0.01 < pagina < 0.99:
        x = 28 - 14 * pagina
        y = -21.5 - 4 * math.sin(math.pi * pagina)
        c.set_source_rgb(0.98, 0.96, 0.88)
        c.move_to(21, -17)
        c.line_to(x, y)
        c.line_to(x + 0.8, y + 9.5)
        c.line_to(21.6, -9)
        c.close_path()
        c.fill()
    ovalo(c, 24.2, -12.5, 1.6, 1.5, 0, PIEL)
    cabeza(c, 0, 0, 0.35)


class Persona:
    """Dónde está y qué hace en esta escena."""

    def __init__(self, c, vivos, carpeta):
        self.c, self.vivos = c, vivos
        self.p = Pintor(c)
        self.que = None  # lo que hace ahora (None: en la hamaca)
        self.viaje = None  # (t0, camino, longitud, a qué va)
        self.estrena, self.t_ant, self.ta_ant = True, 0.0, 0.0
        self.t_que = 0.0
        self.levanta = False  # hay hamaca vacía: puede levantarse
        self.ok = getattr(c, "figura", None) is not None and getattr(c, "telescopio", None) is not None and bool(vivos)
        if self.ok and carpeta is not None:
            try:
                with np.load(carpeta / "hamaca.npz") as d:
                    self.levanta = vivos.poner_vacia({n: d[n] for n in d.files})
            except (OSError, KeyError, ValueError):
                pass

    # ─── dónde ───
    def suelo(self, x):
        p = self.c.cupula
        return float(p[int(min(max(0, x), len(p) - 1))])

    def sitio(self, que):
        """(x, y) de los pies donde hace eso, y hacia dónde mira."""
        c, k = self.c, float(self.c.k)
        fx, fy = float(c.fx), float(c.fy)
        if que == "toca":
            return (fx - 66 * k, fy - 10 * k), 1
        if que == "cocina":
            return (fx + 38 * k, fy + 8 * k), -1
        if que == "mira":
            (ox, _oy), m = self.ocular()
            x = ox - m * 12 * k
            return (x, self.suelo(x) + 6 * k), m
        hx = float(c.figura[0]) + 34 * k  # junto a la hamaca, al bajar
        return (hx, self.suelo(hx) + 7 * k), -1

    def ocular(self):
        """Dónde queda el ocular del telescopio (cielo.telescopio_spr) y de qué lado se pone (1: a su izquierda)."""
        c = self.c
        mx, my, kk = (float(v) for v in c.telescopio)
        ang = getattr(c, "_tel_ang", None)
        ang = ang[1] if ang is not None else math.atan2(float(c.sy) - my, float(c.sx) - mx)
        ux, uy = math.cos(ang), math.sin(ang)
        return (mx - ux * 16 * kk - (-uy) * -2 * kk, my - uy * 16 * kk + ux * 2 * kk + 3 * kk), 1 if ux >= 0 else -1

    def camino(self, a, b):
        """De un sitio a otro: los puntos, rodeando la hoguera y los troncos por delante."""
        c, k = self.c, float(self.c.k)
        fx, fy = float(c.fx), float(c.fy)
        (xa, _), (xb, _) = a, b
        pts = [a]
        medio = [(fx - 62 * k, fy + 24 * k), (fx - 10 * k, fy + 52 * k), (fx + 60 * k, fy + 46 * k), (fx + 118 * k, fy + 20 * k),
                 (fx + 190 * k, self.suelo(fx + 190 * k) + 12 * k)]
        if xb < xa:
            medio = medio[::-1]
        lo, hi = min(xa, xb), max(xa, xb)
        pts += [p for p in medio if lo + 6 * k < p[0] < hi - 6 * k]
        return pts + [b]

    @staticmethod
    def largo(pts):
        return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))

    @staticmethod
    def por(pts, s):
        """El punto a distancia s y hacia dónde va."""
        for p, q in zip(pts, pts[1:]):
            d = math.dist(p, q)
            if s <= d and d > 0:
                f = s / d
                return (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f), 1 if q[0] >= p[0] else -1
            s -= d
        return pts[-1], 1 if pts[-1][0] >= pts[-2][0] else -1

    # ─── qué ───
    def actualizar(self, t, ta, tiempo, sueño, activa=True, quieto=False, forzada=None):
        """forzada: (qué, desde cuándo) de un evento lanzado a mano, o None."""
        if not self.ok:
            return
        quiere = toca(ta, tiempo, sueño) if activa else None
        desde = t
        if forzada is not None:
            quiere, desde = forzada
        if not self.levanta and quiere != "lee":
            quiere = None
        # de golpe (sin andar): al empezar, si se cambia la hora a mano, si ya llevaba un rato en ello o sin animación
        golpe = (self.estrena or quieto or not 0 <= t - self.t_ant < 5 or abs((ta - self.ta_ant) - (t - self.t_ant)) > 60
                 or t - desde > 12)
        self.estrena, self.t_ant, self.ta_ant = False, t, ta
        if self.viaje is not None:
            t0, pts, d, a = self.viaje
            if golpe or t - t0 >= d / (VELOCIDAD * float(self.c.k)):
                self.viaje, self.que, self.t_que = None, a, t
            elif a != quiere:  # ha cambiado de idea por el camino
                aqui, _ = self.por(pts, (t - t0) * VELOCIDAD * float(self.c.k))
                self.ir(t, aqui, quiere)
        if self.viaje is None and quiere != self.que:
            en_hamaca = lambda q: q in (None, "lee")  # noqa: E731
            if golpe or (en_hamaca(quiere) and en_hamaca(self.que)):
                self.que, self.t_que = quiere, t
            else:
                self.ir(t, self.sitio(self.que)[0], quiere)

    def ir(self, t, desde, a):
        pts = self.camino(desde, self.sitio(a)[0])
        self.viaje = (t, pts, max(1.0, self.largo(pts)), a)

    def en_hamaca(self):
        return self.viaje is None and self.que in (None, "lee")

    def fps(self):
        return 12 if self.viaje is not None else 8 if self.que else 0

    # ─── lo que se ve ───
    def sprites(self, t, luz, brinda=0.0):
        """Todo lo que sustituye a la figura de la hamaca (o [] si está en ella sin hacer nada)."""
        if not self.ok:
            return []
        self.vivos.vaciar(not self.en_hamaca())
        c, k = self.c, float(self.c.k)
        b = round(float(brinda), 1)
        if self.viaje is not None:
            t0, pts, d, _a = self.viaje
            s = (t - t0) * VELOCIDAD * k
            (x, y), m = self.por(pts, s)
            f = int(s / (4.6 * k)) % 8 / 8
            op = min(1.0, (t - t0) / 0.4 + 0.2) if t - t0 < 1 else 1.0
            return self.p.sprites(("anda", f), lambda q: andando(q, f), (-24, -72, 24, 4), x, y, luz, mira=m, opacidad=op, bombillas=0.16)
        if self.que is None:
            return []
        e = t - self.t_que
        if self.que == "lee":
            hx, hy = float(c.figura[0]), float(c.figura[1])
            u = (t % 23) / 1.2
            pag = round(u * 8) / 8 if u < 1 else 0.0
            out = self.p.sprites(("lee", pag, b), lambda q: lector(q, pag, b), (-14, -30, 34, 9), hx, hy, luz, bombillas=0.22)
            for s_ in out:
                s_.bandas = self.vivos.bandas("hamaca", s_.y, s_.y + s_.arr.shape[0])
            return out
        (x, y), m = self.sitio(self.que)
        if self.que == "toca":
            compas = 1.0 if t % 47 < 38 else 0.0  # entre canción y canción, para un momento
            f = int(t * 1.7 * 8) % 8 / 8 if compas else 0.0
            return self.p.sprites(("toca", f, b), lambda q: musico(q, f, b), (-12, -44, 38, 16), x, y, luz, mira=m)
        if self.que == "cocina":
            fx, fy = float(c.fx), float(c.fy)
            f = int(t * 0.45 * 8) % 8 / 8 if t % 31 < 22 else 0.0
            fv = int(t * 0.28 * 24) % 24 / 24
            out = self.p.sprites("trebede", trebede, (-31, -60, 31, 9), fx, fy, luz)
            out += self.p.sprites(("vapor", fv), lambda q: vapor(q, fv), (-14, -40, 14, 6), fx, fy - 33 * k, luz)
            return out + self.p.sprites(("cocina", f, b), lambda q: cocinero(q, f, b), (-24, -52, 38, 4), x, y, luz, mira=m)
        (ox, oy), _m = self.ocular()
        ciclo = e % 70  # cada poco se endereza y mira el cielo a simple vista
        cielo = round(float(ss(50, 51.5, ciclo) * (1 - ss(62, 63.5, ciclo))) * 6) / 6
        r = lambda v: round(v * 2) / 2  # noqa: E731
        ax, ay = r((ox - x) * m / k), r((oy - y) / k)
        f = int(t * 0.25 * 6) % 6 / 6
        return self.p.sprites(("mira", ax, ay, cielo, f, b), lambda q: observador(q, ax, ay, f, cielo, b), (-26, -74, 26, 4), x, y,
                              luz, mira=m, bombillas=0.22)


# ─── a mano, desde el menú (Eventos → El campamento) ───
class Rato(cl.Evento):
    """Un rato haciendo eso, a la hora que sea: lo mira la capa (Persona.actualizar, forzada)."""
    que = None
    fps = 8

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.dur = 120.0

    def describir(self):
        return f"en el campamento: {QUE[self.que]}"


def _rato(nombre, que_):
    return type(nombre.capitalize(), (Rato,), dict(nombre=nombre, que=que_))


EVENTOS = {n: _rato(n, q) for n, q in (("guitarra", "toca"), ("cocina", "cocina"), ("lectura", "lee"), ("telescopio", "mira"))}
cl.EVENTOS.update(EVENTOS)


def forzada(vivos_ev):
    """(qué, desde cuándo) del último rato lanzado a mano que siga en marcha."""
    r = [e for e in vivos_ev if isinstance(e, Rato)]
    return (r[-1].que, r[-1].t0) if r else None
