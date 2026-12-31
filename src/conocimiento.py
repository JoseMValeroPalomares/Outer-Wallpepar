"""
Mi cielo crece conmigo (Fase 8, bloque 1).

Constelación del conocimiento: cada nota de Panel Maestro es una estrella diminuta en una zona propia del cielo,
agrupada con las de su categoría raíz; los enlaces [[…]] (y los del grafo) son líneas finísimas. Su sitio sale de su id y
su categoría: una nota siempre está en el mismo lugar. Una nota nueva enciende su estrella con un destello suave.
Brillo dentro de los niveles de lo oculto: se descubre al pararse a mirar.

Racha de flashcards: cada día que repasas se enciende una piedra luminosa en el suelo del campamento. Las de la
racha actual respiran despacio; si la rompes, simplemente deja de crecer (las piedras siguen ahí).

K6.4: con las estrellas reales, la constelación está en un sitio fijo del cielo (`ra`, `dec`; por defecto al sur de
Piscis, el hueco más grande del cielo de otoño: 14° sin estrellas de magnitud 4) y gira con él; se reproyecta cada
REPROYECTAR_S s. El dibujo de las notas es el mismo de siempre, pasado a grados al tamaño con que se veía.

Ajustes en ajustes.toml, [conocimiento] y [racha]. Pruebas: generate.py --conocimiento, --racha N.
"""

import hashlib
import math

import numpy as np

import cielo as cl
import generate as g
import hilos
from generate import F32, TAU, ss


def _h(*partes):
    """Número estable en [0, 1) a partir de un texto (no cambia entre sesiones, a diferencia de hash())."""
    d = hashlib.blake2b("\x1f".join(map(str, partes)).encode(), digest_size=8).digest()
    return int.from_bytes(d, "big") / 2**64


def raiz(categoria):
    return (categoria or "Sin categoría").split(" - ")[0].strip() or "Sin categoría"


GRUPOS = ["Biología", "Electrónica", "Física", "Ingeniería", "Matematicas", "Neurociencia", "Personal", "Química",
          "Universidad"]  # categorías raíz con sitio fijo en el anillo (una nueva toma un ángulo por su nombre)


def posiciones(notas, cfg, W, H, k):
    """id → (x, y). Grupos por categoría raíz en un anillo dentro de una elipse; dentro del grupo, según el id.
    El tamaño del grupo crece con el logaritmo de sus notas: una nota nueva mueve a las demás < 0,1 px."""
    cx, cy = cfg.get("centro", [0.6, 0.6])
    rx, ry = cfg.get("radio", [270, 150])
    cx, cy, rx, ry = cx * W, cy * H, rx * k, ry * k
    base = cfg.get("dispersion", 34) * k
    grupos = cfg.get("grupos", GRUPOS)
    cuantas = {}
    for n in notas:
        cuantas[raiz(n["categoria"])] = cuantas.get(raiz(n["categoria"]), 0) + 1
    out = {}
    for n in notas:
        r_ = raiz(n["categoria"])
        a = (grupos.index(r_) / len(grupos) if r_ in grupos else _h("grupo", r_)) * TAU + 0.4
        rr = 0.58 + 0.12 * (_h("radio", r_) - 0.5)
        gx, gy = cx + rx * rr * math.cos(a), cy + ry * rr * math.sin(a)
        sigma = base * (0.6 + 0.35 * math.log2(1 + cuantas[r_] / 4))
        u1, u2 = max(1e-9, _h("x", n["id"])), _h("y", n["id"])  # Box-Muller: alrededor del centro del grupo
        m = sigma * math.sqrt(-2 * math.log(u1))
        x, y = gx + m * math.cos(TAU * u2), gy + m * 0.75 * math.sin(TAU * u2)
        dx, dy = (x - cx) / rx, (y - cy) / ry  # dentro de la elipse, siempre
        d = math.hypot(dx, dy)
        if d > 1:
            x, y = cx + dx / d * rx * 0.98, cy + dy / d * ry * 0.98
        out[n["id"]] = (x, y)
    return out


