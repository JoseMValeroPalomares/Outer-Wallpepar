"""Antiguas nubes del registro, solo para pruebas de referencia y generate.py --nubes.

El escritorio usa ahora las animaciones de registro.py.
"""

import math

import numpy as np

import cielo as cl
import generate as g
import hilos
from generate import F32, smoothstep, ss

Q = 4  # resolución de las nubes: 1/4 (son suaves; la capa las escala)


def cobertura(hora, cfg):
    """0…1 según la hora del día (en horas, con decimales) cuando falta el registro."""
    def h(s, defecto):
        try:
            hh, mm = str(s).split(":")
            return int(hh) + int(mm) / 60
        except ValueError:
            return defecto
    desde, plena = h(cfg.get("desde", "10:00"), 10.0), h(cfg.get("plena", "19:00"), 19.0)
    return ss(desde, max(desde + 0.5, plena), hora) if hora >= desde else 0.0


class Nubes:
    """Capa de nubes sobre la estrella y la espiral. sprites(t, cobertura) → lista de sprites."""

    def __init__(self, c, maximo=0.7):
        self.c = c
        k = c.k
        self.maximo = maximo
        fx, fy = float(c.frase_xy[0]), float(c.frase_xy[1])
        fh, fw = np.asarray(c.frase).shape[:2]
        ex, ey = (c.sx + fx + fw / 2) / 2, (c.sy + fy + fh / 2) / 2  # entre la estrella y la espiral
        self.centro = (ex, ey)
        self.x0 = max(0.0, min(c.sx, fx) - 300 * k)
        self.y0 = max(0.0, min(c.sy, fy) - 260 * k)
        x1 = min(float(c.W) + 200 * k, max(c.sx, fx + fw) + 380 * k)  # un poco más allá del borde: entran y salen
        y1 = min(float(c.y0) + 40 * k, max(c.sy, fy + fh) + 260 * k)
        self.w, self.h = int((x1 - self.x0) / Q), int((y1 - self.y0) / Q)
        yy, xx = np.mgrid[0 : self.h, 0 : self.w].astype(F32)
        self.X = self.x0 + (xx + 0.5) * Q
        self.Y = self.y0 + (yy + 0.5) * Q
        rx, ry = (x1 - self.x0) * 0.55, (y1 - self.y0) * 0.55
        self.sobre = np.exp(-(((self.X - ex) / rx) ** 2 + ((self.Y - ey) / ry) ** 2)).astype(F32)  # se juntan en medio
        d = np.hypot(self.X - c.sx, self.Y - c.sy)
        self.luz_estrella = np.exp(-d / (90 * k)).astype(F32)
        bx = np.minimum(xx, self.w - 1 - xx) / (self.w * 0.18)  # el recuadro se funde en los bordes
        by = np.minimum(yy, self.h - 1 - yy) / (self.h * 0.18)
        self.borde = smoothstep(0.0, 1.0, np.minimum(bx, by)).astype(F32)  # la estrella ilumina por detrás el borde de las nubes
        self.ruido = g.Ruido(77)
        self.velocidad = 3.0 * k  # px/s de deriva
        self.cache = None  # (t, cobertura, sprite)
        self.viento = None  # t0 del viento que las despeja
        self._aparte = hilos.Aparte("nubes del registro")

    def soplar(self, t):
        self.viento = t
        self.cob_viento = self.cache[1] if self.cache else 0.0

    def _dibujar(self, t, cob, desplaz, dia=0.0):
        """Nubes con la deriva de t ya aplicada en el ruido; el sprite se mueve en subpíxel hasta la próxima."""
        esc = 1 / (260 * self.c.k)
        du = (desplaz * esc) % 256  # el ruido se repite cada 256: sin perder precisión con la hora de época
        u = self.X * esc - F32(du)
        v = self.Y * esc * 1.6 + F32(0.07 * math.sin((t % 628.3) * 0.01))
        n = self.ruido.fbm(u, v, octavas=4) * 0.5 + 0.5
        n2 = self.ruido.fbm(u * 2.3 + 11, v * 2.3 + F32((t * 0.004) % 256), octavas=3) * 0.5 + 0.5  # se rehacen
        f = (n * 0.7 + n2 * 0.3) * (0.45 + 0.55 * self.sobre)  # se juntan sobre la estrella y la espiral
        umbral = float(np.quantile(f, 1 - min(0.97, cob * 0.9)))  # cob ≈ fracción del recuadro cubierta
        a = smoothstep(umbral, umbral + 0.09, f) * self.borde * F32(self.maximo * ss(0.0, 0.15, cob))
        a = a.astype(F32)
        espesor = smoothstep(umbral, umbral + 0.3, f)  # 0 en el borde de la nube, 1 en su panza
        # de noche, algo más claras que el cielo; de día, nubes blancas iluminadas (con la panza gris)
        base = np.array((0.075, 0.08, 0.1), F32) * (1 - dia) + np.array((0.62, 0.65, 0.7), F32) * dia
        panza = (0.75 + 0.25 * (1 - espesor))[..., None]  # la panza, más oscura
        luz = (self.luz_estrella * (1 - espesor) * 0.55 + self.luz_estrella * 0.08)[..., None] * np.array((1.0, 0.78, 0.55), F32)
        rgb = (base * panza + luz) * a[..., None]
        return np.concatenate([rgb, a[..., None]], -1).astype(F32)

    def _tomar(self, t):
        hecho = self._aparte.tomar()
        if hecho is not None and (self.cache is not None or abs(t - hecho[0][0]) < 3):  # (unas que se pidieron y ya no tocaban, no)
            self.cache = hecho[0]

    def sprites(self, t, cob, dia=0.0):
        dia = round(float(dia), 2)
        e_v = (t - self.viento) if self.viento is not None else None
        if e_v is not None and e_v > 9:
            self.viento = e_v = None
            if cob > 0:
                return []
        if e_v is None and cob <= 0.003:
            self.cache = None
            return []
        if e_v is not None:  # el viento: se las lleva hacia un lado y se deshilachan
            empuje = 420 * self.c.k * ss(0.0, 7.0, e_v) ** 1.6
            cob = self.cob_viento * (1 - ss(1.5, 8.0, e_v))
        else:
            empuje = 0.0
        d = self.velocidad * t + empuje
        self._tomar(t)
        cambio_luz = self.cache is not None and abs(self.cache[4] - dia) > 0.01  # el fondo cambió: se rehace
        if self.cache is None or cambio_luz or e_v is not None or t - self.cache[0] > 2.0 or abs(cob - self.cache[1]) > 0.01:
            if e_v is None or self.cache is None or t - self.cache[0] > 0.12:  # (en otro hilo; mientras, las de antes: c13)
                self._aparte.pedir(lambda: (t, cob, self._dibujar(t, cob, d, dia), d, dia))
                self._tomar(t)
        if self.cache is None:
            return []
        t0, c0, arr, d0, _ = self.cache
        return [cl.Sprite(self.x0 + (d - d0), self.y0, arr, escala=Q)]


