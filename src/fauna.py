"""
(L4) Animales que pasan de vez en cuando por el campamento y la loma, cada uno a su hora y en su época:

- zorro: de noche, todo el año. Se acerca al fuego, se sienta a mirarlo y se va por donde vino.
- conejos: al amanecer y al atardecer, a este lado de la valla. Comen, se ponen de pie a escuchar y se van a saltos.
- erizo: noches de primavera a otoño (en invierno hiberna). Cruza despacio por delante del fuego, olisqueando.
- ciervos: al amanecer y al atardecer, en la loma de la derecha (el monitor grande). El macho vigila y la hembra pace; en
  invierno, tras el desmogue (de marzo a julio crecen las cuernas), él las lleva más cortas.

Salen solos con cielo.Planificador (generate.EVENTOS: cada cuánto; cielo.con_este_tiempo y su_hora: cuándo pegan) y a mano desde
el menú. Son eventos, pero van delante del paisaje: la capa pinta su sprites_delante. Interruptor: [mundo] fauna.
"""
import math

import numpy as np

import cielo as cl
from figuras import Pintor, afilado, curva, entre, forma, linea, ovalo, sombra
from generate import F32, TAU, ss

NEGRO = (0.07, 0.05, 0.04)


def pata(c, x, y, fase, paso, alza, ancho, col, atras=False, largo=1.0):
    """Una pata: cadera en (x, y), el pie en el suelo que va y viene. fase 0…1 (None: quieta)."""
    if fase is None:
        px, py = x + (-0.6 if atras else 0.4), 0.0
    else:
        a = TAU * fase
        px, py = x + paso * math.cos(a), -alza * max(0.0, math.sin(a))
    cod = (entre(x, px, 0.45) + (-2.2 if atras else 1.0) * largo, entre(y, py, 0.52) - 0.4 * abs(py))
    linea(c, [(x, y), cod, (px, py - ancho * 0.45)], ancho, col)


# ─── zorro ───
ZR, ZB, ZN, ZO = (0.74, 0.35, 0.13), (0.93, 0.87, 0.79), (0.16, 0.10, 0.08), (0.50, 0.23, 0.10)


def _cabeza_zorro(c, x, y, giro):
    c.save()
    c.translate(x, y)
    c.rotate(giro)
    for ox in (-2.6, 1.4):
        c.set_source_rgb(*ZN)
        c.move_to(ox - 1.9, -3.4)
        c.line_to(ox - 0.2, -10)
        c.line_to(ox + 2.4, -3.2)
        c.fill()
    forma(c, [(-5.5, -1), (-3.5, -4.6), (1, -5), (4.6, -2.4), (11, 0.4), (10.6, 1.6), (4, 3.4), (-2, 3.8)], ZR)
    forma(c, [(-3, 2.2), (2, 1), (6, 0.8), (10.6, 1.1), (5, 3.3), (-1, 4.2)], ZB)
    ovalo(c, 11, 0.7, 0.95, 0.85, 0, ZN)
    ovalo(c, 3.2, -1.3, 0.75, 0.75, 0, ZN)
    c.restore()


def zorro_anda(c, f):
    sombra(c, 0, 19)
    b = 0.5 * math.sin(2 * TAU * f)
    co = 1.8 * math.sin(TAU * f)
    forma(c, [(-12, -14.5 + b), (-20, -12.5), (-30, -8 + co), (-37, -7.6 + co), (-31, -12.4 + co), (-20, -16.6)], ZR)
    ovalo(c, -35.4, -8.3 + co, 3.4, 1.9, 0.1, ZB)
    pata(c, 9.5, -11, f + 0.5, 4.2, 2.6, 2.0, ZO)
    pata(c, -8.5, -11, f, 4.2, 2.6, 2.1, ZO, True)
    forma(c, [(-14, -13.6 + b), (-11, -18.2 + b), (0, -17 + b), (10, -18.6 + b), (15, -15 + b), (12, -9.8 + b), (0, -9.6 + b), (-10, -9 + b)], ZR)
    pata(c, 11, -11, f, 4.2, 2.6, 2.1, ZN)
    pata(c, -10, -11, f + 0.5, 4.2, 2.6, 2.3, ZN, True)
    forma(c, [(8, -16 + b), (13, -21 + b), (18, -20 + b), (17, -14 + b), (11, -11 + b)], ZR)
    _cabeza_zorro(c, 18.5, -20.5 + b, 0.10)


