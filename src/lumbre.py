"""Lumbre, sobre Sierra viva. Las copas comparten el viento de cada árbol.
El cielo y la luz en el prado se dibujan una vez, solo cambia su intensidad.
"""
import math

import numpy as np

import cielo as cl
import figuras
from generate import F32, TAU, ss


def copa(ctx, semilla, tronco, amarre):
    """Ramas y hojas en planos, en coordenadas del árbol y con el tronco original delante."""
    rng = np.random.default_rng(semilla)
    madera = (.17, .11, .09)
    ax, ay = tronco[-1]
    for j, (a, b) in enumerate(zip(tronco, tronco[1:])):
        figuras.linea(ctx, [a, b], 7.6 - 4.6 * j / len(tronco), madera)
    if amarre:
        u, v = amarre
        x = min(tronco, key=lambda p: abs(p[1] - v))[0]
        figuras.linea(ctx, [(x, v - 1), (u, v)], 1.15, (.47, .34, .18))
        figuras.linea(ctx, [(x - 3, v - 2), (x + 3, v - 1)], 2.4, (.55, .35, .18))
    # El árbol de la izquierda abre su copa hacia la hoguera, el otro hacia el telescopio.
    lado = -1 if semilla == 0 else 1
    grupos = []
    for dx, dy, radio in ((-43, 41, 22), (13, 35, 29), (56, 32, 24), (35, 12, 31),
                          (-21, 17, 26), (0, 3, 25), (72, 54, 18), (-9, 62, 16)):
        x, y = dx * lado, dy + rng.uniform(-13, 13)
        if semilla == 0 and dx > 50:
            x -= 12
            y += 15
        origen = tronco[-1 if dx < 30 else -3]
        codo = (ax + (x - ax) * .1, y + (ay - y) * .44)
        figuras.curva(ctx, (origen, codo, (x, y + 22), (x, y)), rng.uniform(1.7, 3.4), madera)
        for j in range(7):
            a = j * 2.4
            r = radio * math.sqrt(j / 7)
            u, v = x + r * math.cos(a), y + r * .66 * math.sin(a)
            figuras.linea(ctx, [(x, y + 7), (u, v)], .8, madera)
            grupos.append((u, v, rng.uniform(.38, .72) * radio, rng.uniform(.6, 1.15)))
    for x, y, r, tono in grupos:
        # Manchas de sombra con pequeñas ventanas de cielo entre las ramas.
        col = (.14 * tono, .22 * tono, .115 * tono)
        figuras.ovalo(ctx, x, y, .86 * r, .52 * r, rng.uniform(-.45, .45), col)
        for i in range(54):
            a = rng.uniform(0, TAU)
            d = r * rng.uniform(.55, 1.36)
            u, v = x + d * math.cos(a), y + .62 * d * math.sin(a)
            brillo = tono * rng.uniform(.65, 1.42) * (1.22 if v < y else .88)
            figuras.ovalo(ctx, u, v, rng.uniform(1.5, 4), rng.uniform(.8, 2), rng.uniform(-1.3, 1.3),
                          (.18 * brillo, .27 * brillo, .12 * brillo))


def arboles(vivos):
    for i, nombre in enumerate(("t1", "t2", "grande", "joven")):
        if nombre not in vivos.indice:
            continue
        o = vivos.obj[vivos.indice[nombre]]
        alfa = o["capas"]["base"][..., 3]
        ys, xs = np.nonzero(alfa > .55)
        if not len(ys):
            continue
        # Buscar la copa y el punto de bifurcación en el dibujo de cada disposición.
        escala = o["al"] / 190
        alto = o["b"] - o["y0"]
        arriba = ys < ys.min() + 42 * escala
        x = o["x0"] + float(np.median(xs[arriba]))
        y = o["y0"] + float(ys.min())
        tronco = []
        for fila in np.linspace(alto - 2 * escala, alto - .58 * o["al"], 19):
            cerca = np.abs(ys - fila) < 2 * escala
            if cerca.any():
                u = o["x0"] + float(np.median(xs[cerca])) + .5
                tronco.append(((u - x) / escala, (o["y0"] + fila - y) / escala))
        if len(tronco) < 3:
            continue
        amarre = None
        if i < 2 and "hamaca" in vivos.indice:
            ham = vivos.obj[vivos.indice["hamaca"]]
            v, u = np.nonzero(ham["capas"]["base"][..., 3] > .1)
            if len(u):
                extremo = u.min() if i == 0 else u.max()
                amarre = ((ham["x0"] + extremo + .5 - x) / escala,
                          (ham["y0"] + float(v[u == extremo].mean()) + .5 - y) / escala)
        yield nombre, i, x, y, escala, tronco, amarre


