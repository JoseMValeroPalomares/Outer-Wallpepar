"""Diario de estrellas y «¿Qué tal el día?» para el registro de hoy.

Una sola animación para todos los monitores. El dibujo está en píxeles de
1920 × 1080 y se coloca en el rectángulo visible de cada pantalla.
"""
from functools import lru_cache
from math import cos, pi, sin

import cairo
import numpy as np

from cielo import Sprite
from generate import ss

DURACION = 9
FPS = 24
DIARIO, GIRO = 352, -.08  # lado del lienzo del diario y su inclinación
OPCIONES = ("diario", "luciernagas")
AZUL = (0.56, 0.80, 1)
BLANCO = (0.87, 0.96, 1)
ORO = (1, 0.79, 0.41)
HALO = ((0, 1), (.12, .8), (.25, .48), (.5, .16), (.73, .046), (1, 0))  # (radio, luz)


def _halo(ctx, x, y, radio, color, brillo):
    if brillo < 0.003:
        return
    luz = cairo.RadialGradient(x, y, 0, x, y, radio)
    for r, a in HALO:
        luz.add_color_stop_rgba(r, *color[::-1], a * brillo)
    ctx.set_source(luz)
    ctx.rectangle(x - radio, y - radio, 2 * radio, 2 * radio)
    ctx.fill()


def _punto(ctx, x, y, r, color, brillo):
    ctx.set_source_rgba(*color[::-1], brillo)
    ctx.arc(x, y, r, 0, 2 * pi)
    ctx.fill()


def _estrella(ctx, x, y, r, color, brillo, puntas=False):
    _halo(ctx, x, y, r * 12, color, brillo * .36)
    _halo(ctx, x, y, r * 4, color, brillo * .68)
    _punto(ctx, x, y, r, (1, 1, .97), brillo)
    if puntas:
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(.12)
        ctx.set_source_rgba(*color[::-1], brillo * .7)
        for largo in (7, 4, 7, 4):
            ctx.move_to(-r * .64, 0)
            ctx.line_to(0, r * largo)
            ctx.line_to(r * .64, 0)
            ctx.fill()
            ctx.rotate(pi / 2)
        ctx.restore()


def _linea(ctx, puntos, color, brillo, grosor):
    ctx.set_source_rgba(*color[::-1], brillo)
    ctx.set_line_width(grosor)
    ctx.move_to(*puntos[0])
    for punto in puntos[1:]:
        ctx.line_to(*punto)
    ctx.stroke()


def _diario(ctx, t, pix):
    ctx.rotate(GIRO)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    luz = ss(0, 1.3, t) * ss(8.9, 6.6, t)
    tinta = ss(8, 6, t)
    if luz == 1:
        ctx.get_target().flush()
        pix[:] = _fondo_diario()
        ctx.get_target().mark_dirty()
    else:
        _halo(ctx, 0, -8, 172, AZUL, .07 * luz)

    def trazo(puntos, inicio, duracion, color, grosor, brillo, estrellas=False):
        avance = min(1., max(0., (t - inicio) / duracion)) * (len(puntos) - 1)
        for i, (x, y) in enumerate(puntos):
            f = avance - i
            if i + 1 < len(puntos) and f > 0:
                u, v = puntos[i + 1]
                fin = (x + (u - x) * min(1, f), y + (v - y) * min(1, f))
                _linea(ctx, [(x, y), fin], color, brillo * tinta * .16, 4 * grosor)
                _linea(ctx, [(x, y), fin], color, brillo * tinta, grosor)
                if f < 1:
                    _estrella(ctx, *fin, 1.95, color, sin(f * pi) * .83)
            if estrellas:
                r = 1.3 + .67 * cos(i * 4.9) + sin(pi * min(1, max(0, (f + .12) / 1.2)))
                a = luz * (.15 + .75 * ss(-.55, .16, f) + .1 * sin(i * 10 + t * 3))
                _estrella(ctx, x, y, r, color, a, i in (2, 4))

    trazo([(0, 37), (-32, 24), (-71, 21), (-78, -42), (-41, -39), (0, -19)], .38, 2.1, AZUL, 1.22, .81, True)
    trazo([(0, 37), (38, 24), (79, 28), (78, -37), (37, -37), (0, -19)], .72, 2.05, AZUL, 1.22, .81, True)
    trazo([(0, -19), (0, 37)], 2.53, .61, BLANCO, 1, .65)
    trazo([(-81, -30), (-85, 31), (-40, 34), (0, 48), (44, 34), (89, 40), (86, -25)], 2.15, 1.46, AZUL, .88, .48)
    trazo([(36, -36), (36, -9), (44, -16), (51, -9), (51, -38)], 2.75, .91, ORO, 1.28, .97)
    _estrella(ctx, 44, -16, 1.55, ORO, ss(3, 3.8, t) * tinta, True)

    # La hoja gira alrededor del lomo y deja tres líneas en la página izquierda.
    angulo = pi * ss(3.43, 5.75, t)
    x, alto = 70 * cos(angulo), sin(angulo)
    medio = x / 2 + alto * 11
    a, b = (x, -37 - 48 * alto), (x, 21 - 37 * alto)
    _linea(ctx, [(0, -19), (medio, -36 - 31 * alto), a, b, (medio, 24 - 21 * alto), (0, 37)], BLANCO, alto * .78, 1.1)
    _estrella(ctx, *a, 2.6, BLANCO, alto, True)
    _estrella(ctx, *b, 1.5, AZUL, alto)
    for y in (-15, -4, 7):
        _linea(ctx, [(-60, y), (-38, y + 2), (-16, y + 10)], AZUL, .4 * tinta * ss(4.7, 5.5, t), .95)