RA, DEC = 13.0, 4.0  # (K6.4) al sur de Piscis
REPROYECTAR_S = 20.0  # (el cielo gira ~1 px en ese rato)


class Conocimiento:
    """La constelación: un solo sprite (se rehace cuando cambian notas o enlaces y, en el cielo real, cada
    REPROYECTAR_S s) y los destellos."""

    def __init__(self, c, cfg=None):
        self.c = c
        self.cfg = cfg or {}
        self.firma = None
        self.spr = None
        self.pos = {}
        self.destellos = []  # (t0, x, y)
        self.por_situar = []  # (t0, id): destellos de notas aún sin proyectar (cielo real)
        self.enlaces = []
        self.cel = None  # (K6.4) id → (ra, dec)
        self.t_proy = None
        self._aparte = hilos.Aparte("constelación del conocimiento")  # (al girar con el cielo se rehace en otro hilo)

    def real(self):
        return getattr(self.c, "estrellas_obj", None) is not None

    def actualizar(self, notas, enlaces):
        notas = [n for n in notas if raiz(n["categoria"]) not in self.cfg.get("excluir", ["Plantillas"])]
        firma = (tuple(sorted((n["id"], raiz(n["categoria"])) for n in notas)), tuple(sorted(enlaces)))
        if firma == self.firma:
            return
        self.firma = firma
        c, k = self.c, self.c.k
        self.enlaces = list(enlaces)
        self.pos = posiciones(notas, self.cfg, c.W, c.H, k)
        self.cel, self.t_proy = None, None
        if self.pos and self.real():  # (K6.4) a grados, alrededor de su sitio del cielo (el este, a la izquierda)
            import celeste
            from escena import proyeccion
            _, gx, _, _ = proyeccion(c)
            cx, cy = self.cfg.get("centro", [0.6, 0.6])
            cx, cy = cx * c.W, cy * c.H
            ids = list(self.pos)
            xy = np.array([self.pos[i] for i in ids], float)
            ra, dec = celeste.desde_tangente(float(self.cfg.get("ra", RA)), float(self.cfg.get("dec", DEC)),
                                             -(xy[:, 0] - cx) * gx, -(xy[:, 1] - cy) * gx)
            self.cel = (ids, ra, dec)
            self.pos, self.spr = {}, None  # (se proyecta en sprites(), a la hora del cielo)
            return
        self._construir()

    def _proyectar(self, t, t_c=None):
        """La constelación donde está ahora en el cielo, aquí mismo."""
        import celeste
        self._poner(self._situar(self.cel, self.enlaces, celeste.t_cielo(self.c, t) if t_c is None else t_c))

    def _poner(self, r):
        cel, t_c, pos, spr = r
        if cel is self.cel:  # (si han cambiado las notas mientras se hacía, no vale)
            self.t_proy, self.pos, self.spr = t_c, pos, spr

    def _situar(self, cel, enlaces, t_c):
        """(cel, t_c, {id: (x, y)}, sprite) a esa hora del cielo. Va en otro hilo: no toca lo que se está viendo."""
        import celeste
        c = self.c
        ids, ra, dec = cel
        x, y, alt = celeste.pantalla(c, ra, dec, t_c)
        ok = (alt > 0.5) & (x > -20) & (x < c.W + 20) & (y > -20) & (y < c.H)
        pos = {i: (float(x[j]), float(y[j])) for j, i in enumerate(ids) if ok[j]}
        return cel, t_c, pos, self._pintar(pos, enlaces, True)

    def _construir(self):
        self.spr = self._pintar(self.pos, self.enlaces, self.cel is not None)

    def _pintar(self, pos, enlaces, en_el_cielo):
        c, k = self.c, self.c.k
        if not pos:
            return None
        grado = {}
        for a, b in enlaces:
            if a in pos and b in pos:
                grado[a] = grado.get(a, 0) + 1
                grado[b] = grado.get(b, 0) + 1
        xs = [p[0] for p in pos.values()]
        ys = [p[1] for p in pos.values()]
        m = 8 * k
        x0, y0 = int(min(xs) - m), int(min(ys) - m)
        w, h = int(max(xs) + m) - x0 + 1, int(max(ys) + m) - y0 + 1
        capa = np.zeros((h, w, 3), F32)
        brillo, lin = self.cfg.get("brillo", 0.07), self.cfg.get("lineas", 0.022)
        for a, b in set(enlaces):  # líneas finísimas: más tenues cuanto más largas
            if a not in pos or b not in pos:
                continue
            (ax, ay), (bx, by) = pos[a], pos[b]
            ax, ay, bx, by = ax - x0, ay - y0, bx - x0, by - y0
            L = math.hypot(bx - ax, by - ay)
            if L < 1:
                continue
            # solo los píxeles junto a la línea (más lejos no llega a nada): una tira a lo largo de su eje largo
            i0, i1 = int(max(0, min(ax, bx) - 2)), int(min(w, max(ax, bx) + 3))
            j0, j1 = int(max(0, min(ay, by) - 2)), int(min(h, max(ay, by) + 3))
            lejos = 3.2 * k  # (6,4 σ)
            if abs(bx - ax) >= abs(by - ay):
                X = np.arange(i0, i1)[:, None]
                medio = ay + np.clip((X - ax) / (bx - ax), 0, 1) * (by - ay)
                Y = np.floor(medio).astype(int) + np.arange(-int(1.5 * lejos) - 1, int(1.5 * lejos) + 3)
            else:
                Y = np.arange(j0, j1)[:, None]
                medio = ax + np.clip((Y - ay) / (by - ay), 0, 1) * (bx - ax)
                X = np.floor(medio).astype(int) + np.arange(-int(1.5 * lejos) - 1, int(1.5 * lejos) + 3)
            X, Y = np.broadcast_arrays(X, Y)
            dentro = (X >= i0) & (X < i1) & (Y >= j0) & (Y < j1)
            xi, yi = X[dentro], Y[dentro]
            X, Y = xi.astype(F32), yi.astype(F32)
            s = np.clip(((X - ax) * (bx - ax) + (Y - ay) * (by - ay)) / (L * L), 0, 1)
            d = np.hypot(X - (ax + s * (bx - ax)), Y - (ay + s * (by - ay)))
            hub = max(grado.get(a, 1), grado.get(b, 1))  # los abanicos de una nota muy enlazada, más tenues
            v = np.exp(-d * d / (2 * (0.5 * k) ** 2)) * F32(lin * min(1.0, 90 * k / L) ** 0.5 * min(1.0, (3 / hub) ** 0.6))
            capa[yi, xi] = np.maximum(capa[yi, xi], v[:, None] * np.array((0.75, 0.82, 1.0), F32))
        for id_, (x, y) in pos.items():  # las estrellas: las más enlazadas, algo más brillantes
            gr = grado.get(id_, 0)
            amp = brillo * (0.7 + 0.15 * min(gr, 6))
            tinte = (0.85, 0.9, 1.0) if _h("tinte", id_) < 0.7 else (1.0, 0.9, 0.78)
            g.gauss(capa, x - x0, y - y0, (0.55 + 0.06 * min(gr, 6)) * k, amp, tinte, corte=3)
        if en_el_cielo:  # (K6.4) al girar puede pasar por detrás de la loma o la montaña
            vis = np.zeros((h, w), F32)
            ya, yb, xa, xb = max(0, y0), min(c.H, y0 + h), max(0, x0), min(c.W, x0 + w)
            if yb > ya and xb > xa:
                vis[ya - y0 : yb - y0, xa - x0 : xb - x0] = np.asarray(c.visible[ya:yb, xa:xb], F32).reshape(yb - ya, xb - xa, -1)[..., 0]
            capa *= vis[..., None]
        return cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32)))

    def destello(self, t, id_):
        if id_ in self.pos:
            self.destellos.append((t, *self.pos[id_]))
        elif self.cel is not None and self.t_proy is None:  # (la constelación acaba de cambiar: aún no se sabe dónde cae)
            self.por_situar.append((t, id_))

    def sprites(self, t, nivel=0.0):
        if self.cel is not None:
            import celeste
            t_c = celeste.t_cielo(self.c, t)
            hecho = self._aparte.tomar()
            if hecho is not None:
                self._poner(hecho[0])
            if self.t_proy is None:  # (la primera vez, o con notas nuevas: ya)
                self._proyectar(t, t_c)
            elif not 0 <= t_c - self.t_proy < REPROYECTAR_S:
                cel, enlaces = self.cel, self.enlaces
                self._aparte.pedir(lambda: self._situar(cel, enlaces, t_c))
                hecho = self._aparte.tomar()
                if hecho is not None:
                    self._poner(hecho[0])
            for t0, id_ in self.por_situar:  # (la que ahora no se ve, bajo el horizonte, no destella)
                if id_ in self.pos:
                    self.destellos.append((t0, *self.pos[id_]))
            self.por_situar = []
        out = []
        if self.spr is not None:
            self.spr.opacidad = 0.8 + 0.2 * nivel  # al contemplar se distingue un poco mejor
            out.append(self.spr)
        k = self.c.k
        self.destellos = [d for d in self.destellos if t - d[0] < 6]
        for t0, x, y in self.destellos:  # un destello suave: crece, brilla y se queda en estrella
            e = t - t0
            f = ss(0, 0.8, e) * (1 - ss(1.5, 6, e))
            out += cl.limpiar([cl.punto(self.c, x, y, (1.2 + 2.5 * ss(0, 2, e)) * k, 0.35 * f, (0.85, 0.92, 1.0), tapar=False),
                               cl.punto(self.c, x, y, 9 * k, 0.05 * f, (0.7, 0.8, 1.0), tapar=False)])
        return out

    def hay_destellos(self):
        return bool(self.destellos)


