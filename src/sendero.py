"""Lumbre. Una senda de tierra que sube desde el prado hasta la portilla."""
import math

import numpy as np

import cielo as cl
import figuras
import silvestre
from generate import F32, Ruido, smoothstep, ss


def tramo(c):
    """El vano entre los dos árboles aislados. Usar los postes reales, también en una sola pantalla."""
    postes = getattr(c, "valla", ())
    if len(postes) < 2:
        return None
    meta = c.W * .524
    arboles = getattr(c, "vivos_meta", ())
    if len(arboles) >= 4:
        meta = .5 * (float(arboles[2][2]) + float(arboles[3][2]))
    a, b = min(zip(postes, postes[1:]), key=lambda par: abs(.5 * (par[0][0] + par[1][0]) - meta))
    x, y = (float(u + v) / 2 for u, v in zip(a[:2], b[:2]))
    ancho = abs(float(b[0] - a[0]))
    if ancho < 1 or not 0 <= y <= c.H - max(8, 40 * c.k) or not 0 <= x < c.W:
        return None
    return x, y, ancho


def portilla(ctx):
    """Las bisagras y los dos travesaños en cruz, con el origen en el umbral."""
    madera, canto = (.27, .16, .095), (.78, .50, .26)
    figuras.sombra(ctx, 0, 40, 4)
    for x in (-28, 28):
        figuras.linea(ctx, [(x, 1), (x, -31)], 5, madera)
        figuras.linea(ctx, [(x+2, -3), (x+2, -31)], 1, canto)
    for a, b in ((-24, -4), (-4, -24), (-25, -25), (-4, -4)):
        figuras.linea(ctx, [(-26, a), (26, b)], 3.6, madera)
        figuras.linea(ctx, [(-26, a-1), (26, b-1)], .8, canto)
    for y in (-24, -5):
        figuras.linea(ctx, [(-28, y), (-20, y)], 2, (.10, .09, .09))


