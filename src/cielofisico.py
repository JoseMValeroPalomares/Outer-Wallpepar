"""
Luz realista con el ciclo de día y noche (bloque 2): todo continuo con la posición real del Sol en el lugar (Jaén).

- Cielo: modelo de Preetham (dispersión de Rayleigh y Mie con turbidez) para el día y la hora dorada, y un modelo propio
  para los crepúsculos (astronómico, náutico, civil, hora azul): resplandor del lado del Sol, cinturón de Venus rosa y
  sombra de la Tierra azul del lado contrario. Se pinta encima del cielo de awww con transparencia: al amanecer las
  estrellas se apagan solas (primero las débiles: la luz del cielo las supera) y de día no se ven.
- El Sol real: grande, anaranjado y achatado cerca del horizonte; blanco y con resplandor arriba. Tras la loma, oculto.
- La luz del día ilumina el paisaje con su color y su dirección (mapas de generate.py: un sol desde el este, el oeste
  y arriba, con sombras) y una luz ambiente del color del cielo. Al amanecer y al atardecer, siluetas a contraluz.
- Los detalles ocultos (frase, espiral, constelaciones, órbitas, la constelación del conocimiento) siguen en su nivel
  de contraste (3–8 % de luminancia) a cualquier hora: de noche algo más claros que el cielo; de día, más oscuros.
- La exposición del día se ajusta con BRILLO_MAXIMO_DIA y SATURACION_DIA (generate.py o ajustes.toml [mundo]).
- La Vía Láctea, en su sitio real para la hora y la estación (coordenadas galácticas de cada píxel del cielo).
"""

import functools
import math
import threading
import time

import numpy as np

import cielo as cl
import escena
import estilo
import generate as g
import gl
import gpu
import hilos
from generate import F32, smoothstep, ss


def mirada(c, X, Y):
    """Píxeles → (altura, acimut) en grados: la inversa de mundo.a_pantalla (escena.py)."""
    return escena.mirada(c, X, Y)


# ─────────────────────────── el color del cielo ───────────────────────────


def _coef_preetham(T):
    return dict(Y=(0.1787 * T - 1.4630, -0.3554 * T + 0.4275, -0.0227 * T + 5.3251, 0.1206 * T - 2.5771, -0.0670 * T + 0.3703),
                x=(-0.0193 * T - 0.2592, -0.0665 * T + 0.0008, -0.0004 * T + 0.2125, -0.0641 * T - 0.8989, -0.0033 * T + 0.0452),
                y=(-0.0167 * T - 0.2608, -0.0950 * T + 0.0092, -0.0079 * T + 0.2102, -0.0441 * T - 1.6537, -0.0109 * T + 0.0529))


def _preetham(theta, gamma, theta_s, T=3.0):
    """Preetham, Shirley y Smits (1999): luminancia relativa y cromaticidad (x, y) del cielo despejado."""
    cs = _coef_preetham(T)

    def F(c_, th, ga):
        A, B, C, D, E = c_
        return (1 + A * np.exp(B / np.maximum(np.cos(th), 0.02))) * (1 + C * np.exp(D * ga) + E * np.cos(ga) ** 2)
    ts = theta_s
    xz = (T * T * (0.00166 * ts**3 - 0.00375 * ts**2 + 0.00209 * ts) + T * (-0.02903 * ts**3 + 0.06377 * ts**2 - 0.03202 * ts + 0.00394)
          + (0.11693 * ts**3 - 0.21196 * ts**2 + 0.06052 * ts + 0.25886))
    yz = (T * T * (0.00275 * ts**3 - 0.00610 * ts**2 + 0.00317 * ts) + T * (-0.04214 * ts**3 + 0.08970 * ts**2 - 0.04153 * ts + 0.00516)
          + (0.15346 * ts**3 - 0.26756 * ts**2 + 0.06670 * ts + 0.26688))
    Yr = F(cs["Y"], theta, gamma) / F(cs["Y"], 0.0, ts)
    x = xz * F(cs["x"], theta, gamma) / F(cs["x"], 0.0, ts)
    y = yz * F(cs["y"], theta, gamma) / F(cs["y"], 0.0, ts)
    return Yr, x, y


LUMA = np.array((0.2126, 0.7152, 0.0722), F32)


def _n(c):
    """Un color con luminancia 1 (para multiplicarlo después por el brillo que toque)."""
    c = np.asarray(c, F32)
    return c / float(c @ LUMA)


def _tramos(h, puntos):
    return float(np.interp(h, [p[0] for p in puntos], [p[1] for p in puntos]))


# Luminancia del cénit (relativa a la de un mediodía de verano) según la altura del Sol, de la noche cerrada al
# mediodía. Crepúsculo astronómico −18…−12, náutico −12…−6, civil −6…−0,83: a −3,6° (las 07:55 en Jaén a finales de
# noviembre) el cielo ya es claro. Con el Sol a 30° (mediodía de invierno en Jaén) un 10 % menos que a 75° (verano).
BRILLO_REL = [(-18, 0.0), (-15, 0.04), (-12, 0.14), (-9, 0.30), (-6, 0.52), (-4.5, 0.62), (-3, 0.70), (-1.5, 0.76),
              (0, 0.80), (2, 0.83), (5, 0.85), (10, 0.87), (20, 0.89), (30, 0.90), (45, 0.95), (60, 0.98), (80, 1.0)]
# Cuánto tapa el cielo iluminado la noche de awww: las estrellas se apagan por brillo (primero las débiles; a −3° solo
# quedan las más brillantes).
OPACIDAD = [(-18, 0.0), (-15, 0.12), (-12, 0.38), (-9, 0.66), (-6, 0.84), (-4.5, 0.89), (-3, 0.925), (-1.5, 0.945),
            (0, 0.955), (3, 0.965), (8, 0.975), (15, 0.98)]


def ajustes_luz(cfg=None):
    """(brillo máximo del día, saturación): generate.py, o ajustes.toml [mundo] si lo dice."""
    cfg = cfg or {}
    return float(cfg.get("brillo_maximo_dia", g.BRILLO_MAXIMO_DIA)), float(cfg.get("saturacion_dia", g.SATURACION_DIA))


def brillo_cielo(h_s, brillo_max=None):
    """Luminancia del cénit (0–1, en pantalla) según la altura del Sol."""
    return _tramos(h_s, BRILLO_REL) * (g.BRILLO_MAXIMO_DIA if brillo_max is None else brillo_max)


def opacidad_cielo(h_s):
    """Cuánto tapa el cielo iluminado lo que pinta awww (estrellas, la noche): 0 de noche … casi 1 de día."""
    return _tramos(h_s, OPACIDAD)


AZUL_ZENIT = _n((0.20, 0.39, 0.80))  # día: azul intenso arriba…
CALIMA = _n((0.62, 0.74, 0.92))  # …y más claro hacia el horizonte (nunca rosa a mediodía)
BLANCO_SOL = _n((1.0, 0.96, 0.88))
MALVA = _n((.36, .29, .56) if estilo.SIERRA else (0.56, 0.42, 0.55))  # atardecer: malva arriba…
if estilo.VIVA:
    MALVA = _n((.30, .27, .49)) * F32(.78)
    AZUL_ZENIT = _n((.19, .40, .78))
    CALIMA = _n((.65, .78, .94))
MELOCOTON = _n((1.0, 0.60, 0.44))  # …melocotón y naranja abajo…
ORO = _n((1.0, 0.74, 0.38))  # …y dorado junto al Sol
ROSADO = _n((0.86, 0.56, 0.64))
AZUL_HORA = _n((0.20, 0.25, 0.56))  # hora azul: azul violáceo arriba, lavanda abajo
LAVANDA = _n((0.56, 0.48, 0.70))
NARANJA_ROSA = _n((1.0, 0.56, 0.42))
INDIGO = _n((0.14, 0.12, 0.34))  # anochecer: índigo y violeta, con un resto rojizo en el horizonte
VIOLETA = _n((0.34, 0.20, 0.44))
ROJIZO = _n((0.80, 0.26, 0.22))
GRIS_NUBE = _n((0.62, 0.64, 0.68))


def pesos_luz(h_s):
    """Cuánto de cada momento hay con el Sol a h_s: (anochecer, hora azul, atardecer, día). Suman 1."""
    hs = [-14, -10, -7, -5, -3, -1, 1, 3, 6, 10]
    an = np.interp(h_s, hs, [1, 1, 0.6, 0, 0, 0, 0, 0, 0, 0])
    az = np.interp(h_s, hs, [0, 0, 0.4, 1, 0.8, 0, 0, 0, 0, 0])
    at = np.interp(h_s, hs, [0, 0, 0, 0, 0.2, 1, 1, 0.7, 0.3, 0])
    di = np.interp(h_s, hs, [0, 0, 0, 0, 0, 0, 0, 0.3, 0.7, 1])
    t = an + az + at + di
    return an / t, az / t, at / t, di / t


def saturar(rgb, sat):
    lum = (rgb @ LUMA)[..., None]
    return lum + (rgb - lum) * F32(sat)


def luz_rasante(h_s, az_s, cubierto, activa):
    """Paleta común a NumPy y al shader. El este queda a la izquierda y el oeste a la derecha."""
    peso = .91 * ss(-6, -2.5, h_s) * (1 - ss(3, 12, h_s)) * (1 - ss(.12, .95, cubierto))
    if not activa or not estilo.LUMBRE or not peso:
        return None
    alba = ss(-.45, .45, math.sin(math.radians(az_s)))
    dia = ss(-4.5, 2, h_s)

    def tono(azul, mañana, tarde):
        return np.array([(1 - dia)*u + dia*(alba*v + (1 - alba)*w)
                         for u, v, w in zip(azul, mañana, tarde)], F32)

    alto = tono((.12, .14, .31), (.205, .385, .61), (.17, .18, .37))
    medio = tono((.49, .31, .46), (.705, .646, .72), (.79, .365, .415))
    bajo = tono((.92, .32, .22), (.99, .619, .409), (.99, .50, .245))
    return (peso, dia, max(0., -h_s)), alto, medio, bajo


def crepusculo(rgb, alt, daz, gamma, paleta):
    """La primera luz se abre hacia el este. Enfrente, la sombra terrestre sube bajo una banda rosa."""
    (peso, dia, profundidad), alto, medio, bajo = paleta

    def campana(x):
        return np.exp(-x*x)[..., None]

    lado = campana(daz / 88.)
    frente = campana((180 - daz) / 58.)
    velo = campana(alt / (20 + 10*dia)) * (.67 + .33*lado)
    orilla = campana(alt / (6 + 6*dia)) * (.27 + .73*lado)
    col = alto + (medio - alto)*velo
    col += (bajo - col)*orilla
    col += campana(gamma / .185) * np.array((.09, .19, .115), F32)
    arco = 5 + 2.2*profundidad
    col += frente * campana((alt - arco) / 5.5) * np.array((.23, .082, .055), F32)
    sombra = frente * campana(alt / (.62*arco)) * (1 - .73*dia)
    col += (np.array((.225, .25, .415), F32) - col)*sombra
    return rgb + (col * F32(3.35) - rgb) * F32(peso)


