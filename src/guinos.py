"""
Guiños, en original (Fase 8, bloque 6).

- Objeto cuántico: una roca pequeña sobre la loma que solo cambia de sitio cuando nadie la ve (una ventana la tapa,
  la pantalla está apagada o bloqueada, o hay algo a pantalla completa). Al volver al escritorio, está en otro sitio;
  mientras se ve, nunca se mueve.
- Señal lejana: una luz diminuta en el horizonte que parpadea en morse «PARATE A MIRAR», una y otra vez.
- Aniversarios (fechas.toml, tipo «aniversario»): al pararte a mirar ese día, una vez, una onda dorada sale de la
  hoguera, una nave despega del campamento hacia las estrellas y cae una lluvia de estrellas.

Ajustes en ajustes.toml, [guinos]. Pruebas: generate.py --guino cuantico|senal|aniversario, outer-evento --aniversario.
"""

import json
import math

import cairo
import numpy as np

import cielo as cl
import gl
import gpu
from generate import F32, ss

MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..",
         "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
         "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..", "Ñ": "--.--"}


def secuencia_morse(texto):
    """[(encendida, unidades)]: punto 1, raya 3, entre señales 1, entre letras 3, entre palabras 7 y una pausa larga."""
    import unicodedata
    texto = "".join(ch for ch in unicodedata.normalize("NFD", texto.upper()) if unicodedata.category(ch) != "Mn" or ch == "̃")
    texto = texto.replace("Ñ", "Ñ")
    out = []
    for i, palabra in enumerate(texto.split()):
        if i:
            out.append((False, 7))
        for j, letra in enumerate(palabra):
            if letra not in MORSE:
                continue
            if j:
                out.append((False, 3))
            for k, s in enumerate(MORSE[letra]):
                if k:
                    out.append((False, 1))
                out.append((True, 1 if s == "." else 3))
    out.append((False, 21))  # y vuelta a empezar
    return out


class Senal:
    def __init__(self, c, cfg):
        self.c, self.cfg = c, cfg
        self.seq = secuencia_morse(cfg.get("senal_texto", "Párate a mirar"))
        self.total = sum(u for _, u in self.seq)
        self.unidad = cfg.get("senal_unidad_s", 0.32)
        k = c.k
        x = c.en_x(cfg.get("senal_x", 0.935))
        y = float(c.cupula[int(x)]) - 2.5 * k
        b = cfg.get("senal_brillo", 0.35)
        col = (1.0, 0.55, 0.4)
        self.on = cl.limpiar([cl.punto(c, x, y, 0.7 * k, b, col, tapar=False), cl.punto(c, x, y, 3.2 * k, 0.04 * b / 0.35, col, tapar=False)])

    def encendida(self, t):
        u = (t / self.unidad) % self.total
        for luz, n in self.seq:
            if u < n:
                return luz
            u -= n
        return False

    def sprites(self, t):
        return self.on if self.encendida(t) else []