def zorro_sentado(c, giro, cola, oreja):
    """Sentado, mirando el fuego. giro: la cabeza; cola: la punta, que se mueve; oreja: una que gira."""
    sombra(c, -1, 14)
    forma(c, [(-8, -3), (-15, -5.5), (-23, -3.4), (-27 - cola, -4.4 - cola), (-24, 0), (-12, 0.4)], ZR)
    ovalo(c, -25 - cola * 0.7, -2.8 - cola * 0.6, 3.0, 2.0, 0.2, ZB)
    forma(c, [(-10, 0), (-11, -7), (-6, -14), (1, -21), (7, -23), (8.5, -16), (6, -8), (7, 0)], ZR)
    linea(c, [(5, -13), (6, -5), (6.6, -0.8)], 2.3, ZN)
    linea(c, [(2.6, -12), (3.2, -5), (3.4, -0.8)], 2.2, ZN)
    ovalo(c, -4.6, -4.4, 5.6, 4.6, 0.1, ZR)
    linea(c, [(-5, -0.9), (0.6, -0.9)], 1.9, ZN)
    forma(c, [(5.4, -21), (8.6, -18), (7.6, -11), (5.6, -12), (4.6, -16)], ZB)
    _cabeza_zorro(c, 7.4, -26.5, giro + 0.02 * oreja)


# ─── conejo ───
CG, CB, CO = (0.66, 0.53, 0.40), (1.0, 0.97, 0.92), (0.52, 0.41, 0.31)


def _cabeza_conejo(c, x, y, orejas):
    for i, g_ in enumerate((-0.62, -0.28)):
        ovalo(c, x - 1.2 + 5.2 * math.sin(g_ - orejas), y - 5.6 * math.cos(orejas * 0.8), 1.15, 4.4, g_ - orejas, CO if i == 0 else CG)
    ovalo(c, x, y, 3.6, 2.9, 0.25, CG)
    ovalo(c, x + 2.6, y + 1.1, 1.3, 1.0, 0.2, CB)
    ovalo(c, x + 1.1, y - 0.8, 0.65, 0.65, 0, NEGRO)


def conejo_come(c, masca):
    sombra(c, 0, 10, 1.3)
    ovalo(c, -8, -4.4, 2.2, 2.0, 0, CB)
    forma(c, [(-8, 0), (-8.4, -5), (-4, -9.6), (2, -8.6), (6.5, -5), (6.5, 0)], CG)
    ovalo(c, -3.4, -4, 4.4, 3.8, 0.1, CG)
    linea(c, [(-5, -0.9), (1, -0.9)], 1.8, CO)
    linea(c, [(5, -3), (6, -0.8)], 1.6, CO)
    _cabeza_conejo(c, 8, -4.2 + masca, 0.35)


def conejo_alerta(c, orejas):
    sombra(c, -1, 8, 1.3)
    ovalo(c, -6.6, -3, 2.1, 1.9, 0, CB)
    forma(c, [(-6.4, 0), (-7.4, -5), (-3.4, -12), (1, -15.6), (4.6, -11), (4.2, -4), (4.4, 0)], CG)
    forma(c, [(2.4, -13), (4.8, -10), (4.2, -4), (2.2, -5)], CB)
    linea(c, [(-4, -0.9), (3.6, -0.9)], 1.8, CO)
    linea(c, [(2.4, -10), (5, -7.4)], 1.5, CO)
    _cabeza_conejo(c, 2.4, -17, orejas)