# ─────────────────────────── racha de flashcards ───────────────────────────


def rachas(dias):
    """(días totales, días de la racha actual). La racha sigue viva si el último repaso fue hoy o ayer."""
    import datetime as dt
    ds = sorted({dt.date.fromisoformat(d) for d in dias})
    if not ds:
        return 0, 0
    actual = 1
    for a, b in zip(ds[::-1][1:], ds[::-1]):
        if (b - a).days == 1:
            actual += 1
        else:
            break
    if (dt.date.today() - ds[-1]).days > 1:
        actual = 0
    return len(ds), actual


class Racha:
    """Piedras luminosas en el suelo: una por cada día de repaso, siempre en el mismo sitio (por orden)."""

    def __init__(self, c, cfg=None):
        self.c = c
        self.cfg = cfg or {}
        self.firma = None
        self.fijas = self.vivas = None
        self.nuevas = []  # (t0, x, y): la piedra de hoy se enciende con un destello

    def sitio(self, i):
        c, k = self.c, self.c.k
        x_ini, x_fin = self.cfg.get("desde", -60), self.cfg.get("hasta", 380)
        f = (0.5 + i * 0.6180339887) % 1.0  # proporción áurea: llenan el suelo sin amontonarse
        x = c.fx + (x_ini + (x_fin - x_ini) * f) * k
        prof = _h("prof", i)  # más cerca (abajo y algo mayores) o más lejos
        yb = float(c.cupula[int(min(max(x, 0), c.W - 1))])
        return x, yb + (5 + 26 * prof) * k, 0.8 + 0.5 * prof

    def _capa(self, indices, t_brillo):
        c, k = self.c, self.c.k
        if not indices:
            return None
        pts = [self.sitio(i) for i in indices]
        m = 14 * k
        x0, y0 = int(min(p[0] for p in pts) - m), int(min(p[1] for p in pts) - m)
        w, h = int(max(p[0] for p in pts) + m) - x0 + 1, int(max(p[1] for p in pts) + m) - y0 + 1
        capa = np.zeros((h, w, 3), F32)
        col = tuple(self.cfg.get("color", (0.4, 0.95, 0.85)))
        for x, y, e in pts:
            g.gauss(capa, x - x0, y - y0, 3.5 * k * e, 0.035 * t_brillo, col)  # su luz en el suelo
            g.gauss(capa, x - x0, y - y0, 0.9 * k * e, 0.5 * t_brillo, col, sy=0.6 * k * e, corte=3)  # la piedra
        return cl.Sprite(x0, y0, cl.rgba(capa, np.zeros((h, w), F32)))

    def actualizar(self, dias, t=None):
        total, actual = rachas(dias)
        total = min(total, self.cfg.get("maximo", 365))
        firma = (total, actual)
        if firma == self.firma:
            return
        if self.firma and t is not None and total > self.firma[0]:  # un día nuevo: la piedra se enciende
            x, y, _ = self.sitio(total - 1)
            self.nuevas.append((t, x, y))
        self.firma = firma
        self.fijas = self._capa(list(range(0, total - actual)), 0.55)
        self.vivas = self._capa(list(range(total - actual, total)), 1.0)

    def sprites(self, t):
        out = []
        if self.fijas:
            out.append(self.fijas)
        if self.vivas:
            self.vivas.opacidad = 0.72 + 0.28 * (0.5 + 0.5 * math.sin(TAU * (t % 6.0) / 6.0))  # respiran
            out.append(self.vivas)
        k = self.c.k
        self.nuevas = [n for n in self.nuevas if t - n[0] < 5]
        for t0, x, y in self.nuevas:
            f = math.sin(math.pi * min(1.0, (t - t0) / 5))
            out += cl.limpiar([cl.punto(self.c, x, y, 7 * k, 0.12 * f, tuple(self.cfg.get("color", (0.4, 0.95, 0.85))), tapar=False)])
        return out


