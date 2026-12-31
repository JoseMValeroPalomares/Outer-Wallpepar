"""
El mundo real en la escena (Fase 8, bloque 4) y los eventos astronómicos reales (Fase 9).

- Día y noche con el Sol real de Jaén (ajustes.toml, [lugar]). La escena sigue siendo nocturna en espíritu: de día, un crepúsculo azul
  (velo azulado que atenúa las estrellas sin borrarlas; al pararte a mirar, se aclara la noche) y, al amanecer y al
  atardecer, un resplandor cálido en el horizonte por el lado del Sol. En un eclipse de Sol, vuelve la noche un rato.
- La Luna real: fase, posición (sale por la izquierda, el este, y se pone por la derecha) y su luz sobre la escena.
  Superluna, algo mayor y más brillante; en un eclipse de Luna se oscurece y, si es total, se vuelve rojiza.
- Los planetas (Venus, Marte, Júpiter, Saturno) siempre en su sitio real; en una conjunción, con algo más de halo
  ([mundo] planetas = false los quita).
- El arco iris tras la lluvia (o con lluvia floja) y el Sol entre 0° y 55°, en su sitio real ([mundo] arcoiris).
- Rayos crepusculares con el Sol entre −4° y 6° y nubes a medias ([mundo] rayos_crepusculares).
- El halo de 22° con cirros, alrededor del Sol (con parhelios si está bajo) o de la Luna gibosa alta ([mundo] halo).
- Estaciones: hojas que caen en otoño, nieve en invierno, flores en primavera, más luciérnagas en verano.
- Música (MPRIS/playerctl): los instrumentos junto a la hoguera brillan con el ritmo (energía del audio a 8 kHz, solo
  en memoria y solo mientras suena algo) o, si no se puede, con un pulso lento.
- Batería baja: la hoguera se va apagando; al enchufar, revive con un chisporroteo.

Ajustes en ajustes.toml, [mundo]. Pruebas: generate.py --mundo …, outer-evento --hora / --estacion / --bateria.
"""

import datetime as dt
import math
import os
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

import cielo as cl
import efectos
import escena
import estilo
import generate as g
import gpu
import luna as lunar
from generate import F32, TAU, smoothstep, ss

ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "outer-wallpaper"


def a_pantalla(c, alt, az):
    """Altura y acimut reales → píxel. Miramos al sur: el este a la izquierda, el oeste a la derecha (escena.py)."""
    return escena.a_pantalla(c, alt, az)


# ─────────────────────────── día y noche ───────────────────────────


DESTELLO_ALT = 18.0  # (K6.1) la altura con la que proyecta sus sombras (grados)
DESTELLO_GANANCIA = 3.0  # (K6.1) el destello de la supernova: cuánto más que la luz del día sobre el paisaje


# ─────────────────────────── la Luna ───────────────────────────


class Luna:
    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.cache = self.ultima = None
        self.rojo = 0.

    def sprites(self, astro, t, dia=0.0, tiempo=None):
        import cielofisico as cf
        self.ultima, self.rojo = None, 0.
        l = astro.luna(t)
        if l is None or l["alt"] < -1:
            return []
        c = self.c
        cosecha = self.cosecha(astro, t) * (1 - ss(4, 16, l["alt"]))
        R = lunar.radio(l, self.cfg, c.k, cosecha)
        if R <= 0:
            return []
        tiempo = tiempo or {}
        polvo = max(ss(15000, 2000, tiempo.get("visib", 30000)), ss(30, 36, tiempo.get("temp", 15)), cosecha)
        sombra = tuple(round(v, 3) for v in l["sombra"]) if l["sombra"] else None
        clave = (round(l["fase"], 4), round(l["limbo"], 1), round(l["polo"], 1), round(R, 2),
                 round(min(21, l["alt"]), 1), round(dia, 2), round(polvo, 2), sombra)
        if self.cache is None or self.cache[0] != clave:
            self.cache = (clave, lunar.disco(R, l, dia, polvo))
        arr = self.cache[1]
        n = arr.shape[0]
        x, y = a_pantalla(c, l["alt"], l["az"])
        # Al salir debe asomar primero el borde superior. Arriba, conservar el centro astronómico.
        _, borde = a_pantalla(c, l["alt"] + cf.ALT_PUESTA, l["az"])
        y += (borde + R - y) * (1 - ss(-1, 7, l["alt"]))
        vis = ss(-1, 1.5, l["alt"])
        brillo = l["brillo"] * (384400 / l["dist"])**2 * vis * (1 - dia)
        self.rojo = l["rojo"] * vis * (1 - dia)
        out = []
        if brillo > 0.01:
            col = lunar.color(l["alt"], polvo)
            out += cl.limpiar([cl.punto(c, x, y, R * 2.2, 0.06 * brillo, col, tapar=True)])
        if self.rojo > 0.005:
            out += cl.limpiar([cl.punto(c, x, y, R * 1.65, 0.18 * self.rojo, (1., 0.16, 0.045), tapar=True)])
        pos = (round(x - n / 2), round(y - n / 2), id(arr))
        if getattr(self, "_tapada", (None,))[0] != pos:
            self._tapada = (pos, cf.tapar_disco(c, arr, pos[0], pos[1]))
        if self._tapada[1] is not None:
            out.append(cl.Sprite(pos[0], pos[1], self._tapada[1]))
        self.ultima = (x, y, R, brillo)
        return out

    def cosecha(self, astro, t):
        """1 en los días de la luna de la cosecha (la llena más cerca del equinoccio de otoño) o si se prueba."""
        if t < getattr(self, "cosecha_forzada", 0):
            return 1.0
        if getattr(self, "_cosechas", (None,))[0] is not astro.eventos:  # (una vez por lectura, no en cada fotograma)
            llenas = [e["t"] for e in astro.de_tipo("luna_llena", "superluna")]
            self._cosechas = (astro.eventos, [min(llenas, key=lambda x: abs(x - e["t"])) for e in astro.de_tipo("estacion")
                                              if e.get("estacion") == 2 and llenas])
        return 1.0 if any(abs(t - cerca) < 1.3 * 86400 for cerca in self._cosechas[1]) else 0.0

    def luces(self, astro, t, dia=0.0):
        l = astro.luna(t)
        if not l:
            return []
        i = 0.035 * l["brillo"] * (384400 / l["dist"])**2 * ss(-1, 16, l["alt"]) * (1 - dia)
        return [("cielo", (0.75, 0.8, 0.95), i)] if i > 0.002 else []


class Planetas:
    """Venus, Marte, Júpiter y Saturno, siempre en su sitio real (astro.npz): un punto con un halo pequeño, con el
    brillo y el color de cada uno. Venus sale ya en el crepúsculo (el lucero del alba o de la tarde, con el Sol hasta
    unos −2°); los demás, con el Sol por debajo de unos −6°. En una conjunción, algo más de halo. Van justo encima del
    velo del cielo (un punto de luz se suma al cielo del crepúsculo, no queda detrás) y debajo de las nubes, que los
    tapan. (No son los planetas inventados de la estrella del ciclo.)"""

    # brillo relativo (≈ magnitud: Venus −4, Júpiter −2,5, Marte de +1 a −2, Saturno +0,5), color, y con qué Sol se ven
    DATOS = {"venus": (1.0, (1.0, 0.98, 0.93), -1.0, -5.0), "jupiter": (0.72, (1.0, 0.94, 0.82), -5.0, -9.0),
             "mars": (0.5, (1.0, 0.62, 0.42), -5.0, -9.0), "saturn": (0.42, (1.0, 0.9, 0.68), -5.0, -9.0)}

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.cache = {}

    def sprites(self, astro, t, sol_alt):
        if sol_alt is None or sol_alt > -1:
            return []
        conj = set()
        for e in astro.en_curso(t, "conjuncion", margen=1.5 * 86400):
            conj.update(e["cuerpos"])
        c, k = self.c, self.c.k
        out = []
        for nombre, (brillo, col, sol_ini, sol_fin) in self.DATOS.items():
            p = astro.planeta(nombre, t)
            if p is None or p[0] < -0.5:
                self.cache.pop(nombre, None)
                continue
            b = brillo * ss(sol_ini, sol_fin, sol_alt) * ss(-0.5, 2.5, p[0])  # tras la loma al salir y al ponerse
            if b < 0.01:
                self.cache.pop(nombre, None)
                continue
            x, y = a_pantalla(c, *p)
            en_conj = nombre in conj
            clave = (round(x * 4), round(y * 4), round(b * 60), en_conj)  # se rehace al moverse ¼ de píxel
            if self.cache.get(nombre, (None,))[0] != clave:
                halo = (0.12 if en_conj else 0.07) * b
                spr = cl.limpiar([cl.punto(c, x, y, 0.8 * k, 1.4 * b, col), cl.punto(c, x, y, (5 if en_conj else 3.2) * k, halo, col)])
                self.cache[nombre] = (clave, spr)
            out += self.cache[nombre][1]
        return out


def rejilla(c, q=4):
    """(alt, az, cielo) a 1/q: la altura y el acimut (radianes) de cada celda, deshaciendo a_pantalla, y cuánto cielo
    visible tiene. La piden el halo y el arco iris al dibujarse (una vez por minuto como mucho): no se guarda (4 MB)."""
    w, h = c.W // q + 1, c.H // q + 1
    yy, xx = np.mgrid[0:h, 0:w].astype(F32)
    X, Y = (xx + 0.5) * q, (yy + 0.5) * q
    alt, az = escena.mirada(c, X, Y)
    az = np.radians(az).astype(F32)
    alt = np.radians(np.clip(alt, -5, 89)).astype(F32)
    return alt, az, cl.visible_media(c, q)