def color_cielo(alt, az, h_s, az_s, turbidez=3.0, brillo_max=None, sat=None, cubierto=0.0, info=None, paleta=None):
    """RGB (pantalla, sin premultiplicar) de cada dirección del cielo para el Sol a (h_s, az_s). Todo depende de la
    altura real del Sol, nunca de la hora del reloj: día, atardecer (o amanecer), hora azul y anochecer se funden.
    info (dict): ahí se deja «plano», la mediana de la luminancia antes de cubrir (el shader del cielo la necesita)."""
    bm, s_ = ajustes_luz()
    bm = bm if brillo_max is None else brillo_max
    sat = s_ if sat is None else sat
    B = brillo_cielo(h_s, bm)
    alt_c = np.clip(alt, 0.0, 89.0)
    ra, raz = np.radians(alt_c), np.radians(az)
    rs, rzs = np.radians(max(h_s, -0.5)), np.radians(az_s)
    cosg = np.sin(ra) * np.sin(rs) + np.cos(ra) * np.cos(rs) * np.cos(raz - rzs)
    gamma = np.arccos(np.clip(cosg, -1, 1))
    daz = np.abs((az - az_s + 180) % 360 - 180)  # distancia en acimut al Sol
    lado = np.exp(-(daz / 70.0) ** 2)[..., None]  # del lado del Sol
    w_an, w_az, w_at, w_di = pesos_luz(h_s)
    rgb = np.zeros(alt.shape + (3,), F32)

    def degradado(arriba, abajo, escala):
        t = np.exp(-alt_c / escala)[..., None]
        return arriba * (1 - t) + abajo * t, t

    if w_di > 0:  # día: la forma del brillo, de Preetham (más claro junto al Sol y en el horizonte)
        Yr, _, _ = _preetham(np.radians(90 - alt_c), gamma, np.radians(90 - max(h_s, 0.5)), turbidez)
        Yr = np.clip(Yr, 0, 12)
        col, t = degradado(AZUL_ZENIT, CALIMA, 18.0)
        rel = (1 + 0.45 * (1 - np.exp(-np.clip(Yr - 1, 0, None) / 1.5)) - 0.2 * np.clip(1 - Yr, 0, 1))[..., None] * (1 + 0.75 * t)
        cerca = np.exp(-(gamma / 0.22) ** 2)[..., None]
        col = col * (1 - 0.4 * cerca) + BLANCO_SOL * (0.4 * cerca)
        rgb += F32(w_di) * col * rel
    if w_at > 0:  # atardecer: malva arriba, melocotón abajo, dorado junto al Sol; enfrente, rosado
        col, t = degradado(MALVA, MELOCOTON, 40.0)
        enfrente = 1 - lado
        col = col * (1 - 0.35 * t * enfrente) + ROSADO * (0.35 * t * enfrente)
        lado_ancho = np.exp(-(daz / 110.0) ** 2)[..., None]
        brillo_sol = 1.6 * np.exp(-alt_c / 14.0)[..., None] * lado_ancho + 1.4 * np.exp(-(gamma / 0.22) ** 2)[..., None]
        if estilo.VIVA:
            # Franja rosa bajo el índigo. Evitar que el halo queme el disco del Sol.
            col += (t * (1 - t)) * np.array((.94, .35, .50), F32)
            brillo_sol *= .78
        col = col * (1 + 0.55 * t) + ORO * brillo_sol
        rgb += F32(w_at) * col
    if w_az > 0:  # hora azul
        col, t = degradado(AZUL_HORA, LAVANDA, 20.0)
        col = col * (1 + 0.4 * t) + NARANJA_ROSA * (1.4 * np.exp(-alt_c / 6.0)[..., None] * lado)
        rgb += F32(w_az) * col
    if w_an > 0:  # anochecer
        col, t = degradado(INDIGO, VIOLETA, 30.0)
        ancho = np.exp(-(daz / 120.0) ** 2)[..., None]
        col = col * (1 + 0.8 * t) + ROJIZO * (2.4 * np.exp(-alt_c / 5.0)[..., None] * ancho)
        rgb += F32(w_an) * col
    if paleta is not None:
        rgb = crepusculo(rgb, alt_c, daz, gamma, paleta)
    rgb = rgb * F32(B)
    rgb = saturar(rgb, 1 + (sat - 1) * w_di)
    if info is not None:
        info["plano"] = float(np.median(rgb @ LUMA)) if rgb.size else 0.0
    if cubierto > 0:  # cubierto: gris, plano y más oscuro (la forma del cielo apenas se nota)
        lum = (rgb @ LUMA)[..., None]
        plano = float(np.median(lum)) if lum.size else 0.0
        gris = GRIS_NUBE * (0.4 * lum + 0.6 * plano) * F32(0.75)
        rgb = rgb * F32(1 - 0.85 * cubierto) + gris * F32(0.85 * cubierto)
    return np.clip(rgb, 0, 1).astype(F32)


ESPERA_FALLO = 30.0  # s hasta volver a intentar un cálculo que ha fallado
EN_HILO = True  # las fotos de prueba lo apagan: así cada foto sale exacta


def _plano2d(a):
    a = np.asarray(a)
    return a[..., 0] if a.ndim == 3 else a


def preludio_cielo():
    """Las constantes de color (las mismas que usa numpy) y la geometría de la escena, para shaders/cielo.frag."""
    v = lambda c: "vec3({:.6f}, {:.6f}, {:.6f})".format(*map(float, c))  # noqa: E731
    cols = dict(AZUL_ZENIT=AZUL_ZENIT, CALIMA=CALIMA, BLANCO_SOL=BLANCO_SOL, MALVA=MALVA, MELOCOTON=MELOCOTON, ORO=ORO,
                ROSADO=ROSADO, AZUL_HORA=AZUL_HORA, LAVANDA=LAVANDA, NARANJA_ROSA=NARANJA_ROSA, INDIGO=INDIGO,
                VIOLETA=VIOLETA, ROJIZO=ROJIZO, GRIS_NUBE=GRIS_NUBE, LUMA=LUMA)
    return estilo.GLSL + "".join(f"const vec3 {n} = {v(c)};\n" for n, c in cols.items()) + escena.glsl()


def rehacer_aparte(obj, salto, calcular):
    """Lo caro que depende del Sol (el cielo, la luz del paisaje), en otro hilo: mientras se calcula, se sigue viendo lo
    de antes (el Sol se mueve ~0,25° por minuto: un par de segundos de retraso no se notan) y el fotograma no da un
    tirón de 100–300 ms. Se calcula aquí mismo la primera vez y cuando hay un salto (salto=True: pruebas a otra hora,
    vuelta del bloqueo…), para que nunca se vea algo de otra hora. calcular() deja el resultado en obj (de una vez)."""
    hilo = getattr(obj, "_hilo", None)
    if salto or not EN_HILO:
        if hilo is not None:
            hilo.join()
        calcular()
        return
    if hilo is not None and hilo.is_alive():
        return  # ya se está rehaciendo; cuando acabe, si la clave sigue distinta, se pide otra vez
    falla = getattr(obj, "_falla", None)  # (qué, cuándo) de la última vez, si falló
    if falla is not None and time.monotonic() - falla[1] < ESPERA_FALLO:
        return

    def trabajar():
        try:
            calcular()
            obj._falla = None
        except Exception as e:  # nunca tumbar la capa por la luz: se queda la de antes
            que = f"{type(e).__name__}: {e}"
            if falla is None or falla[0] != que:  # (cada error, una vez)
                print(f"{type(obj).__name__}: {que}", flush=True)
            obj._falla = (que, time.monotonic())

    obj._hilo = threading.Thread(target=trabajar, daemon=True)
    obj._hilo.start()


def gran_salto(obj, h_s, az_s):
    """Si el Sol ha saltado (más de lo que se mueve en unos minutos): entonces se rehace sin esperar."""
    ant = getattr(obj, "_sol_ant", None)
    obj._sol_ant = (h_s, az_s)
    return ant is None or abs(h_s - ant[0]) > 1.5 or abs((az_s - ant[1] + 180) % 360 - 180) > 3


def muestrear(arr, q, y0, y1, x0, x1):
    """Bilineal de una rejilla a 1/q (centros en q·i + q/2) en los píxeles [y0, y1) × [x0, x1)."""
    h_, w_ = arr.shape[:2]
    fy = np.clip((np.arange(y0, y1, dtype=F32) + 0.5) / q - 0.5, 0, h_ - 1)
    fx = np.clip((np.arange(x0, x1, dtype=F32) + 0.5) / q - 0.5, 0, w_ - 1)
    iy, ix = np.floor(fy).astype(int), np.floor(fx).astype(int)
    iy1, ix1 = np.minimum(iy + 1, h_ - 1), np.minimum(ix + 1, w_ - 1)
    wy, wx = (fy - iy)[:, None], (fx - ix)[None, :]
    filas = arr[iy] * (1 - wy) + arr[iy1] * wy
    return (filas[:, ix] * (1 - wx) + filas[:, ix1] * wx).astype(F32)


def subir(arr, q, y0, y1, w):
    """Bilineal de una rejilla a 1/q (centros en q·i + q/2) a píxeles [y0, y1) × [0, w): igual que escala GTK."""
    h_, w_ = arr.shape[:2]
    fy = np.clip((np.arange(y0, y1, dtype=F32) + 0.5) / q - 0.5, 0, h_ - 1)
    fx = np.clip((np.arange(w, dtype=F32) + 0.5) / q - 0.5, 0, w_ - 1)
    iy, ix = np.floor(fy).astype(int), np.floor(fx).astype(int)
    iy1, ix1 = np.minimum(iy + 1, h_ - 1), np.minimum(ix + 1, w_ - 1)
    wy, wx = (fy - iy)[:, None, None], (fx - ix)[None, :, None]
    filas = arr[iy] * (1 - wy) + arr[iy1] * wy
    return (filas[:, ix] * (1 - wx) + filas[:, ix1] * wx).astype(F32)


