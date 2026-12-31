"""Hierba de Lumbre. Las manchas y la luz rasante se pintan una vez por vista.
Las puntas de las espigas se doblan con la misma racha que las briznas del prado.
"""
import math

import cairo
import numpy as np

import cielo as cl
import prado_anual as anual
from generate import ss


def lienzo(x, y, w, h):
    ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h))
    ctx.translate(-x, -y)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return ctx


def pixeles(ctx):
    """Cairo ya da alfa premultiplicado. Conservar solo los cuatro canales en orden RGBA."""
    sup = ctx.get_target()
    sup.flush()
    a = np.frombuffer(sup.get_data(), np.uint8).reshape(sup.get_height(), -1, 4)
    return np.ascontiguousarray(a[:, :sup.get_width(), [2, 1, 0, 3]])


def hoja(ctx, x, y, dx, h, ancho):
    ctx.move_to(x, y)
    ctx.rel_curve_to(.18 * dx, -.6 * h, .67 * dx, -.83 * h, dx, -h)
    ctx.curve_to(x + .64 * dx + ancho, y - .78 * h, x + .2 * dx + ancho, y - .48 * h, x + ancho, y)
    ctx.fill()


def loma(c, x0, x1, pie, k, semilla):
    """Grupos de hierba fina que siguen la curva del terreno y dejan libre el campamento."""
    y0 = max(0, int(c.cupula[x0:x1].min() - 34 * k))
    if pie <= y0:
        return
    rng = np.random.default_rng(semilla)
    tinta, sol = (lienzo(x0, y0, x1 - x0, pie - y0) for _ in range(2))
    rocas = getattr(c, "rocas", ())
    for _ in range(int(.36 * (x1 - x0) / k)):
        x = rng.uniform(x0, x1)
        if c.fx - 200 * c.k < x < c.fx + 405 * c.k:
            continue
        cresta = float(c.cupula[int(x)])
        if pie - cresta < 4 * k:
            continue
        d = rng.random()
        y = cresta + 4 * k + d * (pie - cresta - 4 * k)
        if any(abs(x - xr) < r + 8 * k and abs(y - yr) < .7 * r + 5 * k for xr, yr, r in rocas):
            continue
        # En primer plano se distinguen los tallos. Más lejos, pequeños trazos juntos.
        aqui = min(1., (y - cresta) / (180 * k))
        alto = (5 + 15 * aqui) * k * rng.uniform(.7, 1.35)
        lado = .26 * math.cos(.011 * x / k) + rng.uniform(-.3, .25)
        luz = rng.uniform(.06, .41) * (.4 + .6 * (1 - d))
        tinta.set_source_rgba(.058, .042, .08, rng.uniform(.36, .86))
        sol.set_source_rgba(1., .62, .31, luz)
        for u, v, b in rng.random((12, 3)):
            h = alto * (.36 + .78 * v)
            px = x + alto * (u - .5) * 2.4
            dx = h * (lado + 1.22 * (b - .5))
            hoja(tinta, px, y, dx, h, (.6 + .88 * aqui) * k)
            if v > .34:
                hoja(sol, px + .53 * dx, y - .68 * h, .47 * dx, .32 * h, .92 * k)
    # El canto superior del poste y el travesaño siguen las coordenadas del dibujo original.
    postes = getattr(c, "valla", ())
    for i, (x, y, tx, ty) in enumerate(postes):
        if not x0 - 80 * k < x < x1 + 80 * k:
            continue
        sol.set_source_rgba(1., .74, .44, .75)
        sol.set_line_width(.9 * c.k)
        sol.move_to(tx - c.k, ty)
        sol.line_to(tx + c.k, ty)
        sol.stroke()
        if i:
            a, b, u, v = postes[i - 1]
            sol.set_source_rgba(.99, .66, .35, rng.uniform(.18, .46))
            sol.move_to(.24 * a + .76 * u, .24 * b + .76 * v - .5 * c.k)
            sol.line_to(.24 * x + .76 * tx, .24 * y + .76 * ty - .5 * c.k)
            sol.stroke()
        # Las matas al pie rompen el ritmo regular de los postes.
        if rng.random() < .32:
            tinta.set_source_rgba(.078, .051, .069, .9)
            for dx, h in rng.uniform((-10, 4), (10, 16), size=(23, 2)):
                hoja(tinta, x + dx * .46 * c.k, y + 3 * c.k, dx * c.k, h * c.k, 1.6 * c.k)
    yield x0, y0, pixeles(tinta), pixeles(sol), 0


