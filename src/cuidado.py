"""
El fondo me cuida (Fase 8, bloque 5).

- Madrugada (desde las 2:00, configurable): quien está en la hamaca se duerme, el fuego baja y de vez en cuando cruza
  un búho despacio. Al acercarse el amanecer, todo vuelve.
- Pausa: tras 90 minutos seguidos usando el ordenador, el tronco vacío junto al fuego se ilumina un poco, como una
  invitación a sentarse. Se apaga en cuanto paras (la misma inactividad que despierta la contemplación) y una pausa
  de verdad (5 min) pone el contador a cero.

Ajustes en ajustes.toml, [cuidado]. Pruebas: generate.py --cuidado madrugada|pausa, outer-evento --hora 03:00,
outer-evento --uso 95.
"""

import json
import math
import time


import cielo as cl
from generate import TAU, ss


def _h(s, defecto):
    try:
        hh, mm = str(s).split(":")
        return int(hh) + int(mm) / 60
    except ValueError:
        return defecto


def madrugada(t, cfg):
    """0…1: cuánto «es de madrugada» (con 20 min de transición al empezar y al acabar)."""
    lt = time.localtime(t)
    h = lt.tm_hour + lt.tm_min / 60 + lt.tm_sec / 3600
    desde, hasta = _h(cfg.get("madrugada", "02:00"), 2.0), _h(cfg.get("hasta", "07:00"), 7.0)
    if desde <= hasta:
        dentro = desde <= h < hasta
        e_ini, e_fin = h - desde, hasta - h
    else:  # pasa por medianoche
        dentro = h >= desde or h < hasta
        e_ini, e_fin = (h - desde) % 24, (hasta - h) % 24
    if not dentro:
        return 0.0
    return float(ss(0, 1 / 3, e_ini) * ss(0, 1 / 3, e_fin))


def buho(c, rng, t0):
    """Un búho que cruza despacio (el de los pájaros, forzado)."""
    ev = cl.Pajaros.__new__(cl.Pajaros)
    ev.forzar_buho = True
    cl.Pajaros.__init__(ev, c, rng, t0)
    return ev


class Uso:
    """Cuánto tiempo seguido llevas usando el ordenador. «quieto» (hypridle) = estás parado."""

    def __init__(self, ruta, cfg):
        self.ruta, self.cfg = ruta, cfg
        ahora = time.time()
        try:
            d = json.loads(ruta.read_text())
            # si el fondo se reinició hace poco, sigue contando; si estuvo parado (apagado, suspendido), empieza de cero
            self.desde = d["desde"] if ahora - d.get("visto", 0) < 300 else ahora
        except (OSError, ValueError, KeyError):
            self.desde = ahora
        self.quieto_desde = None
        self.t_ant = ahora
        self.t_guardado = 0.0

    def actualizar(self, t, quieto):
        if t - self.t_ant > 300:  # el equipo estuvo suspendido: eso también es una pausa
            self.desde = t
        self.t_ant = t
        if quieto:
            if self.quieto_desde is None:
                self.quieto_desde = t
        else:
            if self.quieto_desde is not None and t - self.quieto_desde >= self.cfg.get("pausa_min", 5) * 60:
                self.desde = t  # una pausa de verdad: el contador vuelve a cero
            self.quieto_desde = None
        if t - self.t_guardado > 60:
            self.t_guardado = t
            try:
                cl.guardar_estado(self.ruta, dict(desde=self.desde, visto=t))
            except OSError:
                pass

    def minutos(self, t):
        return (t - self.desde) / 60


class Tronco:
    """La luz suave sobre el tronco vacío: aparece despacio, respira y se apaga deprisa al parar."""

    def __init__(self, c):
        self.c = c
        ax, ay, kk = (float(v) for v in c.asiento)
        self.x, self.y, self.kk = ax - 4 * kk, ay - 1 * kk, kk
        self.nivel = 0.0
        self.t_ant = None

    def sprites(self, t, encendido):
        dt = 0.0 if self.t_ant is None else min(5.0, t - self.t_ant)
        self.t_ant = t
        v = 1 / 60 if encendido else 1 / 3  # se enciende en un minuto; se apaga en unos segundos
        self.nivel += max(-v * dt, min(v * dt, (1.0 if encendido else 0.0) - self.nivel))
        if self.nivel <= 0.01:
            return []
        f = self.nivel * (0.75 + 0.25 * math.sin(TAU * (t % 7.0) / 7.0))
        k = self.kk
        col = (1.0, 0.78, 0.5)
        return cl.limpiar([cl.punto(self.c, self.x, self.y, 16 * k, 0.05 * f, col, tapar=False),
                           cl.punto(self.c, self.x, self.y - 2 * k, 6 * k, 0.07 * f, col, tapar=False),
                           cl.punto(self.c, self.x, self.y + 6 * k, 22 * k, 0.025 * f, col, tapar=False)])


class CuidadoEvento(cl.Evento):
    """Para las pruebas: la madrugada (se duerme, baja el fuego, cruza un búho) o la invitación del tronco."""
    nombre = "cuidado"
    fps = 12

    def __init__(self, c, rng, t0, que, carpeta=None):
        super().__init__(c, rng, t0)
        self.que = que
        import mundo
        self.brasas = mundo.Brasas(c, carpeta, {}) if carpeta else None
        self.tronco = Tronco(c)
        self.b = buho(c, rng, t0 + 2) if que == "madrugada" else None
        self.dur = 14.0 if que == "madrugada" else 12.0

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        if self.que == "madrugada":
            self.c.sueño = ss(0, 4, e)  # la figura (la dibuja la prueba) se duerme
            out = []
            if self.brasas is not None:
                self.brasas.nivel = 0.55 * self.c.sueño  # el fuego baja
                out += self.brasas.sprites(self.brasas.nivel, 0.0)
            return out + (self.b.sprites(t) if self.b.t0 <= t else [])
        self.tronco.nivel = min(1.0, ss(0, 4, e) * (1 - ss(9, 10, e)) * 1.0)  # acelerado: se enciende y se apaga
        self.tronco.t_ant = None
        return self.tronco.sprites(t, e < 9)
