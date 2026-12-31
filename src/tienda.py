"""El refugio de Lumbre, de madera o de lona, con su leña junto al farol."""

from functools import lru_cache

import cairo
import numpy as np

import cielo as cl
from figuras import curva, linea, ovalo, sombra

CUERDA = (.61, .47, .28)
BORDE = (.26, .12, .07)


def paño(ctx, puntos, color):
    ctx.move_to(*puntos[0])
    for p in puntos[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgb(*color)
    ctx.fill()


def lona(ctx):
    sombra(ctx, -10, 81, 8, .86)
    for x, y, pie in ((-42, -58, -102), (26, -68, 87)):
        linea(ctx, [(x, y), (pie, -4)], .82, CUERDA)
        linea(ctx, [(pie - 1, 0), (pie + 1, -8)], 1.7, BORDE)
        linea(ctx, [(x, y + 6), (x, y - 4)], 2.2, BORDE)

    # La pared lateral queda en sombra. Cada pliegue nace en una piqueta.
    ctx.move_to(-83, -5)
    ctx.curve_to(-65, -22, -52, -45, -42, -58)
    ctx.curve_to(-18, -57, 8, -61, 26, -68)
    ctx.curve_to(17, -45, 0, -13, -16, 3)
    ctx.close_path()
    tela = cairo.LinearGradient(0, -63, 3, 5)
    for pos, rgb in ((0., (.82, .51, .25)), (.4, (.55, .28, .12)), (1., (.26, .12, .07))):
        tela.add_color_stop_rgb(pos, *rgb)
    ctx.set_source(tela)
    ctx.fill()
    for x, y in ((-81, -5), (-48, -1), (-17, 3)):
        u = x + 40
        paño(ctx, [(x, y), (x+21, y-39), (x+6, y-5)], (.31, .14, .075))
        paño(ctx, [(x, y), (x+9, y-8), (x+24, y-29)], (.56, .28, .15))
        curva(ctx, [(x, y), (x+16, y-18), (u-6, -46), (u, -58-(x+81)*.13)], .72, CUERDA)
        linea(ctx, [(x-4, y+1), (x+1, y-4)], 1.6, BORDE)
    linea(ctx, [(-82, -8), (-16, 0)], 2.4, BORDE)
    linea(ctx, [(-82, -10), (-16, -2)], .78, CUERDA)
    curva(ctx, [(-42, -58), (-18, -57), (8, -61), (26, -68)], 1.3, (.91, .68, .39))

    # Doble techo, abertura y faldones recogidos con cintas.
    paño(ctx, [(-17, 3), (26, -68), (67, -4)], (.78, .43, .17))
    paño(ctx, [(-9, 2), (26, -56), (60, -4)], (.28, .115, .055))
    paño(ctx, [(0, 1), (26, -53), (51, -3)], (.064, .034, .024))
    paño(ctx, [(1, 1), (13, -8), (44, -9), (50, -3)], (.33, .125, .06))
    ovalo(ctx, 32, -8, 10, 3.5, -.08, (.55, .21, .09))
    linea(ctx, [(33, -11), (34, -6)], 2., CUERDA)
    for lado, col in ((-1, (.92, .58, .24)), (1, (.62, .29, .105))):
        x, y = 26 + lado*23, -18
        pie = 26 + lado*41
        paño(ctx, [(26, -57), (x, y), (pie, -1-3*lado), (x+lado*7, y)], col)
        linea(ctx, [(26, -57), (x, y), (pie, -1-3*lado)], 1.35, (.97, .68, .33))
        linea(ctx, [(x, y), (x+lado*7, y-1)], 2.4, BORDE)
        curva(ctx, [(26, -68), (x, -24), (pie-lado*11, -16), (pie, -1-3*lado)], 1.8, CUERDA)
    linea(ctx, [(21, -54), (31, -54)], 1.25, BORDE)


def leña(ctx):
    sombra(ctx, 0, 29, 4, .94)
    for x, y, r in ((-6, -3, 3.6), (2, -3, 3.1), (9, -3, 4), (0, -9, 3.9), (7, -9, 3.3), (3, -15, 3.8)):
        linea(ctx, [(x-14, y-2), (x, y)], r*2, BORDE)
        linea(ctx, [(x-14, y-r+1), (x, y-r+3)], 1., (.52, .31, .16))
        ovalo(ctx, x, y, r*.84, r, -.12, (.79, .53, .28))
        ovalo(ctx, x, y, r*.52, r*.66, -.12, (.53, .27, .12))
        linea(ctx, [(x, y+1), (x+1, y+r)], .6, BORDE)


@lru_cache(maxsize=1)
def lampara():
    """Luz transmitida por la tela y el farolillo del interior. Sin halo sobre el prado."""
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 152, 72)
    ctx = cairo.Context(sup)
    ctx.translate(84, 68)
    ctx.move_to(-78, -6)
    ctx.line_to(-42, -55)
    ctx.line_to(26, -64)
    ctx.line_to(62, -5)
    ctx.line_to(-17, 1)
    ctx.close_path()
    ctx.clip()
    for x, y, radio, intensidad in ((-8, -22, 57, .41), (16, -14, 23, .79)):
        luz = cairo.RadialGradient(x, y, 0, x, y, radio)
        luz.add_color_stop_rgba(0, 1, .61, .19, intensidad)
        luz.add_color_stop_rgba(.46, 1, .36, .053, intensidad * .54)
        luz.add_color_stop_rgba(1, .83, .19, .02, 0)
        ctx.set_source(luz)
        ctx.paint()
    ctx.set_operator(cairo.OPERATOR_DEST_OUT)
    linea(ctx, [(-42, -2), (-4, -59)], 1.4, BORDE)
    paño(ctx, [(-16, 2), (25, -57), (4, -18)], BORDE)
    ctx.set_operator(cairo.OPERATOR_OVER)
    ovalo(ctx, 16, -14, 1.55, 2.5, 0, (1., .86, .48))
    return luz_aditiva(sup)