def espiga(tinta, sol, x, y, largo, curva, rng):
    """Una espiga arqueada, con dos hileras de granos y sus aristas finas."""
    for ctx, color, ancho in ((tinta, (.067, .042, .068, .95), 1.9), (sol, (.95, .60, .28, .65), .75)):
        ctx.set_source_rgba(*color)
        ctx.set_line_width(ancho)
        ctx.move_to(x, y)
        ctx.rel_curve_to(.08 * curva, -.32 * largo, .42 * curva, -.70 * largo, curva, -largo)
        ctx.stroke()
    for i in range(13):
        t = i / 12
        lado = (-1) ** i
        px, py = x + curva * (1 + t * .46), y - largo - 26 * t
        dx = lado * (3.4 - 1.45 * t) + curva * .1
        h = rng.uniform(5.5, 8)
        tinta.set_source_rgba(.12, .077, .081, .97)
        hoja(tinta, px, py, dx, h, 2.2)
        sol.set_source_rgba(1., .69 + .13 * t, .36, rng.uniform(.61, .94))
        hoja(sol, px + .55, py, dx, h, 1.65)
        sol.set_line_width(.48)
        sol.move_to(px + dx, py - h)
        sol.rel_line_to(dx * .65, -7)
        sol.stroke()


def umbela(tinta, sol, x, largo, curva, rng):
    """Tallos que se abren en abanico con pequeños racimos a distintas alturas."""
    for ctx, color, ancho in ((tinta, (.065, .04, .072, .98), 2.4), (sol, (.86, .49, .27, .38), .85)):
        ctx.set_source_rgba(*color)
        ctx.set_line_width(ancho)
        ctx.move_to(x, 4)
        ctx.curve_to(x + curva * .06, -largo * .68, x + curva, -largo * .63, x + curva, -largo)
        ctx.stroke()
    for i in range(-4, 5):
        u = x + curva + 4.1 * i
        v = -largo - rng.uniform(11, 16) + .43 * i * i
        tinta.set_source_rgba(.11, .069, .084, .94)
        tinta.set_line_width(1.)
        tinta.move_to(x + curva, -largo + 3)
        tinta.line_to(u, v)
        tinta.stroke()
        for du, dv, r in rng.random((6, 3)):
            px, py = u + (du - .5) * 7, v - dv * 4
            tinta.set_source_rgba(.24 + .18 * dv, .13 + .15 * dv, .22 + .13 * dv, .94)
            tinta.arc(px, py, 1 + 1.5 * r, 0, math.tau)
            tinta.fill()
            sol.set_source_rgba(1., .72, .6, .22 + .48 * r)
            sol.arc(px, py - 1, .6 + .65 * r, 0, math.tau)
            sol.fill()


def borde(x, pie, lado, k, alto, semilla, estacion):
    """Algunas espigas a distinta profundidad, entre la loma y la hierba desenfocada."""
    rng = np.random.default_rng(semilla)
    w, h = math.ceil(350 * k), math.ceil(alto * k)
    x0, y0 = (x if lado > 0 else x - w), pie - h
    tinta, sol = (lienzo(x0, y0, w, h) for _ in range(2))
    for ctx in (tinta, sol):
        ctx.translate(x, pie)
        ctx.scale(lado * k, k)
    for origen in (26, 74, 153, 217, 276):
        tam = (alto - 24) * (1 - origen / 384)
        for _ in range(23):
            u = origen + rng.uniform(-14, 14)
            dx = rng.uniform(-.29, .68) * tam
            l = rng.uniform(.18, .8) * tam
            color = ((.073, .116, .042), (.043, .033, .061), (.105, .055, .029), (.074, .063, .056))[estacion]
            tinta.set_source_rgba(*color, rng.uniform(.62, .98))
            hoja(tinta, u, 7, dx, l, rng.uniform(1.7, 4.7))
            sol.set_source_rgba(.94, .55, .28, rng.uniform(.08, .53))
            hoja(sol, u + .49 * dx, 7 - .62 * l, dx * .51, .38 * l, 1.1)
        if estacion == anual.PRIMAVERA and lado < 0 and origen in (74, 217) and tam > 48:
            umbela(tinta, sol, origen, .8*tam, rng.uniform(-.2, .38)*tam, rng)
        elif estacion != anual.VERANO:
            if tam > 49:
                anual.orla(tinta, sol, origen, tam, rng, estacion)
        elif lado > 0 and tam > 48:
            umbela(tinta, sol, origen, rng.uniform(.53, .95) * tam, rng.uniform(-.22, .39) * tam, rng)
        elif tam > 54:
            for _ in range(rng.integers(1, 4)):
                l = rng.uniform(.54, .95) * (tam - 14)
                espiga(tinta, sol, origen + rng.uniform(-21, 21), 6, l, rng.uniform(-.14, .44) * l, rng)
    return x0, y0, pixeles(tinta), pixeles(sol), lado


