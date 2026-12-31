"""Hoja del calendario de entrenamiento apoyada en el suelo del campamento."""
import math
import random

import cairo

ANCHO_MM = 11.1
ANCHO, ALTO = 62, 78
TINTA = (.40, .12, .07)
CARBON = (.13, .095, .08)


def linea(ctx, puntos, ancho, color):
    ctx.set_source_rgba(*color)
    ctx.set_line_width(ancho)
    ctx.move_to(*puntos[0])
    for punto in puntos[1:]:
        ctx.line_to(*punto)
    ctx.stroke()


def circulo(ctx, x, y, r, color):
    ctx.arc(x, y, r, 0, math.tau)
    ctx.set_source_rgba(*color)
    ctx.fill()


def icono(ctx, tipo, x, y, k=1):
    """Pictogramas propios sobre una cuadrícula de 24 unidades."""
    ctx.save()
    ctx.translate(x-12*k, y-12*k)
    ctx.scale(k, k)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    def trazo(*puntos):
        linea(ctx, puntos, 2.15, TINTA)

    if tipo == "cardio":
        ctx.move_to(12, 21)
        ctx.curve_to(-9, 6, 8, -2, 12, 7)
        ctx.curve_to(16, -2, 33, 6, 12, 21)
        ctx.set_source_rgb(*TINTA)
        ctx.set_line_width(2.15)
        ctx.stroke()
        trazo((2, 12), (8, 12), (10.5, 9), (13, 15), (15.5, 12), (22, 12))
    elif tipo == "pierna":
        ctx.move_to(5, 2)
        ctx.curve_to(4, 7, 8, 9, 8, 11)
        ctx.curve_to(5, 15, 9, 17, 7, 21)
        ctx.line_to(18, 21)
        ctx.line_to(18, 19)
        ctx.line_to(12, 17)
        ctx.line_to(14, 10)
        ctx.curve_to(15, 8, 11, 5, 13, 2)
        ctx.set_source_rgb(*TINTA)
        ctx.set_line_width(2.15)
        ctx.stroke()
        trazo((9, 4), (10, 7), (11, 8))
    elif tipo == "descanso":
        ctx.move_to(14, 2)
        ctx.curve_to(0, 3, 0, 22, 13, 22)
        ctx.curve_to(17, 22, 21, 19, 22, 15)
        ctx.curve_to(12, 18, 8, 7, 14, 2)
        ctx.set_source_rgb(*TINTA)
        ctx.set_line_width(2.15)
        ctx.stroke()
        trazo((19, 4), (19, 9))
        trazo((16.5, 6.5), (21.5, 6.5))
    elif tipo == "pecho":  # press de banca visto de lado
        trazo((2, 17), (17, 17), (20, 21))
        trazo((4, 17), (4, 21))
        circulo(ctx, 4, 12.5, 2.3, TINTA)
        trazo((9, 14), (15, 13), (19, 13), (22, 19))
        trazo((10, 13), (10, 5))
        trazo((3, 5), (17, 5))
        for i in (5, 15):
            trazo((i, 2), (i, 8))
    else:  # espalda y abdomen, misma silueta de camiseta
        trazo((9, 2), (4, 4), (2, 9), (6, 11), (7, 21), (17, 21),
              (18, 11), (22, 9), (20, 4), (15, 2), (12, 4), (9, 2))
        if tipo == "espalda":
            trazo((7, 8), (9, 12), (12, 15), (15, 12), (17, 8))
            trazo((12, 5), (12, 11))
        else:
            for i in (9, 13, 17):
                for j in (10, 14):
                    trazo((j-.45, i), (j+.45, i))
    ctx.restore()