def conejo_salta(c, f):
    """Un salto entero (0…1): se estira en el aire y se recoge al caer. La altura la pone quien lo coloca."""
    s = math.sin(math.pi * f)
    lar = 1 + 0.30 * s
    ovalo(c, -8.6 * lar, -5.4, 2.1, 1.9, 0, CB)
    linea(c, [(-5 * lar, -3.6), (-9 * lar, -1.0 + 0.8 * s)], 2.0, CO)
    forma(c, [(-8 * lar, -2), (-8 * lar, -6.4), (-3 * lar, -9.6 + 1.2 * s), (4 * lar, -9), (7 * lar, -6), (5 * lar, -2.4), (-2, -1.4)], CG)
    linea(c, [(5 * lar, -4), (8.6 * lar, -0.8 - 1.4 * s)], 1.6, CO)
    _cabeza_conejo(c, 8.6 * lar, -8.6, 0.55 + 0.35 * s)


# ─── erizo ───
EP, EL = (0.34, 0.27, 0.21), (0.70, 0.57, 0.42)


def erizo(c, f, hocico):
    sombra(c, 0, 10, 1.3)
    for p, d in ((-3.6, 0.0), (3.8, 0.5)):
        for dd, col in ((0.5, tuple(v * 0.7 for v in EL)), (0.0, EL)):
            a = TAU * (f + d + dd)
            linea(c, [(p, -1.6), (p + 1.3 * math.cos(a), -0.3 - 0.7 * max(0.0, math.sin(a)))], 1.3, col)
    rng = np.random.default_rng(5)
    for i in range(64):  # las púas, por capas
        a = math.pi * (1.02 + 0.93 * rng.random())
        r = 0.55 + 0.45 * math.sqrt(rng.random())
        x, y = 6.2 * r * math.cos(a) - 0.4, -1.4 + 5.7 * r * math.sin(a)
        linea(c, [(x, y), (x - 1.9 + 0.5 * math.cos(a), y - 1.3 + 0.8 * math.sin(a))], 0.6, EL if i % 3 == 0 else EP)
    c.new_path()
    forma(c, [(-6.6, -0.9), (-6, -4.4), (-1, -6.4), (4.2, -4.8), (5.8, -0.9)], EP)
    for i in range(26):
        a = math.pi * (1.05 + 0.85 * rng.random())
        r = 0.35 + 0.6 * rng.random()
        x, y = 5.6 * r * math.cos(a), -1.6 + 4.6 * r * math.sin(a)
        linea(c, [(x, y), (x - 1.6, y - 0.8)], 0.5, EL if i % 2 else (0.22, 0.17, 0.13))
    forma(c, [(4.0, -4.4), (7.4, -3.5 + 0.4 * hocico), (11.4, -1.7 + hocico), (8, -0.5), (4.0, -0.6)], EL)
    ovalo(c, 11.4, -1.9 + hocico, 0.85, 0.8, 0, NEGRO)
    ovalo(c, 7.6, -2.9 + 0.4 * hocico, 0.55, 0.55, 0, NEGRO)
    ovalo(c, 5.0, -4.2, 1.1, 1.0, 0, tuple(v * 0.8 for v in EL))


# ─── ciervo ───
DM, DO, DB, DH = (0.50, 0.32, 0.19), (0.34, 0.21, 0.13), (0.92, 0.86, 0.76), (0.76, 0.66, 0.50)