def rodales(c, a, b, pie, k, semilla, estacion):
    if estacion == anual.VERANO:
        return
    sitios = np.random.default_rng(semilla)
    rng = np.random.default_rng(semilla + estacion)
    for f in (.13, .22, .42, .53, .58, .69, .81, .88):
        x = round(a + (b - a) * (f + sitios.uniform(-.045, .045)))
        alto = pie - c.cupula[x]
        y = round(pie - alto * sitios.uniform(.15, .74))
        if alto < 52*k or c.fx - 420*c.k < x < c.fx + 448*c.k:
            continue
        if any(abs(x-u) < r + 56*k and abs(y-v) < r + 10*k for u, v, r in getattr(c, "rocas", ())):
            continue
        e = k * (.42 + .65 * (1 - (pie-y)/alto))
        x0, y0 = x - math.ceil(88*e), y - math.ceil(41*e)
        ctx = lienzo(x0, y0, math.ceil(176*e), math.ceil(56*e))
        ctx.translate(x, y)
        ctx.scale(e, e)
        anual.rodal(ctx, rng, estacion)
        yield x0, y0, pixeles(ctx)


class Pradera:
    def __init__(self, c):
        self.capas = []
        self.bordes = [[] for _ in range(4)]
        self.rodales = [[] for _ in range(4)]
        for i, (x, y, z, w, h) in enumerate(getattr(c, "rects", None) or [(0, 0, 1., c.W, c.H)]):
            a, b, pie = max(0, round(x)), min(c.W, round(x + w * z)), min(c.H, round(y + h * z))
            k = z * h / 1080
            self.capas.extend(loma(c, a, b, pie, k, 817 + i))
            for est in range(4):
                self.rodales[est].extend(rodales(c, a, b, pie, k, 740 + i, est))
                for lado, extremo in ((1, a), (-1, b)):
                    profundidad = (pie - c.cupula[min(c.W - 1, extremo)]) / k
                    alto = min(184, max(139 if lado < 0 else 108, profundidad * .91))
                    self.bordes[est].append(borde(extremo, pie, lado, k, alto, 918 + 7 * i + lado, est))

    def sprites(self, visible, sol, fuerza, fase, viento, cerca, dia=None):
        alt, _, color, direccion = sol or (-20., 0., (0., 0., 0.), 0.)
        rasante = 1 - ss(3, 21, alt)
        brillo = min(1., max(color) * 1.55) * (.16 + .84 * rasante)
        out = []
        capas = [(capa, visible) for capa in self.capas]
        estaciones = anual.mezcla(dia) if dia is not None else [(anual.VERANO, 1.)]
        for est, peso in estaciones:
            op = visible * peso
            luz = op * (.18 + .54 * ss(-3, 14, alt))
            out.extend(cl.Sprite(x, y, arr, opacidad=luz) for x, y, arr in self.rodales[est])
            if cerca:
                capas.extend((capa, op) for capa in self.bordes[est])
        for (x, y, tinta, filo, lado), op in capas:
            bandas = None
            if lado and fuerza > .01:
                h = tinta.shape[0]
                dx = h * .08 * fuerza * (.55 * math.tanh(viento / 3) + .45 * math.sin(fase + lado + .01 * x))
                cortes = [(y + round(h * u), dx * (1 - u)**2) for u in (0., .25, .5, .75, 1.)]
                bandas = [(a, b, da, db) for (a, da), (b, db) in zip(cortes, cortes[1:])]
            out.append(cl.Sprite(x, y, tinta, opacidad=op * (.88 if lado else .61), bandas=bandas))
            luz = op * brillo * (1 - .63 * max(0., direccion * lado))
            if luz > .005:
                out.append(cl.Sprite(x, y, filo, opacidad=luz, bandas=bandas))
        return out