def luz_aditiva(sup):
    sup.flush()
    rgb = np.frombuffer(sup.get_data(), np.uint8).reshape(sup.get_height(), sup.get_width(), 4)
    arr = np.ascontiguousarray(rgb[..., [2, 1, 0, 3]])
    arr[..., 3] = 0  # capa aditiva
    return arr


def fachada(ctx, frontal):
    """Coordenadas locales de cada pared, con el origen en la esquina junto al porche."""
    ctx.transform(cairo.Matrix(1, -.115 if frontal else .095, 0, 1, -3, 3))


def ventana(ctx):
    ctx.rectangle(-52, -34, 24, 18)
    ctx.fill()
    linea(ctx, [(-40, -34), (-40, -16)], 1.8, BORDE)
    linea(ctx, [(-52, -27), (-28, -27)], 1.35, BORDE)


def madera(ctx):
    sombra(ctx, -5, 95, 10, .95)
    rng = np.random.default_rng(413)
    oscura = (.14, .09, .065)
    corte = (.61, .39, .21)
    # Tablones horizontales con el canto al sol y sombra bajo el alero.
    for frente in (False, True):
        ctx.save()
        fachada(ctx, frente)
        a, b = (0, 68) if frente else (-75, 0)
        tejado = [(34, -84)] if frente else []
        paño(ctx, [(a, 0), (b, 0), (b, -49), *tejado, (a, -49)], oscura)
        for i in range(7):
            y = -5 - i*6
            brillo = rng.uniform(.78, 1.12) * (1 if frente else .73) * (1 - .45*(i/6)**3)
            linea(ctx, [(a, y-2), (b, y-2)], 5.3, (.54*brillo, .32*brillo, .17*brillo))
            u = rng.uniform(a, b-21)
            linea(ctx, [(u, y-4), (u+20, y-4)], .7, corte)
        for u in (a, b):
            linea(ctx, [(u, -1), (u, -48)], 5, oscura)
            linea(ctx, [(u+2, -3), (u+2, -43)], 1, corte)
        if frente:
            for u in range(8, 67, 8):
                linea(ctx, [(u, -47), (u, -47-min(u, 68-u))], 5.8, (.36, .20, .11))
            linea(ctx, [(4, -46), (65, -46)], 4, oscura)
            linea(ctx, [(7, -47), (61, -47)], 1, corte)
            # Puerta de tablas, dintel y dos peldaños de piedra.
            ctx.set_source_rgb(.075, .047, .035)
            ctx.rectangle(20, -44, 26, 43)
            ctx.fill()
            for u in range(24, 45, 5):
                linea(ctx, [(u, -5), (u, -39)], 4.4, (.32, .185, .10))
            for v in (-35, -11):
                linea(ctx, [(22, v), (43, v)], 2.4, oscura)
            ovalo(ctx, 40, -21, 1.1, 1.1, 0, (.92, .63, .28))
            linea(ctx, [(18, -1), (48, -1)], 4, (.38, .32, .26))
            linea(ctx, [(24, 2), (53, 2)], 3, (.27, .23, .21))
        else:
            vidrio = cairo.LinearGradient(0, -34, 0, -16)
            vidrio.add_color_stop_rgb(0, .39, .46, .48)
            vidrio.add_color_stop_rgb(1, .10, .12, .13)
            ctx.set_source(vidrio)
            ventana(ctx)
            for v in (-36, -14):
                linea(ctx, [(-56, v), (-24, v)], 3.5, oscura)
                linea(ctx, [(-56, v-1), (-24, v-1)], 1, corte)
        ctx.restore()

    # Tejas de madera, ligeramente desiguales. La cumbrera continúa sobre el porche.
    paño(ctx, [(-89, -53), (-47, -93), (39, -85), (78, -50), (74, -46), (38, -77), (-3, -37)], oscura)
    for j in range(7):
        x, y = -89 + j*6, -55 - j*5.5
        paño(ctx, [(x, y), (x+87, y+9), (x+94, y+2), (x+7, y-7)], (.21, .205, .18))
        for u in range(2, 82, 9):
            v = y + u*.102 + rng.uniform(-.7, .7)
            tono = rng.uniform(.27, .47)
            linea(ctx, [(x+u, v), (x+u+7, v+.75)], 1.7, (tono, tono*.93, tono*.71))
    linea(ctx, [(-47, -94), (39, -85)], 3, (.48, .39, .27))
    linea(ctx, [(-3, -43), (39, -85), (78, -50)], 5, (.45, .26, .135))
    linea(ctx, [(-4, -45), (39, -87), (79, -51)], 1.6, (.82, .62, .36))
    for i in range(6):
        linea(ctx, [(-42, -81-4*i), (-32, -81-4*i)], 4.3, (.31, .26, .21) if i%2 else (.42, .34, .27))
    linea(ctx, [(-45, -104), (-29, -104)], 3.5, oscura)

    # Matas que rompen la línea entre el zócalo y el prado.
    for u in (-78, -67, -54, -13, -4, 56, 66):
        v = 4 - abs(u)*.094
        for _ in range(12):
            x = u + rng.uniform(-5, 5)
            linea(ctx, [(x, v), (x+rng.uniform(-5, 5), v-rng.uniform(3, 13))], 1, (.21, .23, .11))