class Rachas(cl.Evento):
    """Las ráfagas del viento: líneas finísimas que cruzan deprisa (acompañan al despeje)."""
    nombre = "viento"
    fps = 20

    def __init__(self, c, rng, t0, centro):
        super().__init__(c, rng, t0)
        k = c.k
        self.lineas = [(centro[0] + rng.uniform(-500, 200) * k, centro[1] + rng.uniform(-260, 260) * k, rng.uniform(0, 2.5),
                        rng.uniform(90, 220) * k) for _ in range(14)]
        self.dur = 6.0

    def sprites(self, t):
        e = t - self.t0
        out = []
        for x, y, d, largo in self.lineas:
            q = e - d
            if 0 < q < 2.2:
                xx = x + q * 520 * self.c.k
                f = math.sin(math.pi * q / 2.2)
                out.append(cl.trazo(self.c, (xx, y), (xx + largo, y - largo * 0.08), 0.7 * self.c.k,
                                    lambda s, f=f: 0.09 * f * np.sin(np.pi * s), (0.8, 0.85, 1.0)))
        return cl.limpiar(out)


class NubesEvento(cl.Evento):
    """Para las pruebas: nubes con una cobertura fija y, si se pide, el viento que las despeja."""
    nombre = "nubes"
    fps = 12

    def __init__(self, c, rng, t0, cob=0.6, viento_en=None, dur=8.0):
        super().__init__(c, rng, t0)
        self.n = Nubes(c)
        self.cob, self.viento_en = cob, viento_en
        self.dur = dur if viento_en is None else viento_en + 9.5
        self.rachas = Rachas(c, rng, t0 + viento_en, self.n.centro) if viento_en is not None else None

    def sprites(self, t):
        e = t - self.t0
        if self.viento_en is not None and e >= self.viento_en and self.n.viento is None and e < self.viento_en + 1:
            self.n.soplar(self.t0 + self.viento_en)
        out = self.n.sprites(t, self.cob if (self.viento_en is None or e < self.viento_en) else 0.0)
        if self.rachas:
            out += self.rachas.sprites(t)
        return out