def distancia(alt, az, a0, z0):
    """Distancia angular (grados) de cada celda a (a0, z0) en grados."""
    a0, z0 = math.radians(a0), math.radians(z0)
    cosd = np.sin(alt) * math.sin(a0) + np.cos(alt) * math.cos(a0) * np.cos(az - z0)
    return np.degrees(np.arccos(np.clip(cosd, -1, 1))).astype(F32)


def _cerca(vieja, nueva, pasos=8):
    """¿Son casi la misma clave? (números a pocos pasos; lo demás, igual): entonces lo nuevo puede hacerse en otro hilo."""
    return all(abs(a - b) <= pasos if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b for a, b in zip(vieja, nueva))


def _rehacer(obj, clave, hacer):
    """obj.cache = (clave, hacer()), en otro hilo: mientras, lo de antes (el Sol avanza despacio) o nada (la primera vez: entran con un
    fundido desde cero). Con un salto (otra hora), ya. Eran 25–170 ms en el hilo que dibuja, una vez por minuto. → ¿hay algo que pintar?"""
    import cielofisico as cf

    def calcular():
        obj.cache = (clave, hacer())
    cf.rehacer_aparte(obj, obj.cache is not None and not _cerca(obj.cache[0], clave), calcular)
    return obj.cache is not None


class Halo:
    """El halo de 22° (y, con el Sol bajo, los parhelios): con cirros (tiempo["altas"] ≥ 0,5) alrededor del Sol, o de
    noche alrededor de la Luna (fase > 0,5) alta. Geometría real: cada punto del cielo se pasa a (altura, acimut)
    deshaciendo a_pantalla y se mide su distancia angular al astro; el anillo, con el borde de dentro nítido y rojizo y
    el de fuera difuso y azulado. Luz aditiva a 1/4, solo sobre el cielo visible, encima de las nubes (se forma en los
    cirros). Se rehace solo al moverse el astro 0,2° (una vez por minuto o menos)."""

    Q = 4
    R = 22.0

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.cache = None

    def _anillo(self, alt, az, parhelios, blanco=0.0):
        a0, z0 = math.radians(alt), math.radians(az)
        r_alt, r_az, cielo = rejilla(self.c, self.Q)
        u = distancia(r_alt, r_az, alt, az) - self.R
        dentro = np.exp(-((u / 0.6) ** 2))  # el borde de dentro, nítido
        fuera = np.exp(-np.maximum(u, 0) / 3.5) * (u > 0)  # hacia fuera se apaga despacio
        r = np.where(u < 0, np.exp(-((u / 0.45) ** 2)), np.exp(-np.maximum(u - 0.2, 0) / 1.6))
        g_ = np.where(u < 0.3, np.exp(-(((u - 0.3) / 0.55) ** 2)), np.exp(-np.maximum(u - 0.5, 0) / 2.4))
        b = np.where(u < 0.8, np.exp(-(((u - 0.8) / 0.7) ** 2)), np.exp(-np.maximum(u - 0.8, 0) / 4.0))
        rgb = np.stack([0.95 * r + 0.25 * fuera, 0.85 * g_ + 0.28 * fuera, 0.8 * b + 0.34 * fuera], -1) * (0.55 + 0.45 * dentro)[..., None]
        if parhelios > 0.01:  # dos manchas a la altura del Sol, algo más allá de 22°, rojas hacia el Sol y con cola blanca
            da = math.radians(self.R + 0.1 * alt)
            cdz = (math.cos(da) - math.sin(a0) ** 2) / max(1e-6, math.cos(a0) ** 2)
            dz = math.acos(max(-1.0, min(1.0, cdz)))
            for s in (-1, 1):
                ddz = np.degrees(r_az - (z0 + s * dz)) * s  # > 0 hacia fuera
                dal = np.degrees(r_alt - a0)
                vert = np.exp(-((dal / 1.1) ** 2))
                mancha = vert * np.exp(-((ddz / 0.9) ** 2))
                cola = vert * np.exp(-np.maximum(ddz, 0) / 3.0) * (ddz > 0) * 0.35
                rgb = rgb + (mancha[..., None] * np.array((1.4, 1.0, 0.65), F32) + cola[..., None] * np.array((0.9, 0.92, 1.0), F32)) * F32(parhelios * 2.2)
        if blanco > 0:  # el de la Luna: casi sin color (de noche el ojo no lo distingue)
            rgb = rgb * F32(1 - blanco) + rgb.mean(-1, keepdims=True) * np.array((0.95, 0.97, 1.0), F32) * F32(blanco)
        rgb = rgb * cielo[..., None]
        return cl.en_8bits(cl.rgba(rgb.astype(F32), np.zeros(rgb.shape[:2], F32)))

    def sprites(self, astro, t, sol_alt, sol_az, tiempo, f_dia):
        if not tiempo:
            return []
        altas = float(tiempo.get("altas", 0.0))
        if altas < 0.5:
            self.cache = None
            return []
        tapan = (1 - 0.85 * float(tiempo.get("bajas", 0.0))) * (1 - 0.5 * float(tiempo.get("medias", 0.0)))
        cir = float(ss(0.5, 1.0, altas)) * 0.5 + 0.5
        quien = None
        if sol_alt is not None and sol_alt > 0:
            quien, alt, az = "sol", sol_alt, sol_az
            fuerza = 0.10 * cir * float(ss(0, 4, sol_alt))
            parhelios = 0.6 * float(1 - ss(20, 32, sol_alt))
        else:
            l_ = astro.luna(t) if self.cfg.get("luna", True) else None
            if l_ is not None and l_["brillo"] > 0.5 and l_["alt"] > 15:
                quien, alt, az = "luna", float(l_["alt"]), float(l_["az"])
                fuerza = 0.05 * cir * float(ss(0.5, 0.9, l_["brillo"])) * float(ss(15, 25, l_["alt"])) * (1 - f_dia)
                parhelios = 0.0  # los paraselenios casi no se ven
        if quien is None or fuerza * tapan < 0.004:
            self.cache = None
            return []
        clave = (quien, round(alt * 5), round(az * 5), round(parhelios, 1))
        if self.cache is None or self.cache[0] != clave:
            if not _rehacer(self, clave, lambda: self._anillo(alt, az, parhelios, 0.85 if quien == "luna" else 0.0)):
                return []
        return [cl.Sprite(0, 0, self.cache[1], escala=self.Q, opacidad=min(1.0, fuerza * tapan))]


class ArcoIris:
    """El arco iris con su geometría real: centro en el punto antisolar (alt = −Sol, az = Sol + 180°), el primario a 42°
    (rojo fuera, violeta dentro), el secundario a 51°, tenue y al revés, el cielo algo más claro dentro del primario y
    la banda oscura de Alejandro entre los dos. Miramos al sur: en invierno sale sobre todo el pie del arco en un borde;
    en verano, por la tarde, el arco entero a la izquierda.

    Cuándo («un poco más fácil de ver»): ha llovido en las 2 últimas horas (Clima.ult_lluvia) o llueve flojo ahora
    (llovizna o < 2 mm/h), el Sol entre 0° y 55° y no tapado del todo (cobertura de las nubes reales < 0,9). Entra y se
    va con un fundido de ~90 s. Encima del velo y debajo de las nubes (las de delante lo tapan). outer-evento --arcoiris lo
    enciende 10 min (sin lluvia; sigue haciendo falta el Sol)."""

    Q = 4
    PRUEBA = ESTADO / "prueba_arcoiris"

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.cache = None
        self.f, self.t_ant, self.t_prueba, self.forzado = 0.0, None, 0.0, 0.0

    def _arco(self, sol_alt, sol_az):
        r_alt, r_az, cielo = rejilla(self.c, self.Q)
        d = distancia(r_alt, r_az, -sol_alt, sol_az + 180)
        def banda(r, s):
            return np.exp(-(((d - r) / s) ** 2))
        rgb = np.stack([banda(42.0, 0.75) + 0.35 * banda(41.4, 0.6),  # primario: rojo fuera …
                        0.9 * banda(41.3, 0.6) + 0.3 * banda(41.9, 0.5),
                        0.95 * banda(40.6, 0.6)], -1)  # … violeta dentro
        rgb = rgb + 0.38 * np.stack([banda(50.5, 0.9), 0.9 * banda(51.3, 0.9), 0.95 * banda(52.0, 0.9)], -1)  # secundario
        dentro = (np.exp(np.minimum(d - 40.3, 0) / 9.0) * (d < 40.3) + banda(40.3, 0.6) * (d >= 40.3)) * 0.16
        rgb = rgb + dentro[..., None] * np.array((0.92, 0.95, 1.0), F32)  # el cielo, más claro dentro del arco
        alejandro = smoothstep(42.4, 43.6, d) * (1 - smoothstep(49.0, 50.2, d)) * 0.18  # la banda oscura de Alejandro
        hor = smoothstep(math.radians(-1.0), math.radians(1.5), r_alt)  # el pie nace en la loma
        rgb = rgb * (cielo * hor)[..., None]
        alfa = alejandro * cielo * hor
        return cl.en_8bits(cl.rgba(rgb.astype(F32), alfa.astype(F32)))

    def objetivo(self, t, sol_alt, tiempo, ult_lluvia, cubierto):
        if t - self.t_prueba > 2:
            self.t_prueba = t
            try:
                self.forzado = float(self.PRUEBA.read_text())
            except (OSError, ValueError):
                self.forzado = 0.0
        if sol_alt is None or sol_alt <= 0 or sol_alt >= 55:
            return 0.0
        alto = 1 - float(ss(42, 55, sol_alt)) * 0.5  # con el Sol alto apenas asoma un trozo
        if t < self.forzado:
            return alto
        if not tiempo or cubierto >= 0.9:
            return 0.0
        cod = int(tiempo.get("codigo", 0))
        mm = max(float(tiempo.get("lluvia", 0.0)), float(tiempo.get("precipitacion", 0.0)))
        flojo = (51 <= cod <= 57) or (0.05 < mm < 2.0)
        fuerte = mm >= 2.0 or cod in (63, 65, 66, 67, 81, 82, 95, 96, 99)
        reciente = ult_lluvia is not None and 0 <= t - ult_lluvia < 2 * 3600 and not fuerte and mm < 0.05
        if not (flojo or reciente):
            return 0.0
        tapado = 1 - float(ss(0.6, 0.9, cubierto))
        return alto * tapado * (1.0 if flojo else 1 - 0.5 * max(0.0, t - ult_lluvia) / 7200)

    def sprites(self, t, sol_alt, sol_az, tiempo, ult_lluvia, cubierto):
        obj = self.objetivo(t, sol_alt, tiempo, ult_lluvia, cubierto)
        dt = 1e9 if self.t_ant is None else max(0.0, t - self.t_ant)  # al arrancar, ya está como toca
        self.t_ant = t
        paso = dt / 90.0
        self.f = obj if abs(obj - self.f) <= paso else self.f + math.copysign(paso, obj - self.f)
        if self.f < 0.01:
            self.cache = None
            return []
        clave = (round(sol_alt * 5), round(sol_az * 5))
        if self.cache is None or self.cache[0] != clave:
            if not _rehacer(self, clave, lambda: self._arco(sol_alt, sol_az)):
                return []
        return [cl.Sprite(0, 0, self.cache[1], escala=self.Q, opacidad=min(1.0, 0.22 * self.f))]