# Letra manuscrita del boceto. Cada trazo empieza por un punto y sigue con
# segmentos de Bézier de grado 1, 2 o 3 (controles y extremo).
LETRAS = {
    "¿": (30, [[(20, 17), (20, 18)], [(18, 25), (17, 34, 3, 35, 4, 46), (5, 57, 21, 55, 24, 44)]]),
    "Q": (45, [[(29, 5), (18, -2, 0, 22, 5, 37), (12, 56, 40, 34, 40, 12), (40, -2, 25, 0, 17, 10)],
               [(20, 32), (25, 30, 26, 52, 43, 47)]]),
    "u": (30, [[(8, 18), (-3, 50, 8, 50, 23, 18), (12, 53, 31, 35)]]),
    "e": (26, [[(1, 34), (21, 29, 20, 21), (16, 8, -6, 40, 8, 43), (15, 46, 27, 34)]]),
    "t": (20, [[(18, 1), (-10, 65, 21, 34)], [(0, 20), (24, 17)]]),
    "a": (30, [[(22, 22), (16, 6, -6, 41, 5, 43), (11, 45, 24, 18), (12, 54, 31, 34)]]),
    "l": (18, [[(1, 34), (27, 1, 17, 1), (10, 0, -13, 67, 19, 34)]]),
    "d": (31, [[(22, 21), (12, 9, -5, 43, 6, 43), (15, 42, 32, 0), (7, 60, 32, 34)]]),
    "í": (16, [[(8, 19), (-4, 58, 17, 34)], [(9, 11), (19, 2)]]),
    "?": (31, [[(5, 10), (9, -4, 34, -3, 28, 11), (25, 20, 11, 22, 12, 32)], [(10, 42), (10, 43)]]),
    " ": (19, []),
}
LETRAS["é"] = (26, LETRAS["e"][1] + [[(14, 11), (24, 3)]])


def _muestrear(trazo):
    """Una luciérnaga cada tres píxeles de arco, también en las curvas."""
    puntos = [trazo[0]]
    u = np.linspace(0, 1, 33)[1:, None, None]
    for segmento in trazo[1:]:
        p = np.array([*puntos[-1], *segmento]).reshape(1, -1, 2)
        while p.shape[1] > 1:
            p = (1 - u) * p[:, :-1] + u * p[:, 1:]
        puntos.extend(p[:, 0])
    x, y = np.array(puntos).T
    dist = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    pasos = np.linspace(0, dist[-1], max(1, round(dist[-1] / 2.95)) + 1)
    return np.interp(pasos, dist, x), np.interp(pasos, dist, y)


@lru_cache(maxsize=1)
def _letras():
    """Las luciérnagas del texto, una por columna: x, y, retraso y dos dados."""
    ancho, xs, ys = 0, [], []
    for ch in "¿Qué tal el día?":
        avance, trazos = LETRAS[ch]
        for trazo in trazos:
            x, y = _muestrear(trazo)
            xs.append(x + ancho)
            ys.append(y + 2 * sin(ancho * .06))
        ancho += avance
    x, y = np.concatenate(xs), np.concatenate(ys)
    u, v, w = np.random.default_rng(17).random((len(x), 3)).T
    return np.array([x - ancho / 2, y - 23 + .00039 * (x - ancho / 2) ** 2, x / ancho * .96 + u * .88, v, w])


# El resplandor de una luciérnaga (dos halos, de 13 y 4,7 px de radio) según la distancia al cuadrado. Son 454 a la vez: sumar
# este perfil con numpy cuesta la tercera parte que pedirle a cairo 908 degradados, y sale lo mismo (salvo el redondeo: uno en vez de 908).
RADIO, PASOS = 13, 8192
LADO = 2 * RADIO + 2


@lru_cache(maxsize=1)
def _perfil():
    r = np.sqrt(np.linspace(0, RADIO ** 2, PASOS + 1))
    radios, alfas = np.array(HALO).T
    p = .29 * np.interp(r / RADIO, radios, alfas) + .38 * np.interp(r / 4.7, radios, alfas)
    return np.append(p, 0).astype(np.float32)  # (el último: fuera del halo)


