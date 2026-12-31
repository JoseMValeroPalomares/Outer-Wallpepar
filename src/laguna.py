"""(L3) La laguna del valle, ante la montaña, y los cortijos de la otra orilla.

El agua tapa la colina del medio y parte de la más cercana: va desde la orilla lejana (justo bajo la colina del fondo, al pie de
la montaña) hasta la valla o la colina de este lado. No está en los fotogramas: es una pieza más de la capa, recortada con
dia_lejos (lo lejano que no tapan la valla, la loma ni los árboles). Sin GPU o apagada en el menú (mundo.laguna), el valle
de siempre.

Se pinta en dos pasadas: (1) lo que hay encima de la orilla, a menor tamaño, juntando los mismos sprites que ya lleva la
escena (cielo, nubes, luz de la montaña, Luna, aurora, fuegos): laguna_copia.frag; solo cuando algo de eso cambia. De lo que se
pinta en la GPU guarda su propia copia al pintarse (gpu.Lienzo: después, GTK se queda la textura y ya no se puede leer); (2) el
agua: ese trozo del revés, rizado por el viento, con el camino de luz del Sol o de la Luna y las luces de los cortijos:
laguna.frag. Medidas en px de la panorámica del boceto (s: cuánto es eso aquí).
"""
import datetime as dt
import math
from zoneinfo import ZoneInfo

import numpy as np

import cielo as cl
import escena
import estilo
import generate as g
import gl
import gpu
import hilos

F32 = np.float32
S0 = 1.5814  # la escala del monitor de la derecha en el boceto (px del lienzo por px suyo)
ESTIRA = 1.35  # el reflejo, algo comprimido: que quepa más montaña
MARGEN = 30  # lo que asoma por encima de la orilla (los cortijos y el brillo de sus ventanas)
Z = ZoneInfo("Europe/Madrid")
# los cortijos: (dónde, 0…1 a lo largo de la orilla a la vista; subida; tamaño; hora a la que apagan —None: toda la noche—)
CASAS = [(0.241, 0, 1.0, 23.6), (0.257, 3, 0.8, 0.4), (0.379, 1, 0.8, 22.9), (0.508, 2, 1.1, 1.3), (0.775, 0, 1.0, None),
         (0.790, 4, 0.75, 23.2), (0.903, 1, 0.9, 0.8)]


def _onda(x, sem, esc):
    r = np.random.default_rng(sem).normal(size=2000)
    return np.interp(np.asarray(x) / esc % 1990, np.arange(2000), np.convolve(r, (0.25, 0.5, 0.25), "same") * 1.5)


def bruma_orilla(alt, az, viento, estado):
    """Un banco tenue cuando el sol está bajo y el agua tranquila."""
    luz = g.ss(-5, 1, alt) * (1 - g.ss(3, 14, alt))
    calma = 1 - g.ss(.12, .55, viento)
    despejado = 1 - max(estado.get(k, 0.) for k in ("lluvia", "nieve", "niebla", "polvo"))
    fresco = 1 - .85 * g.ss(12, 27, estado.get("temp", 15))
    return (.54 if az < 180 else .23) * luz * calma * despejado * fresco