def luz_prado(c):
    """Luz rasante del fuego. Se corta con la loma y destaca las puntas de hierba."""
    k = float(c.k)
    x0 = max(0, int(c.fx - 290 * k))
    x1 = min(c.W, int(c.fx + 290 * k))
    y0 = max(c.y0, int(c.fy - 65 * k))
    y1 = min(c.H, int(c.fy + 145 * k))
    y, x = np.mgrid[y0:y1, x0:x1].astype(F32)
    bajo = np.clip((y - c.cupula[x0:x1]) / (5 * k), 0, 1)
    x, y = (x - c.fx) / k, (y - c.fy) / k
    d = (x / 122) ** 2 + ((y - 6) / 47) ** 2
    brillo = .14 * np.exp(-d) + .09 * np.exp(-d * 4)
    if hasattr(c, "espigas"):
        pasto = c.espigas[y0 - c.y0:y1 - c.y0, x0:x1]
        brillo += .34 * (pasto.astype(F32) / 255) * np.exp(-d * .72)
    rgb = (brillo * bajo)[..., None] * np.array((1., .42, .105), F32)
    return cl.Sprite(x0, y0, cl.en_8bits(cl.rgba(rgb, 0.)))


class Campamento:
    def __init__(self, c, vivos):
        self.c, self.vivos = c, vivos
        self.pintor = figuras.Pintor(c)
        self.arboles = list(arboles(vivos))
        self.flores = {}
        self.prado = luz_prado(c)
        self.cielo = None
        y, x = np.mgrid[-5:6, -5:6].astype(F32)
        d = x*x + y*y
        luz = .93 * np.exp(-d / 1.1) + .15 * np.exp(-d / 8.)
        self.chispa = cl.en_8bits(cl.rgba(luz[..., None] * np.array((1., .57, .16), F32), 0.))

    def anil(self, alt, cubierto):
        """Solo en el horizonte, como máximo unos cuatro niveles de azul sobre 255."""
        fuerza = (1 - ss(-14, -4, alt)) * (1 - .75 * cubierto)
        if fuerza < .005:
            return []
        if self.cielo is None:
            c, q = self.c, 4
            vis = cl.visible_media(c, q)
            h, w = vis.shape
            primera = max(0, int((c.perfil.min() - .22 * c.H) / q))
            y = (np.arange(primera, h, dtype=F32)[:, None] + .5) * q
            perfil = c.perfil[np.minimum(np.arange(w) * q + q // 2, c.W - 1)]
            altura = np.maximum(0, (perfil - y) / c.H)
            caida = np.maximum(0, 1 - altura / .22) ** 2
            rgb = (caida * vis[primera:])[..., None] * np.array((.29, .45, .78), F32)
            self.cielo = cl.Sprite(0, primera * q, cl.en_8bits(cl.rgba(rgb, 0.)), escala=q)
        s = self.cielo
        return [cl.Sprite(s.x, s.y, s.arr, escala=s.escala, opacidad=.02 * fuerza)]

    def sprites(self, luz, alt, clima, t, quieto):
        out = []
        c, k = self.c, float(self.c.k)
        for nombre, i, x, y, escala, tronco, amarre in self.arboles:
            def pintar(ctx, sem=i, ramas=tronco, cuerda=amarre):
                copa(ctx, sem, ramas, cuerda)
            partes = self.pintor.sprites(nombre, pintar, (-124, -46, 124, tronco[0][1] + 6),
                                         x, y, luz, e=escala / k, ganancia=1.6, ascuas=.36,
                                         silueta=(.017, .019, .032))
            if i < 2 and nombre not in self.flores:
                # La decoración de primavera sigue la copa real de esta disposición.
                base = partes[0]
                v, u = np.nonzero(self.pintor.alfa[:int(122 * escala)] > .85)
                seleccion = np.random.default_rng(433 + i).choice(len(u), min(len(u), 95), replace=False)
                self.flores[nombre] = list(zip(base.x + u[seleccion], base.y + v[seleccion]))
            for s in partes:
                s.bandas = self.vivos.bandas(nombre, s.y, s.y + s.arr.shape[0])
            out.extend(partes)
        tenue = 1 - ss(-3, 11, alt)
        fuego = min(1., luz.fuego * (.11 + .89 * tenue))
        if fuego > .005:
            out.append(cl.Sprite(self.prado.x, self.prado.y, self.prado.arr, opacidad=fuego))
        if quieto or fuego < .08:
            return out
        # Cada pavesa nace dentro de la llama, se enfría y deriva con el humo.
        viento = min(6., max(-6., clima.get("viento", 0.)))
        for i in range(11):
            u = (t / (2.7 + .25 * (i % 5)) + .618 * i) % 1
            peso = fuego * ss(0, .18, u) * (1 - ss(.37, .98, u)) * (1 - clima.get("lluvia", 0.))
            if peso < .02:
                continue
            x = 7 * math.sin(9 * u + i * 2) + (i - 5) * 3 * u + 13 * viento * u * u
            y = 25 + (90 + (i * 43) % 82) * u * (1.6 - .6 * u)
            out.append(cl.Sprite(c.fx + (x - 5.5) * k, c.fy - (y + 5.5) * k, self.chispa, k, peso))
        return out