def ciervo(c, f, cuello, cuernas=0.0, oreja=0.0):
    """f: el paso (None: quieto); cuello: 0 pace … 1 levantado, vigilando; cuernas: 0 (hembra) … 1 (enteras)."""
    sombra(c, 0, 27, 2.2)
    b = 0.0 if f is None else 0.5 * math.sin(2 * TAU * f)
    for x, d, atras, ancho in ((-14.5, 0.25, True, 2.7), (14.5, 0.75, False, 2.5)):
        pata(c, x, -31, None if f is None else f + d, 6.0, 3.2, ancho, DO, atras, 1.5)
    forma(c, [(-23, -38 + b), (-21, -45 + b), (-13, -47.5 + b), (-2, -45 + b), (9, -46.5 + b), (18, -46 + b), (22.5, -40 + b), (20, -32.5 + b), (10, -29 + b),
              (-3, -31 + b), (-13, -30 + b), (-21, -31.5 + b)], DM)
    ovalo(c, -20.6, -38.5 + b, 2.4, 4.6, 0.25, DB)  # la grupa
    ovalo(c, -22.4, -40.5 + b, 1.1, 2.8, 0.35, DO)
    for x, d, atras, ancho in ((-18, 0.75, True, 3.0), (17.5, 0.25, False, 2.8)):
        if atras:
            forma(c, [(x - 4.4, -40 + b), (x + 4.6, -41 + b), (x + 4.2, -31 + b), (x + 0.2, -23), (x - 2.6, -30 + b)], DM)
        pata(c, x, -31, None if f is None else f + d, 6.0, 3.2, ancho, DM, atras, 1.5)
    # el cuello, de pacer (abajo) a vigilar (arriba)
    n = float(ss(0, 1, cuello))
    cab = (entre(37, 31.5, n), entre(-6, -64.5, n) + b)
    if 0.05 < n < 0.95:
        cab = (cab[0] + 9 * math.sin(math.pi * n), cab[1])
    med = (entre(33, 25, n) + 3 * math.sin(math.pi * n), entre(-36, -48, n) + b)
    afilado(c, (15.5, -39.5 + b), med, (cab[0] - entre(1.5, 1.0, n), cab[1] - entre(2.0, -0.5, n)), 7.0, 3.1, DM)
    c.save()
    c.translate(*cab)
    c.rotate(entre(1.15, 0.16, n))
    if cuernas > 0.05:
        L = 0.45 + 0.55 * cuernas
        for dx, col in ((-2.2, tuple(v * 0.75 for v in DH)), (0.6, DH)):
            curva(c, [(-1.6 + dx, -3), (-10 * L + dx, -9 * L), (-12 * L + dx, -20 * L), (-3 * L + dx, -30 * L)], 1.6, col)
            for (ax, ay), (bx, by) in (((-4.4, -7), (4.5, -11)), ((-8.2, -13), (1.5, -17.5)), ((-9.2, -20), (-1.5, -23.5)), ((-7.6, -24.5), (-10.5, -31))):
                linea(c, [(ax * L + dx, ay * L), (bx * L + dx, by * L)], 1.2, col)
    forma(c, [(-4.6, -2.6), (-0.5, -3.7), (4, -2.2), (9.4, 0.3), (9.6, 2.4), (4, 3.2), (-2, 3.6), (-5, 2)], DM)
    forma(c, [(5.6, 0.9), (9.4, 0.9), (9.5, 2.5), (5, 3.0)], DB)
    ovalo(c, 9.6, 0.9, 1.1, 1.0, 0, NEGRO)
    ovalo(c, 1.6, -1.2, 0.8, 0.8, 0, NEGRO)
    ovalo(c, -6.0, -4.2 + oreja, 4.2, 1.7, 0.45 - 0.5 * oreja, DO)
    ovalo(c, -5.6, -4.0 + oreja, 2.8, 0.9, 0.45 - 0.5 * oreja, DB)
    c.restore()


# ─── cuándo ───
def su_hora(nombre, sol_alt, mes):
    """¿Es su hora y su época? sol_alt: la altura del Sol que se ve (°); mes 1…12."""
    if nombre in ("conejos", "ciervos"):
        return -7 < sol_alt < 9
    if nombre == "zorro":
        return sol_alt < -8
    if nombre == "erizo":
        return sol_alt < -8 and 4 <= mes <= 10
    return True


def mes_de(t):
    """El mes del calendario que se ve (con la fecha de prueba o la manual, si la hay)."""
    return int(cl.hoy(t)[:2])


# ─── los eventos ───
def _borde_derecho(c):
    """El borde derecho de lo que ve el monitor de la izquierda (o el único)."""
    r = sorted((float(q[0]), float(q[0] + q[2] * q[3])) for q in getattr(c, "rects", None) or ())
    return r[0][1] if len(r) > 1 else float(c.W)