def tejado_nevado(ctx):
    # La nieve se descuelga del alero y deja asomar algunas tejas.
    borde = [(-89, -55), (-75, -53), (-70, -51), (-59, -52), (-38, -48),
             (-25, -49), (-17, -46), (-3, -46)]
    paño(ctx, [*borde, (39, -87), (-47, -96)], (.76, .81, .91))
    linea(ctx, borde, 2.6, (.94, .94, 1))
    linea(ctx, [(-47, -96), (39, -87)], 3.5, (1., 1., 1.))
    linea(ctx, [(39, -87), (79, -51)], 4, (.94, .94, 1))
    linea(ctx, [(-45, -106), (-29, -106)], 3, (.94, .94, 1))
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    ctx.rectangle(-44, -102, 14, 21)
    ctx.fill()


@lru_cache(maxsize=1)
def ventanal():
    """Luz ámbar tras los cristales, con los travesaños en sombra."""
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 72, 50)
    ctx = cairo.Context(sup)
    ctx.translate(78, 50)
    fachada(ctx, False)
    luz = cairo.RadialGradient(-37, -22, 0, -37, -22, 22)
    luz.add_color_stop_rgba(0, 1, .52, .11, .38)
    luz.add_color_stop_rgba(1, 1, .33, .05, 0)
    ctx.set_source(luz)
    ctx.paint()
    cristal = cairo.LinearGradient(0, -34, 2, -16)
    cristal.add_color_stop_rgb(0, .64, .21, .035)
    cristal.add_color_stop_rgb(1, 1., .67, .23)
    ctx.set_source(cristal)
    ventana(ctx)
    return luz_aditiva(sup)


