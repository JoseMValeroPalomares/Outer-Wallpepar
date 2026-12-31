"""El color de la letra (K9 ter): sale de la escena que hay detrás, en cada momento, y no de una tabla de horas.

- El texto toma el tinte del aire (el horizonte: azul claro de día, melocotón al ponerse el Sol, lavanda en la hora azul,
  plata con nubes) y, de noche, el de la luz de la Luna y las estrellas.
- El resplandor de la palabra que suena toma el de la fuente de luz: el Sol de día y, de noche, la estrella del ciclo.
- La sombra es el mismo cielo, oscurecido, y pesa más cuanto más claro es lo que hay detrás (nubes, mediodía).
Todo se ajusta en OKLCH: el tono y la saturación vienen de la escena; la claridad la fija el contraste."""
from collections import namedtuple

import numpy as np

F32 = np.float32
NOCHE = np.array([.012, .016, .032], F32)  # lo que pinta awww detrás, sin velo
PLATA = np.array([.60, .74, 1.], F32)  # la luz de la noche
LUMA = np.array([.2126, .7152, .0722], F32)
Tono = namedtuple("Tono", "texto brillo sombra peso fondo")  # tres colores RGB, el peso de la sombra y lo que hay detrás

_M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                [.0883024619, .2817188376, .6299787005]])
_M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                [.0259040371, .7827717662, -.8086757660]])
_I1, _I2 = np.linalg.inv(_M1), np.linalg.inv(_M2)


def lineal(rgb):
    rgb = np.clip(np.asarray(rgb, np.float64), 0, 1)
    return np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)


def a_oklab(rgb):
    return _M2 @ np.cbrt(_M1 @ lineal(rgb))


def de_oklab(L, a, b):
    """A sRGB. Si el color no cabe en la pantalla, pierde saturación, nunca tono."""
    for k in np.linspace(1., 0., 21):
        lin = _I1 @ (_I2 @ np.array([L, a*k, b*k]))**3
        if lin.min() >= -1e-4 and lin.max() <= 1.0001:
            break
    lin = np.clip(lin, 0, 1)
    return np.where(lin <= .0031308, lin*12.92, 1.055*lin**(1/2.4)-.055).astype(F32)


def con_claridad(rgb, L, croma_min, croma_max, fuerza=1.):
    """El tono de rgb con esa claridad y la saturación entre esos límites (un gris sigue siendo gris)."""
    lab = a_oklab(rgb)
    c = float(np.hypot(lab[1], lab[2]))
    if c < 1e-4:
        return de_oklab(L, 0., 0.)
    # lo casi gris no se colorea: el mínimo entra poco a poco
    objetivo = np.clip(c*fuerza, croma_min*min(1., c/.03), croma_max)
    return de_oklab(L, lab[1]/c*objetivo, lab[2]/c*objetivo)


def contraste(a, b):
    la, lb = float(lineal(a) @ LUMA), float(lineal(b) @ LUMA)
    return (max(la, lb)+.05)/(min(la, lb)+.05)


def detras(mundo, x, y, w, h):
    """(color medio de lo que hay detrás de ese rectángulo, cuánto tapan las nubes): la noche, el velo del cielo y las nubes."""
    cielo = mundo.cielo
    op = float(cielo.opacidad)
    fondo = NOCHE*(1-op)
    if cielo.rgb is not None and op > .004:
        q = cielo.q_rgb
        trozo = cielo.rgb[max(0, int(y//q)):int((y+h)//q)+1, max(0, int(x//q)):int((x+w)//q)+1]
        if trozo.size:
            fondo = fondo+trozo.reshape(-1, 3).mean(axis=0)*op
    try:
        xs, ys = np.meshgrid(np.linspace(x, x+w, 12), np.linspace(y, y+h, 6))
        nubes = float(mundo.nubes_r.tapa(xs, ys).mean())
    except (AttributeError, IndexError, TypeError, ValueError):
        nubes = 0.
    if nubes > 0:
        claro = np.full(3, .03+1.1*op*float(fondo @ LUMA), F32)  # (las nubes de esta escena: grises, algo más claras que su cielo)
        fondo = fondo*(1-nubes)+claro*nubes
    return np.clip(fondo, 0, 1).astype(F32), nubes


def de_la_escena(mundo, x, y, w, h, estrella=None):
    """El Tono de ahora. estrella: el color de la estrella del ciclo (la luz de la noche)."""
    import cielofisico as cf
    op = float(mundo.cielo.opacidad)*(1-.9*float(getattr(mundo, "ecl", 0.)))
    aire = np.asarray(mundo.cielo.color_horizonte, F32)
    aire = aire/max(float(aire.max()), 1e-3) if op > .004 else PLATA
    # con el Sol bajo o ya puesto el horizonte manda mientras tenga color; de noche, la plata
    peso = float(np.clip((op-.15)/.55, 0., 1.))
    aire = PLATA*(1-peso)+aire*peso
    noche = np.array([1., .80, .52], F32) if estrella is None else np.clip(np.asarray(estrella, F32)[:3], 0, 1)
    sol = np.asarray(cf.color_sol(max(float(mundo.sa), -1.)), F32)
    luz = noche*(1-peso)+sol*peso
    fondo, nubes = detras(mundo, x, y, w, h)
    # con nubes el cielo pierde el color, y el texto con él: queda un marfil suave, la luz del Sol que las atraviesa
    gris = nubes*peso
    aire = aire*(1-gris)+np.array([1., .93, .80], F32)*gris
    claridad = float(lineal(fondo) @ LUMA)
    texto = con_claridad(aire, .935, .045, .085)
    brillo = con_claridad(luz, .84, .07, .15)
    sombra = con_claridad(fondo, .15+.10*min(1., claridad/.3), .02, .06)
    return Tono(texto, brillo, sombra, float(np.interp(claridad, [.0, .05, .2, .45], [.30, .42, .66, .95])), fondo)


NEUTRO = Tono(con_claridad(PLATA, .935, .045, .085), con_claridad((1., .80, .52), .84, .07, .15),
              np.array([.029, .045, .10], F32), .4, NOCHE)


def distinto(a, b, umbral=.012):
    return a is None or b is None or max(float(np.abs(x-y).max()) for x, y in zip(a[:3], b[:3])) > umbral