class Animal(cl.Evento):
    """Va delante del paisaje: sprites_delante, no sprites (que la capa pinta detrás de las nubes y los árboles)."""
    fps = 12
    ganancia = 3.4  # está sobre el suelo: recibe la luz del día casi como él

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.p = Pintor(c, guarda=64)

    def suelo(self, x):
        p = self.c.cupula  # (el suelo de cerca: en un solo monitor, a la derecha la línea que se ve es la otra orilla)
        return float(p[int(min(max(0, x), len(p) - 1))])

    def poner(self, clave, dibujar, caja, x, y, luz, **mas):
        mas.setdefault("ganancia", self.ganancia)
        mas.setdefault("ascuas", 2.2)  # (de noche, lo único que se ve de ellos)
        return self.p.sprites(clave, dibujar, caja, x, y, luz, **mas)

    def sprites_delante(self, t, luz):
        return []


class Zorro(Animal):
    nombre = "zorro"

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = float(c.k)
        self.vel = 46 * k
        self.x1 = float(c.fx) - 76 * k  # donde se sienta, a la izquierda del fuego y por delante de los troncos
        self.x0 = -45 * k
        self.va = (self.x1 - self.x0) / self.vel
        self.mira = float(rng.uniform(16, 28))
        self.fases = rng.uniform(0, 10, 3)
        self.dur = 2 * self.va + self.mira

    def describir(self):
        return "un zorro se acerca al fuego"

    def y(self, x):
        k = float(self.c.k)
        return entre(self.suelo(x) + 52 * k, float(self.c.fy) + 66 * k, float(ss(self.x1 - 260 * k, self.x1, x)))

    def sprites_delante(self, t, luz):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        if e < self.va or e > self.va + self.mira:
            s = min(e, self.dur - e)
            # (se para un momento a media distancia, a mirar si hay alguien)
            x = self.x0 + self.vel * s
            f = int(s * self.vel / float(self.c.k) / 17 * 8) % 8 / 8
            m = 1 if e < self.va else -1
            return self.poner(("anda", f), lambda q: zorro_anda(q, f), (-42, -34, 34, 4), x, self.y(x), luz, e=1.05, mira=m)
        u = e - self.va
        ladea = round(float(ss(5, 5.6, u) * (1 - ss(8, 8.6, u))) * 3) / 3 * -0.38 + round(float(ss(self.mira - 4, self.mira - 3.4, u)) * 2) / 2 * 0.22
        cola = round((0.5 + 0.5 * math.sin(TAU * 0.28 * u + self.fases[0])) * 5) / 5 * 3.0
        oreja = 1.0 if (u + self.fases[1]) % 5.3 < 0.25 else 0.0
        return self.poner(("sienta", ladea, cola, oreja), lambda q: zorro_sentado(q, ladea, cola, oreja), (-34, -42, 24, 4), self.x1, self.y(self.x1), luz, e=1.05)