def poste(ctx):
    """Madera sin texto, con dos flechas talladas y un farol de hierro."""
    sombra, canto = (.20, .115, .062), (.85, .56, .28)
    figuras.sombra(ctx, 0, 33, 5, .82)
    figuras.linea(ctx, [(0, 0), (-1, -115)], 8, sombra)
    figuras.linea(ctx, [(3, -2), (2, -116)], 1.5, canto)
    for sentido, y, largo in ((-1, -97, 40), (1, -77, 36)):
        ctx.save()
        ctx.translate(0, y)
        ctx.scale(sentido, 1)
        ctx.rotate(.035 * sentido)
        contorno = [(-6, -7), (largo-6, -7), (largo, 0), (largo-6, 7), (-6, 6)]
        ctx.move_to(*contorno[0])
        for p in contorno[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source_rgb(.50, .285, .14)
        ctx.fill_preserve()
        ctx.set_source_rgb(*sombra)
        ctx.set_line_width(1.7)
        ctx.stroke()
        figuras.linea(ctx, contorno[:2], 1, canto)
        figuras.linea(ctx, [(-4, -4), (13, -3), (22, -4)], .75, (.66, .39, .18))
        figuras.linea(ctx, [(8, 2), (largo-7, 3)], .8, (.34, .17, .08))
        figuras.ovalo(ctx, 0, -1, 1.35, 1.35, 0, sombra)
        ctx.restore()
    figuras.curva(ctx, [(1, -105), (10, -118), (23, -115), (21, -103)], 1.5, sombra)
    figuras.linea(ctx, [(21, -104), (21, -99)], 1, sombra)
    figuras.linea(ctx, [(21, -97), (21, -90)], 7, sombra)
    figuras.linea(ctx, [(17, -98), (25, -98)], 2, sombra)
    for x, y, w, h in ((-12, -3, 10, 5), (7, -3, 14, 8), (18, 0, 9, 4)):
        figuras.ovalo(ctx, x, y, w, h, .16, (.31, .245, .20))
        figuras.ovalo(ctx, x+2, y-h*.49, w*.72, h*.35, .16, (.51, .38, .26))


def farol():
    y, x = np.mgrid[-32:33, -32:33].astype(F32)
    halo = .42 * np.exp(-(x*x + y*y) / 140)
    cristal = smoothstep(3, 1.8, abs(x)) * smoothstep(4.5, 3.6, abs(y))
    rgb = halo[..., None] * np.array((1., .42, .08), F32) + cristal[..., None] * np.array((1., .78, .4), F32)
    return cl.en_8bits(cl.rgba(rgb, np.zeros_like(halo)))


class Sendero:
    def __init__(self, c, vano):
        self.x, self.y, self.ancho = vano
        self.k = float(c.k)
        self.y0 = round(self.y)
        h = c.H - self.y0
        # La profundidad visible depende de la disposición de monitores.
        self.e = min(1.5 * self.k, h / 260)
        self.px = max(0, min(c.W - 1, self.x - 138 * self.e))
        self.py = float(c.cupula[round(self.px)]) + 15 * self.e
        self.luz = farol()
        self.cache = None
        rng = np.random.default_rng(755)
        t = np.linspace(0, 1, h, dtype=F32)
        # Curva en S. Al llegar a la valla se estrecha al ancho de la entrada.
        u = t / .21
        centro = self.x + self.e * (48 * u * np.exp(.5 * (1 - u*u)) - 145 * smoothstep(.24, 1.14, t))
        radio = .32 * self.ancho + self.e * (12*t + 24*t*t)
        # Abrir el camino tras la primera curva sin ensanchar el umbral.
        radio *= 1 + 1.10 * smoothstep(0, .38, t)
        self.x0 = math.floor((centro - radio).min() - 70 * self.e)
        w = math.ceil((centro + radio).max() + 70 * self.e) - self.x0
        xx = (np.arange(w, dtype=F32) + self.x0 - centro[:, None]) / self.e
        yy = np.arange(h, dtype=F32)[:, None] / self.e
        tierra = Ruido(726).fbm(xx / 25, yy / 10, 5)
        grano = rng.normal(0, .065, xx.shape).astype(F32)
        d = np.abs(xx) * self.e / radio[:, None]
        borde = d + .48 * tierra + grano
        alfa = smoothstep(1.32, .62, borde) * smoothstep(0, .04, t[:, None])
        valor = (.90 + .42*tierra + grano - .25*d) * (1 - .34*t[:, None])
        self.base = cl.en_8bits(cl.rgba(np.maximum(valor, 0)[..., None] * alfa[..., None] *
                                        np.array((.56, .39, .275), F32), alfa))
        # Cantos incrustados, espigas y flores que invaden a trechos los dos márgenes.
        ctx = silvestre.lienzo(self.x0, self.y0, w, h)
        for _ in range(105):
            i = rng.integers(1, h)
            x, y = centro[i] + radio[i]*rng.uniform(-1, 1), self.y0 + i
            r = self.e * (.16 + t[i]) * rng.uniform(.6, 4.2)
            giro = rng.uniform(-.28, .28)
            figuras.ovalo(ctx, x, y+r*.25, r*1.1, r*.50, giro, (.23, .14, .10))
            figuras.ovalo(ctx, x, y, r, r*.39, giro, (.43, .30, .22))
        for _ in range(238):
            i = rng.integers(4, h)
            lado = rng.choice((-1, 1))
            s = self.e * (.26 + t[i])
            x = centro[i] + lado * (radio[i]*.98 + rng.uniform(-6, 32)*s)
            y = self.y0 + i
            brillo = rng.uniform(.6, 1.) * (1 - .44*t[i])
            for _ in range(7):
                a, dx = s*rng.uniform(3, 20), s*rng.uniform(-7, 12)
                b = x + s*rng.uniform(-6, 6)
                ctx.set_source_rgba(.22*brillo, .21*brillo, .075*brillo, .82)
                silvestre.hoja(ctx, b, y, dx, a, 1.45*s)
                ctx.set_source_rgba(.92*brillo, .66*brillo, .29*brillo, rng.uniform(.28, .85))
                silvestre.hoja(ctx, b+.47*dx, y-.60*a, .53*dx, a*.40, .78*s)
            if rng.random() < .13:
                for _ in range(4):
                    figuras.ovalo(ctx, x+rng.normal()*3*s, y-s*rng.uniform(7, 14), 1.6*s, 1.1*s, 0,
                                  (brillo, .84*brillo, .54*brillo))
        self.orillas = silvestre.pixeles(ctx)

    def sprites(self, mu):
        pintor, luz = mu.lumbre.pintor, mu.luz_figuras
        out = []
        visible = 1 - ss(.01, .7, mu.clima.manto.nivel())
        if visible > .005:
            dia = ss(-6, 12, mu.sa) * (1 - .4*mu.cielo.cubierto) * (1 - mu.ecl)
            dorado = ss(-5, 1, mu.sa) * (1 - ss(2, 14, mu.sa)) * (1 - mu.cielo.cubierto)
            mojado = mu.clima.mojado
            clave = tuple(round(v, 2) for v in (dia, dorado, mojado))
            if self.cache is None or self.cache[0] != clave:
                tono = np.array((.09, .11, .18), F32) + dia * .70 + dorado * np.array((.42, .24, .12), F32)
                capas = []
                for original, color in ((self.base, tono * (1-.32*mojado)), (self.orillas, tono)):
                    arr = original.copy()
                    arr[..., :3] = original[..., :3] * color
                    capas.append(arr)
                self.cache = clave, capas
            out.extend(cl.Sprite(self.x0, self.y0, arr, opacidad=visible) for arr in self.cache[1])
        out += pintor.sprites("portilla", portilla, (-42, -35, 42, 6), self.x, self.y, luz,
                              e=self.ancho/(56*self.k), ganancia=2.8)
        out += pintor.sprites("poste_sendero", poste, (-45, -121, 42, 9), self.px, self.py, luz,
                              e=self.e/self.k, ganancia=3.7)
        if luz.guirnalda > 0:
            out.append(cl.Sprite(self.px - 11.5*self.e, self.py - 125.5*self.e, self.luz, self.e, luz.guirnalda))
        return out