class RayosCrepusculares:
    """Haces de luz y de sombra que salen del Sol (aunque ya esté bajo el horizonte) y se abren por el cielo: con el
    Sol entre −4° y 6° y nubes a medias (bajas o medias entre 15 % y 75 %; las nubes son las que cortan la luz). Ruido
    solo en el ángulo, a 1/4, del color cálido del momento. Luz aditiva y sombra (algo de alfa), encima del velo y
    debajo de las nubes. Se rehace solo al moverse el Sol ~0,2°, al cambiar las nubes o cada 40 s (los haces van
    cambiando despacio, como las nubes que los cortan)."""

    Q = 4

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        rng = np.random.default_rng(909)
        self.k = rng.uniform(5, 24, 7).astype(F32)  # «frecuencias» angulares: pocos haces, anchos y desiguales
        self.fase = rng.uniform(0, TAU, 7).astype(F32)
        self.vel = rng.uniform(-0.003, 0.003, 7).astype(F32)  # rad/s: cambian despacio
        self.cache = None

    @staticmethod
    def fuerza(sol_alt, tiempo):
        if sol_alt is None or not tiempo or not (-4 < sol_alt < 6):
            return 0.0
        n = max(float(tiempo.get("bajas", 0.0)), float(tiempo.get("medias", 0.0)))
        nubes = float(ss(0.12, 0.25, n)) * (1 - float(ss(0.65, 0.8, n)))
        sol = float(ss(-4, -2, sol_alt)) * (1 - float(ss(3.5, 6, sol_alt)))
        return nubes * sol

    def _haces(self, xs, ys, t, col):
        cielo = cl.visible_media(self.c, self.Q)
        yy, xx = np.mgrid[0 : cielo.shape[0], 0 : cielo.shape[1]].astype(F32)
        dx, dy = (xx + 0.5) * self.Q - xs, (yy + 0.5) * self.Q - ys
        r = np.sqrt(dx * dx + dy * dy)
        th = np.arctan2(dx, -dy)  # 0 hacia arriba
        n = np.zeros_like(th)
        for k, f, v in zip(self.k, self.fase, self.vel):
            n += np.cos(k * th + f + v * t)
        n /= 2.6  # ~[-1, 1]
        luz = smoothstep(0.1, 0.95, n)
        sombra = smoothstep(0.1, 0.95, -n)
        W = self.c.W
        caida = np.exp(-r / (0.5 * min(W, 2400))) * smoothstep(0.02 * W, 0.1 * W, r) * cielo
        rgb = (luz * caida)[..., None] * np.asarray(col, F32)
        alfa = sombra * caida * 0.5
        return cl.en_8bits(cl.rgba(rgb.astype(F32), alfa.astype(F32)))

    def sprites(self, t, sol_alt, sol_az, tiempo, color_h):
        f = self.fuerza(sol_alt, tiempo)
        if f < 0.02:
            self.cache = None
            return []
        c = self.c
        xs, ys = a_pantalla(c, max(sol_alt, 0.0), sol_az)
        if sol_alt < 0:  # bajo el horizonte: por debajo de la loma, en su dirección (como las nubes)
            ys = float(c.perfil[int(min(max(xs, 0), c.W - 1))]) + (-sol_alt) * 12 * c.k
        n = max(float(tiempo.get("bajas", 0.0)), float(tiempo.get("medias", 0.0)))
        clave = (round(sol_alt * 5), round(sol_az * 5), round(n * 20), int(t // 40))
        if self.cache is None or self.cache[0] != clave:
            calido = np.array((1.0, 0.62, 0.36), F32)
            h = np.asarray(color_h, F32)
            col = calido * 0.7 + (h / max(1e-3, float(h.max()))) * 0.3 if float(np.max(h)) > 0.01 else calido
            if not _rehacer(self, clave, lambda: self._haces(xs, ys, t, col)):
                return []
        return [cl.Sprite(0, 0, self.cache[1], escala=self.Q, opacidad=min(1.0, 0.05 * f))]


# ─────────────────────────── estaciones ───────────────────────────


class Nieve:
    """Copos en dos capas de mosaico que se desplazan: ninguna textura nueva por fotograma."""

    def __init__(self, c, densidad=1.0):
        self.c = c
        k = c.k
        rng = np.random.default_rng([g.SEMILLA, 88])
        self.tw, self.th = int(480 * k), int(360 * k)
        self.capas = []
        for prof, n, tam, b, vel in ((0, 70, 0.8, 0.45, 22), (1, 36, 1.35, 0.6, 38)):
            capa = np.zeros((self.th, self.tw, 3), F32)
            for _ in range(int(n * densidad)):
                g.gauss(capa, rng.uniform(0, self.tw), rng.uniform(0, self.th), tam * k * rng.uniform(0.8, 1.3),
                        b * rng.uniform(0.6, 1.0), (0.92, 0.95, 1.0), corte=3)
            a = np.clip(capa.max(axis=2) * 0.6, 0, 1)
            self.capas.append((cl.en_8bits(cl.rgba(capa, a.astype(F32))), vel * k, prof))

    def sprites(self, t, fuerza):
        if fuerza <= 0.01:
            return []
        c = self.c
        out = []
        for arr, vel, prof in self.capas:
            dy = (t * vel) % self.th
            dx = (math.sin(t * 0.07 + prof) * 30 + t * vel * 0.15) % self.tw
            for i in range(-1, c.W // self.tw + 1):
                for j in range(-1, c.H // self.th + 1):
                    out.append(cl.Sprite(i * self.tw + dx, j * self.th + dy, arr, opacidad=fuerza))
        return out


class Hojas:
    """Otoño: de vez en cuando cae una hoja de los árboles del campamento, meciéndose."""

    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.rng = np.random.default_rng()
        self.hojas = []
        self.dibujos = {}  # (giro, fundido, luz, color) → array (memoria LRU)
        self.t_ant = None
        ax, ay = float(c.arbol_hamaca[0]), float(c.arbol_hamaca[1])
        k = c.k
        self.copas = [(ax, ay - 120 * k, 50 * k), (c.fx + 330 * k, ay - 110 * k, 45 * k)]

    def sprites(self, t, fuerza, viento=0.0):
        k = self.c.k
        if self.t_ant == t:  # ya dibujadas en este fotograma (otoño y rachas a la vez)
            return []
        dt = 0.0 if self.t_ant is None else min(1.0, t - self.t_ant)
        self.viento = viento
        self.t_ant = t
        if fuerza > 0 and self.rng.random() < dt * self.cfg.get("hojas_por_min", 9) / 60 * fuerza:
            cx, cy, r = self.copas[int(self.rng.integers(len(self.copas)))]
            col = [(0.55, 0.25, 0.08), (0.62, 0.38, 0.1), (0.45, 0.16, 0.06), (0.5, 0.32, 0.12)][int(self.rng.integers(4))]
            self.hojas.append(dict(t0=t, x=cx + self.rng.uniform(-r, r), y=cy + self.rng.uniform(-r * 0.4, r * 0.4),
                                   v=self.rng.uniform(9, 16) * k, a=self.rng.uniform(10, 24) * k, w=self.rng.uniform(0.5, 1.1),
                                   p=self.rng.uniform(0, TAU), col=col))
        out = []
        vivas = []
        for h in self.hojas:
            e = t - h["t0"]
            x = h["x"] + h["a"] * math.sin(h["w"] * e + h["p"]) + (4 + getattr(self, "viento", 0.0) * 9) * k * e
            y = h["y"] + h["v"] * e
            suelo = float(self.c.cupula[int(min(max(x, 0), self.c.W - 1))]) + 6 * k
            if y > suelo + 10 * k or e > 40:
                continue
            vivas.append(h)
            giro = abs(math.cos(h["w"] * 2.3 * e + h["p"]))  # da vueltas: se ve de canto y de cara
            n = int(2 * 6 * k) + 2
            fundido = 1 - ss(suelo - 4 * k, suelo + 10 * k, y)
            cerca = math.exp(-abs(x - self.c.fx) / (400 * k))  # cerca de la hoguera, su luz las enciende
            # el dibujo, en pasos que no se notan (giro, fundido, luz): se reutiliza y la capa no hace texturas nuevas
            clave = (round(giro * 10), round(fundido * 10), round(cerca * 20), h["col"])
            arr = self.dibujos.pop(clave, None)
            if arr is None:
                alfa = np.zeros((n, n), F32)
                g.gauss(alfa[..., None], n / 2, n / 2, 2.2 * k, 1.0, (1.0,), sy=(0.3 + 0.7 * clave[0] / 10) * 1.3 * k, corte=3)
                alfa = np.clip(alfa * 1.8, 0, 0.95) * F32(clave[1] / 10)
                capa = alfa[..., None] * np.array(h["col"], F32) * F32(0.5 + 0.6 * clave[2] / 20)
                arr = cl.rgba(capa.astype(F32), alfa.astype(F32))
                if len(self.dibujos) > 160:
                    self.dibujos.pop(next(iter(self.dibujos)))
            self.dibujos[clave] = arr
            out.append(cl.Sprite(x - n / 2, y - n / 2, arr))
        self.hojas = vivas
        return out


# ─────────────────────────── música ───────────────────────────


class Musica:
    """¿Suena algo? (playerctl) y, si se puede, su ritmo (energía del audio a 8 kHz, solo en memoria)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.sonando = False
        self.golpe = 0.0  # 0…1, decae tras cada golpe
        self.t_golpe = 0.0
        self.ritmo = False  # True si el detector funciona; si no, pulso lento
        self.proc = None
        self.pausada = False  # la capa no se ve (pantalla apagada, bloqueo, pantalla completa): todo quieto
        threading.Thread(target=self._vigilar, daemon=True).start()

    @staticmethod
    def suena_algo():
        """¿Algún reproductor (MPRIS, como lee playerctl) está sonando? Por D-Bus: sin lanzar procesos."""
        try:
            from gi.repository import Gio, GLib
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            nombres = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames",
                                    None, GLib.VariantType("(as)"), Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]
            for n in nombres:
                if not n.startswith("org.mpris.MediaPlayer2."):
                    continue
                try:
                    v = bus.call_sync(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get",
                                      GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "PlaybackStatus")),
                                      GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 500, None).unpack()[0]
                    if v == "Playing":
                        return True
                except Exception:
                    continue
        except Exception:
            pass
        return False

    def _vigilar(self):
        while True:
            if self.pausada:  # nadie mira: se suelta pw-record (el bucle de _escuchar acaba) y se pregunta cada 10 s
                self.sonando = False
                time.sleep(10.0)
                continue
            sonando = self.suena_algo()
            if sonando and not self.sonando and self.cfg.get("ritmo", True):
                threading.Thread(target=self._escuchar, daemon=True).start()
            self.sonando = sonando
            time.sleep(2.0)

    def _escuchar(self):
        """Onsets por energía: un golpe cuando la energía de 32 ms supera mucho a su media reciente."""
        try:
            self.proc = subprocess.Popen(["pw-record", "-P", "{ stream.capture.sink=true node.name=parate-a-mirar-ritmo }",
                                          "--rate", "8000", "--channels", "1", "--format", "s16", "-"],
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            self.ritmo = False
            return
        bloque = 256 * 2  # 32 ms
        detector = Onsets()
        while self.sonando:
            datos = self.proc.stdout.read(bloque)
            if not datos:
                break
            x = np.frombuffer(datos, np.int16).astype(np.float32) / 32768
            if detector.bloque(x):
                self.t_golpe = time.time()
            self.ritmo = detector.vivo()
        self.proc.terminate()
        try:
            self.proc.wait(timeout=2)  # sin esperar, quedaría un zombi
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc = None
        self.ritmo = False

    def pulso(self, t):
        """0…1: cuánto brillan los instrumentos ahora."""
        if not self.sonando:
            return 0.0
        if self.ritmo:
            return math.exp(-(t - self.t_golpe) / 0.18)
        return 0.5 + 0.5 * math.sin(TAU * t / 2.4)  # pulso lento


class Onsets:
    """Detector de golpes por energía (sirve para el audio real y para las pruebas)."""

    def __init__(self):
        self.media, self.n, self.ultimo, self.golpes = 1e-6, 0, -10, []

    def bloque(self, x):
        self.n += 1
        e = float(np.mean(x * x))
        golpe = e > 2.2 * self.media and e > 1e-5 and self.n - self.ultimo > 7  # ≥ 224 ms entre golpes
        self.media = 0.92 * self.media + 0.08 * e
        if golpe:
            self.ultimo = self.n
            self.golpes.append(self.n)
            self.golpes = self.golpes[-16:]
        return golpe

    def vivo(self):
        """¿Hay ritmo (golpes regulares recientes)? Si no, mejor el pulso lento."""
        return len(self.golpes) >= 4 and self.n - self.golpes[-1] < 60


class Instrumentos:
    """El brillo de los instrumentos junto a la hoguera al ritmo de la música."""

    def __init__(self, c):
        self.c = c
        k = c.k * 1.2
        en = lambda xr, yr: (c.fx + xr * k, c.fy + yr * k)  # noqa: E731
        self.puntos = [en(-84, 2), en(-46, 6), en(7, 37)]  # banjo, tambor, flauta

    def sprites(self, pulso):
        if pulso <= 0.01:
            return []
        k = self.c.k
        out = []
        for x, y in self.puntos:
            out += cl.limpiar([cl.punto(self.c, x, y, 8 * k, 0.1 * pulso, (1.0, 0.75, 0.45), tapar=False),
                               cl.punto(self.c, x, y, 2.2 * k, 0.16 * pulso, (1.0, 0.85, 0.6), tapar=False)])
        return out


# ─────────────────────────── batería ───────────────────────────


def liberar():
    """Devuelve al sistema la memoria de los picos pasajeros (glibc se la queda si no)."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def bateria():
    """(porcentaje, enchufado) o None si no hay batería."""
    base = Path("/sys/class/power_supply")
    try:
        bats = [p for p in base.iterdir() if (p / "type").read_text().strip() == "Battery"]
        if not bats:
            return None
        pct = int((bats[0] / "capacity").read_text())
        estado = (bats[0] / "status").read_text().strip()
        enchufado = estado in ("Charging", "Full", "Not charging")
        for p in base.iterdir():
            if (p / "type").read_text().strip() == "Mains" and (p / "online").read_text().strip() == "1":
                enchufado = True
        return pct, enchufado
    except (OSError, ValueError):
        return None


class Brasas:
    """La hoguera baja (madrugada, batería baja) SIN parches: oscurece con transparencia lo que haya debajo, en la medida
    en que lo ilumina el fuego (su propio mapa de luz), y atenúa las llamas a la mitad como mucho (más débiles, nunca
    una mancha). Va bajo el velo del día, como todo lo que pinta awww. Con la batería muy baja no hace falta: rotar.sh
    pone los fijos «en brasas» de cada paso (generate.py --brasas), con su humo y su luz de verdad."""

    def __init__(self, c, carpeta, cfg):
        """La luz que pone el fuego en cada píxel = el fotograma normal menos el mismo paso «en brasas» (humo iluminado
        incluido); llega a 0 sola lejos de la hoguera, así que la capa no tiene bordes."""
        self.c, self.cfg = c, cfg
        self.arr = None
        self.nivel = 0.0  # 0 fuego del ciclo … 1 lo más bajo que lo deja la capa (la mitad)
        if carpeta is not None:  # aparte: decodifica dos fotogramas completos (sin tirones al arrancar)
            import threading
            threading.Thread(target=self._preparar, args=(carpeta,), daemon=True).start()

    def _preparar(self, carpeta):
        c, k = self.c, self.c.k
        try:
            def mitad(a):  # a media resolución desde el principio (4 veces menos memoria)
                h2, w2 = a.shape[0] // 2, a.shape[1] // 2
                return a[: h2 * 2, : w2 * 2].reshape(h2, 2, w2, 2, 3).mean(axis=(1, 3), dtype=F32) / 255
            P = mitad(cl.png_paso(carpeta, 20))  # un paso con el fuego vivo
            B = mitad(cl.png_paso(carpeta, 20, "brasas"))  # el mismo, en brasas
            frac = np.clip((P - B).max(axis=2) / np.maximum(P.max(axis=2), 0.02), 0, 1)  # parte del brillo que es fuego
            del P, B
            for _ in range(4):  # suave: sin escalones
                frac = (frac + np.roll(frac, 1, 0) + np.roll(frac, -1, 0) + np.roll(frac, 1, 1) + np.roll(frac, -1, 1)) / 5
            ys, xs = np.nonzero(frac > 0.004)
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            self.x0, self.y0 = int(x0) * 2, int(y0) * 2
            a = (frac[y0:y1, x0:x1] * F32(0.92)).astype(F32)  # casi toda la luz del fuego (de día); de noche, la mitad
            rgb = np.zeros(a.shape + (3,), F32)  # negro premultiplicado: oscurece con transparencia
            g.gauss(rgb, (c.fx - self.x0) / 2, (c.fy - self.y0 - 3 * k) / 2, 3.5 * k, 0.18, (1.0, 0.35, 0.08), sy=1.8 * k)
            self.arr = cl.en_8bits(cl.rgba(rgb, a).astype(np.float16))  # (como quedará en la textura)
            liberar()
        except (OSError, ValueError) as e:
            print(f"brasas: {e}", flush=True)

    def objetivo(self, pct, enchufado):
        if enchufado or pct is None:
            return 0.0
        bajo = self.cfg.get("bateria_baja", 20)
        return float(ss(bajo, 5, pct))  # por debajo del 20 % se va apagando; al 5 %, brasas

    def sprites(self, objetivo, dt, dia=0.0):
        # se apaga despacio (minutos) y revive deprisa (unos segundos) al enchufar
        v = 1 / 120 if objetivo > self.nivel else 1 / 4
        self.nivel += max(-v * dt, min(v * dt, objetivo - self.nivel))
        op = max(min(1.0, self.nivel) * 0.54, 0.5 * dia)  # batería/madrugada: hasta la mitad; de día, también
        if self.arr is None or op <= 0.01:
            return []
        return [cl.Sprite(self.x0, self.y0, self.arr, escala=2, opacidad=op)]


# ─────────────────────────── todo junto (lo usa la capa en vivo) ───────────────────────────


def cf_lado(c, alt, az):
    import cielofisico as cf
    return cf.lado_lejos(c, alt, az)


class Mundo:
    """Reúne las piezas para un cielo. sprites_fondo (bajo los eventos), sprites_delante, luces."""

    def __init__(self, c, astro, cfg, carpeta=None):
        import astro as astro_
        import cielofisico as cf
        self.c, self.astro, self.cfg = c, astro, cfg
        self.luna, self.planetas, self.halo = Luna(c, cfg), Planetas(c, cfg), Halo(c, cfg)
        self.arcoiris, self.rayos_c = ArcoIris(c, cfg), RayosCrepusculares(c, cfg)
        import viento
        self.vivos = viento.Vivos(c)  # árboles y hamaca: fuera de los fotogramas, se mecen con el viento real
        self.lumbre = None
        if estilo.LUMBRE:
            import lumbre
            self.lumbre = lumbre.Campamento(c, self.vivos)
        import hierba_cerca
        self.hierba_c = hierba_cerca.HierbaCerca(c, self.vivos)  # la hierba de las esquinas, también
        self.cielo, self.sol, self.luz = cf.CieloFisico(c, cfg), cf.Sol(c), cf.LuzDia(c, cfg)
        import avisos
        via_real = avisos.config().get("cielo", {}).get("via_lactea_real", False)  # (K6.3e; por defecto, fija a la izquierda)
        self.ocultos, self.via, self.llamas = cf.OcultosDia(c), cf.ViaLactea(c, astro_.lugar(), via_real), cf.LlamasDia(c)
        import telescopio
        self.telescopio = telescopio.Telescopio(c, astro_.lugar())  # (K6.3h) a qué apunta el del campamento
        self.tel_nombre = None
        import luz_zodiacal
        self.zodiacal = luz_zodiacal.LuzZodiacal(c, astro_.lugar(), avisos.config().get("cielo", {}))  # (K6.3f)
        self.estrellas = None  # (K6.3b) las de verdad; con fotogramas de antes (que traen las suyas), no
        if c.tiene("estrellas_reales"):
            import estrellas_reales
            self.estrellas = estrellas_reales.EstrellasReales(c, astro_.lugar(), avisos.config().get("cielo", {}))
            c.estrellas_obj = self.estrellas  # (K6.4: el agujero negro curva su luz)
        import clima
        import nubes_reales
        self.nubes_r = nubes_reales.NubesReales(c, cfg)  # (K2 bis: las de antes de f4d99b2, elegidas por el usuario)
        c.nubes_tapa = lambda xs, ys: (self.nubes_r.tapa(xs, ys) if self.cfg.get("nubes_reales", True)
                                       else np.zeros(np.shape(xs), F32))  # (K6.5: dónde no hay nubes delante)
        c.nubes_cubierto = lambda: self.nubes_r.cobertura() if self.cfg.get("nubes_reales", True) else 0.0  # (J1)
        self.humo = cf.HumoVivo(c)
        self.cfg_tiempo = avisos.config().get("tiempo", {})
        self.clima = clima.Clima(c, self.cfg_tiempo)
        c.nieve_suelo = self.clima.manto.cubierto  # (J1: la luz de los eventos y los rayos, más fuerte sobre ella)
        self.clima.rayos.hacer_luz = lambda xs, mojado: self.luz.luz_punto(xs, mojado)  # el rayo ilumina el suelo (E8)
        import temporada
        import cartel
        self.cartel = cartel.Cartel(c, carpeta)
        self.temporada = temporada.Temporada(c)
        self.temporada.vivos = self.vivos
        if self.lumbre:
            self.temporada.flores_copa = self.lumbre.flores
        self.san_juan = None
        import temporada_eventos
        self.eventos_t = temporada_eventos.EventosTemporada(c, self, self.temporada)
        self.capas = {}
        import flora
        self.efectos = efectos.Efectos(c)  # resplandor, halos, contraluz y destello (E12, según la calidad gráfica)
        self.nieve, self.hojas, self.flora = Nieve(c, cfg.get("nieve", 1.0)), Hojas(c, cfg), flora.Flora(c, cfg)
        self.doy_hierba = None
        self.instr = Instrumentos(c)
        self.brasas = Brasas(c, carpeta, cfg) if carpeta else None
        import laguna
        self.laguna = laguna.Laguna(c, carpeta) if carpeta else None  # (L3) el agua del valle y los cortijos
        import prado
        self.prado = prado.Prado(c)  # (L5) las sombras de las nubes y la hierba con el viento
        import persona
        self.persona = persona.Persona(c, self.vivos, carpeta)  # (L4) lo que hace quien vive aquí, según la hora
        self.f_dia = 0.0
        self.t_ant = self.t_ant_b = None
        self.verano = None

    def eclipse_sol(self, t):
        m = 0.0
        for e in self.astro.en_curso(t, "eclipse_sol"):
            medio = max(1.0, (e["fin"] - e["ini"]) / 2)
            m = max(m, e["magnitud"] * max(0.0, 1 - abs(t - e["t"]) / medio))
        return m ** 1.5  # hasta casi el máximo apenas se nota; luego, de golpe

    def fondo(self, t, nivel, tiempo=None):
        """(lejanos, velo): el fondo profundo y, por encima, el cielo iluminado con el Sol real, las estrellas,
        los planetas y la Luna. Con transparencia sobre lo de awww."""
        import cielofisico as cf
        self.t_astro = t
        sa, sz = self.astro.sol(t)
        if sa is None or not self.cfg.get("dia_noche", True):  # sin caché, o «siempre de noche»
            sa, sz = -40.0, 0.0
        ecl = self.eclipse_sol(t)
        self.sa, self.sz, self.ecl = sa, sz, ecl
        self.c.t_cielo, self.c.sol_alt = t, sa  # (K6.4: lo nuestro en el cielo real, a la hora del cielo)
        velo = self.cielo.sprites(sa, sz, ecl, nivel)
        self.cielo.polvo = (self.clima.estado or {}).get("polvo", 0.0)  # (L4)
        self.c.color_aire = np.asarray(self.cielo.color_horizonte, F32) * F32(self.cielo.opacidad)  # (J3: lo lejano)
        self.f_dia = self.cielo.opacidad  # cuánto «es de día» (lo usan la Luna, las nubes, la estrella del ciclo…)
        noche = 1 - self.f_dia
        luna_ahora = self.astro.luna(t) if self.cfg.get("luna", True) else None
        if luna_ahora:
            luna_ahora["fase"] = luna_ahora["brillo"]  # luz efectiva para Vía Láctea, zodiacal y estrellas
        lejanos = self.via.sprites(t, self.via.lavada(noche, luna_ahora)) if self.cfg.get("via_lactea", True) else []
        if self.cfg.get("astronomia", True):
            self.tel_nombre = self.telescopio.actualizar(self.astro, t, sa)
        if self.cfg.get("luz_zodiacal", True):
            lejanos += self.zodiacal.sprites(t, sa, luna_ahora)
        if self.estrellas is not None and self.cfg.get("estrellas", True):  # (K6.3b) encima del velo, como los planetas
            velo = velo + self.estrellas.sprites(t, sa, luna_ahora)
        if self.cfg.get("astronomia", True) and self.cfg.get("planetas", True):
            velo = velo + self.planetas.sprites(self.astro, t, sa)
        if self.cfg.get("luna", True):
            # Delante de las estrellas y del velo azul, detrás de las nubes y del terreno.
            velo = velo + self.luna.sprites(self.astro, t, self.f_dia, tiempo)
        if self.cfg.get("sol", True):
            velo += self.sol.sprites(sa, sz, ecl, cf.ajustes_luz(self.cfg)[0], self.cielo.cubierto, self.cielo.rasante)
        # los efectos de luz (efectos.py, según la calidad gráfica): el resplandor del Sol bajo, aquí; el destello, delante
        self.ef_activos = efectos.activos()
        self.ef_destello = []
        if self.ef_activos and self.cfg.get("sol", True):
            ef_velo, self.ef_destello = self.efectos.sol(sa, sz, cf.color_sol(sa), self.cielo.cubierto, ecl, self.ef_activos)
            velo = velo + ef_velo
        return lejanos, velo

    def brillos_eventos(self, t, vivos, noche):
        """(J2) Lo que deslumbra de los eventos de ahora tal como llega: tras las nubes, menos, y de día, casi nada."""
        out = self.eventos_t.brillos(t)
        for e in vivos:
            f = 1 - getattr(e, "nocturno", 0.0) * (1 - noche)
            out += [(x, y, s, a * f, col) for x, y, s, a, col in e.brillos(t)]
        out = [b for b in out if b[3] > 0.003]
        if not out:
            return []
        tapa = np.asarray(self.c.nubes_tapa(np.clip([b[0] for b in out], 0, self.c.W - 1),
                                            np.clip([b[1] for b in out], 0, self.c.H - 1)), F32)
        dia = 1 - 0.8 * float(self.f_dia)
        return [(x, y, s, a * dia * (1 - 0.85 * float(n)), col) for (x, y, s, a, col), n in zip(out, tapa)]

    def efectos_delante(self, ta, brillos=()):
        """Los halos de las luces (bloom) y el destello del Sol: delante de todo (efectos.py). brillos: los de los
        eventos (brillos_eventos)."""
        cuales = getattr(self, "ef_activos", set())
        if not cuales:
            return []
        out = []
        if "halos" in cuales:
            _, fuego, _ = getattr(self, "hierba_luz", (None, 0.0, None))
            luna = getattr(self.luna, "ultima", None) if self.cfg.get("luna", True) else None
            out += self.efectos.halos(float(fuego) * (1 - self.fuego_dia()), self.luces_escena(ta), luna, 1 - self.f_dia)
            out += self.efectos.bloom(brillos)
        if "contraluz" in cuales and brillos:
            out += self.efectos.filo_destello(self.vivos, brillos)
        return out + getattr(self, "ef_destello", [])

    def doy(self, ta):
        """El día del año (o el de prueba): la flora y el color de la hierba van con él."""
        return self.doy_prueba if getattr(self, "doy_prueba", None) is not None else dt.date.fromtimestamp(ta).timetuple().tm_yday

    def hierba_de_hoy(self, ta):
        """El color de la hierba, con la época. Antes de pintar el suelo (J6: se ponía después, en decoracion(), y al
        arrancar o al cambiar de día el suelo salía con el verde de antes hasta que el Sol se movía)."""
        if not (self.cfg.get("estaciones", True) and self.cfg.get("flora", True)) or self.doy(ta) == self.doy_hierba:
            return
        import cielofisico as cf
        import flora
        self.doy_hierba = self.doy(ta)
        cf.SUELO_E["hierba"] = flora.hierba_del_dia(self.doy_hierba)

    def paisaje(self, t, tr=None):
        """La luz del día sobre el paisaje y los detalles ocultos sobre el cielo de día (después del cielo). t: la hora
        astronómica (puede estar congelada: hora manual); tr: el reloj real, para lo que se anima (las llamas)."""
        tr = t if tr is None else tr
        self.hierba_de_hoy(t)
        amb = self.cielo.color_zenit * 0.6 + self.cielo.color_horizonte * 0.4
        # el horizonte tal como se ve: el cielo vivo con su opacidad (de noche, 0: se ve el de los fotogramas; y su color
        # se queda con el del último crepúsculo, que no vale)
        horiz = np.asarray(self.cielo.color_horizonte, F32) * F32(self.cielo.opacidad)
        self.luz.nieve_desde = self.clima.nieve_monte(tr, getattr(self, "tiempo_visto", None))  # (L5)
        lu, self.luz.luna_l = self.astro.luna(t) if self.cfg.get("luna", True) else None, (0.0, 0.0, 0.0, 0.0)
        if lu is not None and lu["alt"] > 0 and self.sa < 0:
            f = 0.34 * float(lu["brillo"]) * float(ss(0, 12, lu["alt"])) * float(ss(-4, -12, self.sa)) * (1 - 0.9 * self.cielo.cubierto)
            if f > 0.01:
                self.luz.luna_l = (*(round(f * v, 3) for v in (0.30, 0.36, 0.50)), round(cf_lado(self.c, lu["alt"], lu["az"]), 2))
        out = self.luz.sprites(self.sa, self.sz, amb, self.ecl, max(self.cielo.cubierto, 0.5 * (self.clima.estado or {}).get("polvo", 0.0)), horiz,
                               mojado=self.clima.mojado if self.cfg.get("charcos", True) else 0.0,
                               fuego=0.25 + 0.75 * (1 - self.fuego_dia()), luces=self.luces_escena(t))
        if self.lumbre:
            out += self.lumbre.anil(self.sa, self.cielo.cubierto)
        out += self.destello_sn(tr)
        out += self.ocultos.sprites(self.cielo)
        if not (self.clima.estado or {}).get("polvo"):  # (con polvo, por delante de él: polvo())
            out += self.llamas.sprites(tr, self.fuego_dia())
        self.c.luz_dia = tuple(float(v) for v in np.clip(amb * 0.5 + 0.35 * ss(-1, 12, self.sa) * (1 - self.ecl), 0, 1))
        return out

    def cielo_real(self, t, tiempo, tr=None):
        """Las nubes reales (encima de lo lejano, debajo del paisaje) y el humo de la hoguera (delante de todo). t: la
        hora astronómica (la Luna, el halo); tr: el reloj real, para lo que se anima o dura (clima, rayos, arco iris,
        nubes que se deslizan): con la hora manual congelada, t no avanza y todo eso se quedaba quieto."""
        c = self.c
        tr = t if tr is None else tr
        self.tiempo_visto = tiempo
        out = []
        import avisos
        cfg_c = avisos.config().get("contemplacion", {})
        self.clima.actualizar(tr, tiempo, getattr(self, "sa", -40.0), bool(cfg_c.get("sonido", False)),
                              float(cfg_c.get("volumen", g.CONTEMPLACION.get("volumen", 0.3))))
        amb = self.cielo.color_zenit * 0.6 + self.cielo.color_horizonte * 0.4
        # con el cielo cubierto y el Sol alto, la luz que le llega al suelo es gris (en la hora azul, aun cubierto, no)
        cub = float(self.cielo.cubierto) * float(ss(3.0, 12.0, getattr(self, "sa", -40.0)))
        amb = amb * (1 - cub) + float(np.mean(amb)) * cub
        out += self.clima.suelo(amb if float(np.max(amb)) > 0.01 else (0.5, 0.55, 0.7), self.luz_escena(),
                                getattr(self.luz, "sol", None), 1 - self.fuego_dia(), cub)
        if self.cfg.get("arcoiris", True):  # encima del velo, debajo de las nubes
            out += self.arcoiris.sprites(tr, getattr(self, "sa", None), getattr(self, "sz", 180.0), tiempo,
                                         self.clima.ult_lluvia, self.cielo.cubierto)
        if self.cfg.get("rayos_crepusculares", True):
            out += self.rayos_c.sprites(tr, getattr(self, "sa", None), getattr(self, "sz", 180.0), tiempo, self.cielo.color_horizonte)
        if self.cfg.get("nubes_reales", True):
            sa = getattr(self, "sa", -40.0)
            xs, ys = a_pantalla(c, max(sa, -12.0), getattr(self, "sz", 180.0))
            if sa < 0:  # bajo el horizonte: por debajo de la loma, en su dirección
                ys = float(c.perfil[int(min(max(xs, 0), c.W - 1))]) + (-sa) * 12 * c.k
            luna = None
            l_ = self.astro.luna(t) if self.cfg.get("luna", True) else None
            if l_ is not None and l_["alt"] > 0:
                lx, ly = a_pantalla(c, l_["alt"], l_["az"])
                luna = (lx, ly, float(l_["brillo"]))
            B = self.cielo.brillo
            rayo = self.clima.rayos.info(tr)
            if rayo is not None:  # de día, el rayo apenas enciende las nubes
                rayo = rayo[:3] + (rayo[3] * (1 - 0.8 * float(self.f_dia)),)
            aire = tuple(float(v) for v in np.asarray(self.cielo.color_horizonte, F32) * F32(self.cielo.opacidad))
            cenit = tuple(float(v) for v in np.asarray(self.cielo.color_zenit, F32) * F32(self.cielo.opacidad))
            luz = dict(h=sa, xs=xs, ys=ys, B=B, luna=luna, rayo=rayo, aire=aire, az=float(getattr(self, "sz", 180.0)), cenit=cenit,
                       clave=(round(sa * 2) / 2, round(xs / 80), round(B * 30), None if luna is None else (round(luna[0] / 120), round(luna[2], 1)),
                              tuple(round(v * 40) for v in aire)))
            out += self.nubes_r.sprites(tr, tiempo, luz)
        if self.cfg.get("astronomia", True) and self.cfg.get("halo", True):  # el halo se forma en los cirros: encima
            out += self.halo.sprites(self.astro, t, getattr(self, "sa", None), getattr(self, "sz", 180.0), tiempo, self.f_dia)
        self.cielo.cubierto = self.nubes_r.cobertura() if self.cfg.get("nubes_reales", True) else 0.0
        return out

    def polvo(self, t):
        """(L4) El polvo del Sáhara: delante del cielo y lo lejano, detrás de la laguna y los árboles."""
        e = self.clima.estado or {}
        if not e.get("polvo"):
            return []
        sa, sol = getattr(self, "sa", -40.0), None
        if sa > -1:
            x, y = a_pantalla(self.c, sa, getattr(self, "sz", 180.0))
            sol = (x, y, float(ss(-1, 4, sa)) * (1 - self.cielo.cubierto) * (1 - getattr(self, "ecl", 0.0)))
        return (self.clima.polvo.sprites(t, e["polvo"], self.luz_escena(), self.cielo._horizonte, e.get("viento", 0.0), sol)
                + self.llamas.sprites(t, self.fuego_dia()))

    def humo_vivo(self, t, tiempo):
        """El humo de la hoguera: delante de los árboles."""
        out = []
        if self.cfg.get("humo_vivo", True):
            dia = self.f_dia
            z = np.asarray(self.cielo.color_zenit, F32)
            claro = z / max(1e-3, float(z.max())) * 0.25 + 0.75  # el gris, con algo del color del cielo
            luz_h = np.array((0.34, 0.32, 0.31), F32) * (1 - dia) + claro * min(1.0, 0.45 + self.cielo.brillo * 1.4) * dia
            v = 0.0
            if tiempo is not None:
                d = math.radians(float(tiempo.get("viento_dir", 0.0)) + 180)
                v = -float(tiempo.get("viento_kmh", 0.0)) / 3.6 * math.sin(d) / 6  # hacia la derecha (oeste)
            out += self.humo.sprites(t, luz_h, 0.75 + 0.25 * dia, v)
            if out and self.lumbre and self.cfg.get("tienda", True) and self.cfg.get("refugio", True):
                import tienda
                out += tienda.chimenea(self.c, out[0], float((tiempo or {}).get("temp", 15)))
        return out

    def destello_sn(self, t):
        """(K6.1) El destello de la supernova sobre el paisaje: la luz del día puesta en su dirección (con sus
        sombras duras: suelo, árboles, valla, rocas…), con la fuerza del destello en la opacidad."""
        import cielofisico as cf
        d = self.c.vida.destello_dir(t)
        if d is None:
            if getattr(self, "luz_sn", None) is not None:
                self.luz_sn.soltar_gpu()
            return []
        S, x, y = d
        import escena
        alt, az = escena.mirada(self.c, np.array([x], F32), np.array([y], F32))
        if getattr(self, "luz_sn", None) is None:
            self.luz_sn = cf.LuzDia(self.c, self.cfg)
        # (más baja de lo que está: sombras largas y duras, que se vean; la dirección, la suya)
        out = self.luz_sn.sprites(min(float(alt[0]), DESTELLO_ALT), float(az[0]), (0.0, 0.0, 0.0), 0.0, 0.0, (0.0, 0.0, 0.0),
                                  mojado=self.clima.mojado if self.cfg.get("charcos", True) else 0.0, fuego=0.0)
        for s_ in out:
            s_.opacidad = s_.opacidad * min(1.0, S) * DESTELLO_GANANCIA
        return out

    def arboles(self, t, tiempo, luces, paso, brasas=False, fuego_bajo=0.0, quietos=False):
        """Los árboles y la hamaca (viento.py) con la luz de ahora. luces: las de la capa (("cielo", rgb, i)…)."""
        v = self.vivos
        if not v:
            return []
        import viento
        v.actualizar(t, tiempo, self.clima.estado.get("viento", 0.0) if self.clima.estado else 0.0,
                     activo=self.cfg.get("arboles_vivos", True) and not quietos)
        cielo_rgb = np.zeros(3, F32)  # (K6.1: la gigante y el destello llegan en luces, de ciclo_estrella)
        aviva_rgb = np.zeros(3, F32)
        for l_ in luces:
            if l_[0] in ("cielo", "evento", "rayo"):
                cielo_rgb = cielo_rgb + np.asarray(l_[1], F32) * F32(l_[2])
            elif l_[0] == "fuego":
                aviva_rgb = aviva_rgb + np.asarray(l_[1] or g.LUZ_FUEGO, F32) * F32(l_[2] * (1 - 0.85 * self.fuego_dia()))
        coef = getattr(self.luz, "coef", {}) or {}
        fuego = viento.fuego_frames(t, paso, brasas) * (1 - 0.85 * fuego_bajo)
        self.hierba_luz = (cielo_rgb, fuego, t)  # (para la hierba de las esquinas, que va delante de todo: cerca())
        out = v.sprites(coef, cielo_rgb, aviva_rgb, fuego, t)
        import figuras
        lt = self.luces_escena(getattr(self, "t_astro", t))
        self.luz_figuras = figuras.Luz(self.c, coef, cielo_rgb, aviva_rgb, fuego, lt[3] if lt is not None else 0.0)  # (L4)
        if self.lumbre:
            out = self.lumbre.sprites(self.luz_figuras, self.sa, self.clima.estado or {}, t, quietos or brasas) + out
            if self.cfg.get("tienda", True):
                import tienda
                out += tienda.sprites(self.lumbre.pintor, self.luz_figuras, refugio=self.cfg.get("refugio", True),
                                      nieve=self.clima.manto.nivel())
        import hierba_cerca
        con = "contraluz" in getattr(self, "ef_activos", set())
        hierba_cerca.REALCE = 1.5 if con else 1.0
        if con:  # el filo dorado de las copas con el Sol bajo detrás (efectos.py)
            out += self.efectos.contraluz(v, getattr(self.luz, "sol", None), self.cielo.cubierto)
        return out

    def cerca(self):
        """La hierba de las esquinas (hierba_cerca.py), delante de todo, con la luz que acaba de calcular arboles()."""
        if not self.hierba_c or not self.cfg.get("hierba_cerca", True):
            return []
        cielo_rgb, fuego, t = getattr(self, "hierba_luz", (np.zeros(3, F32), 0.0, None))
        out = self.hierba_c.sprites(self.luz, cielo_rgb, fuego, t)
        # La hierba más cercana y desenfocada deja entrever las espigas de detrás.
        if self.prado.primer_plano:
            for s in out:
                s.opacidad *= 1 - .54 * self.prado.primer_plano
        return out

    def luces_escena(self, ta):
        """La guirnalda y el farol para la luz del paisaje (cielofisico.mapa_luces): (clave, bombillas, farol,
        encendidas 0…1). De día, nada; en Navidad, encendidas toda la noche; si no, como la guirnalda."""
        tp = self.temporada
        if not self.cfg.get("guirnalda", True) or not getattr(tp, "bombillas", None):
            return None
        import temporada
        sa = getattr(self, "sa", -40.0)
        nav = "navidad" in (getattr(self, "decoracion_activa", None) or ())
        on = 1.0 if nav else float(temporada.encendida(ta, sa))
        f = on * float(np.clip((1 - sa) / 5, 0, 1))
        k = self.c.k
        farol = (tp.poste[0] + 19 * k, tp.poste[1] - 47 * k) if getattr(tp, "poste", None) else None
        return (id(tp.bombillas), [(b_[0], b_[1]) for b_ in tp.bombillas], farol, f)

    def luz_escena(self):
        """0…1: cuánta luz hay en la escena (para la lluvia, la nieve, la niebla)."""
        return float(np.clip(self.cielo.brillo / 0.3, 0, 1)) * (1 - 0.4 * self.cielo.cubierto)

    def clima_delante(self, t, tiempo, hojas=True, partes=("cae", "niebla"), vista=None):
        """Lo que cae (lluvia, nieve), los rayos y la niebla: delante de todo. Y (hojas=True) las hojas que arranca el
        viento (la capa las pide aparte, hojas_viento: no van en el tramo rápido). vista: solo lo que ve un monitor."""
        if tiempo is None:
            return []
        col_h = self.cielo.color_horizonte if float(np.max(self.cielo.color_horizonte)) > 0.01 else np.array((0.08, 0.085, 0.1), F32)
        col_h = np.asarray(col_h, F32) * 0.7 + float(np.mean(col_h)) * 0.3  # la niebla, algo más gris que el cielo
        out = self.clima.delante(t, self.luz_escena(), col_h, 1 - self.fuego_dia(), partes, vista,
                                 detalle=estilo.meteo(self.cfg))
        return out + self.hojas_viento(t) if hojas else out

    def hojas_viento(self, t):
        """Con rachas fuertes, las hojas que se lleva el viento."""
        e = self.clima.estado
        out = []
        rachas = max(e.get("rachas", 0.0), 0.0)
        if rachas >= 30 and self.cfg.get("estaciones", True):  # rachas fuertes: hojas que se lleva el viento
            out += self.hojas.sprites(t, float(np.clip((rachas - 30) / 30, 0.2, 1.0)) * 3, viento=e.get("viento", 0.0))
        return out

    def flora_loma(self, ta):
        if not self.cfg.get("estaciones", True) or not self.cfg.get("flora", True):
            return []
        return self.flora.sprites(ta, getattr(self.c, "luz_dia", (0.3, 0.3, 0.3)), self.clima.acum, self.doy(ta))

    def decoracion(self, ta, t, est, hay_grande=False, nivel=0.0):
        """La decoración de temporada (ajustes.toml) con la luz de ahora; en San Juan, la hoguera alta."""
        import temporada
        estaciones = self.cfg.get("estaciones", True)
        cuales = temporada.activas(ta, est) if estaciones else set()
        ritmo = self.eventos_t.ritmo(t)
        out = []
        if self.cfg.get("guirnalda", True):  # la guirnalda y el farol, siempre (fase E)
            out += self.temporada.siempre(t, ta, getattr(self, "sa", -40.0), self.luz_escena(), cuales, ritmo)
        if not estaciones:
            return out
        self.decoracion_activa = cuales
        if self.prado.sendero is None:  # con sendero, la flora ya se pintó bajo la tierra
            out = self.flora_loma(ta) + out
        enc = temporada.encendida(ta, getattr(self, "sa", -40.0)) if self.cfg.get("guirnalda", True) else 0.0
        out += self.temporada.sprites(t, cuales, self.luz_escena(), 1 - self.fuego_dia(), ritmo, enc)
        if temporada.config().get("eventos", {}).get("activos", True) or self.eventos_t.eventos:
            out += self.eventos_t.actualizar(ta, t, cuales, getattr(self, "sa", -40.0), hay_grande, nivel)
        if cuales & {"san_juan", "san_anton"}:  # la hoguera alta (y las lumbres de San Antón, fase G)
            import avisos
            if self.san_juan is None:
                self.san_juan = avisos.Avivar(self.c, np.random.default_rng(), t, minutos=24 * 60)
            out += self.san_juan.sprites(t)
        else:
            self.san_juan = None
        return out

    def fuego_dia(self):
        """De día la hoguera se ve mucho menos (su luz casi no llega al suelo): 0 de noche … 1 de día."""
        return float(ss(0.35, 0.85, self.f_dia))

    def tiempo_eventos(self):
        """(J4) El tiempo que hace ahora tal como se ve, para decidir qué eventos pegan (cielo.con_este_tiempo)."""
        e = self.clima.estado or {}
        return dict(cubierto=self.c.nubes_cubierto(), lluvia=e.get("lluvia", 0.0), nieve=e.get("nieve", 0.0),
                    niebla=e.get("niebla", 0.0), tormenta=bool(e.get("tormenta")), viento=e.get("viento", 0.0),
                    granizo=e.get("granizo", 0.0), polvo=e.get("polvo", 0.0),
                    temp=e.get("temp", 18.0), suelo_nevado=self.clima.manto.nivel(), eclipse=getattr(self, "ecl", 0.0))

    def luces_temporada(self, t):
        """(J1) Las luces de los eventos de temporada, como las de los del cielo: pasan por las nubes (luz_de_evento)."""
        return self.eventos_t.luces(t)

    def luces(self, ta, t=None):
        """La Luna (a la hora astronómica ta), la hoguera de San Juan y el relámpago (en el reloj de la capa, t)."""
        t = ta if t is None else t
        out = self.luna.luces(self.astro, ta, self.f_dia) if self.cfg.get("luna", True) else []
        if self.san_juan is not None:
            out += self.san_juan.luces(t)
        f = self.clima.destello(t)
        if f > 0.02:  # el relámpago: los árboles y la hierba (el suelo, con su caída y sus sombras: clima.Rayos)
            out.append(("rayo", (0.8, 0.82, 1.0), 0.3 * f))
        return out

    NUBES_LUZ = 1.6  # (J1) cuánto encienden un destello las nubes que tiene cerca (por su intensidad en el suelo)
    NUBES_RAYO = 0.55  # y el rayo (por su destello, 0…1)

    def nubes_encendidas(self, t, luces):
        """(J1) Las nubes reales encendidas por dentro por los destellos de los eventos (las luces «cielo» que traen su
        sitio, (x, y): el bólido, los fuegos artificiales…) y por el rayo: lo que tapan las nubes (tapa, a 1/4) por la
        luz de cada uno, que cae con la distancia. Aditivo, encima de las nubes; se va con el destello. luces: las de
        los eventos tal como salen (las nubes no están detrás de sí mismas: sin luz_de_evento)."""
        if not self.cfg.get("nubes_reales", True):
            return []
        c = self.c
        focos = [(float(l_[3]), float(l_[4]), np.asarray(l_[1], F32), float(l_[2]) * self.NUBES_LUZ)
                 for l_ in luces if l_[0] == "cielo" and len(l_) > 4 and l_[2] > 0.004]
        if self.cfg.get("luna", True) and self.luna.ultima and self.luna.rojo > 0.01:
            x, y = self.luna.ultima[:2]
            focos.append((x, y, np.array((1., 0.15, 0.04), F32), 0.055 * self.luna.rojo))
        rayo = self.clima.rayos.info(t) if self.clima is not None else None
        if rayo is not None:
            focos.append((float(rayo[0]), float(rayo[1]), np.array((0.8, 0.84, 1.0), F32), float(rayo[3]) * self.NUBES_RAYO))
        dia = 1 - 0.8 * float(self.f_dia)
        if not focos or dia <= 0.0 or self.nubes_r.cobertura() <= 0.0 and self.nubes_r.campos is None:
            return []
        r2 = F32(2 * (0.15 * c.W) ** 2)
        if max(float(i * dia * col.max()) for _, _, col, i in focos) < 0.004 / len(focos):  # ni un nivel
            return []
        if gpu.activa("encendidas"):
            try:
                mas = sorted(focos, key=lambda f_: -f_[3] * float(f_[2].max()))[:16]  # (más de 16 a la vez, las más fuertes)
                spr = self.nubes_r.encendidas_gpu([(x, y, 1 / float(r2), col * F32(i * dia)) for x, y, col, i in mas])
                return [] if spr is None else [spr]
            except Exception as e:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("encendidas", e)
        q = 4  # (a 1/8, las nubes encendidas salían desenfocadas)
        cache = getattr(self, "_tapa_q", None)
        if cache is None or abs(t - cache[0]) > 0.3:  # las nubes se mueven despacio: el mapa vale un rato
            h, w = -(-c.H // q), -(-c.W // q)
            xq, yq = (np.arange(w, dtype=F32) + 0.5) * q, (np.arange(h, dtype=F32) + 0.5) * q
            X, Y = np.meshgrid(xq, yq)
            T = np.asarray(self.nubes_r.tapa(X.ravel(), Y.ravel()), F32).reshape(h, w)
            cache = self._tapa_q = (t, T, xq, yq)
        _, T, xq, yq = cache
        if float(T.max()) < 0.02:
            return []
        rgb = np.zeros(T.shape + (3,), F32)
        for x, y, col, i in focos:  # (la campana en dos dimensiones es el producto de dos de una: b12)
            gx = np.exp(-((xq - x) ** 2) / r2)
            m = np.exp(-((yq - y) ** 2) / r2)[:, None] * gx * F32(i * dia)
            for canal in range(3):
                rgb[..., canal] += m * F32(col[canal])
        rgb *= T[..., None]
        if float(rgb.max()) < 0.004:
            return []
        return [cl.Sprite(0, 0, cl.rgba(rgb, np.zeros(T.shape, F32)), escala=q)]

    def bajo_velo(self, t, objetivo):
        """Lo que cambia lo que pinta awww (la hoguera que baja): debajo del velo del día, como awww."""
        dt = 0.0 if self.t_ant_b is None else min(30.0, t - self.t_ant_b)
        self.t_ant_b = t
        if self.brasas is None:
            return []
        return self.brasas.sprites(objetivo or 0.0, dt, self.fuego_dia())

    def delante(self, t, nivel, est, pulso):
        """Instrumentos y estaciones."""
        out = []
        out += self.instr.sprites(pulso)
        if not self.cfg.get("estaciones", True) or est is None:
            return out
        import temporada
        quitadas = {n for n in ("primavera", "verano", "otoño") if not temporada.config().get(n, {}).get("activa", True)}
        if {0: "primavera", 1: "verano", 2: "otoño"}.get(est) in quitadas:
            return out
        if est == 1:  # verano: más luciérnagas (las de la contemplación, a medias, 8 veces por segundo)
            clave = int(t * 8)
            if self.verano is None or self.verano[0] != clave:
                self.verano = (clave, self.c.luciernagas_extra(t))
            spr = self.verano[1]
            spr.opacidad = 0.6 * (1 - nivel)
            out.append(spr)
        elif est == 2:
            out += self.hojas.sprites(t, 1.0)
        elif est == 3 and not self.cfg_tiempo.get("activo", False) and (self.clima.de_verdad or not estilo.meteo(self.cfg)):
            # La nieve decorativa no debe superponerse al tiempo elegido en el panel.
            f = 0.5 + 0.5 * math.sin(t / 5400 + 2 * math.sin(t / 13000))
            out += self.nieve.sprites(t, float(ss(0.35, 0.75, f)) * self.cfg.get("nieve", 1.0))
        return out


class MundoEvento(cl.Evento):
    """Para las pruebas (generate.py --mundo …)."""
    nombre = "mundo"
    fps = 15

    def __init__(self, c, rng, t0, astro, cfg, carpeta, que, valor=None):
        super().__init__(c, rng, t0)
        self.m = Mundo(c, astro, cfg, carpeta)
        self.que, self.valor = que, valor
        self.dur = {"hora": 3.0, "musica": 8.0, "bateria": 14.0}.get(que, 10.0)
        self.det = Onsets()
        if que == "bateria":
            self.m.brasas.nivel = 0.0

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        if self.que == "hora":
            lejanos, velo = self.m.fondo(self.valor + e, 0.0)
            return lejanos + velo + self.m.delante(t, 0.0, None, 0.0)
        if self.que in ("primavera", "verano", "otoño", "invierno"):
            est = ["primavera", "verano", "otoño", "invierno"].index(self.que)
            if est == 3:
                return self.m.nieve.sprites(t, 1.0)
            return self.m.delante(t, 0.0, est, 0.0)
        if self.que == "musica":  # 120 golpes por minuto sintéticos por el mismo detector que el audio real
            n = int(e / 0.032)
            x = np.random.default_rng(n).normal(0, 0.02, 256).astype(np.float32)
            if n % 16 < 2:
                x += np.random.default_rng(n + 1).normal(0, 0.3, 256).astype(np.float32)
            if self.det.bloque(x):
                self.t_golpe = t
            pulso = math.exp(-(t - getattr(self, "t_golpe", -9)) / 0.18)
            return self.m.delante(t, 0.0, None, pulso)
        if self.que == "bateria":  # en 10 s del 20 % al 5 % (acelerado) y luego se enchufa
            pct = 20 - 15 * min(1.0, e / 8)
            obj = self.m.brasas.objetivo(pct, e > 9)
            self.m.brasas.nivel = obj if e <= 9 else self.m.brasas.nivel  # acelerado: sin esperar los minutos
            return self.m.bajo_velo(t, obj)
        return []