class ConocimientoEvento(cl.Evento):
    """Para las pruebas: la constelación (realzada para verla en la previsualización) y el destello de una nota."""
    nombre = "conocimiento"
    fps = 15

    def __init__(self, c, rng, t0, notas, enlaces, cfg, realce=4.0):
        super().__init__(c, rng, t0)
        self.k = Conocimiento(c, dict(cfg, brillo=cfg.get("brillo", 0.08) * realce, lineas=cfg.get("lineas", 0.018) * realce))
        self.k.actualizar(notas, enlaces)
        if self.k.cel is not None:  # (K6.4) en su sitio del cielo; si ahora no se ve, donde estaba antes (la prueba)
            self.k._proyectar(t0)
            if not self.k.pos:
                self.k.cel = None
                self.k.pos = posiciones([n for n in notas if raiz(n["categoria"]) not in cfg.get("excluir", ["Plantillas"])],
                                        cfg, c.W, c.H, c.k)
                self.k._construir()
            else:
                self.k.t_proy = getattr(c, "t_cielo", t0)
        ids = list(self.k.pos)
        self.k.destello(t0 + 1.0, ids[int(rng.integers(len(ids)))])
        self.dur = 8.0

    def sprites(self, t):
        return self.k.sprites(t, 1.0) if 0 <= t - self.t0 <= self.dur else []


class RachaEvento(cl.Evento):
    nombre = "racha"
    fps = 12

    def __init__(self, c, rng, t0, dias, actual, cfg):
        super().__init__(c, rng, t0)
        import datetime as dt
        hoy = dt.date.today()
        fechas = [(hoy - dt.timedelta(days=i)).isoformat() for i in range(actual)]
        fechas += [(hoy - dt.timedelta(days=actual + 2 + i)).isoformat() for i in range(max(0, dias - actual))]
        self.r = Racha(c, cfg)
        self.r.actualizar(fechas[1:] if actual else fechas)  # y «hoy» llega a mitad: la piedra nueva se enciende
        self.r.actualizar(fechas, t0 + 2.0)
        self.dur = 9.0

    def sprites(self, t):
        return self.r.sprites(t) if 0 <= t - self.t0 <= self.dur else []