class Conejos(Animal):
    nombre = "conejos"
    fps = 15

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = float(c.k)
        borde = _borde_derecho(c)
        self.lista = []
        dentro = 75 if len(getattr(c, "rects", None) or ()) > 1 else 330  # (en un solo monitor, a la izquierda de las hierbas de la esquina)
        n = int(rng.integers(3, 5))
        for i in range(n):
            x = borde - (dentro + 78 * i + float(rng.uniform(-20, 20))) * k
            self.lista.append(dict(x=x, prof=float(rng.uniform(13, 52)) * k, sale=float(rng.uniform(0, 5)) + 1.2 * i, e=float(rng.uniform(0.85, 1.12)),
                                   mira=int(rng.choice([-1, 1])), alerta=float(rng.uniform(8, 13)), fase=float(rng.uniform(0, 9))))
        self.come = float(rng.uniform(32, 48))
        self.borde = borde + 16 * k
        self.salto, self.t_salto = 27 * k, 0.42
        self.lista.sort(key=lambda b: b["prof"])
        self.dur = self.come + max(b["sale"] + 2.0 * (self.borde - b["x"]) / self.salto * (self.t_salto + 0.10) for b in self.lista) + 3

    def describir(self):
        return f"{len(self.lista)} conejos junto a la valla"

    def sprites_delante(self, t, luz):
        e, k = t - self.t0, float(self.c.k)
        out = []
        if not 0 <= e <= self.dur:
            return out
        susto = self.come + 5  # todos se van a la vez: uno da la alarma
        for i, b in enumerate(self.lista):
            n = max(1, math.ceil((self.borde - b["x"]) / self.salto))
            paso = self.t_salto + 0.10
            va = b["sale"] + n * paso
            if e < b["sale"]:
                continue
            huye = susto + 0.25 * i
            if e < va or e > huye:
                u = (e - b["sale"]) / paso if e < va else n - (e - huye) / (paso * 0.85)
                if u < 0:
                    continue
                j, f = int(u), min(1.0, (u - int(u)) * paso / self.t_salto)
                j, f = (j, f) if e < va else (j, 1 - min(1.0, (1 - (u - int(u))) * paso / self.t_salto))
                x = self.borde + (b["x"] - self.borde) * min(1.0, (j + f) / n)
                fd = round((f if e < va else 1 - f) * 6) / 6
                y = self.suelo(x) + b["prof"] - 7.5 * k * math.sin(math.pi * f)
                out += self.poner(("salta", fd), lambda q, fd=fd: conejo_salta(q, fd), (-14, -20, 18, 3), x, y, luz, e=b["e"] * 1.1, mira=-1 if e < va else 1)
                continue
            y = self.suelo(b["x"]) + b["prof"]
            w = (e - va + b["fase"]) % (b["alerta"] + 6)
            if w > b["alerta"] or e > susto - 2.5:
                o = 0.22 if (e * 1.3 + i) % 3 < 0.4 else 0.0
                out += self.poner(("alerta", o), lambda q, o=o: conejo_alerta(q, o), (-11, -30, 11, 3), b["x"], y, luz, e=b["e"] * 1.1, mira=b["mira"])
            else:
                m = 0.5 if int(e * 5 + i) % 2 and (e + b["fase"]) % 4 < 2.8 else 0.0
                out += self.poner(("come", m), lambda q, m=m: conejo_come(q, m), (-12, -18, 14, 3), b["x"], y, luz, e=b["e"] * 1.1, mira=b["mira"])
        return out


class Erizo(Animal):
    nombre = "erizo"

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = float(c.k)
        self.sgn = -1 if rng.random() < 0.5 else 1
        self.x0 = float(c.fx) - self.sgn * 235 * k
        self.vel = 11.5 * k
        self.y0 = float(c.fy) + float(rng.uniform(50, 60)) * k
        n = 470 * k / self.vel
        self.paradas = sorted((float(v), float(rng.uniform(2.5, 5))) for v in rng.uniform(0.12, 0.88, 3) * n)  # (tras andar esos s, cuánto se para)
        self.anda = n
        self.dur = n + sum(p for _, p in self.paradas)

    def describir(self):
        return "un erizo olisquea junto al fuego"

    def sprites_delante(self, t, luz):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        quieto, s = False, e
        for cu, p in self.paradas:
            if s > cu:
                quieto = s < cu + p
                s = max(cu, s - p)
        x = self.x0 + self.sgn * self.vel * s
        f = 0.0 if quieto else int(s * 1.9 * 6) % 6 / 6
        h = round(math.sin(TAU * 1.6 * e)) * 0.7 if quieto else round(math.sin(TAU * 0.5 * e)) * 0.35
        op = min(1.0, e / 5, (self.dur - e) / 5)  # sale de lo oscuro y vuelve a ello
        y = self.y0 + 5 * float(self.c.k) * math.sin(x / (90 * float(self.c.k)))
        return self.poner((f, h), lambda q: erizo(q, f, h), (-12, -11, 15, 3), x, y, luz, e=1.2, mira=self.sgn, opacidad=op, ganancia=3.0)