class CieloFisico:
    """El cielo iluminado sobre el de awww (con transparencia). El color, en una rejilla a 1/4 (es suave); la máscara
    del cielo, a resolución completa donde hay siluetas (árboles, lomas, la hoguera), para que sus bordes sigan nítidos.
    Encima de la hoguera no deja hueco: de día, las llamas las pone LlamasDia."""
    Q = 4

    polvo = 0.0  # (L4) 0…1: el polvo del Sáhara tiñe la luz que da el cielo (lo lejano, el humo, el suelo)

    def _tenir(self, rgb):
        if not self.polvo:
            return rgb
        import clima
        rgb = np.asarray(rgb, F32)
        return rgb * F32(1 - 0.85 * self.polvo) + clima.Polvo.OCRE * F32(float(rgb.max()) * 0.85 * self.polvo)

    color_zenit = property(lambda self: self._tenir(self._zenit), lambda self, v: setattr(self, "_zenit", v))
    color_horizonte = property(lambda self: self._tenir(self._horizonte), lambda self, v: setattr(self, "_horizonte", v))

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        q = self.Q
        self.w, self.h = c.W // q + 1, c.H // q + 1
        self.cache = None
        self.cubierto = 0.0  # 0 despejado … 1 cubierto (las nubes reales bajas y medias)
        self.rgb = None  # el color de ahora (rejilla 1/4), para lo oculto y la luz ambiente
        self.brillo = 0.0  # brillo del cénit
        self.opacidad = 0.0
        self.color_zenit = np.zeros(3, F32)
        self.color_horizonte = np.zeros(3, F32)

    @functools.cached_property
    def _rejilla(self):
        """(altura, acimut, cielo, y_corte, máscara de abajo): solo para numpy (R4: 16 MB que la GPU no usa)."""
        c, q = self.c, self.Q
        yy, xx = np.mgrid[0 : self.h, 0 : self.w].astype(F32)
        alt, az = mirada(c, xx * q + q / 2, yy * q + q / 2)
        vis = _plano2d(c.visible_fondo)
        filas = np.nonzero([(np.asarray(f, F32) < 0.999).any() for f in vis])[0]
        y_corte = max(0, (int(filas.min()) - 8) // q * q) if len(filas) else c.H  # de aquí abajo, a resolución completa
        return alt, az, cl.visible_media(c, q), y_corte, np.asarray(vis[y_corte:], np.float16)

    def sprites(self, h_s, az_s, eclipse=0.0, nivel=0.0):
        bm, sat = ajustes_luz(self.cfg)
        a = opacidad_cielo(h_s) * (1 - 0.95 * eclipse) * (1 - 0.35 * nivel * (1 - ss(-6, 2, h_s)))  # al contemplar, más noche
        self.opacidad = a
        self.rasante = 0.
        self.brillo = brillo_cielo(h_s, bm) * (1 - 0.95 * eclipse)
        if a < 0.004:
            self.cache = None
            return []
        cub = round(self.cubierto, 2)
        self.brillo *= 1 - 0.3 * cub
        con_gpu = gpu.activa("cielo")
        activa = self.cfg.get("crepusculos", True)
        paleta = luz_rasante(h_s, az_s, cub, activa)
        if paleta:
            self.rasante = paleta[0][0]
        clave = (round(h_s, 1), round(az_s / 2), round(eclipse, 2), round(nivel, 1), bm, sat, cub, activa, con_gpu)
        salto = gran_salto(self, h_s, az_s)
        if self.cache is None or self.cache[0] != clave:
            rehacer_aparte(self, salto or self.cache is None or clave[-2:] != self.cache[0][-2:],
                           lambda: (self._rejilla_gpu if con_gpu else self._calcular)(clave, h_s, az_s, eclipse, a, bm, sat, cub, paleta))
        if con_gpu and self.cache is not None:
            try:
                return [self._pintar_gpu(h_s, az_s, eclipse, a, bm, sat, cub, paleta)]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy, ya mismo)
                gpu.caer("cielo", e)
                return self.sprites(h_s, az_s, eclipse, nivel)
        return list(self.cache[1]) if self.cache is not None else []

    def _pintar_gpu(self, h_s, az_s, eclipse, a, bm, sat, cub, paleta=None):
        """El velo a tamaño real, por píxel, en la GPU (shaders/cielo.frag): lo mismo que _calcular, sin rejilla."""
        G, c = gpu.obtener(), self.c
        prog = G.programa("cielo", preludio_cielo())
        vis = G.visible_fondo(c)
        perfil = G.fija(("perfil", id(c)), lambda: np.asarray(c.perfil, F32)[None, :], filtro=gl.NEAREST)
        lz = G.lienzo(("cielo", id(c)), c.W, filas_cielo(c))  # (por debajo no hay cielo: transparente)
        T = float(self.cfg.get("turbidez", 3.0))
        cY = _coef_preetham(T)["Y"]
        ts = math.radians(90 - max(h_s, 0.5))
        A, B_, C, D, E = cY
        F0 = (1 + A * math.exp(B_ / max(1.0, 0.02))) * (1 + C * math.exp(D * ts) + E * math.cos(ts) ** 2)
        pesos = pesos_luz(h_s)
        brillo = brillo_cielo(h_s, bm)
        sat_ef = 1 + (sat - 1) * float(pesos[3])
        plano = getattr(self, "plano", 0.0)
        # el Sol en pasos de 0,01° (cada ~2,5 s): invisible, y GTK no importa una textura nueva en cada fotograma
        clave = (round(h_s, 2), round(az_s, 2), round(eclipse, 3), round(a, 3), round(cub, 3), round(plano, 3), bm, sat, T, paleta is not None)

        def poner(p):
            p.tex("visible", 0, vis)
            p.tex("perfil", 1, perfil)
            p.u("escena", c.W, c.H)
            p.u("proy", *escena.proyeccion(c))
            p.u("sol", math.radians(max(h_s, -0.5)), math.radians(az_s), az_s)
            p.u("pesos", *map(float, pesos))
            p.u("rasante", *(paleta[0] if paleta else (0., 0., 0.)))
            if paleta:
                for nombre, tono in zip(("alto", "medio", "bajo"), paleta[1:]):
                    p.u("tono_" + nombre, *map(float, tono))
            p.u("pY", np.asarray(cY, F32))
            p.u("F0", F0)
            p.u("brillo", brillo)
            p.u("sat_ef", sat_ef)
            p.u("cubierto", cub)
            p.u("plano", plano)
            p.u("eclipse_f", 1 - 0.95 * eclipse)
            p.u("alfa", a)

        s = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, clave))
        s.alto = c.H
        return s

    Q_GPU = 16

    def _rejilla_gpu(self, clave, h_s, az_s, eclipse, a, bm, sat, cub, paleta=None):
        """Con el velo en la GPU, solo lo que usan los demás: el color en una rejilla a 1/16 (lo oculto de día, la
        mediana del cubierto, el cénit) y el horizonte en su línea (la misma fila que _calcular)."""
        c, q = self.c, self.Q_GPU
        if not hasattr(self, "_g16"):
            w, h = c.W // q + 1, c.H // q + 1
            yy, xx = np.mgrid[0:h, 0:w].astype(F32)
            alt, az = mirada(c, xx * q + q / 2, yy * q + q / 2)
            cielo = cl.visible_media(c, q)
            q4 = self.Q
            Xh = np.arange(self.w, dtype=F32) * q4 + q4 / 2  # la misma fila que _calcular: 3 celdas de 4 px sobre el perfil, o la última
            fila = np.clip((np.asarray(c.perfil, F32)[np.clip(Xh.astype(int), 0, c.W - 1)] / q4 - 3).astype(int), 0, self.h - 1)
            alt_h, az_h = mirada(c, Xh, (fila * q4 + q4 / 2).astype(F32))
            self._g16 = (alt, az, cielo, alt_h[None, :], az_h[None, :])
        alt, az, cielo, alt_h, az_h = self._g16
        T = self.cfg.get("turbidez", 3.0)
        info = {}
        ecl = F32(1 - 0.95 * eclipse)
        rgb = color_cielo(alt, az, h_s, az_s, T, bm, sat, cub, info, paleta) * ecl
        arriba = cielo[: max(1, rgb.shape[0] // 8)] > 0.5
        zenit = rgb[: max(1, rgb.shape[0] // 8)][arriba].mean(axis=0) if arriba.any() else rgb.reshape(-1, 3).mean(axis=0)
        # el horizonte, con la mediana de la rejilla grande para el cubierto (no la de una sola fila)
        hz = color_cielo(alt_h, az_h, h_s, az_s, T, bm, sat, 0.0, paleta=paleta) * ecl
        if cub > 0:
            lum = (hz @ LUMA)[..., None]
            gris = GRIS_NUBE * (0.4 * lum + 0.6 * info["plano"]) * F32(0.75)
            hz = np.clip(hz * F32(1 - 0.85 * cub) + gris * F32(0.85 * cub), 0, 1)
        self.rgb, self.q_rgb, self.color_zenit, self.color_horizonte, self.plano = rgb, q, zenit, hz[0].mean(axis=0), info["plano"]
        self.cache = (clave, [])

    def _calcular(self, clave, h_s, az_s, eclipse, a, bm, sat, cub, paleta=None):
        q, c = self.Q, self.c
        info = {}
        alt, az, vis, y_corte, vis_abajo = self._rejilla
        rgb = color_cielo(alt, az, h_s, az_s, self.cfg.get("turbidez", 3.0), bm, sat, cub, info, paleta) * F32(1 - 0.95 * eclipse)
        arriba = vis[: max(1, self.h // 8)] > 0.5
        zenit = rgb[: max(1, self.h // 8)][arriba].mean(axis=0) if arriba.any() else rgb.reshape(-1, 3).mean(axis=0)
        fila_h = np.clip((np.asarray(c.perfil, F32)[np.clip(np.arange(self.w) * q + q // 2, 0, c.W - 1)] / q - 3).astype(int), 0, self.h - 1)
        horizonte = rgb[fila_h, np.arange(self.w)].mean(axis=0)
        hq = y_corte // q
        spr = []
        if hq > 0:  # arriba solo hay cielo: la rejilla tal cual (GTK la escala)
            al = np.full((hq, self.w), a, F32)
            spr.append(cl.Sprite(0, 0, cl.rgba((rgb[:hq] * al[..., None]).astype(F32), al), escala=q))
        if y_corte < c.H:  # abajo, la máscara nítida a resolución completa
            col = subir(rgb, q, y_corte, c.H, c.W)
            al = vis_abajo * F32(a)
            spr.append(cl.Sprite(0, y_corte, cl.rgba(col * al[..., None], al).astype(np.float16)))
        self.rgb, self.q_rgb, self.color_zenit, self.color_horizonte, self.plano = rgb, q, zenit, horizonte, info["plano"]
        self.cache = (clave, spr)

    def luminancia(self):
        """Luminancia de lo que se ve en cada celda de la rejilla (el velo sobre la noche de awww, ~0,03)."""
        if self.rgb is None or self.opacidad < 0.004:
            return None
        clave = (id(self.rgb), round(self.opacidad, 3))
        if getattr(self, "_lum", (None,))[0] != clave:
            self._lum = (clave, (self.rgb @ LUMA) * self.opacidad + 0.03 * (1 - self.opacidad))
        return self._lum[1]


class Sol:
    """El Sol real: tras la loma, oculto; cerca del horizonte, grande, anaranjado y achatado; arriba, blanco."""

    def __init__(self, c):
        self.c = c
        self.cache = None

    def sprites(self, h_s, az_s, eclipse=0.0, brillo_max=None, cubierto=0.0, rasante=0.):
        import mundo
        if h_s < -2.5:
            return []
        c, k = self.c, self.c.k
        bajo = 1 - ss(0, 12, h_s)
        col = tuple(np.array((1.0, 0.97, 0.9)) * (1 - bajo) + np.array((1.0, 0.5, 0.2)) * bajo)
        # El disco queda más claro que la luz que lo rodea, sin ensanchar el halo.
        disco_rgb = tuple(v + rasante*(u - v) for u, v in zip((1., 1., .83), col))
        R = (15 + 7 * bajo) * k
        # el disco se dibuja mucho mayor que el de verdad: se coloca por su borde de arriba, que toca el horizonte a la
        # hora oficial de salida y puesta (centro sin refracción a -0,833°: refracción + semidiámetro), y el terreno lo
        # tapa píxel a píxel (antes, por el centro: se paraba en -1° y podía asomar por delante de una ladera)
        x, y_borde = mundo.a_pantalla(c, h_s + ALT_PUESTA, az_s)
        y = y_borde + R * (1 - 0.18 * bajo)
        e = (g.BRILLO_MAXIMO_DIA if brillo_max is None else brillo_max) / 0.5  # el resplandor, con la exposición del día
        clave = (round(R, 1), tuple(round(v, 2) for v in disco_rgb), round(eclipse, 2), round(rasante, 2))
        if self.cache is None or self.cache[0] != clave:  # el disco: achatado por la refracción cerca del horizonte
            S = 3
            n = int(2 * R + 6)
            yy, xx = (np.mgrid[0 : n * S, 0 : n * S].astype(F32) + 0.5) / S - n / 2
            r = np.hypot(xx, yy / (1 - 0.18 * bajo))
            d = smoothstep(R + 0.6, R - 0.6, r) * (1 - 0.9 * eclipse)
            limbo = 0.75 + 0.25 * np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1))
            limbo += (1 - limbo) * (.79*rasante)
            rgb = (d * limbo)[..., None] * np.asarray(disco_rgb, F32)
            rgb = rgb.reshape(n, S, n, S, 3).mean(axis=(1, 3))
            al = d.reshape(n, S, n, S).mean(axis=(1, 3))
            self.cache = (clave, cl.rgba(rgb.astype(F32), al.astype(F32)), n)
        _, arr, n = self.cache
        # el Sol se mueve ~2 px por minuto: el resplandor se rehace solo al moverse un píxel (no en cada fotograma)
        e *= (1 - 0.6 * cubierto) * (1 - .63*rasante)
        clave_pos = (int(x), int(y), clave, round(e, 2))
        if getattr(self, "_pos", (None,))[0] != clave_pos:
            out = cl.limpiar([cl.punto(c, x, y, 200 * k, 0.035 * e * (1 - eclipse), col, tapar=True),  # el halo (bloom)
                              cl.punto(c, x, y, 70 * k, 0.12 * e * (1 - eclipse), col, tapar=True),
                              cl.punto(c, x, y, 26 * k, 0.3 * e * (1 - eclipse), col, tapar=True)])
            disco = tapar_disco(c, arr, int(x - n / 2), int(y - n / 2))
            if disco is not None:
                out.append(cl.Sprite(int(x - n / 2), int(y - n / 2), disco))
            self._pos = (clave_pos, out)
        return self._pos[1]


ALT_PUESTA = 0.833  # ° sobre el centro (sin refracción) del borde de arriba del Sol en el horizonte: salida y puesta oficiales


def tapar_disco(c, arr, x0, y0):
    """Un disco (Sol, Luna) en (x0, y0) con el terreno delante (cielo visible, sin los árboles: van encima): None si no
    asoma nada."""
    h, w = arr.shape[:2]
    ya, yb, xa, xb = max(y0, 0), min(y0 + h, c.H), max(x0, 0), min(x0 + w, c.W)
    if ya >= yb or xa >= xb:
        return None
    vis = np.zeros((h, w), F32)
    vis[ya - y0 : yb - y0, xa - x0 : xb - x0] = np.asarray(c.visible_fondo[ya:yb, xa:xb], F32).reshape(yb - ya, xb - xa, -1)[..., 0]
    if float((vis * arr[..., 3]).max()) < 0.15:  # (menos: un píxel al 2 % «asomaba» ~0,7 min antes de salir)
        return None
    return (arr * vis[..., None]).astype(F32) if float(vis.min()) < 0.999 else arr


# el color de la luz del Sol según su altura: rojizo al salir, dorado bajo, blanco cálido arriba (en invierno, a
# mediodía, más cálido que en verano)
COLOR_SOL = [(-1, (1.0, 0.45, 0.18)), (0, (1.0, 0.50, 0.22)), (2, (1.0, 0.60, 0.30)), (6, (1.0, 0.74, 0.46)),
             (12, (1.0, 0.85, 0.66)), (25, (1.0, 0.91, 0.79)), (45, (1.0, 0.95, 0.88)), (70, (1.0, 0.97, 0.93))]


def color_sol(h_s):
    return np.array([_tramos(h_s, [(h, c_[i]) for h, c_ in COLOR_SOL]) for i in range(3)], F32)


def _borrosa(a, r):
    """Desenfoque de caja (dos pasadas ≈ gaussiano) con sumas acumuladas: barato y sin scipy."""
    for eje in (0, 1):
        for _ in range(2):
            p = np.cumsum(np.pad(a, [(r + 1, r) if e == eje else (0, 0) for e in range(a.ndim)], mode="edge"), axis=eje, dtype=F32)
            n = a.shape[eje]
            a = (np.take(p, np.arange(2 * r + 1, 2 * r + 1 + n), axis=eje) - np.take(p, np.arange(n), axis=eje)) / (2 * r + 1)
    return a


MAPAS_LUZ = ("este", "oeste", "arriba", "ambiente", "suelo", "relieve", "lejos")

# El suelo con luz (fase E, docs/estilo.md §2): intenso y saturado, nunca negro; la cresta más clara que el primer plano.
# Solo el suelo: los objetos siguen con E (siluetas oscuras contra el cielo, con el contraste de lo oculto).
SUELO_E = dict(
    ganancia=8.0,  # la luz del Sol y del cielo sobre el suelo, frente a la de los objetos (E)
    hierba=(0.26, 0.36, 0.13),  # el color del suelo (albedo de la hierba)
    frio=(0.75, 1.0, 1.55),  # el tono de la sombra de abajo (luminancia ~1)
    noche=(0.085, 0.10, 0.19),  # el suelo de noche, en la cresta (añil); abajo, un 40 %
    lado=0.35,  # cuánto ilumina el Sol las caras del relieve que lo miran
    arriba=0.0,  # y las que miran al cielo (más que 0: el relieve se lee como ondas)
    abajo=0.36,  # la luz abajo (cerca) frente a la cresta
    frio_abajo=0.8,  # cuánto enfría la sombra de abajo
    caida=2.6,  # cómo cae la luz de la cresta hacia abajo (más: la sombra sube antes)
    incidencia=0.7,  # el Sol directo sobre el suelo con el Sol bajo (frente a 1 con el Sol alto)
    resplandor=1.5,  # con el Sol bajo, el suelo bajo él se enciende (dorado), más en la cresta
    resplandor_ancho=0.22,  # su ancho (fracción del ancho de la escena)
    rojizo=(1.0, 0.8, 0.7),  # el resplandor bajo el Sol, más rojizo que la luz directa
    bruma=0.92,  # las colinas lejanas: cuánto del color del cielo del horizonte toman (por su bruma)
    dorado=(0.39, 0.29, 0.13),  # el albedo de la hierba a contraluz rasante (seca, ocre): el Sol bajo y el resplandor
    dorado_alto=16.0,  # la altura del Sol (°) por debajo de la cual su luz directa empieza a dorar la hierba
    abajo_dorada=0.75, frio_dorada=0.3,  # la luz y el frío de abajo con el Sol bajo (la referencia: verde oscuro)
)
ALB_LUM = float(np.dot(g.SUELO_ALBEDO, (0.2126, 0.7152, 0.0722)))  # el albedo medio del mapa `suelo`


def luz_suelo(h_s, w_e, w_o, w_a):
    """Los uniformes del suelo de luz.frag (y de _calcular): (hierba, frio, noche, forma, dorado). Con el Sol bajo
    (docs/estilo.md §2, hora dorada), su luz directa dora la hierba (ocre, no verde) y abajo hay algo más de luz y
    menos frío."""
    S = SUELO_E
    ws = max(1e-3, w_e + w_o + w_a)
    lado = (w_o - w_e) / ws * S["lado"]
    noche = np.asarray(S["noche"], F32) * F32(1 - smoothstep(-10.0, -2.0, h_s))
    k = float(1 - smoothstep(2.0, S["dorado_alto"], h_s))  # 1 con el Sol a ras, 0 con el Sol alto
    abajo = S["abajo"] + (S["abajo_dorada"] - S["abajo"]) * k
    frio = S["frio_abajo"] + (S["frio_dorada"] - S["frio_abajo"]) * k
    if estilo.VIVA:
        # Conservar la variación de la hierba con el calendario de flora.py.
        hierba = tuple(.77 * h + .23 * base for h, base in zip(S["hierba"], (.28, .335, .18)))
        return (hierba, (.91, .87, 1.35), tuple(map(float, noche)),
                (float(lado), S["arriba"], float(abajo * (1 - .34 * k)), .68), (.44, .29, .16, k))
    if estilo.SIERRA:
        abajo *= 1 - .35 * k
        return ((.28, .335, .18), (.94, .80, 1.35), tuple(map(float, noche)),
                (float(lado), S["arriba"], float(abajo), .69), (.49, .30, .15, k))
    return (tuple(S["hierba"]), tuple(S["frio"]), tuple(map(float, noche)),
            (float(lado), S["arriba"], float(abajo), float(frio)), tuple(S["dorado"]) + (k,))


def filas_cielo(c):
    """(M1) Las filas de la escena donde se ve algo de cielo, contando desde arriba."""
    n = c.__dict__.get("_filas_cielo")
    if n is None:
        hay = np.nonzero(_plano2d(c.visible_fondo).any(axis=1))[0]
        n = c._filas_cielo = min(int(c.H), int(hay[-1]) + 2) if len(hay) else int(c.H)
    return n


def filas_monte(lj):
    """(L5) (la fila de la cima, la del pie) de la montaña en dia_lejos, o None si no hay."""
    a = np.asarray(lj)[::2, ::4]
    if a.shape[-1] < 4:
        return None
    f = np.nonzero((a[..., 3] > 0.05).any(axis=1))[0]
    return (float(f[0] * 2), float(f[-1] * 2)) if len(f) > 20 else None


def lado_lejos(c, h_s, az_s):
    """(L5) De qué lado le da el Sol (o la Luna) a la montaña vista desde aquí: −1 izquierda … +1 derecha. Con su acimut (está al
    noroeste): con el «este-oeste» del campamento se encendían por la tarde las caras de detrás."""
    az_m = getattr(c, "_az_monte", None)
    if az_m is None:
        _, az = escena.mirada(c, np.array([c.W - 0.24 * c.Wr], F32), np.array([float(c.fy) - 200 * float(c.k)], F32))
        az_m = c._az_monte = float(az[0])
    return math.sin(math.radians(az_s - az_m)) * math.cos(math.radians(max(h_s, 0.0)))


def incid_s(h_s):
    """El Sol directo sobre el suelo según su altura: rasante, pero sin apagarse (en la referencia de la hora dorada
    el suelo está encendido)."""
    i = SUELO_E["incidencia"]
    return i + (1 - i) * math.sin(math.radians(max(h_s, 0)))


def resplandor_suelo(c, h_s, az_s, col_sol, sol_i):
    """Con el Sol bajo, el suelo bajo él se enciende (dorado; docs/estilo.md §2, hora dorada): (x del Sol en px, ancho
    en px, color · fuerza)."""
    S = SUELO_E
    x, _ = escena.a_pantalla(c, max(h_s, 0.0), az_s)
    f = S["resplandor"] * sol_i * float(1 - smoothstep(3.0, 18.0, h_s))
    return float(x), float(S["resplandor_ancho"] * c.Wr), tuple(float(v) * f for v in col_sol)


def mapa_charcos(c):
    """Dónde se hacen charcos al llover (fase E, paso E6; docs/estilo.md §4): manchas alargadas en horizontal (1:7, con
    la perspectiva) en los pliegues del suelo, más grandes cerca y nunca en la cresta ni bajo los objetos. → (alto de la
    banda, ancho) float16, 0…1: «hondura»; con el suelo empapado se encharca lo que pasa de 0,45 (~6 % del suelo) y, al
    secarse, solo lo más hondo (luz.frag, clima.Lluvia)."""
    leer = c.mapa if hasattr(c, "mapa") else (lambda n: getattr(c, n, None))  # (sin dejarlos en la RAM)
    rel, su = leer("dia_relieve"), leer("dia_suelo")
    if rel is None or su is None:
        return None
    hb, wb = np.shape(su)[:2]
    k = float(c.k)
    R = g.Ruido(91)
    v, suelo = np.empty((hb, wb), F32), np.empty((hb, wb), bool)
    franjas = [slice(a, min(hb, a + 96)) for a in range(0, hb, 96)]  # (R4: por franjas, sin todo en float32 a la vez)
    prof_de = lambda fr: np.clip(np.asarray(rel[fr, :, 3], F32), 0, 1.2)  # noqa: E731
    xx = np.arange(wb, dtype=F32)[None, :]
    for fr in franjas:
        prof = prof_de(fr)
        yy = np.arange(fr.start, fr.stop, dtype=F32)[:, None]
        esc = F32(120 * k) * (0.08 + 0.92 * np.minimum(prof, 1.0)) ** 1.3  # el ancho de un charco a esa distancia
        n = R.fbm(xx / esc, (yy + F32(c.y0)) / (esc / 7), 3)
        v[fr] = n + 0.3 * (1 - np.asarray(rel[fr, :, 2], F32))  # en los pliegues (la oclusión), más
        suelo[fr] = ((np.asarray(su[fr], F32) @ np.array((0.2126, 0.7152, 0.0722), F32)) > 0.01) & (prof > 0.1)
    if not suelo.any():
        return None
    q = float(np.quantile(v[suelo][:: 7], 0.94))
    ch = np.empty((hb, wb), np.float16)
    for fr in franjas:
        ch[fr] = np.clip(0.45 + 0.55 * (v[fr] - q) / 0.2, 0, 1) * suelo[fr] * np.clip((prof_de(fr) - 0.1) / 0.1, 0, 1)
    return ch


CERROJO_CHARCOS = threading.Lock()


def charcos_de(c):
    """mapa_charcos(c), una vez por escena (la luz del día, la de la supernova y la lluvia usan el mismo). Si otro hilo ya lo
    está haciendo, se espera: no se hace dos veces."""
    with CERROJO_CHARCOS:
        if getattr(c, "charcos_hechos", None) is None:
            c.charcos_hechos = (mapa_charcos(c),)
        return c.charcos_hechos[0]


def _borrosa_xy(a, rx, ry):
    """Desenfoque de caja (tres pasadas: casi gaussiano, sin bordes) con radios distintos en x y en y (la luz sobre el
    suelo, aplastada por la perspectiva)."""
    for eje, r in ((0, ry), (1, rx)):
        for _ in range(3):
            p = np.cumsum(np.pad(a, [(r + 1, r) if e == eje else (0, 0) for e in range(a.ndim)], mode="edge"), axis=eje, dtype=F32)
            n = a.shape[eje]
            a = (np.take(p, np.arange(2 * r + 1, 2 * r + 1 + n), axis=eje) - np.take(p, np.arange(n), axis=eje)) / (2 * r + 1)
    return a


NIEVE_L = (1.15, 1.20, 1.32)  # (L5) la nieve de la montaña (en luz.frag, la misma)
MONTE = (600.0, 3000.0)  # m: el pie y la cima de la montaña
ROCA = (0.36, 0.33, 0.32)  # el albedo de la roca de la montaña (E11; en luz.frag, el mismo)
ALB_LUCES = 0.42  # el suelo bajo una luz cálida: albedo neutro (con el verde de la hierba se veía gris cian)


def mapa_luces(c, hb, wb, bombillas, farol):
    """Lo que iluminan las luces de la escena (fase E, paso E8): la guirnalda (sus bombillas, a lo largo de la valla) y
    el farol, sobre el suelo y lo que hay alrededor, con caída por distancia y aplastado por la perspectiva. → (hb, wb, 3)
    float16 en la banda (luz.frag lo multiplica por lo encendidas que estén y por el color de cada sitio)."""
    k = float(c.k)
    y0 = float(c.y0)
    out = np.zeros((hb, wb, 3), F32)
    far = [farol] if farol is not None else []
    for pts, (r_x, r_y), baja, col, peso in (
            (bombillas, (30, 10), 14, (1.0, 0.72, 0.40), 1.6),  # cada bombilla, poca cosa; juntas, una franja cálida
            (far, (46, 16), 44, (1.0, 0.60, 0.26), 20.0),        # el farol: un charco de luz debajo…
            (far, (130, 40), 44, (1.0, 0.55, 0.24), 10.0)):      # … y un halo ancho y tenue
        if not pts:
            continue
        sitios = [(int(x), int(y - y0 + baja * k)) for x, y in pts]  # la luz cae al suelo de debajo
        sitios = [(xi, yi) for xi, yi in sitios if 0 <= xi < wb and 0 <= yi < hb]
        if not sitios:
            continue
        rx, ry = max(1, int(r_x * k)), max(1, int(r_y * k))
        # solo donde llega: las tres pasadas del desenfoque no pasan de 3 radios (fuera, 0)
        xa, xb = max(0, min(x for x, _ in sitios) - 3 * rx - 2), min(wb, max(x for x, _ in sitios) + 3 * rx + 3)
        ya, yb = max(0, min(y for _, y in sitios) - 3 * ry - 2), min(hb, max(y for _, y in sitios) + 3 * ry + 3)
        m = np.zeros((yb - ya, xb - xa), F32)
        for xi, yi in sitios:
            m[yi - ya, xi - xa] += peso
        m = _borrosa_xy(m, rx, ry) * F32((2 * rx + 1) * (2 * ry + 1) / 3.0)
        out[ya:yb, xa:xb] += m[..., None] * np.asarray(col, F32)
    return np.clip(out * F32(0.12), 0, 1.5).astype(np.float16)


def _a_bloques(a, q):
    """A 1/q: la media de cada bloque (con cortes: la media de numpy por ejes es ~4× más lenta)."""
    h2, w2 = a.shape[0] // q * q, a.shape[1] // q * q
    a = a[:h2, :w2]
    out = np.zeros((h2 // q, w2 // q) + a.shape[2:], F32)
    for i in range(q):
        for j in range(q):
            out += a[i::q, j::q]
    return out * F32(1 / (q * q))


def charco(ch, mojado):
    """Cuánto charco hay (0…1) con esa hondura y el suelo así de mojado (como luz.frag)."""
    t0 = 1 - 0.55 * mojado
    return np.clip((ch - t0) / 0.04, 0, 1) if mojado > 0.02 else np.zeros_like(ch)


class LuzDia:
    """La luz del Sol y del cielo sobre el paisaje: los objetos con la cara que mira al Sol más iluminada, el suelo con
    la luz que le llega según la altura del Sol, y las sombras proyectadas con el Sol real: cada punto de un objeto,
    desde su base, hacia donde no está el Sol (largas al amanecer y al atardecer, cortas en verano a mediodía)."""

    def __init__(self, c, cfg=None):
        self.c, self.cfg = c, cfg or {}
        if hasattr(c, "tiene"):  # (sin leer los mapas: van a la GPU y no se quedan en la RAM)
            leer = c.mapa
            hay = c.tiene("dia_suelo") and all(c.tiene("dia_" + n) for n in MAPAS_LUZ if n not in ("relieve", "lejos"))
        else:  # (un objeto de pruebas)
            leer = lambda n: getattr(c, n, None)  # noqa: E731
            hay = all(v is not None for v in self.mapas.values())
        tapa, alt = leer("dia_tapa"), leer("dia_altura")
        self.ok = hay and tapa is not None and alt is not None
        self.cache = None
        self._ap_charcos = hilos.Aparte("charcos")
        self._ap_luces = hilos.Aparte("luces")
        if self.ok:
            tapa = np.asarray(tapa)
            ys, xs = np.nonzero(tapa > 76)
            self.ys, self.xs = ys.astype(F32), xs.astype(F32)
            self.hg = np.asarray(alt)[ys, xs].astype(F32)
            self.a = (tapa[ys, xs] / 255).astype(F32)
            self.hb, self.wb = tapa.shape

    def sombras(self, sx, sy):
        """Sombra en el suelo (0–1) con el desplazamiento (sx, sy) por píxel de altura."""
        k = self.c.k
        n = max(1, min(8, int(math.ceil(max(abs(sx), abs(sy))))))
        acc = np.zeros(self.hb * self.wb, F32)
        base = self.ys + self.hg
        for i in range(n):
            hh = self.hg + i / n
            xd = np.rint(self.xs + sx * hh).astype(np.int64)
            yd = np.rint(base + sy * hh).astype(np.int64)
            dentro = (xd >= 0) & (xd < self.wb) & (yd >= 0) & (yd < self.hb)
            d = hh * math.hypot(sx, sy)
            peso = self.a * np.exp(-d / (260 * k))  # las muy largas se desvanecen
            acc += np.bincount((yd * self.wb + xd)[dentro], weights=peso[dentro], minlength=self.hb * self.wb).astype(F32)
        som = np.clip(acc.reshape(self.hb, self.wb), 0, 1)
        return _borrosa(som, max(1, int(round(1.2 * k))))

    nieve_desde = None  # (L5) m: desde dónde hay nieve en la montaña (None: no hay)
    luna_l = (0.0, 0.0, 0.0, 0.0)  # la luz de la Luna en la montaña: color · fuerza, y de qué lado

    def _sierra_u(self, h_s):
        """Con el Sol bajo, la sombra remonta los barrancos hasta la cumbre."""
        f = getattr(self.c, "_filas_monte", None)
        if not hasattr(self.c, "sierra") or not f:
            return (-1., 0., 0., 0.)
        return (1 - ss(2., 16., h_s), 1 - ss(-2., 6., h_s), f[1], 1 / (f[1] - f[0]))

    def _lejos_u(self, h_s, sol_i):
        """(L5) Los uniformes de lo lejano: (lado, contraste y fuerza de la luz rasante), nieve y Luna."""
        k = float(1 - smoothstep(4.0, 22.0, h_s))  # 1 con el Sol a ras
        f = getattr(self.c, "_filas_monte", None)
        nieve = (0.0, 0.0, 1e9, 1.0)
        if f is not None and self.nieve_desde is not None:
            m = (MONTE[0] - MONTE[1]) / (f[1] - f[0])
            nieve = (MONTE[1] - m * f[0], m, float(self.nieve_desde), float(self.c.k))
        return (lado_lejos(self.c, h_s, self.az_s), 1.1 + 0.5 * k, 0.5 + 0.45 * k), nieve, self.luna_l

    def sprites(self, h_s, az_s, color_cielo_amb, eclipse=0.0, cubierto=0.0, col_horizonte=None, mojado=0.0, fuego=0.0,
                luces=None):
        """mojado 0…1: el suelo mojado y sus charcos (clima.Clima.mojado); fuego: cuánto brilla la hoguera en ellos;
        luces: (clave, bombillas, farol, encendidas 0…1): lo que iluminan la guirnalda y el farol (mapa_luces)."""
        self.mojado, self.fuego_ch = round(float(mojado), 2), round(float(fuego), 1) if mojado > 0.02 else 0.0
        self.charcos_suaves = self.mojado > .02 and estilo.meteo(self.cfg)
        if luces is not None and self.ok and (getattr(self, "_luces", None) is None or self._luces[0] != luces[0]):
            self._luces = [luces[0], luces[1], luces[2], None]  # (clave, bombillas, farol, mapa: se hace al usarlo)
        self.luces_f = round(float(luces[3]), 2) if luces is not None else 0.0
        self.coef = {}  # lo que multiplica a cada mapa de los objetos (los árboles vivos se iluminan igual: viento.py)
        if not self.ok:
            self.cache = None
            return []
        h_s = max(h_s, -12.0)  # de noche ya no cambia (el suelo, añil; los objetos, sin luz del día): no se repinta
        self.az_s = az_s
        bm, sat = ajustes_luz(self.cfg)
        E = 0.2 * bm / 0.36  # el paisaje, de día, una silueta oscura: solo un poco de luz y color del cielo
        # el Sol directo: dorado y fuerte aun muy bajo (hasta que se esconde); algo menos en invierno a mediodía
        sol_i = float(np.clip((h_s + 1.0) / 3.0, 0, 1)) ** 0.6 * (0.7 + 0.3 * math.sin(math.radians(max(h_s, 0)))) * (1 - eclipse) * (1 - 0.9 * cubierto)
        amb_i = _tramos(h_s, [(-12, 0.0), (-6, 0.25), (-3, 0.45), (0, 0.62), (5, 0.8), (15, 1.0)]) * (1 - 0.8 * eclipse)
        col_sol = saturar(color_sol(h_s), sat)
        c_ = math.cos(math.radians(max(h_s, 0)))
        w_e = c_ * float(np.clip((180 - az_s) / 70, 0, 1))
        w_o = c_ * float(np.clip((az_s - 180) / 70, 0, 1))
        w_a = math.sin(math.radians(max(h_s, 0))) + 0.15
        # lo que necesita el manto de nieve (clima.Manto): altura y acimut del Sol, su color · fuerza y de qué lado da
        self.sol = (h_s, az_s, tuple(float(v) * sol_i for v in col_sol), (w_o - w_e) / max(1e-3, w_e + w_o + w_a))
        amb_col = np.asarray(color_cielo_amb, F32)
        amb_n = amb_col / max(1e-3, float(amb_col.max())) * 0.55 + 0.1
        # la sombra: hacia donde no está el Sol (x: oeste a la derecha; y: hacia nosotros = abajo, acortado)
        cot = min(7.0, 1 / math.tan(math.radians(max(h_s, 1.5))))
        A = math.radians(az_s)
        sx, sy = math.sin(A) * cot * 0.9, -math.cos(A) * cot * 0.35
        incid = 0.45 + 0.55 * math.sin(math.radians(max(h_s, 0)))  # el suelo casi horizontal: le llega más con el Sol alto
        ws_ = max(1e-3, w_e + w_o + w_a)
        sol_c = np.asarray(col_sol, F32) * F32(1.1 * sol_i * E)
        self.coef = dict(este=sol_c * F32(w_e / ws_), oeste=sol_c * F32(w_o / ws_), arriba=sol_c * F32(w_a / ws_),
                         ambiente=amb_n * F32(0.9 * amb_i * E))
        Es = E * SUELO_E["ganancia"]
        # las colinas lejanas: el color del cielo junto al horizonte según su bruma (perspectiva atmosférica)
        ch = np.asarray(col_horizonte if col_horizonte is not None else color_cielo_amb, F32)
        self.horiz_c = tuple(float(v) for v in np.clip(ch * F32(SUELO_E["bruma"]), 0, 1))
        if gpu.activa("luz"):
            try:
                self.cache = None  # (lo de numpy, fuera de la memoria)
                clave_g = (round(h_s, 2), round(az_s, 2), tuple(round(float(v), 3) for v in color_cielo_amb), round(eclipse, 3),
                           round(cubierto, 3), round(E, 4), tuple(round(v, 3) for v in self.horiz_c), self.mojado,
                           self.fuego_ch, self.charcos_suaves, self.luces_f, self._luces[0] if self.luces_f else None,  # el Sol, en pasos de 0,01°
                           self.nieve_desde, self.luna_l, SUELO_E["hierba"])  # (J6: y el color de la hierba, que va con el día del año)
                return [self._pintar_gpu(w_e, w_o, w_a, col_sol, sol_i, amb_n, amb_i, E, Es, incid, sx, sy, h_s, clave_g)]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy, ya mismo)
                gpu.caer("luz", e)
        q = lambda v, paso: round(round(float(v) / paso) * paso, 3)  # noqa: E731  (pasos que no se notan: se rehace poco)
        clave = (q(sol_i, 0.03), q(amb_i, 0.04), q(w_e, 0.06), q(w_o, 0.06), q(sx, 0.08), q(sy, 0.05), q(incid, 0.03),
                 tuple(q(v, 0.03) for v in col_sol), tuple(q(v, 0.04) for v in amb_n), round(E, 3), q(h_s, 0.5),
                 tuple(q(v, 0.02) for v in self.horiz_c), self.mojado, self.fuego_ch, q(self.luces_f, 0.05),
                 self._luces[0] if self.luces_f else None, self.nieve_desde, self.luna_l, SUELO_E["hierba"], self.charcos_suaves)
        salto = gran_salto(self, h_s, az_s)
        if self.cache is None or self.cache[0] != clave:
            args = (clave, w_e, w_o, w_a, col_sol, sol_i, amb_n, amb_i, E, Es, incid, sx, sy, h_s)
            rehacer_aparte(self, salto or self.cache is None, lambda: self._calcular(*args))
        return [cl.Sprite(0, self.c.y0, self.cache[1])] if self.cache is not None else []

    def _mojar(self, luz, suelo_luz, tex, cresta, noche):
        mo = F32(self.mojado)
        sm = np.clip(tex * 3, 0, 1)[..., None]
        hz = np.asarray(self.horiz_c, F32)
        luz = luz - suelo_luz * (F32(0.3) * mo) + hz * (F32(0.1) * mo) * cresta ** 2 * sm
        ch = np.asarray(self.charcos(), F32)
        m = (charco(ch, self.mojado)[..., None] * sm).astype(F32)
        if self.charcos_suaves:
            # Hacia la cresta la hierba oculta los charcos pequeños.
            m *= (.17 + .83 * smoothstep(.1, .77, 1 - cresta)) * (.42 + .58 * ch[..., None])
        if m.any():
            fx, fy, fa, fl = self.fuego_reflejo()
            yy, xx = np.mgrid[0 : luz.shape[0], 0 : luz.shape[1]].astype(F32) + 0.5
            ref = np.exp(-(((xx - fx) / fa) ** 2)) * np.exp(-np.maximum(yy - fy, 0) / fl) * (yy > fy)
            refl = hz * F32(0.9) + noche * F32(0.7) + ref[..., None] * np.asarray(g.LUZ_FUEGO, F32) * F32(self.fuego_ch)
            if self.luces_f > 0.01:
                refl = refl + self._lu * F32(0.8)  # y las luces de la escena
            luz = luz + (refl - luz) * (m * F32(0.85))
        return luz

    def charcos(self):
        """La hondura de cada punto del suelo (mapa_charcos), una vez."""
        ch = charcos_de(self.c)
        return ch if ch is not None else np.zeros((self.hb, self.wb), np.float16)

    def mapa_luces(self):
        """Lo que iluminan la guirnalda y el farol (mapa_luces), hecho la primera vez que se pide."""
        if self._luces[3] is None:
            self._luces[3] = mapa_luces(self.c, self.hb, self.wb, self._luces[1], self._luces[2])
        return self._luces[3]

    SOLTAR_PUNTO = 120.0  # s sin luces breves: se suelta de la memoria lo que no cambia (_base_punto)

    def _base_punto(self, q):
        """Lo que no cambia de luz_punto (a 1/q, float16), una vez: cómo responde el suelo a una luz desde arriba, sus
        sombras hacia cada lado, la hondura de los charcos y dónde hay hierba que los deje ver. Se guarda un rato."""
        b = self.__dict__.get("_punto")
        if b is not None and b["q"] == q:
            b["uso"] = time.monotonic()
            return b
        lc = getattr(self.c, "luz_cielo", None)
        if lc is None:
            return None
        hb, wb = lc.shape[:2]
        LUMA = np.array((0.2126, 0.7152, 0.0722), F32)
        luz = _a_bloques(lc, q)
        luz += ((luz @ LUMA)[..., None] - luz) * F32(0.6)  # de noche no se ven colores
        b = dict(q=q, luz=luz.astype(np.float16), som=None, ch=None, nieve=None, uso=time.monotonic())
        if self.ok and (self.hb, self.wb) == (hb, wb):
            b["som"] = [(1 - F32(0.85) * _a_bloques(self.sombras(s_ * 1.9, 0.9), q)).astype(np.float16) for s_ in (-1, 1)]
            tex = _a_bloques(self.c.mapa("dia_suelo") if hasattr(self.c, "mapa") else self.mapas["suelo"], q) @ LUMA  # (solo ese: no los siete)
            b["ch"] = _a_bloques(self.charcos(), q).astype(np.float16)
            b["hierba"] = np.clip(tex * F32(3 / ALB_LUM), 0, 1).astype(np.float16)
        self._punto = b
        return b

    def soltar_punto(self):
        b = self.__dict__.get("_punto")
        if b is not None and time.monotonic() - b["uso"] > self.SOLTAR_PUNTO:
            self._punto = None
            G = gpu.puesta()
            if b.get("tex") and G is not None:
                G.actual()
                for tid in b["tex"].values():
                    gl.borrar_textura(tid)

    def punto_listo(self):
        """¿Está ya hecho lo que no cambia de luz_punto? Si no, lo empieza en otro hilo (~0,4 s; en las pruebas, ya)."""
        if self.__dict__.get("_punto") is not None:
            return True
        if not EN_HILO:
            return self._base_punto(2) is not None
        h = self.__dict__.get("_hilo_punto")
        if h is None:  # (una sola vez: si falla, la luz sigue plana, como antes)
            def hacer():
                try:
                    self._base_punto(2)
                    self._hilo_punto = None
                except Exception as e:  # noqa: BLE001
                    print(f"luz de los eventos en el suelo: {type(e).__name__}: {e}", flush=True)
            self._hilo_punto = threading.Thread(target=hacer, daemon=True)
            self._hilo_punto.start()
        return False

    NIEVE_LUZ = np.array((0.46, 0.48, 0.52), F32)  # lo que devuelve la nieve (la hierba, ~0,13)

    def luz_punto(self, xb=None, mojado=0.0, q=2, sombra=1.0):
        """Lo que ilumina una luz breve del cielo encima de la columna xb (el rayo; fase E, paso E8; desde J1, también
        los bólidos, los fuegos…): la escena como responde a una luz desde arriba (luz_cielo), más cuanto más cerca de
        xb, con sombras duras hacia el otro lado (la luz viene de lo alto y de detrás de la loma: hacia nosotros y hacia
        fuera; sombra 0…1, cuánto) y, con el suelo mojado, los charcos que la reflejan; sobre la nieve, mucho más (es
        blanca). Con xb None, una luz de todo el cielo (la aurora): por igual y sin sombras. Se suma y se va: nada cambia
        de los mapas. → rgb (alto/q, ancho/q, 3) float32 a plena intensidad, blanca (se tiñe con su color), o None."""
        c, k = self.c, float(self.c.k)
        b = self._base_punto(q)
        if b is None:
            return None
        luz = b["luz"].astype(F32)
        nieve = getattr(c, "nieve_suelo", None)  # (clima.Manto.cubierto)
        nieve = nieve() if nieve is not None else None
        if nieve is not None:
            if b["nieve"] is None or b["nieve"][0] != nieve[0]:
                b["nieve"] = (nieve[0], _a_bloques(nieve[1](), q).astype(np.float16))
            cub = b["nieve"][1].astype(F32)[..., None]
            luz += (self.NIEVE_LUZ - luz) * cub
        cerca = None
        if xb is not None:
            xs = (np.arange(luz.shape[1], dtype=F32) + F32(0.5)) * F32(q)
            cerca = F32(0.3) + F32(1.3) * np.exp(-(((xs - F32(xb)) / F32(0.3 * c.Wr)) ** 2))  # más luz cerca
            luz *= cerca[None, :, None]
            if b["som"] is not None and sombra > 0:
                lado = smoothstep(F32(xb - 160 * k), F32(xb + 160 * k), xs)[None, :]  # a su izquierda, hacia la izquierda
                som = b["som"][0] * (1 - lado) + b["som"][1] * lado
                luz *= (1 - F32(sombra) * (1 - som))[..., None]
        if b["ch"] is not None and mojado > 0.02:  # los charcos: un espejo del cielo encendido
            ch = charco(b["ch"].astype(F32), mojado) * b["hierba"] * F32(0.35)
            if cerca is not None:
                ch = ch * cerca[None, :]
            if nieve is not None:
                ch = ch * (1 - cub[..., 0])
            luz += ch[..., None].astype(F32)
        return luz

    def punto_gpu(self, xb, mojado, color, ranura, clave):
        """luz_punto · color con shaders/punto.frag (en numpy, ~70 ms cada vez que cambia de columna o de color, con un
        tirón): (textura, el máximo por el que va partida). ranura: cuál de las luces de este fotograma es (cada una, su lienzo)."""
        c, k = self.c, float(self.c.k)
        b = self._base_punto(2)
        if b is None:
            return None
        G = gpu.obtener()
        G.actual()
        tx = b.setdefault("tex", {})
        if "luz" not in tx:
            tx["luz"] = gl.textura(b["luz"], filtro=gl.NEAREST)
            b["luz_col"] = b["luz"].max(0).astype(F32)  # (el máximo de cada columna: el de la imagen, sin recorrerla)
            det = np.zeros(b["luz"].shape[:2] + (4,), np.float16)
            if b["som"] is not None:
                det[..., 0], det[..., 1], det[..., 2], det[..., 3] = *b["som"], b["ch"], b["hierba"]
            tx["detalle"] = gl.textura(det, filtro=gl.NEAREST)
            b["hierba_max"] = 0.35 * float(b["hierba"].max()) if b["ch"] is not None else 0.0
        nieve = getattr(c, "nieve_suelo", None)
        nieve = nieve() if nieve is not None else None
        if nieve is not None:
            if b["nieve"] is None or b["nieve"][0] != nieve[0]:
                b["nieve"] = (nieve[0], _a_bloques(nieve[1](), 2).astype(np.float16))
            if b.get("nieve_tex") != nieve[0]:
                tx["nieve"], b["nieve_tex"] = gl.textura(b["nieve"][1], filtro=gl.NEAREST, tid=tx.get("nieve")), nieve[0]
        col = np.asarray(color, F32)
        lc = np.maximum(b["luz_col"], self.NIEVE_LUZ) if nieve is not None else b["luz_col"]
        if mojado > 0.02:
            lc = lc + F32(b["hierba_max"])
        if xb is not None:
            xs = (np.arange(len(lc), dtype=F32) + F32(0.5)) * 2
            lc = lc * (F32(0.3) + F32(1.3) * np.exp(-(((xs - F32(xb)) / F32(0.3 * c.Wr)) ** 2)))[:, None]
        m = float((lc * col).max()) or 1.0
        h, w = b["luz"].shape[:2]
        lz, prog = G.lienzo(("suelo", id(c), ranura), w, h), G.programa("punto")

        def poner(p):
            p.tex("luz", 0, tx["luz"])
            p.tex("detalle", 1, tx["detalle"])
            p.tex("nieve", 2, tx.get("nieve", tx["luz"]))
            p.u("hay_nieve", 1.0 if nieve is not None else 0.0)
            p.u("hay_detalle", 1.0 if b["som"] is not None else 0.0)
            p.u("hay_x", 0.0 if xb is None else 1.0)
            p.u("xb", xb or 0.0)
            p.u("ancho", 0.3 * c.Wr)
            p.u("corte", 160 * k)
            p.u("mojado", mojado)
            p.u("nieve_luz", *self.NIEVE_LUZ)
            p.u("tinte", *(col / m))
        return lz.pintar(prog, poner, clave), m

    def plana_gpu(self, xb, color, ranura, clave):
        """La luz de todo el cielo, sin sombras (cielo_vivo.textura_luz con luz_cielo), con shaders/plana.frag: (textura,
        máximo). False mientras el mapa se lee del archivo (en otro hilo: ~0,3 s)."""
        c = self.c
        if "luz_cielo_col" not in c.__dict__:
            def leer():
                try:
                    v = c.luz_cielo
                    c.__dict__["luz_cielo_col"] = np.asarray(v.max(0), F32)
                except Exception as e:  # noqa: BLE001
                    print(f"luz del cielo en el suelo: {type(e).__name__}: {e}", flush=True)
            if not EN_HILO:
                leer()
            elif self.__dict__.get("_hilo_plana") is None:
                self._hilo_plana = threading.Thread(target=leer, daemon=True)
                self._hilo_plana.start()
            if "luz_cielo_col" not in c.__dict__:
                return False
        G = gpu.obtener()
        if ("luz_cielo", id(c)) not in G.fijas:
            G.fija(("luz_cielo", id(c)), lambda: c.luz_cielo, bloques=True)
            c.soltar("luz_cielo")
        col, lc = np.asarray(color, F32), c.__dict__["luz_cielo_col"]
        m = float(((lc if xb is None else lc * c.cerca_x(xb)[:, None]) * col).max()) or 1.0
        lz, prog = G.lienzo(("suelo", id(c), ranura), c.W, c.H - int(c.y0)), G.programa("plana")

        def poner(p):
            p.tex("luz", 0, G.fijas["luz_cielo", id(c)])
            p.u("hay_x", 0.0 if xb is None else 1.0)
            p.u("xb", xb or 0.0)
            p.u("ancho", 0.3 * c.W)
            p.u("tinte", *(col / m))
        return lz.pintar(prog, poner, clave), m

    def fuego_reflejo(self):
        """(x, y en la banda, ancho, largo) del reflejo de la hoguera en los charcos."""
        c = self.c
        return float(c.fx), float(c.fy) - float(c.y0), 26.0 * float(c.k), 150.0 * float(c.k)

    @property
    def mapas(self):
        """Los mapas de luz (de cielo.npz; con la GPU no se quedan en la RAM: Cielo.soltar)."""
        m = {n: getattr(self.c, f"dia_{n}", None) for n in MAPAS_LUZ}
        if m["relieve"] is None and m["suelo"] is not None:  # un cielo.npz de antes de la fase E: relieve neutro
            rel = np.zeros(np.shape(m["suelo"])[:2] + (4,), np.float16)
            rel[..., 2], rel[..., 3] = 1, 0.5
            m["relieve"] = self.c.dia_relieve = rel
        if m["lejos"] is None and m["suelo"] is not None:  # sin colinas lejanas
            m["lejos"] = self.c.dia_lejos = np.zeros(np.shape(m["suelo"])[:2] + (4,), np.float16)
        elif m["lejos"] is not None and np.shape(m["lejos"])[-1] == 2:  # un cielo.npz de antes de la montaña (E11)
            lj = np.zeros(np.shape(m["lejos"])[:2] + (4,), np.float16)
            lj[..., :2] = m["lejos"]
            m["lejos"] = self.c.dia_lejos = lj
        return m

    def _pintar_gpu(self, w_e, w_o, w_a, col_sol, sol_i, amb_n, amb_i, E, Es, incid, sx, sy, h_s, clave):
        """Lo mismo que _calcular, en la GPU (shaders/luz*.frag): sin rejillas ni arrays; se rehace en cuanto el Sol
        se mueve 0,01° (la luz y las sombras se mueven continuas)."""
        G, c = gpu.obtener(), self.c
        hb, wb = self.hb, self.wb
        # (se leen solo al subirlos; los que falten en un cielo.npz viejo, neutros: mapas)
        def uno(n):  # de uno en uno y sin quedárselo (si no, los siete a la vez en la RAM al arrancar: ~170 MB)
            a = np.asarray(c.mapa("dia_" + n) if hasattr(c, "tiene") and c.tiene("dia_" + n) else self.mapas[n], np.float16)
            if n == "lejos":
                c._filas_monte = filas_monte(a)
            return a
        mapas = {n: G.fija(("dia_" + n, id(c)), lambda n=n: uno(n), bloques=True) for n in MAPAS_LUZ}
        # los charcos (~1 s de cuentas): con el suelo seco el shader no los mira, y se van haciendo en otro hilo
        if self.mojado > 0.02:
            charcos = G.fija(("charcos", id(c)), self.charcos, bloques=True)
        else:
            charcos = mapas["suelo"]
            if getattr(c, "charcos_hechos", None) is None:
                self._ap_charcos.tomar()
                self._ap_charcos.pedir(self.charcos)
        hay_luces = self.luces_f > 0.01
        if hay_luces:
            clave_l = ("luces_escena", id(c), self._luces[0])
            if clave_l not in G.fijas and EN_HILO and self.luces_f < 0.15:
                # al anochecer: se prepara en otro hilo mientras las luces aún casi no se ven (sin parar la capa)
                hecho = self._ap_luces.tomar()
                if hecho is not None and hecho[0][0] == clave_l:
                    self._luces[3] = hecho[0][1]
                else:
                    hay_luces = False
                    pts = self._luces[1:3]
                    self._ap_luces.pedir(lambda: (clave_l, mapa_luces(c, hb, wb, *pts)))
        luces = G.fija(clave_l, self.mapa_luces, bloques=True) if hay_luces else charcos
        if getattr(self, "_luces", None) is not None:
            self._luces[3] = None  # (ya en la GPU, o sin usar: fuera de la RAM, 13 MB)
        c.soltar(*("dia_" + n for n in MAPAS_LUZ), "dia_tapa", "dia_altura")  # ya en la GPU (55 MB menos de RAM)
        ws = max(1e-3, w_e + w_o + w_a)
        directa = 0.55 * sol_i * incid * E
        con_sombra = directa > 0.005
        directa_s = 0.55 * sol_i * incid_s(h_s) * Es
        r = max(1, int(round(1.2 * c.k)))
        col_sol = np.asarray(col_sol, F32)
        amb_n = np.asarray(amb_n, F32)
        if con_sombra:
            n = max(1, min(8, int(math.ceil(max(abs(sx), abs(sy))))))
            clave_s = (round(sx, 3), round(sy, 3), n)
            if getattr(self, "_sombra_gpu", (None,))[0] != clave_s:
                self._sombras_gpu(G, sx, sy, n, r, hb, wb)
                self._sombra_gpu = (clave_s,)
        lz = G.lienzo(("luz", id(self)), wb, hb)  # (por LuzDia: la del día y la de la supernova pintan a la vez)
        prog = G.programa("luz")
        hierba, frio, noche, forma, dorado = luz_suelo(h_s, w_e, w_o, w_a)
        u = dict(wdir=(w_e / ws, w_o / ws, w_a / ws), solc=tuple(col_sol * (1.1 * sol_i * E)),
                 ambc=tuple(amb_n * (0.9 * amb_i * E)), dirc=tuple(col_sol * directa_s) if con_sombra else (0.0, 0.0, 0.0),
                 sueloc=tuple(amb_n * (0.42 * amb_i * Es)), hierba=hierba, frio=frio, noche=noche, forma=forma,
                 alb_lum=(ALB_LUM,), caida=(SUELO_E["caida"],), dorado=dorado, horizc=self.horiz_c)
        u["lado_l"], u["nieve_l"], u["luna_l"] = self._lejos_u(h_s, sol_i)
        u["sol_i"] = (sol_i,)
        u["sierra"] = self._sierra_u(h_s)
        tallos = G.fija(("espigas", id(c)), lambda: c.espigas) if hasattr(c, "espigas") else mapas["suelo"]
        rx, rancho, rcol = resplandor_suelo(c, h_s, self.az_s, col_sol, sol_i)
        u.update(resp=(rx, rancho), respc=tuple(float(v) * r_ for v, r_ in zip(rcol, SUELO_E["rojizo"])))
        self.u_suelo = u  # (L5: el prado vivo ilumina la hierba igual)

        def poner(p):
            for i, nombre in enumerate(("este", "oeste", "arriba", "ambiente", "suelo")):
                p.tex(nombre, i, mapas[nombre])
            p.tex("sombra", 5, self._dest_sombra[1].tex.value if con_sombra else mapas["suelo"])
            p.tex("relieve", 6, mapas["relieve"])
            p.tex("lejos", 7, mapas["lejos"])
            p.tex("charcos", 8, charcos)
            p.tex("luces", 9, luces)
            p.tex("espigas", 10, tallos)
            p.u("luces_f", self.luces_f if hay_luces else 0.0)
            p.u("mojado", self.mojado)
            p.u("charcos_suaves", float(self.charcos_suaves))
            p.u("fuego_r", *self.fuego_reflejo())
            p.u("fuego_c", *map(float, np.asarray(g.LUZ_FUEGO, F32) * F32(self.fuego_ch)))
            for k_, v in u.items():
                p.u(k_, *map(float, v))
            gl.glUniform1i(p.loc("r"), r)
            p.u("con_sombra", 1.0 if con_sombra else 0.0)

        return gpu.SpriteGL(0, c.y0, lz, lz.pintar(prog, poner, (clave, hay_luces)))  # (hay_luces: al acabar el hilo, se repinta)

    def soltar_gpu(self):
        """Los mapas de las sombras, fuera de la GPU (se rehacen al volver a pintar)."""
        if getattr(self, "_dest_sombra", None) is not None:
            gpu.obtener().actual()
            for d in self._dest_sombra:
                d.borrar()
            self._dest_sombra, self._sombra_gpu = None, (None,)

    def _sombras_gpu(self, G, sx, sy, n, r, hb, wb):
        """La sombra en el suelo: puntos sumados (como el bincount de sombras()) y desenfocada en x; en y, en luz.frag."""
        G.actual()
        if getattr(self, "_dest_sombra", None) is None:
            self._dest_sombra = (gl.Destino(wb, hb, gl.R16F), gl.Destino(wb, hb, gl.R16F))  # (un solo valor)
            N = len(self.xs)
            filas = (N + 1023) // 1024
            obj = np.zeros((filas * 1024, 4), F32)
            obj[:N] = np.stack([self.xs, self.ys, self.hg, self.a], -1)
            self._objetos = (G.fija(("objetos", id(self.c)), lambda: obj.reshape(filas, 1024, 4), filtro=gl.NEAREST), N)
        acc, borrosa = self._dest_sombra
        tex_obj, N = self._objetos
        G.actual()
        acc.activar()
        gl.limpiar()
        p = G.programa("luz_sombras")
        p.usar()
        p.tex("objetos", 0, tex_obj)
        p.u("s", sx, sy)
        gl.glUniform1i(p.loc("n"), n)
        p.u("tam", wb, hb)
        p.u("atenua", math.hypot(sx, sy) / (260 * self.c.k))
        gl.sumar_puntos(N * n)
        borrosa.activar()
        p = G.programa("luz_borrosa")
        p.usar()
        p.tex("acc", 0, acc.tex.value)
        gl.glUniform1i(p.loc("r"), r)
        gl.dibujar()
        gl.glBindFramebuffer(gl.FRAMEBUFFER, 0)
        gl.error("en las sombras")

    def _calcular(self, clave, w_e, w_o, w_a, col_sol, sol_i, amb_n, amb_i, E, Es, incid, sx, sy, h_s):
        H = np.float16  # en 16 bits: los mapas ya lo son y así no se duplican en memoria
        m = self.mapas
        ws = max(1e-3, w_e + w_o + w_a)
        luz = (np.asarray(m["este"]) * H(w_e / ws) + np.asarray(m["oeste"]) * H(w_o / ws) + np.asarray(m["arriba"]) * H(w_a / ws))
        luz *= (col_sol * F32(1.1 * sol_i * E)).astype(H)
        luz += np.asarray(m["ambiente"]) * (amb_n * F32(0.9 * amb_i * E)).astype(H)
        luz = luz.astype(F32)
        directa = F32(0.55 * sol_i * incid * E)
        # el suelo (como luz.frag)
        hierba, frio, noche, forma, dorado = (np.asarray(v, F32) for v in luz_suelo(h_s, w_e, w_o, w_a))
        rel = np.asarray(m["relieve"], F32)
        tex = (np.asarray(m["suelo"], F32) @ np.array((0.2126, 0.7152, 0.0722), F32)) / F32(ALB_LUM)
        base = hierba * tex[..., None]
        cresta = 1 - rel[..., 3:4]
        base_sol = (hierba + (dorado[:3] - hierba) * (dorado[3] * cresta ** 2)) * tex[..., None]  # lo que ve el Sol
        cara = np.clip(1 + rel[..., 0:1] * forma[0] + rel[..., 1:2] * forma[1], 0.3, 2.0)
        cielo_ = (amb_n * F32(0.42 * amb_i * Es)) * (0.9 + 0.1 * rel[..., 1:2])
        if directa > 0.005:
            som = 1 - 0.85 * self.sombras(sx, sy)[..., None]
            dia = (base_sol * (col_sol * F32(0.55 * sol_i * incid_s(h_s) * Es)) * som * cara + base * cielo_) * rel[..., 2:3]
        else:
            dia = base * cielo_ * rel[..., 2:3]
        rx, rancho, rcol = resplandor_suelo(self.c, h_s, self.az_s, col_sol, sol_i)
        xs = np.arange(rel.shape[1], dtype=F32)[None, :, None] + 0.5
        dia += dorado[:3] * np.asarray(SUELO_E["rojizo"], F32) * tex[..., None] * np.asarray(rcol, F32) * np.exp(-((xs - rx) / rancho) ** 2) * cresta ** 1.5
        dia *= forma[2] + (1 - forma[2]) * cresta ** SUELO_E["caida"]
        ld = dia @ np.array((0.2126, 0.7152, 0.0722), F32)
        dia += (ld[..., None] * frio - dia) * ((1 - cresta) * forma[3])
        if directa > .005 and hasattr(self.c, "espigas"):
            puntas = self.c.espigas.astype(F32) / 255
            brillo = (.14 + .86 * dorado[3]) * sol_i * tex * puntas
            dia += brillo[..., None] * som * np.array((.64, .37, .16), F32)
        luz += dia + noche * tex[..., None] * (0.35 + 0.65 * cresta ** SUELO_E["caida"]) * rel[..., 2:3]
        luz += np.asarray(m["arriba"], F32) * (noche * F32(0.35))  # de noche, lo de arriba de los objetos (como luz.frag)
        if self.luces_f > 0.01:  # lo que iluminan la guirnalda y el farol (como luz.frag)
            lu = np.asarray(self.mapa_luces(), F32) * F32(self.luces_f)
            luz += lu * (tex[..., None] * F32(ALB_LUCES) + np.asarray(m["ambiente"], F32) * F32(0.6))
            self._lu = lu
        if self.mojado > 0.02:  # el suelo mojado y los charcos (como luz.frag)
            luz = self._mojar(luz, dia + noche * tex[..., None] * (0.35 + 0.65 * cresta ** SUELO_E["caida"]) * rel[..., 2:3],
                              tex, cresta, noche)
        lj = np.asarray(m["lejos"], F32)  # las colinas lejanas (como luz.frag)
        if lj.any():
            dirc = col_sol * F32(0.55 * sol_i * incid_s(h_s) * Es) if directa > 0.005 else np.zeros(3, F32)
            r_ = np.maximum(lj[..., 0:1], F32(1e-3))
            ld, ro = lj[..., 2:3] / r_, lj[..., 3:4] / r_  # la ladera (−1 este … +1 oeste) y la roca (la montaña, E11)
            if not hasattr(self.c, "_filas_monte"):
                self.c._filas_monte = filas_monte(m["lejos"])
            (sl, contr, fu), nl, lun = self._lejos_u(h_s, sol_i)
            alb = hierba + (np.asarray(ROCA, F32) - hierba) * ro
            nv = F32(0.0)
            if nl[2] < 1e8:  # (la nieve, sin las manchas del borde)
                alto = nl[0] + nl[1] * (np.arange(lj.shape[0], dtype=F32)[:, None, None] + 0.5)
                nv = smoothstep(-300.0, 360.0, alto - nl[2]) * smoothstep(0.0, 0.25, ro)
                alb = alb + (np.asarray(NIEVE_L, F32) - alb) * nv
            rasa = np.clip(1 + F32(contr) * ld * F32(sl), 0.12, 2.6)
            lejano = (alb * (amb_n * F32(0.42 * amb_i * Es) * F32(0.9) * (1 + 0.15 * ld * F32(sl)) + dirc * F32(fu) * rasa) + noche * (F32(0.6) + F32(0.55) * nv)
                      + alb * np.asarray(lun[:3], F32) * np.clip(1 + 0.9 * ld * F32(lun[3]), 0.1, 2.0))
            aire = np.asarray(self.horiz_c, F32)
            tarde, sombra, pie, inv = self._sierra_u(h_s)
            if tarde >= 0:
                altura = (pie - np.arange(lj.shape[0], dtype=F32)[:, None, None] - .5) * inv
                sol = smoothstep(-.16, .12, altura - sombra + .14 * ld * sl)
                aire = aire * (1 + F32(tarde) * np.array((-.27, -.26, .04), F32))
                tinte = np.array((.87, .94, 1.13), F32) + F32(tarde) * np.array((-.09, -.23, .18), F32)
                lejano *= tinte * (1 - .42 * tarde * (1 - sol))
                lejano += dirc * np.array((1., .61, .32), F32) * (tarde * sol * ro * np.maximum(0, .23 + ld * np.tanh(8 * sl) * 3.2))
            luz += lj[..., 1:2] * (aire + noche * F32(0.8)) + (lj[..., 0:1] - lj[..., 1:2]) * lejano
        np.clip(luz, 0, 1, out=luz)
        luz = luz.astype(H)
        self.cache = (clave, np.concatenate([luz, np.zeros(luz.shape[:2] + (1,), H)], -1))


# ─────────────────────────── lo oculto, a cualquier hora ───────────────────────────

CONTRASTE_OCULTO = 0.05  # diferencia de luminancia con el cielo de detrás (como CONTRASTE de generate.py: 3–8 %)


def a_oscuro(op):
    """De noche lo oculto es algo más claro que el cielo; de día, algo más oscuro (nunca más claro). El cambio, rápido
    y a mitad del crepúsculo (cuando el velo tapa la mitad de la noche)."""
    return float(ss(0.5, 0.6, op))


def gemelo_oscuro(arr):
    """De un sprite de luz (sumada: alfa 0) su gemelo que oscurece lo mismo que aclaraba: alfa = luminancia de la luz."""
    lum = np.clip(np.asarray(arr[..., :3], F32) @ LUMA, 0, 1)
    return cl.rgba(np.zeros(lum.shape + (3,), F32), lum)


class OcultosDia:
    """La frase, la espiral y las constelaciones a cualquier hora en su nivel de contraste. Las grabadas en awww quedan
    debajo del velo (de día casi no se ven): esto lo compensa, más claro antes de mitad del crepúsculo y más oscuro
    después, con la luminancia real del cielo detrás de cada píxel."""

    def __init__(self, c):
        self.c = c
        m = getattr(c, "ocultos", None)
        self.ok = m is not None
        self.cache = None
        if self.ok:
            ys, xs = np.nonzero(np.asarray(m) > 2)  # (> 0,01)
            self.ok = len(xs) > 0
            if self.ok:
                self.y0, self.y1, self.x0, self.x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
                self.m8 = np.asarray(m)[self.y0 : self.y1, self.x0 : self.x1].copy()  # en 8 bits (en coma flotante, al usarlo)
                self.luz = None  # el claro: se hace al usarlo
            if hasattr(c, "soltar"):
                c.soltar("ocultos")  # (con el recorte basta)

    def sprites(self, cielo):
        op = cielo.opacidad
        if not self.ok or op < 0.02:
            self.cache = self.luz = None
            return []
        x = a_oscuro(op)
        C = CONTRASTE_OCULTO
        out = []
        if x < 1:  # lo grabado se queda en C·(1 − op) bajo el velo: se añade lo que falta (encima)
            if self.luz is None:
                mf = self.m8.astype(F32) / F32(255)
                self.luz = cl.Sprite(self.x0, self.y0, cl.en_8bits(cl.rgba(mf[..., None] * _n((0.93, 0.92, 0.88)), np.zeros_like(mf)).astype(np.float16)))
            self.luz.opacidad = C * op * (1 - x)
            out.append(self.luz)
        else:
            self.luz = None
        L = cielo.luminancia()
        if x > 0 and L is not None:
            clave = (cielo.cache[0] if cielo.cache else None, round(x, 2))
            if self.cache is None or self.cache[0] != clave:
                q = getattr(cielo, "q_rgb", cielo.Q)
                Lp = np.maximum(muestrear(L, q, self.y0, self.y1, self.x0, self.x1), 0.04)
                # oscurece C (y lo que aún aclara lo grabado): alfa = (C + C·(1 − op)) / luminancia de detrás
                al = np.clip(self.m8.astype(F32) / F32(255) * (C * (2 - op) / Lp), 0, 0.5) * F32(x)
                self.cache = (clave, cl.Sprite(self.x0, self.y0, cl.en_8bits(cl.rgba(np.zeros(al.shape + (3,), F32), al.astype(F32)).astype(np.float16))))
            out.append(self.cache[1])
        return out


class LlamasDia:
    """De día el velo tapa también la hoguera de awww (sin huecos): estas llamas, más bajas y tenues, van encima.
    El resto de la luz del fuego la quita Brasas (debajo del velo)."""

    def __init__(self, c):
        self.c = c
        fr = getattr(c, "llamas_extra", None)
        self.ok = fr is not None
        self.frames = []
        if self.ok:
            from PIL import Image
            fr = np.asarray(fr)
            h, w = fr.shape[1:3]
            h2 = max(4, int(round(h / 1.45)))  # las de la capa son las avivadas (1,45 veces más altas)
            for f in fr:
                im = np.asarray(Image.fromarray(f).resize((w, h2), Image.BILINEAR), F32) / 255
                self.frames.append(cl.en_8bits(cl.rgba(im, np.zeros(im.shape[:2], F32))))
            self.dy = h - h2  # apoyadas abajo, donde las de awww

    def sprites(self, t, dia):
        if not self.ok or dia < 0.02:
            return []
        i = int((t * 12) % len(self.frames))
        x, y = float(self.c.llamas_xy[0]), float(self.c.llamas_xy[1]) + self.dy
        return [cl.Sprite(x, y, self.frames[i], opacidad=0.55 * dia)]


class HumoVivo:
    """El humo de la hoguera, gris, suave y semitransparente (como en la referencia), a cualquier hora: una tira de ruido
    que se repite (se calcula una vez) y sube deslizándose; el viento real lo tumba. Barato: ~6000 celdas por fotograma."""
    Q = 2

    def __init__(self, c):
        self.c, k = c, c.k
        q = self.Q
        self.alto, self.ancho = int(420 * k / q), int(220 * k / q)
        R = g.Ruido(77)
        yy, xx = np.mgrid[0 : 2 * self.alto, 0 : self.ancho].astype(F32)
        per = 2 * self.alto / 22.0
        self.ruido = [np.clip(0.5 + 0.9 * R.fbm(xx / 14.0 + o, yy / 22.0, 4, py=int(per)), 0, 1).astype(F32) for o in (0.0, 37.0)]
        self.x0, self.y0 = float(c.fx) - self.ancho * q / 2, float(c.fy) - 30 * k - self.alto * q
        v = (np.arange(self.alto, dtype=F32)[::-1] + 0.5) / self.alto  # 0 abajo … 1 arriba
        self.v = v
        self.cache = (None, None)

    def sprites(self, t, luz, op, viento_x=0.0):
        """luz: (r, g, b) con la que se ve (del cielo); op: opacidad; viento_x: componente del viento hacia la derecha."""
        if op < 0.02:
            return []
        clave = (int(t * 8), tuple(round(float(v_), 2) for v_ in luz), round(op, 2), round(viento_x, 1))
        if self.cache[0] == clave:
            return [self.cache[1]]
        q, a, w = self.Q, self.alto, self.ancho
        v = self.v
        sube = t * 9.0 / q  # celdas por segundo hacia arriba
        filas = []
        for i, (r, vel) in enumerate(zip(self.ruido, (1.0, 0.63))):
            fi = ((np.arange(a) + sube * vel) % (2 * a)).astype(int)
            filas.append(r[fi])
        dens = filas[0] * 0.6 + filas[1] * 0.4
        # la columna: estrecha abajo, se abre y se desvanece arriba; el viento la tumba (más cuanto más sube)
        ancho = (7 + 75 * v**1.1) / q
        centro = w / 2 + (viento_x * 9 + 4) * (v**1.6) * 6 / q + 3 * np.sin(v * 7 + t * 0.15) / q
        xx = np.arange(w, dtype=F32)[None, :]
        forma = np.exp(-(((xx - centro[:, None]) / ancho[:, None]) ** 2)) * (smoothstep(0, 0.06, v) * (1 - smoothstep(0.45, 1.0, v)))[:, None]
        al = np.clip(forma * (dens * 1.6 - 0.15), 0, 1) * F32(0.62 * op)
        col = np.asarray(luz, F32) * F32(0.5)
        arr = cl.rgba(col * al[..., None], al.astype(F32))
        spr = cl.Sprite(self.x0, self.y0, arr, escala=q)
        self.cache = (clave, spr)
        return [spr]


# ─────────────────────────── la Vía Láctea en su sitio ───────────────────────────


def gmst_grados(t):
    jd = t / 86400.0 + 2440587.5
    return (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360


_M = None


def _ecu_a_gal():
    """Matriz ICRS → galácticas (J2000)."""
    global _M
    if _M is None:
        _M = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
                       [0.4941094279, -0.4448296300, 0.7469822445],
                       [-0.8676661490, -0.1980763734, 0.4559837762]], F32)
    return _M


# (K6.3e) la Vía Láctea, fija en la izquierda (lo pidió el usuario: «que quede más bonito y lleno el fondo»), sin
# relación con las estrellas, que sí van en su sitio: el núcleo bajo, hacia la mitad izquierda, y la banda subiendo en
# diagonal hasta la esquina de arriba a la izquierda. Es la del cielo visto desde una latitud y una hora sidérea fijas,
# con el acimut girado (buscadas para eso). `[cielo] via_lactea_real = true`: la de verdad, girando con la hora.
VIA_ARTE = dict(lat=34.0, lst=268.0, giro=310.0)
VIA_BRILLO = 2.8  # (y más luminosa que la de los fotogramas de antes: que llene; el polvo, igual)


class ViaLactea:
    Q = 3

    def __init__(self, c, lugar, real=False):
        self.c, self.lugar, self.real = c, lugar, bool(real)
        self.ligera = True  # (sin sus mapas en la RAM: _cargar los hace la primera noche; los de la gráfica, `t_noche`)
        self.t_noche = None
        self.lat, self.lon = math.radians(lugar["lat"]), lugar["lon"]
        self.giro = 0.0
        if not self.real:
            self.lat, self.giro = math.radians(VIA_ARTE["lat"]), VIA_ARTE["giro"]
        self.ok = c.tiene("via_rgb") if hasattr(c, "tiene") else getattr(c, "via_rgb", None) is not None
        if self.ok:
            self.px, self.b0 = float(c.via_px), float(c.via_b0)
            self.w, self.h = c.W // self.Q + 1, c.H // self.Q + 1
        self.cache = None

    def _cargar(self):
        """Sus mapas, a la RAM (~25 MB): para subirlos a la gráfica o pintarla con numpy."""
        c, q = self.c, self.Q
        self.tex = np.asarray(c.via_rgb, F32)
        self.abs = np.asarray(c.via_abs, F32)
        yy, xx = np.mgrid[0 : self.h, 0 : self.w].astype(F32)
        alt, az = mirada(c, xx * q + q / 2, yy * q + q / 2)
        self.vis = cl.visible_media(c, q) * (alt > -2)
        a, z = np.radians(alt), np.radians(az - self.giro)
        # dirección de cada píxel en coordenadas horizontales → declinación y ángulo horario (fijos: solo dependen
        # del lugar); la hora solo gira la ascensión recta
        sd = np.sin(self.lat) * np.sin(a) + np.cos(self.lat) * np.cos(a) * np.cos(z)
        self.dec = np.arcsin(np.clip(sd, -1, 1))
        self.ha = np.arctan2(-np.sin(z) * np.cos(a), np.cos(self.lat) * np.sin(a) - np.sin(self.lat) * np.cos(a) * np.cos(z))
        self.ligera = False

    def _aligerar(self):
        self.ligera = True
        self.tex = self.abs = self.dec = self.ha = self.vis = None
        if hasattr(self.c, "soltar"):
            self.c.soltar("via_rgb", "via_abs")

    SOLTAR = 900.0  # s de día: fuera también de la gráfica (~20 MB); al anochecer se vuelve a subir

    def sprites(self, t, noche):
        if not self.ok or noche < 0.04:  # (con el Sol a más de 1,5°, el cielo iluminado la tapa del todo)
            if self.t_noche is not None and time.monotonic() - self.t_noche > self.SOLTAR:
                self.t_noche = self.cache = None
                if not self.ligera:
                    self._aligerar()
                G = gpu.puesta()
                if G is not None:
                    G.soltar_fijas(*((n, id(self)) for n in ("via_celdas", "via_rgb", "via_abs")))
            return []
        self.t_noche = time.monotonic()
        if gpu.activa("via"):
            try:
                self.cache = None
                return [self._pintar_gpu(t, noche)]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("via", e)
        if self.ligera:
            self._cargar()
        if self.cache is None or (self.real and abs(t - self.cache[0]) > 120) or abs(noche - self.cache[1]) > 0.05:
            lst = self._lst(t)
            ra = lst - self.ha
            v = np.stack([np.cos(self.dec) * np.cos(ra), np.cos(self.dec) * np.sin(ra), np.sin(self.dec)], -1)
            gal = v @ _ecu_a_gal().T
            l_ = np.degrees(np.arctan2(gal[..., 1], gal[..., 0])) % 360
            b_ = np.degrees(np.arcsin(np.clip(gal[..., 2], -1, 1)))
            th, tw = self.tex.shape[:2]
            u = np.clip(l_ * self.px, 0, tw - 1).astype(int)
            vv = np.clip((self.b0 - b_) * self.px, 0, th - 1).astype(int)
            dentro = (np.abs(b_) < self.b0 - 0.5) * self.vis * F32(noche)
            rgb = self.tex[vv, u] * (dentro[..., None] * F32(VIA_BRILLO))
            al = self.abs[vv, u] * dentro
            self.cache = (t, noche, cl.rgba(rgb.astype(F32), al.astype(F32)))
        return [cl.Sprite(0, 0, self.cache[2], escala=self.Q)]

    def _lst(self, t):
        if not self.real:
            return math.radians(VIA_ARTE["lst"])
        return math.radians((gmst_grados(t) + self.lon) % 360)

    @staticmethod
    def lavada(noche, luna):
        """Cuánto se ve: de noche, y menos con la Luna (llena y alta, casi nada: es lo primero que se pierde)."""
        if not luna:
            return noche
        return noche * (1 - 0.85 * float(luna.get("fase", 0.0)) ** 1.3 * ss(-3, 20, float(luna.get("alt", -90))))

    def _pintar_gpu(self, t, noche):
        """Lo mismo en la GPU (shaders/via.frag), girando continua (numpy: cada 2 min, a saltos de ~10 px)."""
        G = gpu.obtener()
        if self.ligera and ("via_celdas", id(self)) not in G.fijas:
            self._cargar()
        celdas = G.fija(("via_celdas", id(self)), lambda: np.stack([self.dec, self.ha, self.vis, np.zeros_like(self.vis)], -1).astype(F32),
                        filtro=gl.NEAREST)
        rgb = G.fija(("via_rgb", id(self)), lambda: self.tex.astype(np.float16), filtro=gl.NEAREST)
        ab = G.fija(("via_abs", id(self)), lambda: self.abs.astype(np.float16), filtro=gl.NEAREST)
        if not self.ligera:  # ya en la GPU: fuera de la RAM (~25 MB)
            self._aligerar()
        lz = G.lienzo(("via", id(self)), self.w, self.h)
        prog = G.programa("via")
        lst = self._lst(t)
        M = _ecu_a_gal()
        clave = (round(lst, 4), round(noche, 3))  # 0,006°: ~0,1 px de giro

        def poner(p):
            p.tex("celdas", 0, celdas)
            p.tex("via_rgb", 1, rgb)
            p.tex("via_abs", 2, ab)
            p.u("lst", lst)
            for i in range(3):
                p.u(f"M{i}", *map(float, M[i]))
            p.u("px", self.px)
            p.u("b0", self.b0)
            p.u("noche", noche)
            p.u("brillo", VIA_BRILLO)

        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, clave))
        spr.escala = self.Q
        return spr