def _resplandor(x, y, brillo, ancho, alto):
    """La suma de todos los halos (alto, ancho), en float: 1 = luz llena."""
    ix, iy = np.floor(x - .5).astype(int) - RADIO, np.floor(y - .5).astype(int) - RADIO
    k = np.arange(LADO)
    dx = (ix[:, None] + k + .5 - x[:, None]).astype(np.float32) ** 2
    dy = (iy[:, None] + k + .5 - y[:, None]).astype(np.float32) ** 2
    cual = (dy[:, :, None] + dx[:, None, :]) * np.float32(PASOS / RADIO ** 2)
    halos = _perfil()[np.minimum(cual, PASOS + 1).astype(np.int32)] * brillo[:, None, None].astype(np.float32)
    donde = (iy * ancho + ix)[:, None, None] + (k[:, None] * ancho + k)
    return np.bincount(donde.ravel(), halos.ravel(), ancho * alto).reshape(alto, ancho).astype(np.float32)


def _suave(a, b, t):
    """generate.ss, con un inicio y un final por luciérnaga."""
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def _luciernagas(t):
    """→ (textura, x, y): solo el recuadro donde hay luciérnagas. None si aún no se ve ninguna."""
    dx, dy, retraso, v, w = _letras()
    luz = _suave(.02 + retraso, 1.67 + retraso, t) * _suave(8.9, 6.34 + retraso * .68, t)
    hay = luz >= .01
    if not hay.any():
        return None
    dx, dy, retraso, v, w, luz = (a[hay] for a in (dx, dy, retraso, v, w, luz))
    ida = _suave(.08 + retraso, 2.86 + retraso, t)
    vuelta = _suave(5.62 + retraso * .66, 8.85, t)
    vuelo = (1 - ida + vuelta) * 55
    x = (-142 + 410 * v) * (1 - ida) + dx * ida + (w - .18) * vuelta * 282 + np.sin(t * 3 + 12 * v) * (vuelo + .46)
    y = (284 + 42 * w) * (1 - ida) + dy * ida - (v + .34) * vuelta * 225 + np.cos(t * 3 + 30 * w) * (vuelo + .48)
    brillo = luz * (.74 + .25 * np.sin(t * 3 + 34 * v))
    # (con un píxel vacío alrededor: al escalar la textura no se nota el borde)
    x0, y0 = int(np.floor(x.min())) - RADIO - 2, int(np.floor(y.min())) - RADIO - 2
    ancho, alto = int(np.ceil(x.max())) + RADIO + 3 - x0, int(np.ceil(y.max())) + RADIO + 3 - y0
    x, y = x - x0, y - y0
    pix, ctx = _lienzo(ancho, alto)
    for x_, y_, r, b in zip(x.tolist(), y.tolist(), (.89 + .56 * w).tolist(), brillo.tolist()):
        _punto(ctx, x_, y_, r, (1, .96, .78), b)
    ctx.get_target().flush()
    color = _resplandor(x, y, brillo, ancho, alto)[..., None] * np.array([*ORO, 1], np.float32)
    color *= 255
    color += pix
    color += .5
    return np.minimum(color, 255, out=color).astype(np.uint8), x0, y0


def _lienzo(ancho, alto):
    # Cairo escribe BGRA en esta máquina. Invertimos los colores al pintar
    # para entregar a GTK el mismo búfer RGBA sin copiarlo en cada fotograma.
    pix = np.zeros((alto, ancho, 4), np.uint8)
    ctx = cairo.Context(cairo.ImageSurface.create_for_data(pix, cairo.FORMAT_ARGB32, ancho, alto))
    ctx.set_operator(cairo.OPERATOR_ADD)
    return pix, ctx


@lru_cache(maxsize=1)
def _fondo_diario():
    """El halo grande del diario a plena luz (5 de los 9 segundos): era la mitad de lo que cuesta cada fotograma."""
    pix, ctx = _lienzo(DIARIO, DIARIO)
    ctx.translate(DIARIO / 2, DIARIO / 2)
    ctx.rotate(GIRO)
    _halo(ctx, 0, -8, 172, AZUL, .07)
    ctx.get_target().flush()
    return pix


def dibujar(nombre, segundos):
    """(textura RGBA premultiplicada, x, y): su esquina, respecto al ancla del dibujo. None si no hay nada que ver."""
    if not 0 <= segundos < DURACION:
        return None
    if nombre != "diario":
        return _luciernagas(segundos)
    pix, ctx = _lienzo(DIARIO, DIARIO)
    ctx.translate(DIARIO / 2, DIARIO / 2)
    _diario(ctx, segundos, pix)
    ctx.get_target().flush()
    return pix, -DIARIO / 2, -DIARIO / 2


def sprite(dibujo, nombre, vista):
    arr, dx, dy = dibujo
    x, y, zoom, ancho, alto = vista
    escala = min(ancho / 1920, alto / 1080) * zoom
    cx = x + ancho * zoom * (.65 if x > 0 else .487)
    cy = y + alto * zoom * (.396 if nombre == "diario" else .458)
    return Sprite(cx + dx * escala, cy + dy * escala, arr, escala)