def posicion(c, refugio=True):
    """Dejar sitio para el refugio entre el borde del encuadre y el farol."""
    k = float(c.k)
    # La cabaña ocupa menos ancho que la tienda con sus vientos.
    hueco = c.fx / k - 137
    escala = min(1.54, hueco / 204) if refugio else min(1., hueco / 210)
    if escala < .55:
        return None
    paso = escala * k
    x = c.fx - 137*k - 102*paso
    if refugio:
        x = max(102*paso, x - 4*paso)  # conservar el alero entero en un solo monitor
    y = max(float(c.cupula[round(x + u*paso)]) for u in (-83, 0, 67)) + 8*paso
    return x, y, escala, paso


def chimenea(c, humo, temperatura):
    """Con frío, una hebra más fina de la misma columna que mueve el viento en la hoguera."""
    if temperatura >= 12:
        return []
    sitio = posicion(c)
    if sitio is None:
        return []
    x, y, escala, paso = sitio
    alto, ancho = humo.arr.shape[:2]
    e = humo.escala * escala * .38
    return [cl.Sprite(x - 37*paso - ancho*e/2, y - 104*paso - alto*e, humo.arr, e,
                      opacidad=.65 * min(1., (12-temperatura)/10))]


def sprites(pintor, luz, refugio=True, nieve=0.):
    sitio = posicion(pintor.c, refugio)
    if sitio is None:
        return []
    x, y, escala, paso = sitio
    if refugio:
        out = pintor.sprites("refugio", madera, (-99, -110, 84, 11), x, y, luz,
                             e=escala, ganancia=2.6, ascuas=3., bombillas=.24)
        if nieve > .01:
            out += pintor.sprites("nieve_refugio", tejado_nevado, (-92, -110, 84, -40), x, y, luz,
                                  e=escala, ganancia=6.3, opacidad=nieve, bombillas=.16,
                                  silueta=(.062, .067, .095))
        if luz.guirnalda > 0:
            out.append(cl.Sprite(x - 78*paso, y - 50*paso, ventanal(), paso, luz.guirnalda * .78))
    else:
        out = pintor.sprites("tienda", lona, (-105, -75, 91, 10), x, y, luz,
                             e=escala, ganancia=2.2, ascuas=3., bombillas=.47)
        if luz.guirnalda > 0:
            out.append(cl.Sprite(x - 84*paso, y - 68*paso, lampara(), paso, luz.guirnalda * .86))
    out += pintor.sprites("leña", leña, (-30, -22, 30, 5), x + 65*paso, y + 12*paso, luz,
                           e=escala, ganancia=2.1, ascuas=3.6, bombillas=.32)
    return out