class Laguna:
    def __init__(self, c, carpeta):
        self.c, self.carpeta = c, carpeta
        self.geo = None  # None: aún no; False: aquí no cabe
        self.texs, self.dest, self.clave_f = {}, None, None
        self.copias = {}  # {(id del lienzo, para qué): [lienzo, pintados, Destino]}
        self._ap = hilos.Aparte("laguna")

    # ── lo que no cambia ──
    def _geometria(self):
        c = self.c
        rects = getattr(c, "rects", None)
        mc = getattr(c, "marco", None)
        m = escena.Marco(c.W, c.H, *(float(v) for v in mc), monitores=dict(enumerate(tuple(map(float, r)) for r in rects))) \
            if rects and mc is not None else None
        lz = g.Lienzo(c.W, c.H, m, solo_curvas=True)
        if not lz.colinas:
            return False
        xs = np.arange(c.W)
        cup, col = np.asarray(c.cupula, F32), [y for y, _ in lz.colinas]
        s = float(lz.escala_v[-1]) / 1080 / S0  # 1 en la panorámica del boceto
        der = xs > lz.m.fx(g.PLANETA_X) + 0.1 * (c.W - lz.m.fx(g.PLANETA_X))
        ve = der & (col[0] < cup - 2 * s)  # donde se ve la colina del fondo
        if ve.sum() < 200 * s:
            return False
        orilla = float(np.max(col[0][ve])) + 15 * s + (2.2 * _onda(xs, 3, 60 * s) + 1.2 * _onda(xs, 4, 17 * s)) * s
        cerca = col[2] + 34 * s + 1.5 * s * _onda(xs, 9, 25 * s)
        hay = ve & (cup > orilla + 3 * s)
        if hay.sum() < 200 * s:
            return False
        xa = max(0, int(np.nonzero(hay)[0][0]) - 2)
        ya = int(orilla[xa:].min() - MARGEN * max(s, 0.8))
        yb = min(c.H, int(math.ceil(np.minimum(cup, cerca + 2)[xa:].max())) + 2)
        w, h = c.W - xa, yb - ya
        fondo = yb - float(orilla[xa:].min())  # lo que baja el agua
        alto = int(fondo * ESTIRA + 125 * s)  # lo que se refleja por encima de la orilla
        curvas = np.zeros((1, w, 4), F32)
        curvas[0, :, 0], curvas[0, :, 1], curvas[0, :, 2] = orilla[xa:], cerca[xa:], cup[xa:]
        detalle, casas = self._detalle(xa, ya, w, h, orilla, cerca, cup, s)
        y1 = int(orilla[xa:].max()) + 1
        y0 = max(0, y1 - alto)
        base = cl.png_paso(self.carpeta, 0)[y0:y1, xa : c.W]
        base = np.concatenate([base, np.full(base.shape[:2] + (1,), 255, np.uint8)], -1)
        return dict(xa=xa, ya=ya, w=w, h=h, s=s, curvas=curvas, detalle=detalle, casas=casas, y0=y0, y1=y1, base=base,
                    x_ve=(xa, c.W), orilla=float(orilla[xa:].mean()))

    def _detalle(self, xa, ya, w, h, orilla, cerca, cup, s):
        """Máscaras: r, las paredes; g, los tejados; b, los juncos y matas de esta orilla. Y dónde está cada ventana."""
        yy, xx = np.mgrid[ya : ya + h, xa : xa + w].astype(F32) + 0.5
        out = np.zeros((h, w, 4), F32)
        casas = []
        x0, largo = xa + 0.0, w
        for i, (f, sube, e, apaga) in enumerate(CASAS):
            x = x0 + f * largo
            if casas and x - casas[-1][0] < 14 * s:
                x = casas[-1][0] + 15 * s
            y = float(orilla[int(x)]) - (5 + sube) * s
            e = max(e * s, 0.62)  # (en un monitor pequeño, que se sigan viendo)
            an, al = 7.5 * e, 6.0 * e
            if estilo.SIERRA:
                an *= (.85, 1.1, .80, 1.25, 1., .86, .94)[i]
                # Fachada en sombra y dos huecos, también en el reflejo.
                sombra = np.clip((xx - x) / e - 2, 0, 1)
                hueco = np.clip(1.3 * e - np.minimum(abs(xx - x + 3 * e), abs(xx - x - e)), 0, 1)
                out[..., 3] += (.28 * sombra + .52 * hueco * (yy > y - al * .68)) * (abs(xx - x) <= an + .5)
            ax = np.abs(xx - x)
            pared = np.clip(an - ax + 0.5, 0, 1) * np.clip(y - yy + 0.5, 0, 1) * np.clip(yy - (y - al) + 0.5, 0, 1)
            tejado = (np.clip(an + 1.5 * e - ax - np.maximum(y - al - yy, 0) * 1.6 + 0.5, 0, 1)
                      * np.clip(yy - (y - al - 4 * e) + 0.5, 0, 1) * np.clip(y - al - yy + 0.5, 0, 1))
            out[..., 0] = np.maximum(out[..., 0], pared)
            out[..., 1] = np.maximum(out[..., 1], tejado)
            casas.append((x, y - 3 * e, e, apaga, (-2.5, 3.0)[i % 2] * e))
        rng = np.random.default_rng([g.SEMILLA, 330])
        x = xa + 4.0
        while x < xa + w - 4:  # juncos sueltos y alguna mata, donde la orilla de aquí se ve
            x += rng.exponential(7.0) * s
            i = int(min(x, xa + w - 1))
            if cerca[i] > cup[i] - 8 * s:
                continue
            mata = rng.random() < 0.13
            al = (rng.uniform(5, 9) if mata else rng.uniform(4, 14)) * s
            a, b = max(0, int(x - xa - 14 * s)), min(w, int(x - xa + 14 * s))
            u, v = xx[:, a:b], yy[:, a:b]
            if mata:
                m = np.clip(al + 0.5 - np.hypot(u - x, (v - cerca[i] + al * 0.4) * 1.2), 0, 1) * 0.6
            else:
                m = np.clip(0.55 * s + 0.4 - np.abs(u - x - (cerca[i] - v) * rng.uniform(-0.05, 0.2)), 0, 1) * (v < cerca[i] + 2 * s) * (v > cerca[i] - al)
            out[:, a:b, 2] = np.maximum(out[:, a:b, 2], m)
        return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), casas

    def lista(self):
        if self.geo:
            self.c.orilla_laguna = self.geo["orilla"]  # (dias_deco: que nada arda en el agua)
        if self.geo is None:
            if not _en_hilo():
                self.geo = self._geometria()
            else:
                hecho = self._ap.tomar()
                if hecho is not None:
                    self.geo = hecho[0]
                else:
                    self._ap.pedir(self._geometria)
        return bool(self.geo)

    # ── lo que se refleja ──
    def _textura(self, s_, G):
        """(textura, x, y, ancho, alto en el lienzo) de un sprite que cae en lo que se refleja, o None."""
        q = self.geo
        X0, X1, Y0, Y1 = q["xa"], self.c.W, q["y0"], q["y1"]
        es = float(s_.escala)
        if isinstance(s_, gpu.SpriteGL):
            if s_.lienzo.ultimo is None or s_.x >= X1 or s_.y >= Y1 or s_.x + s_.w * es <= X0 or s_.y + s_.h * es <= Y0:
                return None
            d = self._copia(G, s_.lienzo, (s_.x, s_.y, s_.w * es, (s_.alto or s_.h) * es), (X0, Y0, X1 - X0, Y1 - Y0), alto=s_.alto)
            return None if d is None else (d[2].tex.value, X0, Y0, X1 - X0, Y1 - Y0, (id(d), d[1]))
        arr = s_.arr
        if arr is None or getattr(arr, "ndim", 0) != 3 or arr.shape[2] != 4 or isinstance(s_, cl.Mosaico):
            return None
        h, w = arr.shape[:2]
        a, b = max(0, int((X0 - s_.x) / es) - 1), min(w, int(math.ceil((X1 - s_.x) / es)) + 1)
        d, e = max(0, int((Y0 - s_.y) / es) - 1), min(h, int(math.ceil((Y1 - s_.y) / es)) + 1)
        if b <= a or e <= d:
            return None
        clave = (id(arr), a, b, d, e)
        t = self.texs.get(clave)
        if t is None:
            trozo = arr[d:e, a:b]
            if trozo.dtype not in (np.uint8, np.float16, np.float32):
                trozo = trozo.astype(F32)
            t = self.texs[clave] = [arr, gl.textura(trozo) if trozo.any() else 0]
        self.usadas.add(clave)
        return (t[1], s_.x + a * es, s_.y + d * es, (b - a) * es, (e - d) * es, clave) if t[1] else None

    def _copia(self, G, lienzo, rect, zona, para="reflejo", alto=None):
        """[lienzo, pintados, Destino]: la copia nuestra de lo que ese lienzo (que va en rect) pinta en la zona. Se hace en el
        fotograma en que se pinta; si ya es tarde, se pide otra vez y mientras vale la de antes (None si no hay)."""
        clave = (id(lienzo), para)
        self.usadas.add(clave)
        c_ = self.copias.get(clave)
        if c_ is not None and c_[1] == lienzo.pintados:
            return c_
        if not lienzo.fresco():
            lienzo.rehacer = True
            return c_
        f = self.geo["f"]
        G.actual()
        if c_ is None:
            c_ = self.copias[clave] = [lienzo, 0, gl.Destino(max(1, int(zona[2] * f)), max(1, int(zona[3] * f)))]
        gl.copiar(lienzo.ultimo[2], c_[2], rect, zona, alto)
        gl.error("al copiar para la laguna")
        c_[1] = lienzo.pintados
        return c_

    def _fuente(self, sprites, G):
        """Pasada 1: lo de encima de la orilla, en self.dest. Solo si algo ha cambiado."""
        q = self.geo
        f = q["f"]
        G.actual()
        piezas = []
        for s_ in sprites:
            if s_.opacidad < 0.004:
                continue
            p = self._textura(s_, G)
            if p is not None:
                piezas.append(p + (min(1.0, float(s_.opacidad)),))
        clave = [(p[5], round(p[1] * f, 1), round(p[2] * f, 1), round(p[6], 2)) for p in piezas]
        if clave != self.clave_f:
            base = G.fija(("laguna_base", id(self)), lambda: q["base"])
            G.actual()
            self.dest.activar()
            p_ = G.programa("laguna_copia")
            p_.usar()
            W, H = self.dest.w, self.dest.h
            gl.sumar_encima(p_, base, (0, 0, W, H), 1.0, primero=True)
            for tid, x, y, w, h, _, op in piezas:
                gl.sumar_encima(p_, tid, ((x - q["xa"]) * f, (y - q["y0"]) * f, w * f, h * f), op)
            gl.glBindFramebuffer(gl.FRAMEBUFFER, 0)
            gl.error("en lo que refleja la laguna")
            self.clave_f = clave
        for k_ in [k_ for k_ in self.copias if k_ not in self.usadas]:
            self.copias.pop(k_)[2].borrar()
        for k_ in [k_ for k_ in self.texs if k_ not in self.usadas]:
            t = self.texs.pop(k_)
            if t[1]:
                gl.borrar_textura(t[1])

    # ── cada fotograma ──
    def _astro(self, x, y, alt, radio):
        """Cuánto se ve ese astro (0…1): ni tapado por la montaña ni por las nubes."""
        c = self.c
        xi, yi = np.array([x - radio, x, x + radio]), np.full(3, y)
        dentro = (xi >= 0) & (xi < c.W - 1) & (yi >= 0) & (yi < c.H - 1)
        if not dentro.any():
            return 0.0
        xi, yi = xi[dentro].astype(int), yi[dentro].astype(int)
        ve = float(cl.visible_en(c, yi, xi, "visible_fondo").mean())
        return ve * (1 - 0.85 * float(np.mean(c.nubes_tapa(xi, yi))))

    def sprites(self, t, ta, mu, sprites, luces=(), quieto=False):
        """El agua, encima de `sprites` (lo que ya está pintado: lo que refleja). luces: las de los eventos (la capa)."""
        if not mu.cfg.get("laguna", True) or not gpu.activa("laguna"):
            if self.dest is not None:
                self.soltar_gpu()
            self.c.orilla_laguna = None
            return []
        if not self.lista():
            return []
        G, c, q = gpu.obtener(), self.c, self.geo
        luz = G.lienzos.get(("luz", id(mu.luz)))
        if luz is None or luz.ultimo is None or not c.tiene("dia_lejos"):
            return []
        try:
            spr = self._pintar(G, t, ta, mu, sprites, luz, luces, quieto)
            return [spr] if spr is not None else []
        except Exception as e:  # noqa: BLE001 (sin laguna: el valle de siempre)
            gl.glBindFramebuffer(gl.FRAMEBUFFER, 0)
            gpu.caer("laguna", e)
            return []

    def _pintar(self, G, t, ta, mu, sprites, luz, luces, quieto):
        c, q = self.c, self.geo
        import cielofisico as cf
        if self.dest is None:
            q["f"] = 1 / max(1.0, S0 * q["s"])
            G.actual()
            self.dest = gl.Destino(max(1, int(q["w"] * q["f"])), max(1, int((q["y1"] - q["y0"]) * q["f"])))
            self.clave_f = None
        self.usadas = set()
        colina = self._copia(G, luz, (0.0, float(c.y0), float(luz.w), float(luz.h)), (q["xa"], q["ya"], q["w"], q["h"]), "colina")
        self._fuente(sprites, G)
        if colina is None:  # (recién puesta: en el fotograma siguiente ya está)
            return None
        lejos = G.fija(("dia_lejos", id(c)), lambda: np.asarray(c.mapa("dia_lejos"), np.float16), bloques=True)
        curvas = G.fija(("laguna_curvas", id(self)), lambda: q["curvas"], filtro=gl.NEAREST)
        detalle = G.fija(("laguna_detalle", id(self)), lambda: q["detalle"])
        s, dia = q["s"], float(mu.f_dia)
        est = mu.clima.estado or {}
        vx = float(est.get("viento", 0.0))  # (m/s, solo lo de lado; las rachas, en km/h, en cualquier dirección)
        viento = _entre(max(abs(vx), 0.55 * float(est.get("rachas", 0.0)) / 3.6) / 10.0, 0, 1.3)
        lluvia = _entre(est.get("lluvia", 0.0), 0, 1)
        cub = float(mu.cielo.cubierto)
        # el camino de luz: el Sol bajo y la Luna
        astros = []
        sa, sz = float(getattr(mu, "sa", -40.0)), float(getattr(mu, "sz", 180.0))
        if sa > -1.0:
            x, y = escena.a_pantalla(c, sa, sz)
            fz = self._astro(x, y, sa, 6 * c.k) * (1 - cub) * float(np.interp(sa, (-1, 0.5, 12, 40), (0, 1, 0.8, 0.25)))
            astros.append((x, fz, np.maximum(cf.color_sol(sa), 0.3)))
        l_ = mu.astro.luna(ta) if mu.cfg.get("luna", True) else None
        if l_ is not None and l_["alt"] > -0.5:
            x, y = escena.a_pantalla(c, l_["alt"], l_["az"])
            fz = (self._astro(x, y, l_["alt"], 8 * c.k) * float(l_["brillo"]) ** 0.7 * (1 - dia) * (1 - 0.8 * cub)
                  * float(np.interp(l_["alt"], (-0.5, 1, 22, 60), (0, 1.0, 0.95, 0.4))))
            astros.append((x, fz, np.array((0.92, 0.94, 1.0), F32)))
        astros = [a for a in astros if a[1] > 0.01 and q["x_ve"][0] - 200 * s < a[0] < q["x_ve"][1] + 200 * s]
        astros = (astros + [(0.0, 0.0, np.zeros(3, F32))] * 2)[:2]
        # los cortijos: de anochecida a la hora de cada uno, y al amanecer los que madrugan
        noche = _entre((1.5 - sa) / 5.0, 0, 1)
        h = dt.datetime.fromtimestamp(ta, Z)
        h = h.hour + h.minute / 60 + h.second / 3600
        ventanas = []
        for i, (x, y, e, apaga, dx) in enumerate(q["casas"]):
            on = noche
            if apaga is not None:
                desde_mediodia, fin = (h - 12) % 24, (apaga - 12) % 24
                manana = (6.4 + 0.23 * i - 12) % 24
                on *= max(_entre((fin - desde_mediodia) * 60, 0, 1), _entre((desde_mediodia - manana) * 60, 0, 1))
            ventanas.append((x + dx, y, e, on))
        cenit = np.asarray(mu.cielo.color_zenit, F32) * F32(dia) + np.array((0.012, 0.015, 0.03), F32) * F32(1 - dia)
        # lo que encienden el relámpago, la aurora y los fuegos en el agua: (x o −1, fuerza) y color
        destellos = [(-1.0, 0.22 * float(mu.clima.destello(t)), np.array((0.8, 0.82, 1.0), F32))]
        for l_ in luces:
            if l_[0] in ("cielo", "evento") and l_[2] > 0.003:
                destellos.append((float(l_[3]) if len(l_) > 3 and l_[3] is not None else -1.0, min(0.3, 1.1 * float(l_[2])), np.asarray(l_[1], F32)))
        destellos = (sorted(destellos, key=lambda d: -d[1]) + [(-1.0, 0.0, np.zeros(3, F32))] * 3)[:3]
        lz = G.lienzo(("laguna", id(self)), q["w"], q["h"])
        prog = G.programa("laguna", estilo.GLSL + f"const bool SIERRA = {str(estilo.SIERRA).lower()};")
        tq = 0.0 if quieto else t % 7200.0

        def poner(p):
            p.tex("fuente", 0, self.dest.tex.value)
            p.tex("lejos", 1, lejos)
            p.tex("curvas", 2, curvas)
            p.tex("detalle", 3, detalle)
            p.tex("luz", 4, colina[2].tex.value)
            p.u("origen", float(q["xa"]), float(q["ya"]))
            p.u("f0", float(q["xa"]), float(q["y0"]), float(q["w"]), float(q["y1"] - q["y0"]))
            p.u("banda", float(c.y0))
            p.u("s", s)
            p.u("estira", ESTIRA)
            p.u("t", tq)
            p.u("viento", viento)
            p.u("sopla", -1.0 if vx < 0 else 1.0)
            p.u("lluvia", lluvia)
            p.u("impactos", float(estilo.meteo(mu.cfg)))
            p.u("cenit", *map(float, cenit))
            p.u("dia", dia)
            if estilo.VIVA:
                fuerza = bruma_orilla(sa, sz, viento, est) if mu.clima.cfg.get("niebla", True) else 0.
                tinte = .72 * np.asarray(mu.cielo.color_horizonte) + (.16, .19, .26)
                p.u("bruma", *map(float, tinte), float(fuerza * (1 - mu.ecl)))
            for i, (x, fz, col) in enumerate(astros):
                p.u(f"astro{i}", float(x), float(fz))
                p.u(f"astro_c{i}", *map(float, col))
            for i, (x, fz, col) in enumerate(destellos):
                p.u(f"destello[{i}]", *map(float, np.asarray(col) * fz), x)
            for i, v in enumerate(ventanas):
                p.u(f"ventanas[{i}]", *map(float, v))

        return gpu.SpriteGL(q["xa"], q["ya"], lz, lz.pintar(prog, poner, None))

    def soltar_gpu(self):
        """Lo que no lleva la cuenta de GPU.olvidar: donde se junta el reflejo y sus trozos."""
        if self.dest is None or gpu.puesta() is None:
            return
        gpu.puesta().actual()
        for t in self.texs.values():
            if t[1]:
                gl.borrar_textura(t[1])
        for d in self.copias.values():
            d[2].borrar()
        self.dest.borrar()
        self.texs, self.copias, self.dest, self.clave_f = {}, {}, None, None


def _entre(v, a, b):
    return float(min(max(v, a), b))


def _en_hilo():
    import cielofisico
    return cielofisico.EN_HILO