class Ciervos(Animal):
    nombre = "ciervos"
    ganancia = 1.7  # a contraluz, en lo alto de la loma

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        k = float(c.k)
        r = sorted((float(q[0]), float(q[0] + q[2] * q[3]), float(q[2])) for q in getattr(c, "rects", None) or ())
        if len(r) > 1:  # la panorámica: en el monitor de la derecha; salen del hueco entre los dos
            self.entra, self.z = r[1][0] - 52 * r[1][2] * k * 0.8, r[1][2] * 0.80
            sitios, self.sgn = (r[1][0] + 560 * k, r[1][0] + 760 * k), 1
        else:
            self.entra, self.z = float(c.W) + 45 * k, 0.72
            sitios, self.sgn = (float(c.W) - 250 * k, float(c.W) - 380 * k), -1
        mes = mes_de(t0)
        cuernas = 0.0 if mes in (3, 4) else {5: 0.25, 6: 0.5, 7: 0.75}.get(mes, 1.0)  # el desmogue, en marzo; vuelven a crecer hasta agosto
        self.vel = 27 * k * self.z
        self.lista = [dict(x=sitios[1], cuernas=max(cuernas, 0.06), sale=0.0, prof=5 * k, e=1.0, fase=float(rng.uniform(0, 9)), macho=True),
                      dict(x=sitios[0], cuernas=0.0, sale=4.5, prof=13 * k, e=0.88, fase=float(rng.uniform(0, 9)), macho=False)]
        if mes in (6, 7, 8, 9, 10) and rng.random() < 0.6:  # con la cría del año
            self.lista.append(dict(x=sitios[0] - self.sgn * 92 * k, cuernas=0.0, sale=7.0, prof=20 * k, e=0.55, fase=float(rng.uniform(0, 9)), macho=False))
        self.queda = float(rng.uniform(40, 60))
        self.va = max(b["sale"] + abs(b["x"] - self.entra) / self.vel for b in self.lista)
        self.dur = 2 * self.va + self.queda

    def describir(self):
        return f"{len(self.lista)} ciervos en la loma"

    def sprites_delante(self, t, luz):
        e = t - self.t0
        out = []
        if not 0 <= e <= self.dur:
            return out
        for b in self.lista:
            va = abs(b["x"] - self.entra) / self.vel
            vuelve = self.dur - va - b["sale"]
            z = self.z * b["e"]
            if e < b["sale"] or e > vuelve + va:
                continue
            if e < b["sale"] + va or e > vuelve:
                s = (e - b["sale"]) * self.vel if e < b["sale"] + va else abs(b["x"] - self.entra) - (e - vuelve) * self.vel
                x = self.entra + self.sgn * s
                f = int(s / (float(self.c.k) * z) / 26 * 10) % 10 / 10
                m = self.sgn if e < b["sale"] + va else -self.sgn
                pose, cu, o = f, 0.85, 0.0
            else:
                x, m, pose = b["x"], self.sgn, None
                u = (e + b["fase"]) % 21
                arriba = float(ss(0, 1.6, u) * (1 - ss(6 if not b["macho"] else 16, 7.8 if not b["macho"] else 17.8, u)))
                if e < b["sale"] + va + 1.5:
                    arriba = max(arriba, 1 - float(ss(0, 1.5, e - b["sale"] - va)))
                elif e > vuelve - 1.5:
                    arriba = max(arriba, float(ss(-1.5, 0, e - vuelve)))
                cu = round((0.0 if not b["macho"] else 0.12) * 10 + arriba * 10) / 10
                cu = min(1.0, cu)
                o = 0.6 if (e + b["fase"]) % 6.1 < 0.3 else 0.0
            cn = b["cuernas"]
            out += self.poner((pose, cu, cn, o), lambda q, pose=pose, cu=cu, cn=cn, o=o: ciervo(q, pose, cu, cn, o), (-30, -104, 52, 5), x,
                              self.suelo(x) + b["prof"], luz, e=z, mira=m)
        return out


EVENTOS = {"zorro": Zorro, "conejos": Conejos, "erizo": Erizo, "ciervos": Ciervos}
cl.EVENTOS.update(EVENTOS)


def sprites(vivos_ev, t, luz):
    """Los de ahora, para poner delante del paisaje."""
    return [s for e in vivos_ev if isinstance(e, Animal) for s in e.sprites_delante(t, luz)]


del F32
