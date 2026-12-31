"""Relieve de Sierra. Se calcula una vez, en las coordenadas del monte de cielo.npz.

El recorte reemplaza los cuatro canales de dia_lejos (cobertura, bruma, orientación
y roca). Las mismas curvas recortan el cielo, la Luna, las nubes y sus reflejos.
"""
import numpy as np

import estilo
from generate import F32, Ruido, smoothstep

# Distancias en alturas de la sierra original, desde la cumbre hacia los lados.
# Las cornisas de caliza se escalonan hacia el valle por la izquierda.
CRESTAS = (
    ((-1.42, 0), (-1.18, .07), (-1.08, .19), (-.94, .23), (-.8, .39), (-.68, .47),
     (-.56, .65), (-.44, .68), (-.33, .85), (-.21, .89), (-.14, 1.01), (.03, 1.025),
     (.21, .99), (.35, .9), (.51, .87), (.64, .79), (.78, .8), (.93, .7), (1.4, .58)),
    ((-1.38, 0), (-.97, .08), (-.83, .21), (-.56, .29), (-.37, .44), (-.25, .48),
     (-.04, .64), (.12, .62), (.23, .64), (.51, .53), (.65, .56), (.86, .42), (1.42, .38)),
    ((-1.42, 0), (-.89, .04), (-.66, .16), (-.4, .2), (-.17, .14), (.14, .29),
     (.39, .44), (.55, .46), (.74, .36), (1.4, .28)),
    ((-1.48, 0), (-1.02, .02), (-.72, .08), (-.32, .03), (.19, .13),
     (.46, .11), (.82, .26), (1.02, .32), (1.41, .37)),
)


def _arboledas(fila, alto, escala, i):
    """Olivos en grupos y algún ciprés sobre las dos lomas más cercanas."""
    import cairo
    rng = np.random.default_rng(814 + i)
    ancho = len(fila)
    superficie = cairo.ImageSurface(cairo.FORMAT_A8, ancho, alto)
    ctx = cairo.Context(superficie)
    k = escala / (330 if i == 2 else 240)
    for centro in rng.uniform(0, ancho, 21):
        for _ in range(rng.integers(3, 10)):
            x = centro + rng.normal(0, 14 * k)
            if not 0 <= x < ancho:
                continue
            y = float(fila[int(x)]) + rng.uniform(0, 5) * k
            h = rng.uniform(4, 10) * k
            ctx.set_line_width(.17 * h)
            ctx.move_to(x, y + 2 * k)
            ctx.line_to(x, y - .65 * h)
            ctx.stroke()
            if rng.random() < .13:
                for lado in (-1, 1):
                    ctx.move_to(x, y - 2 * h)
                    ctx.rel_curve_to(.18 * h * lado, .5 * h, .39 * h * lado, 1.7 * h, 0, 1.85 * h)
                ctx.fill()
            else:
                for dx in (-.32, .03, .31):
                    ctx.arc(x + dx * h, y - (.77 - .42 * abs(dx)) * h, rng.uniform(.26, .44) * h, 0, 6.284)
                    ctx.fill()
    superficie.flush()
    a = np.frombuffer(superficie.get_data(), np.uint8).reshape(alto, -1)
    return a[:, :ancho].astype(F32) / 255


def _relieve(x, y, escala):
    r = Ruido(531)
    # Se inclinan los barrancos y se rompe su dirección a dos escalas.
    pliegue = r.fbm(x * 6, y * 5, 3)
    u = x + .44 * y + .044 * pliegue
    grano = r.fbm(u * 57, y * 35, 3)
    piedra = np.abs(r.fbm(u * 12 + .012 * grano, y * 6, 4))
    cara = np.clip(np.gradient(piedra, axis=1) * escala * .055 + .6 * grano, -1, 1)
    matas = r.fbm(x * 49, y * 40, 3)
    # Olivos sobre terrazas que siguen la curva de la ladera.
    filas = np.cos(310 * (y - .11 * np.sin(x * 3) - .012 * pliegue))
    copas = np.cos(180 * x + 23 * y + 3 * matas)
    olivos = smoothstep(.5, 1.7, filas + copas) * smoothstep(-.2, .2, pliegue)
    bruma, lado, roca = np.zeros((3, *pliegue.shape), F32)
    techo = np.zeros_like(x)
    for i, puntos in enumerate(CRESTAS):
        altura = np.interp(x, *zip(*puntos)).astype(F32)
        altura += .073 * r.fbm(x * 6, i + .31, 5, .56) + .006 * r.perlin(x * 79, i + .8)
        if i >= 2:  # manchas de bosque con copas desiguales sobre el perfil
            altura += .045 * np.maximum(0, r.perlin(x * 15, i)) * (.9 + r.perlin(x * 91, i))
        altura *= smoothstep(-1.43, -1.12, x)
        techo = np.maximum(techo, altura)
        bajo = altura - y
        peso = np.clip(.5 + bajo * escala, 0, 1)
        # La calima se concentra en el fondo de cada valle, entre dos crestas.
        valle = smoothstep(.03, (.53, .42, .31, .19)[i], bajo + .065 * pliegue)
        aire = (.50, .37, .26, .21)[i] + (.31, .29, .20, .09)[i] * valle
        mineral = (1, .84, .25, .04)[i] * (1 - .78 * valle)
        bosque = (matas - .5 * olivos) * (.03, .055, .12, .14)[i]
        aire += .10 * pliegue - .09 * piedra + bosque
        normal = np.clip(.51 * cara + .75 * pliegue + .15 * grano, -1, 1)
        pendiente = np.gradient(altura) * escala
        normal -= .39 * np.clip(pendiente, -1, 1)
        normal *= (.95, .63, .18, .07)[i] * (1 - .7 * valle)
        if estilo.VIVA and i >= 2:
            arbol = _arboledas((y[0] - altura) * escala + .5, len(y), escala, i)
            arbol *= smoothstep(0., .023, techo - y)
            peso = np.maximum(peso, arbol)
            aire *= 1 - .58 * arbol
            mineral *= 1 - arbol
            normal *= 1 - arbol
        bruma += peso * (np.clip(aire, .04, .9) - bruma)
        lado += peso * (normal - lado)
        roca += peso * (mineral - roca)
    return techo, bruma, lado, roca