class Cuantico:
    """La roca que solo se mueve cuando no la mira nadie."""

    def __init__(self, c, cfg, ruta_estado=None):
        self.c, self.cfg, self.ruta = c, cfg, ruta_estado
        self.rng = np.random.default_rng()
        self.x = None
        try:  # guardada como fracción del ancho del encuadre de antes (u): vale en «uno», en la panorámica y en la física
            d = json.loads(ruta_estado.read_text()) if ruta_estado else {}
            self.x = c.en_x(float(d["u"])) if "u" in d else float(d["x"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if self.x is None or not (0 <= self.x < c.W - 1):  # la de otra disposición que no cabe: a otro sitio
            self.x = None
            self.saltar()
        self.cache = {}
        self.saltos = 0

    def candidato(self):
        lo, hi = self.cfg.get("cuantico_zona", [0.42, 0.97])
        return float(self.c.en_x(self.rng.uniform(lo, hi)))

    def saltar(self):
        """Elige otro sitio (lejos del anterior). Solo se llama cuando no se ve."""
        viejo = self.x
        for _ in range(20):
            x = self.candidato()
            if viejo is None or abs(x - viejo) > 0.12 * self.c.Wr:
                break
        self.x = x
        self.saltos = getattr(self, "saltos", 0) + 1
        if self.ruta:
            try:
                cl.guardar_estado(self.ruta, dict(x=self.x, u=(self.x - self.c.mx0) / self.c.Wr))  # (fracción del encuadre de antes)
            except OSError:
                pass

    def punto(self):
        """Dónde está en pantalla (para saber si una ventana la tapa)."""
        return self.x, float(self.c.cupula[int(min(max(self.x, 0), self.c.W - 1))]) - 4 * self.c.k

    def _roca(self, semilla):
        c, k = self.c, self.c.k
        rng = np.random.default_rng(semilla)
        w, h = int(18 * k), int(13 * k)
        S = 3
        surf = cairo.ImageSurface(cairo.FORMAT_A8, w * S, h * S)
        ctx = cairo.Context(surf)
        ctx.scale(S, S)
        n = 9
        pts = []
        for i in range(n):  # un canto irregular, más ancho que alto, apoyado en el suelo
            a = math.pi + math.pi * i / (n - 1)
            r = rng.uniform(0.75, 1.0)
            pts.append((w / 2 + math.cos(a) * w * 0.42 * r, h - 1.5 * k + math.sin(a) * h * 0.8 * r))
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.fill()
        surf.flush()
        m = np.ndarray((h * S, surf.get_stride()), np.uint8, surf.get_data())[:, : w * S].astype(F32) / 255
        m = m.reshape(h, S, w, S).mean(axis=(1, 3))
        col = np.asarray(c.telescopio_color, F32)  # el color de las siluetas del campamento
        col = col + np.array((0.34, 0.31, 0.28), F32) * np.asarray(getattr(c, "luz_dia", (0, 0, 0)), F32)  # de día, piedra
        borde = np.clip(m - np.roll(m, 1, 0), 0, 1) * 0.05  # un filo de luz arriba
        return cl.rgba(col * m[..., None] + borde[..., None] * np.array((0.7, 0.75, 0.9), F32), m.astype(F32))

    def sprites(self, t):
        clave = (int(self.x), tuple(round(v, 2) for v in getattr(self.c, "luz_dia", (0, 0, 0))))
        if clave not in self.cache:
            self.cache = {clave: self._roca(clave[0])}
        arr = self.cache[clave]
        h, w = arr.shape[:2]
        yb = float(self.c.cupula[int(min(max(self.x, 0), self.c.W - 1))])
        return [cl.Sprite(self.x - w / 2, yb - h + 2 * self.c.k, arr)]


def tapado(punto, monitores, ventanas, desplaz=None, ancho=None, rects=None):
    """¿Nadie lo ve? monitores: {nombre: (pausado, ...)}, ventanas: {nombre: [(x, y, w, h) relativos al monitor]}.
    Panorámica: desplaz = {nombre: x de la escena donde empieza ese monitor} y ancho = {nombre: su ancho}; la física
    (fase F), rects = {nombre: (x, y, zoom, ancho, alto en px del monitor)}."""
    for mon, (pausado, *_r) in monitores.items():
        if pausado:
            continue
        if rects and mon in rects:
            rx, ry, z, w, h = rects[mon]
            x, y = (punto[0] - rx) / z, (punto[1] - ry) / z  # en píxeles de ese monitor
            if not (0 <= x < w and 0 <= y < h):
                continue  # no cae en este monitor (o cae en el hueco entre los dos): desde aquí no se ve
        else:
            x, y = punto[0] - (desplaz or {}).get(mon, 0), punto[1]
            a = (ancho or {}).get(mon)
            if a and not 0 <= x < a:
                continue  # no cae en este monitor: desde aquí no se ve
        if not any(vx <= x < vx + vw and vy <= y < vy + vh for vx, vy, vw, vh in ventanas.get(mon, [])):
            return False  # en este monitor se ve
    return True


# ─────────────────────────── aniversario ───────────────────────────


class Onda(cl.Evento):
    """Una onda dorada que sale de la hoguera y recorre el cielo despacio."""
    nombre = "onda"
    fps = 15

    def __init__(self, c, rng, t0):
        super().__init__(c, rng, t0)
        self.dur = 16.0

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        c, k = self.c, self.c.k
        q = 4
        w, h = c.W // q + 1, c.H // q + 1
        if gpu.activa("onda"):
            try:
                return [self._pintar_gpu(e, w, h, q)]
            except Exception as ex:  # noqa: BLE001 (el plan B: numpy)
                gpu.caer("onda", ex)
        if not hasattr(self, "_d"):
            yy, xx = np.mgrid[0:h, 0:w].astype(F32) * q
            self._d = np.hypot(xx - c.fx, (yy - c.fy) * 1.15)
            self._vis = cl.visible_en(c, slice(None, None, q), slice(None, None, q))[:h, :w]
        r = ss(0, self.dur, e) ** 0.8 * 2300 * k
        u = (self._d - r) / F32(55 * k)
        anillo, cerca = np.zeros_like(u), np.abs(u) < 3.5  # (R5: la exponencial, solo en el anillo; más allá no llega ni a 1/1000 de nivel)
        anillo[cerca] = np.exp(-u[cerca] ** 2)
        anillo = anillo * (1 - ss(self.dur * 0.6, self.dur, e)) * ss(0, 1, e)
        a = anillo[: self._vis.shape[0], : self._vis.shape[1]] * self._vis
        rgb = a[..., None] * np.array((1.0, 0.82, 0.45), F32) * F32(0.09)
        return [cl.Sprite(0, 0, cl.rgba(rgb.astype(F32), np.zeros(a.shape, F32)), escala=q)]

    def _pintar_gpu(self, e, w, h, q):
        """El mismo anillo con shaders/onda.frag (en numpy, ~25 ms por fotograma en la panorámica, más subir la textura)."""
        G, c, k = gpu.obtener(), self.c, self.c.k

        def hacer_vis():
            v = cl.visible_en(c, slice(None, None, q), slice(None, None, q))[:h, :w]
            out = np.zeros((h, w), np.float16)
            out[: v.shape[0], : v.shape[1]] = v
            return out
        vis = G.fija(("onda_vis", id(c)), hacer_vis, filtro=gl.NEAREST)
        lz, prog = G.lienzo(("onda", id(c)), w, h), G.programa("onda")

        def poner(p):
            p.tex("vis", 0, vis)
            p.u("foco", float(c.fx), float(c.fy))
            p.u("r", float(ss(0, self.dur, e) ** 0.8 * 2300 * k))
            p.u("ancho", 55.0 * float(k))
            p.u("fuerza", float((1 - ss(self.dur * 0.6, self.dur, e)) * ss(0, 1, e)))
        spr = gpu.SpriteGL(0, 0, lz, lz.pintar(prog, poner, None))
        spr.escala = q
        return spr

    def luces(self, t):
        e = t - self.t0
        return [("cielo", (1.0, 0.82, 0.5), 0.03 * math.sin(math.pi * min(1.0, e / self.dur)))] if 0 <= e <= self.dur else []


def aniversario(c, rng, t0):
    """La celebración del aniversario: onda dorada, una nave que despega hacia las estrellas y lluvia de estrellas."""
    evs = [Onda(c, rng, t0)]
    nave = cl.Nave(c, rng, t0 + 5.0, modo="despega")
    evs.append(nave)
    import avisos
    evs.append(avisos.Rafaga(c, rng, t0 + 12.0))
    evs.append(avisos.Rafaga(c, rng, t0 + 16.0))
    return evs


def aniversario_hoy(t):
    import cielo
    return [f["nombre"] for f in cielo.fechas_anuales() if f["tipo"] == "aniversario" and cielo.toca_hoy(f["dia"], t)]


class GuinoEvento(cl.Evento):
    """Para las pruebas: la señal en morse (ampliada), la roca que salta cada vez que «se tapa» o el aniversario."""
    nombre = "guino"
    fps = 12

    def __init__(self, c, rng, t0, que, cfg):
        super().__init__(c, rng, t0)
        self.que = que
        self.dur = {"senal": 20.0, "cuantico": 12.0}.get(que, 30.0)
        if que == "senal":
            self.s = Senal(c, dict(cfg, senal_brillo=1.2))
        elif que == "cuantico":
            self.q = Cuantico(c, cfg)
            self.tapado = False
        else:
            self.evs = aniversario(c, rng, t0)

    def sprites(self, t):
        e = t - self.t0
        if not 0 <= e <= self.dur:
            return []
        if self.que == "senal":
            return self.s.sprites(t)
        if self.que == "cuantico":  # cada 3 s «una ventana la tapa» medio segundo: al destaparse, está en otro sitio
            tap = (e % 3) > 2.5
            if tap and not self.tapado:
                self.q.saltar()
            self.tapado = tap
            return [] if tap else self.q.sprites(t)
        return sum((ev.sprites(t) for ev in self.evs if ev.t0 <= t <= ev.t0 + ev.dur), [])

    def luces(self, t):
        if self.que == "aniversario":
            return sum((ev.luces(t) for ev in self.evs if ev.t0 <= t <= ev.t0 + ev.dur), [])
        return []