def escribir(ctx, texto, y, tam, limite, cursiva=False):
    ctx.save()
    estilo = cairo.FONT_SLANT_ITALIC if cursiva else cairo.FONT_SLANT_NORMAL
    ctx.select_font_face("Noto Serif", estilo, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(tam)
    e = ctx.text_extents(texto)
    ctx.translate(ANCHO/2, y)
    ctx.scale(min(1., limite/max(1., e.width)), 1.)
    ctx.move_to(-e.x_bearing-e.width/2, -e.y_bearing-e.height/2)
    ctx.set_source_rgb(*CARBON)
    ctx.show_text(texto)
    ctx.restore()


def borde(ctx):
    """La hoja cede un poco por el centro y la esquina inferior se dobla."""
    ctx.move_to(1, .2)
    ctx.curve_to(18, -1.5, 38, 2.5, 61, 0)
    ctx.curve_to(59, 29, 63, 54, 62, 69)
    ctx.line_to(53, 77)
    ctx.curve_to(33, 75.5, 14, 80, 0, 77)
    ctx.curve_to(2, 58, -1.5, 18, 1, .2)
    ctx.close_path()


def hoja(ctx, dato, nieve=0.):
    """Papel de dibujo sobre una tapa de cartón, con un doblez y marcas de encuadernación."""
    ctx.save()
    ctx.translate(-1.4, 1.4)
    borde(ctx)
    ctx.set_source_rgb(.23, .14, .09)
    ctx.set_line_width(1.7)
    ctx.stroke_preserve()
    ctx.fill()
    ctx.restore()
    ctx.save()
    borde(ctx)
    ctx.clip()
    papel = cairo.LinearGradient(1, 0, 54, 78)
    for pos, color in ((0, (.80, .69, .52)), (.21, (.94, .86, .69)), (.52, (.86, .78, .62)),
                       (.56, (.91, .83, .67)), (.83, (.88, .78, .60)), (1, (.66, .53, .37))):
        papel.add_color_stop_rgb(pos, *color)
    ctx.set_source(papel)
    ctx.paint()
    rng = random.Random(812)
    for _ in range(430):
        circulo(ctx, rng.uniform(0, ANCHO), rng.uniform(0, ALTO), rng.uniform(.14, .56),
                (.31, .19, .08, rng.uniform(.03, .17)))
    for x in range(6, 60, 6):
        circulo(ctx, x, 3.4, .87, (.28, .18, .10, .57))
    escribir(ctx, dato.dia, 14.2, 12.6, 54, True)
    escribir(ctx, str(dato.fecha.day), 34, 30, 43)
    linea(ctx, ((13, 49), (30, 49.5), (48, 48.8)), .9, (*TINTA, .66))
    icono(ctx, dato.icono, 31, 62.3, 1.05)
    # Sombra del pliegue, con la punta clara vuelta hacia el lector.
    ctx.move_to(51, 77)
    ctx.line_to(52, 66)
    ctx.line_to(62, 69)
    ctx.set_source_rgba(.22, .12, .07, .42)
    ctx.fill()
    ctx.move_to(53, 77)
    ctx.line_to(54, 67)
    ctx.line_to(62, 69)
    ctx.set_source_rgb(.99, .90, .75)
    ctx.fill()
    ctx.restore()
    if nieve > .02:
        ctx.save()
        ctx.scale(1, nieve**.55)
        ctx.move_to(-.5, 1)
        ctx.curve_to(1, -6, 15, -3, 22, -4)
        ctx.curve_to(35, -6, 41, -1, 56, -4)
        ctx.curve_to(59, -4, 63, -3, 62, 2)
        ctx.curve_to(46, 1, 34, 6, 22, 3)
        ctx.line_to(1, 3)
        ctx.set_source_rgb(.9, .94, 1.)
        ctx.fill()
        ctx.restore()


def miniatura(dato, ruta):
    """El mismo papel ampliado para la vista semanal de rofi."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 336, 336)
    ctx = cairo.Context(surf)
    ctx.set_source_rgb(.06, .078, .11)
    ctx.paint()
    ctx.translate(168, 168)
    ctx.rotate(-.08)
    ctx.scale(3.55, 3.55)
    ctx.translate(-ANCHO/2, -ALTO/2)
    hoja(ctx, dato)
    surf.write_to_png(str(ruta))


def mm_por_pixel(c, carpeta):
    """En panorámica las dos ventanas comparten la densidad del lienzo de referencia."""
    import json
    from pathlib import Path
    import calibracion
    import rutas

    if carpeta:
        carpeta = Path(carpeta)
        try:
            d = json.loads((carpeta / "disposicion.json").read_text())
            ref = min(d["mm"].values(), key=lambda m: m[0])
            return float(ref[2])
        except (OSError, ValueError, KeyError, IndexError):
            pass
        medidas = calibracion.edid_mm(carpeta.name)
        if medidas:
            return medidas[0]/c.W
        try:
            d = json.loads((rutas.FRAMES/"pano/disposicion.json").read_text())
            return float(d["mm"][carpeta.name][2])
        except (OSError, ValueError, KeyError, IndexError):
            pass
    return .17916667/c.k


def contacto(ctx, giro):
    """El canto inferior hundido entre la hierba y una sombra alargada detrás."""
    ctx.save()
    ctx.rotate(giro)
    ctx.scale(1, .27)
    sombra = cairo.RadialGradient(0, -6, 0, 0, -6, 43)
    sombra.add_color_stop_rgba(0, .02, .014, .009, .8)
    sombra.add_color_stop_rgba(1, .02, .014, .009, 0)
    ctx.set_source(sombra)
    ctx.rectangle(-45, -49, 90, 92)
    ctx.fill()
    ctx.restore()
    ctx.save()
    ctx.rotate(giro)
    linea(ctx, ((-30, .2), (1, 1), (23, 0)), 2., (.065, .04, .02, .8))
    ctx.restore()


def suelo(ctx, giro, nieve):
    ctx.save()
    ctx.rotate(giro)
    azar = random.Random(89)
    if nieve > .02:
        linea(ctx, ((-34, 0), (-22, -1), (-5, 1), (11, 0), (26, -1)), 4.5*nieve, (.8, .88, .98))
    else:
        for i in range(16):
            x = azar.uniform(-35, 29)
            linea(ctx, ((x, 2), (x+azar.uniform(-3, 3), -azar.uniform(1, 5))), .85, (.13, .15, .043, .84))
    ctx.restore()


class Cartel:
    def __init__(self, c, carpeta):
        self.c = c
        self.escala = ANCHO_MM/ANCHO/mm_por_pixel(c, carpeta)
        self.clave = self.luz = None

    def forma(self, sitio, poste, dato, nieve):
        import temporada
        c, k, s = self.c, self.c.k, self.escala
        px, py = poste
        # El punto de contacto sigue a los objetos del campamento, no al borde del monitor.
        if sitio == "farola":
            x, y = px-30*s, py+27*s
            giro, sesgo = .125, -.10
        elif sitio == "tronco":
            x, y = c.fx+94*k+23*s, c.fy+23*k+32*s
            giro, sesgo = -.145, .10
        elif sitio == "telescopio":
            # El trípode y la cara grabada delimitan el claro en ambos encuadres.
            tripode = float(c.telescopio[0])
            roca = float(c.grabado_xy[0]) if hasattr(c, "grabado_xy") else c.en_x(.42)-62*k
            x = (tripode+roca)/2+5*s  # compensar el desplazamiento del papel al inclinarlo
            y = c.fy+43*k+32*s
            giro, sesgo = -.145, .10
        else:
            x, y = c.fx-23*k+26*s, c.fy+88*k+27*s
            giro, sesgo = -.19, .16
        w, h = math.ceil(132*s), math.ceil(109*s)
        x0, y0 = round(x-66*s), round(y-88*s)
        surf, ctx = temporada._lienzo(w*3, h*3)
        ctx.scale(3, 3)
        ctx.translate(x-x0, y-y0)
        ctx.scale(s, s)
        contacto(ctx, giro)
        if sitio == "telescopio":
            # Pie trasero de cartón plegado, visible bajo el costado izquierdo.
            ctx.move_to(-39, -43)
            ctx.line_to(-50, -6)
            ctx.line_to(-27, -2)
            ctx.close_path()
            ctx.set_source_rgb(.31, .22, .14)
            ctx.fill()
            linea(ctx, ((-39, -43), (-50, -6)), 1.4, (.58, .45, .29))
        # La hoja se vence hacia el apoyo, acortada por la perspectiva.
        ctx.save()
        ctx.rotate(giro)
        ctx.transform(cairo.Matrix(1, 0, sesgo, .86, -ANCHO/2, -ALTO*.86))
        hoja(ctx, dato, nieve)
        ctx.restore()
        suelo(ctx, giro, nieve)
        arr = temporada._arr(surf, w*3, h*3).reshape(h, 3, w, 3, 4).mean(axis=(1, 3))
        return x0, y0, arr

    def sprites(self, mundo, ta, cfg):
        import numpy as np
        import cielo
        import rutina
        sitio = cfg.get("ubicacion")
        if not cfg.get("activa", True) or sitio not in ("farola", "tronco", "roca", "telescopio"):
            return []
        dato = rutina.actual(ta, cfg)
        poste = mundo.temporada.poste
        nieve = round(max(mundo.clima.manto.nivel(), .35*mundo.clima.estado.get("nieve", 0)), 2)
        clave = (sitio, dato, nieve)
        if self.clave != clave:
            self.x, self.y, self.papel = self.forma(sitio, poste, dato, nieve)
            self.clave, self.luz = clave, None
        sol = getattr(mundo.luz, "sol", None)
        color, lado = (sol[2], sol[3]) if sol else ((0., 0., 0.), 0.)
        extra, fuego, _ = getattr(mundo, "hierba_luz", ((0., 0., 0.), 0., None))
        farol = getattr(mundo.temporada, "intensidad_farol", 0.) if mundo.cfg.get("guirnalda", True) else 0.
        luz = (round(mundo.luz_escena(), 2), round(farol, 2), round(float(fuego), 1),
               tuple(round(float(i), 2) for i in color), round(lado, 2), tuple(round(float(i), 2) for i in extra))
        if self.luz != luz:
            self.sprite = cielo.Sprite(self.x, self.y, self.iluminar(poste, *luz))
            self.luz = luz
        return [self.sprite]

    def iluminar(self, poste, dia, farol, fuego, sol, lado, extra):
        """Luz direccional de la escena y dos focos cálidos con caída por distancia."""
        import numpy as np
        c, k = self.c, self.c.k
        h, w = self.papel.shape[:2]
        x = self.x + np.arange(w, dtype=np.float32)[None, :]
        y = self.y + np.arange(h, dtype=np.float32)[:, None]

        def foco(x0, y0, radio):
            return 1/(1+((x-x0)**2 + (y-y0)**2)/(radio*k)**2)

        lampara = farol * foco(poste[0]+19*k, poste[1]-47*k, 89)
        brasa = fuego * (1-.75*dia) * foco(c.fx, c.fy-20*k, 90)
        luz = np.array((.155, .19, .285), np.float32) + dia*np.array((.43, .43, .37), np.float32)
        if self.clave[0] == "telescopio":
            # En el claro el papel recibe la luz difusa del cielo, lejos de la hoguera.
            luz += max(0., 1.-2*dia)*np.array((.15, .16, .18), np.float32)
        luz += np.array(extra, np.float32)*.65
        luz = luz + (.21+.2*lado*((x-self.x)/w-.5))[..., None]*np.array(sol, np.float32)
        luz = luz + lampara[..., None]*np.array((.53, .36, .155), np.float32)
        luz += brasa[..., None]*np.array((.56, .26, .07), np.float32)
        arr = self.papel.copy()
        arr[..., :3] = np.minimum(arr[..., :3]*luz, arr[..., 3:])
        return arr