def montar(c):
    """Modifica únicamente la vista privada de los mapas, nunca los archivos originales."""
    if not c.tiene("dia_lejos"):
        return
    mapa = c.dia_lejos
    if mapa.shape[-1] != 4:
        return
    perfil = c.perfil - c.y0
    monte = mapa[..., 3] > .05
    altos = np.where(monte.any(axis=0), perfil - monte.argmax(axis=0), 0)
    centro = int(altos.argmax())
    escala = float(altos[centro])
    if escala < 60:
        return
    xa = max(0, int(centro - 1.5 * escala))
    xb = min(c.W, int(centro + 1.45 * escala))
    xs = slice(xa, xb)
    ya = max(0, int(perfil[xs].min() - 1.13 * escala))
    yb = min(mapa.shape[0], int(perfil[xs].max() + .15 * escala))
    ys = slice(ya, yb)
    x = (np.arange(xa, xb, dtype=F32) - centro) / escala
    y = (perfil[xs] - np.arange(ya, yb, dtype=F32)[:, None] - .5) / escala
    techo, bruma, lado, roca = _relieve(x, y, escala)
    zona = mapa[ys, xs]
    cielo = slice(c.y0 + ya, c.y0 + yb)
    fondo = c.visible_fondo[cielo, xs]
    # Lo que ocupan el cielo y las colinas juntos excluye la valla y el prado.
    libre = fondo.astype(F32) + zona[..., 0]
    cubre = np.clip((techo - y) * escala + .5, 0, 1)
    nuevo = np.maximum(zona[..., 0], libre * cubre)
    cambio = np.maximum(0, nuevo - zona[..., 0])
    for vis in (c.visible, c.visible_fondo):
        parte = vis[cielo, xs]
        parte[:] = np.maximum(0, parte - cambio)
    mezcla = smoothstep(-1.46, -1.22, x) * smoothstep(-.14, -.05, y)
    zona[..., 0] = nuevo
    for canal, valor in enumerate((bruma, lado, roca), 1):
        zona[..., canal] += mezcla * (valor * nuevo - zona[..., canal])
    # Tras subirlo a la GPU se descarta dia_lejos. Solo guardamos el recorte
    # para reconstruirlo si la luz vuelve a NumPy.
    c.sierra = (ys, xs, zona.copy())
    c.espigas = espigas(c)


def espigas(c):
    """Máscara de espigas para la luz rasante, recortada después con el suelo y sus sombras."""
    import cairo
    rng = np.random.default_rng(772)
    alto = c.H - c.y0
    ancho = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, c.W)
    a = np.zeros((alto, ancho), np.uint8)
    superficie = cairo.ImageSurface.create_for_data(a, cairo.FORMAT_A8, c.W, alto, ancho)
    ctx = cairo.Context(superficie)
    k = float(c.k)
    for x, prof, fuerza in rng.random((int(c.W / k * .54), 3)):
        x *= c.W
        d = 5 + 115 * prof ** 2
        y = float(c.cupula[int(x)]) - c.y0 + d * k
        largo = (3 + .095 * d) * k
        inclina = rng.uniform(-.48, .25)
        ctx.set_source_rgba(1, 1, 1, (.25 + .73 * fuerza) * (1 - prof ** 3))
        for dx, dy, h, curva in rng.random((10, 4)):
            u = x + (dx - .5) * largo * 3.2
            v = y + (dy - .5) * largo
            l = largo * (.42 + h)
            b = l * (inclina + .75 * (curva - .5))
            ctx.move_to(u, v)
            ctx.rel_curve_to(.18 * b, -.43 * l, .48 * b, -.8 * l, b, -l)
            ctx.rel_line_to(.95 * k - b, l)
            ctx.fill()
    superficie.flush()
    return a[:, :c.W]
