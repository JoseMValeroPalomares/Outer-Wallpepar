"""
Decoración de temporada del campamento (bloque 5), según ajustes.toml: Navidad (guirnalda de luces, luces en el árbol
grande y su estrella), Nochevieja (la guirnalda dorada y plateada, más viva), Reyes (tres zapatos junto a la hoguera),
primavera (flores en los árboles), San Juan (la hoguera alta toda la noche), otoño (hojas al pie de los árboles) y
Halloween (calabazas con cara encendidas y una telaraña).

Todo se dibuja una vez (cairo) y queda en caché; lo que parpadea son puntos de luz baratos. De día las luces apenas se
ven y lo demás es silueta, como el resto del paisaje; de noche lo de junto a la hoguera lo ilumina el fuego.
"""

import datetime as dt
import math
import os
import time
import tomllib
from pathlib import Path

import numpy as np

import cielo as cl
import dias
import dias_deco
import estilo
import generate as g
import hilos
from generate import F32, TAU

AQUI = Path(__file__).resolve().parent
import rutas  # noqa: E402

RUTA = rutas.AJUSTES  # la sección [temporada.*]
ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "outer-wallpaper"
PRUEBA = ESTADO / "prueba_temporada"
ESTACIONES = {"primavera": 0, "verano": 1, "otoño": 2}
_CFG = [None, {}]


_MIRADO = [0.0]


def config():
    """[temporada.*] de config/ajustes.toml con los interruptores del menú (ajustes.json, sección «temporada») por encima. Los archivos se
    miran como mucho cada medio segundo (se llama varias veces por fotograma)."""
    import time
    ahora = time.monotonic()
    if _CFG[0] is not None and ahora - _MIRADO[0] < 0.5:
        return _CFG[1]
    _MIRADO[0] = ahora
    aj = ESTADO / "ajustes.json"
    try:
        m = (RUTA.stat().st_mtime, aj.stat().st_mtime if aj.exists() else 0)
        if _CFG[0] != m:
            import json
            with open(RUTA, "rb") as f:
                base = tomllib.load(f).get("temporada", {})
            try:
                encima = json.loads(aj.read_text()).get("temporada", {})
            except (OSError, ValueError):
                encima = {}
            for k_, v_ in encima.items():
                if isinstance(v_, dict):
                    base.setdefault(k_, {}).update(v_)
            try:  # los interruptores del menú (secciones planas de ajustes.json)
                aj_ = json.loads(aj.read_text())
                for nombre, v_ in aj_.get("temporada_deco", {}).items():
                    base.setdefault(nombre, {})["activa"] = bool(v_)
                base.setdefault("eventos", {}).update(aj_.get("temporada_eventos", {}))
            except (OSError, ValueError):
                pass
            _CFG[:] = [m, base]
    except (OSError, ValueError) as e:
        if _CFG[0] != "error":
            print(f"ajustes.toml [temporada]: {e}", flush=True)
        _CFG[0] = "error"
    return _CFG[1]


def _md(s):
    d, m = str(s).split("-")
    return int(m), int(d)


def en_fechas(hoy, desde, hasta):
    a, b = _md(desde), _md(hasta)
    x = (hoy.month, hoy.day)
    return a <= x <= b if a <= b else (x >= a or x <= b)


def activas(t, estacion):
    """Qué decoraciones tocan ahora (o la de prueba de outer-evento --temporada)."""
    try:
        p = PRUEBA.read_text().strip()
        if p:
            return {p} | ({"navidad"} if p in ("nochevieja", "reyes") else set())
    except OSError:
        pass
    cfg = config()
    hoy = dt.date.fromtimestamp(t)
    out = set()
    for nombre, c_ in cfg.items():
        if not isinstance(c_, dict) or not c_.get("activa", True):
            continue
        try:
            if nombre in ESTACIONES:
                if estacion == ESTACIONES[nombre]:
                    out.add(nombre)
            elif "dia" in c_:
                if nombre == "san_juan":  # la noche: de la víspera por la tarde a la madrugada siguiente
                    h0, h1 = c_.get("desde_hora", "21:30"), c_.get("hasta_hora", "03:30")
                    m, d = _md(c_["dia"])
                    ini = dt.datetime(hoy.year, m, d, *map(int, h0.split(":"))).timestamp()
                    fin = ini + ((int(h1[:2]) + 24 - int(h0[:2])) % 24) * 3600 + (int(h1[3:]) - int(h0[3:])) * 60
                    for ini_ in (ini, ini - 365 * 86400):
                        if ini_ <= t <= ini_ + (fin - ini):
                            out.add(nombre)
                elif (hoy.month, hoy.day) == _md(c_["dia"]):
                    out.add(nombre)
            elif "desde" in c_ and "hasta" in c_ and en_fechas(hoy, c_["desde"], c_["hasta"]):
                out.add(nombre)
        except (ValueError, KeyError):
            continue
    return out | dias.activos(dt.datetime.fromtimestamp(t), cfg)  # (fase G) los días señalados


def agenda(hoy):
    """Para «Próximas fechas» del menú: (fecha de inicio, fecha de fin o None, título, qué se ve)."""
    cfg = config()
    textos = {
        "navidad": ("Navidad", "guirnalda de luces entre los árboles de la hamaca, luces en el árbol grande y su estrella"),
        "nochevieja": ("Nochevieja", "la guirnalda, dorada y plateada, parpadea más deprisa"),
        "reyes": ("Reyes", "tres zapatos junto a la hoguera la víspera"),
        "san_juan": ("Noche de San Juan", "la hoguera arde alta toda la noche"),
        "halloween": ("Halloween", "calabazas con cara encendidas junto al fuego y una telaraña en el árbol"),
    }
    out = []
    for nombre, (titulo, que) in textos.items():
        c_ = cfg.get(nombre, {})
        if not c_.get("activa", True):
            continue
        try:
            if "dia" in c_:
                m, d = _md(c_["dia"])
                a = dt.date(hoy.year, m, d)
                a = a if a >= hoy else dt.date(hoy.year + 1, m, d)
                out.append((a, None, titulo, que))
            else:
                (m1, d1), (m2, d2) = _md(c_["desde"]), _md(c_["hasta"])
                for y in (hoy.year - 1, hoy.year, hoy.year + 1):
                    a = dt.date(y, m1, d1)
                    b = dt.date(y + (1 if (m2, d2) < (m1, d1) else 0), m2, d2)
                    if b >= hoy:
                        out.append((a, b, titulo, que))
                        break
        except (ValueError, KeyError):
            continue
    return out + dias.agenda(hoy, cfg)


def encendida(ta, sa):
    """0…1: la guirnalda de siempre, de la hora azul (de tarde, el Sol de −1° a −4°) a medianoche (se apaga en 2 min)."""
    lt = time.localtime(ta)
    m = lt.tm_hour * 60 + lt.tm_min + lt.tm_sec / 60
    if m < 12 * 60:
        return 0.0
    return float(np.clip((-1 - sa) / 3, 0, 1)) * min(1.0, (24 * 60 - m) / 2)


# ─────────────────────────── dibujo ───────────────────────────


def _lienzo(w, h):
    import cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    return surf, ctx


def _arr(surf, w, h):
    surf.flush()
    px = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w].astype(F32) / 255
    return np.concatenate([px[..., [2, 1, 0]], px[..., 3:4]], -1)  # premultiplicado


def _teselas(arr, lado=64, alto=96):
    """Un sprite grande y casi vacío (las guirnaldas cruzan media escena) en franjas de `alto` filas, y en cada una solo
    los tramos con algo (de `lado` en `lado` columnas, los contiguos juntos: pocos nodos para GTK): [(x, y, trozo)].
    En la panorámica, 54 → 16 MB las cuatro capas de luces, con 50 piezas en vez de 24. Van en posiciones enteras, una
    junto a otra: sin costuras."""
    h, w = arr.shape[:2]
    out = []
    for y in range(0, h, alto):
        fila = arr[y : y + alto]
        hay = [bool(fila[:, x : x + lado].any()) for x in range(0, w, lado)]
        i = 0
        while i < len(hay):
            if not hay[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(hay) and hay[j + 1]:
                j += 1
            out.append((i * lado, y, fila[:, i * lado : (j + 1) * lado].copy()))
            i = j + 1
    return out


class Temporada:
    def __init__(self, c):
        self.c = c
        self._aparte = {}  # {«guirnalda», «ramas»}: sus luces se preparan en otro hilo
        k = c.k
        self.k = k
        fx, fy = float(c.fx), float(c.fy)
        self.fx, self.fy = fx, fy
        perfil = np.asarray(c.cupula, F32)
        suelo = lambda x: float(perfil[int(min(max(x, 0), c.W - 1))]) + 2 * k  # noqa: E731
        # los árboles (los mismos números que generate.py): base y copa
        t1x, t2x = fx + 150 * k, fx + 285 * k
        self.t1, self.t2 = (t1x, suelo(t1x), 196 * k), (t2x, suelo(t2x), 170 * k)
        xg = c.en_x(0.795)
        self.grande = (xg, suelo(xg) + k, 150 * k)
        xj, xs_ = c.en_x(0.585), c.en_x(0.935)
        self.joven, self.seco = (xj, suelo(xj), 72 * k), (xs_, suelo(xs_) + k, 80 * k)
        self.arboles = [self.t1, self.t2, self.joven, self.grande, self.seco]
        self.nombres_arboles = ["t1", "t2", "joven", "grande", "seco"]  # como en viento.py (lo que cuelga va con ellos)
        self.vivos = None  # viento.Vivos: lo pone Mundo
        self.dias = None  # (fase G) lo de los días señalados: dias_deco.Deco, al hacer falta
        self.cache = {}
        self.rng = np.random.default_rng([g.SEMILLA, 501])
        self.luces_ramas = []  # (x, y, fase, velocidad): sobre las ramas y las hojas de cada árbol
        for (x, b, h) in self.arboles:
            x0, x1 = int(max(0, x - 0.55 * h)), int(min(c.W, x + 0.55 * h))
            y0, y1 = int(max(0, b - 1.05 * h)), int(b - 0.35 * h)
            sub = cl.visible_en(c, slice(y0, y1), slice(x0, x1))
            ys, xs = np.nonzero(sub < 0.4)  # lo que tapa el cielo: el árbol
            if len(xs) == 0:
                continue
            n = int(min(len(xs), 26 + h / k * 0.3))
            for i in self.rng.choice(len(xs), n, replace=False):
                self.luces_ramas.append((x0 + xs[i] + 0.5, y0 + ys[i] + 0.5, self.rng.uniform(0, TAU), self.rng.uniform(0.3, 0.9)))
        # la guirnalda (siempre, fase E: docs/estilo.md §4): entre los dos de la hamaca (por encima de ella) y luego, por
        # la valla, hasta el horizonte (con un cielo.npz de antes de la valla, de árbol en árbol por la loma)
        self.tramos = []

        def colgar(a_, b_, cuelga, holgura):
            tramo = []
            for f in np.linspace(0, 1, max(8, int(abs(b_[0] - a_[0]) / (6 * k)))):  # cuelga, sin tocar la loma
                x = a_[0] + (b_[0] - a_[0]) * f
                tramo.append((x, min(a_[1] + (b_[1] - a_[1]) * f + cuelga * k * math.sin(math.pi * f), suelo(x) - holgura * k)))
            self.tramos.append(tramo)

        valla = np.asarray(getattr(c, "valla", np.zeros((0, 4))), F32).reshape(-1, 4)
        valla = valla[np.argsort(valla[:, 0])] if len(valla) else valla
        (xa, ba, ha), (xb, bb, hb) = self.t1, self.t2
        hamaca = ((xa, min(ba - 0.62 * ha, ba - 30 * k)), (xb, min(bb - 0.62 * hb, bb - 30 * k)))
        colgar(self._atar(*hamaca[0], ba, ha), self._atar(*hamaca[1], bb, hb), 26, 16)
        postes = [(float(tx), float(ty) + 1.0 * k) for x, _, tx, ty in valla if x > xb + 120 * k]
        if postes:
            postes = postes[1::2] if valla[0, 0] > xb else postes[::2]  # de poste en poste (uno sí y otro no; no del vencido del final)
            colgar(self._atar(xb, bb - 0.5 * hb, bb, hb), postes[0], 12, 6)
            for p0, p1 in zip(postes, postes[1:]):
                colgar(p0, p1, 5, 3)
        else:
            pares = [(self.t2, self.joven, 0.35, 40), (self.joven, self.grande, 0.4, 50), (self.grande, self.seco, 0.4, 40)]
            for (xa, ba, ha), (xb, bb, hb), alto, cuelga in pares:
                ya, yb = ba - alto * ha, bb - alto * min(hb, ha) * (0.9 if hb < 100 * k else 1.0)
                colgar((xa, min(ya, ba - 30 * k)), (xb, min(yb, bb - 30 * k)), cuelga, 16)
        self.bombillas = []  # cada 14 px a lo largo de cada tramo
        for tramo in self.tramos:
            L = sum(math.hypot(b_[0] - a_[0], b_[1] - a_[1]) for a_, b_ in zip(tramo, tramo[1:]))
            paso = (16 if tramo is self.tramos[0] else 22) if estilo.LUMBRE else 10
            n = max(2 if estilo.LUMBRE else 4, int(L / (paso * k)))
            for i in range(n):
                f = (i + 0.5) / n * (len(tramo) - 1)
                j = int(f)
                a_, b_ = tramo[j], tramo[min(j + 1, len(tramo) - 1)]
                x, y = a_[0] + (b_[0] - a_[0]) * (f - j), a_[1] + (b_[1] - a_[1]) * (f - j)
                if estilo.LUMBRE:
                    y += k * (3.3 + .8 * math.sin(i * 2.4))
                self.bombillas.append((x, y, self.rng.uniform(0, TAU), self.rng.uniform(0.25, 0.7)))
        # el poste del farol, a la izquierda de la hoguera (desde la fase E está en los fotogramas: aquí, su corona)
        farola = np.asarray(getattr(c, "farola", ()), F32).ravel()
        self.farola_fija = len(farola) == 2
        self.tela = self._en_telarana()
        self.poste = (float(farola[0]), float(farola[1])) if self.farola_fija else (fx - 120 * k, suelo(fx - 120 * k) + 4 * k)

    def _atar(self, x, y, b, h):
        """Dónde está de verdad, a la altura y, el tronco del árbol con la base en (x, b) y alto h: serpentea, y por
        encima de su base puede no haber nada (el de la izquierda, a ~20 px). Lo que se ata a él, ahí."""
        c, k = self.c, self.k
        lado = 0.02 * h + 0.25 * max(0.0, b - y)  # cuánto puede haberse ido (abajo, poco: que no coja la hamaca)
        x0, x1 = int(max(0, x - lado)), int(min(c.W, x + lado)) + 1
        y0, y1 = int(max(0, y - 2 * k)), int(y + 2 * k) + 1
        tapa = 1 - np.asarray(cl.visible_en(c, slice(y0, y1), slice(x0, x1)), F32).mean(axis=0)
        n = max(1, int(round(3 * k)))
        grueso = np.convolve(tapa, np.ones(n, F32) / n, "same")  # lo más grueso que tapa el cielo: el tronco, no una rama
        if not len(grueso) or float(grueso.max()) < 0.3:
            return x, y
        xs = np.arange(x0, x1) + 0.5
        p = grueso * (np.abs(xs - xs[int(grueso.argmax())]) <= n)
        return float((xs * p).sum() / p.sum()), y

    # — objetos fijos (una vez) —
    def _objeto(self, nombre, dibujar, caja):
        if nombre not in self.cache:
            x0, y0, w, h = (int(v) for v in caja)
            surf, ctx = _lienzo(w, h)
            ctx.translate(-x0, -y0)
            dibujar(ctx)
            self.cache[nombre] = (x0, y0, _arr(surf, w, h).astype(np.float16))  # fijo: en 16 bits (la textura es de 8)
        return self.cache[nombre]

    def _cable(self):
        """El cable de la guirnalda, en teselas (va de la hamaca al horizonte: un lienzo entero, casi vacío, pesaría)."""
        if "cable" not in self.cache:
            k = self.k
            xs = [p[0] for t_ in self.tramos for p in t_]
            ys = [p[1] for t_ in self.tramos for p in t_]
            x0, y0 = int(max(0, min(xs) - 4 * k)), int(max(0, min(ys) - 4 * k))
            w, h = int(min(self.c.W, max(xs) + 4 * k)) - x0, int(min(self.c.H, max(ys) + 4 * k)) - y0
            surf, ctx = _lienzo(w, h)
            ctx.translate(-x0, -y0)
            self._cuerda(ctx)
            arr = _arr(surf, w, h).astype(np.float16)
            self.cache["cable"] = [cl.Sprite(x0 + px, y0 + py, t_) for px, py, t_ in _teselas(arr, 128, 64)]
        return self.cache["cable"]

    def _cuerda(self, ctx):
        ctx.set_source_rgba(0.08, 0.08, 0.08, 0.9)
        ctx.set_line_width(0.8 * self.k)
        for tramo in self.tramos:
            ctx.move_to(*tramo[0])
            for p in tramo[1:]:
                ctx.line_to(*p)
            ctx.stroke()
        if estilo.LUMBRE:
            for x, y, _, _ in self.bombillas:
                ctx.move_to(x, y - 4 * self.k)
                ctx.line_to(x, y)
                ctx.stroke()
                ctx.arc(x, y, 1.35 * self.k, 0, TAU)
                ctx.fill()

    def _lazos(self, ctx):
        """Un lazo rojo en el tronco de cada árbol."""
        k = self.k
        for (x, b, h) in self.arboles:
            cx, cy = self._atar(x, b - min(0.3 * h, 38 * k), b, h)
            s = 3.2 * k * (1.0 if h > 100 * k else 0.8)
            ctx.set_source_rgba(0.75, 0.08, 0.08, 1.0)
            for lado in (-1, 1):  # las dos lazadas
                ctx.move_to(cx, cy)
                ctx.curve_to(cx + lado * 2.2 * s, cy - 1.6 * s, cx + lado * 2.4 * s, cy + 1.2 * s, cx, cy)
                ctx.fill()
                ctx.set_line_width(0.9 * k)  # las cintas
                ctx.move_to(cx, cy)
                ctx.line_to(cx + lado * 1.1 * s, cy + 2.4 * s)
                ctx.stroke()
            ctx.arc(cx, cy, 0.6 * s, 0, TAU)
            ctx.fill()

    def _poste(self, ctx):
        """Poste de madera con travesaño, corona con lazo y el farol colgado (su luz va aparte)."""
        k = self.k
        x, y = self.poste
        if not self.farola_fija:  # (un cielo.npz de antes: el poste no está en los fotogramas)
            ctx.set_source_rgba(0.28, 0.19, 0.12, 1.0)
            ctx.rectangle(x - 2 * k, y - 62 * k, 4 * k, 62 * k)
            ctx.fill()
            ctx.rectangle(x - 4 * k, y - 60 * k, 26 * k, 3 * k)
            ctx.fill()
        cx, cy = x, y - 40 * k  # la corona
        ctx.set_source_rgba(0.12, 0.3, 0.12, 1.0)
        ctx.set_line_width(3.2 * k)
        ctx.arc(cx, cy, 8 * k, 0, TAU)
        ctx.stroke()
        ctx.set_source_rgba(0.8, 0.1, 0.1, 1.0)
        for a in np.linspace(0, TAU, 7)[:-1]:  # bayas
            ctx.arc(cx + 8 * k * math.cos(a), cy + 8 * k * math.sin(a), 1.1 * k, 0, TAU)
            ctx.fill()
        for lado in (-1, 1):
            ctx.move_to(cx, cy - 8 * k)
            ctx.curve_to(cx + lado * 6 * k, cy - 13 * k, cx + lado * 6 * k, cy - 4 * k, cx, cy - 8 * k)
            ctx.fill()
        if self.farola_fija:
            return
        lx, ly = x + 19 * k, y - 57 * k  # el farol
        ctx.set_source_rgba(0.1, 0.1, 0.1, 1.0)
        ctx.set_line_width(0.8 * k)
        ctx.move_to(lx, ly)
        ctx.line_to(lx, ly + 5 * k)
        ctx.stroke()
        ctx.rectangle(lx - 3.5 * k, ly + 5 * k, 7 * k, 10 * k)
        ctx.stroke()
        ctx.set_source_rgba(0.25, 0.2, 0.12, 1.0)
        ctx.rectangle(lx - 4.5 * k, ly + 4 * k, 9 * k, 2 * k)
        ctx.fill()

    def _regalos(self, ctx):
        k = self.k
        for dx, dy, w, h, col in ((52, 6, 9, 7, (0.7, 0.1, 0.1)), (61, 8, 7, 9, (0.12, 0.4, 0.18)), (-80, 10, 8, 6, (0.75, 0.6, 0.15))):
            x, y = self.fx + dx * k, self.fy + dy * k
            ctx.set_source_rgba(*col, 1.0)
            ctx.rectangle(x - w * k / 2, y - h * k, w * k, h * k)
            ctx.fill()
            ctx.set_source_rgba(0.95, 0.85, 0.4, 1.0)
            ctx.rectangle(x - 0.7 * k, y - h * k, 1.4 * k, h * k)
            ctx.fill()
            ctx.rectangle(x - w * k / 2, y - h * k * 0.6, w * k, 1.2 * k)
            ctx.fill()

    def _estrella(self, ctx):
        xg, bg, hg = self.grande
        cx, cy, r = xg, bg - hg - 6 * self.k, 6 * self.k
        ctx.move_to(cx, cy - r)
        for i in range(1, 10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.42
            ctx.line_to(cx + rr * math.cos(a), cy + rr * math.sin(a))
        ctx.close_path()
        ctx.set_source_rgba(1.0, 0.82, 0.35, 1.0)
        ctx.fill()

    def _zapatos(self, ctx):
        k = self.k
        for i, (dx, dy) in enumerate(((-36, 18), (-27, 20), (-18, 21))):
            x, y = self.fx + dx * k, self.fy + dy * k
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(1.0, 0.55)
            ctx.arc(0, 0, 3.4 * k, math.pi, 2 * math.pi)  # la puntera
            ctx.line_to(3.4 * k, 0)
            ctx.rel_line_to(0, 3 * k)
            ctx.rel_line_to(-7.2 * k, 0)
            ctx.close_path()
            ctx.restore()
            ctx.set_source_rgba(*((0.35, 0.12, 0.1), (0.12, 0.18, 0.35), (0.3, 0.22, 0.12))[i], 1.0)
            ctx.fill()

    def _calabazas(self, ctx):
        k = self.k
        for dx, dy, r in ((-58, 16, 6.5), (44, 14, 5.0), (62, 20, 7.5)):
            x, y = self.fx + dx * k, self.fy + dy * k
            for j in (-1, 0, 1):  # gajos
                ctx.save()
                ctx.translate(x + j * r * 0.45, y)
                ctx.scale(0.62, 0.78)
                ctx.arc(0, 0, r * k / 0.9, 0, TAU)
                ctx.restore()
                ctx.set_source_rgba(0.62, 0.28, 0.05, 1.0)
                ctx.fill()
            ctx.set_source_rgba(0.18, 0.25, 0.08, 1.0)
            ctx.set_line_width(1.3 * k)
            ctx.move_to(x, y - r * k * 0.75)
            ctx.line_to(x + 0.8 * k, y - r * k * 1.15)
            ctx.stroke()

    def _caras(self, ctx):
        """Lo encendido de las calabazas (ojos y boca): luz que se suma."""
        k = self.k
        for dx, dy, r in ((-58, 16, 6.5), (44, 14, 5.0), (62, 20, 7.5)):
            x, y = self.fx + dx * k, self.fy + dy * k
            s = r * k / 6
            ctx.set_source_rgba(1.0, 0.62, 0.18, 1.0)
            for ox in (-2.2, 2.2):  # ojos triangulares
                ctx.move_to(x + ox * s - 1.3 * s, y - 1.2 * s)
                ctx.line_to(x + ox * s + 1.3 * s, y - 1.2 * s)
                ctx.line_to(x + ox * s, y - 3.0 * s)
                ctx.close_path()
                ctx.fill()
            ctx.move_to(x - 3.2 * s, y + 1.0 * s)  # boca en zigzag
            for i in range(1, 7):
                ctx.line_to(x - 3.2 * s + i * 6.4 * s / 6, y + (1.0 if i % 2 == 0 else 2.4) * s)
            ctx.line_to(x + 3.2 * s, y + 3.0 * s)
            ctx.line_to(x - 3.2 * s, y + 3.0 * s)
            ctx.close_path()
            ctx.fill()

    def _en_telarana(self):
        (x1, b1, h1) = self.t1
        x, y = self._atar(x1, b1 - 0.55 * h1, b1, h1)
        return x - 18 * self.k, y

    def _telarana(self, ctx):
        k = self.k
        cx, cy = self.tela
        ctx.set_source_rgba(0.85, 0.87, 0.9, 0.55)
        ctx.set_line_width(0.6 * k)
        R = 16 * k
        angs = [i * TAU / 9 + 0.2 for i in range(9)]
        for a in angs:
            ctx.move_to(cx, cy)
            ctx.line_to(cx + R * math.cos(a), cy + R * math.sin(a))
            ctx.stroke()
        for anillo in range(1, 6):
            rr = R * anillo / 6
            ctx.move_to(cx + rr * math.cos(angs[0]), cy + rr * math.sin(angs[0]))
            for a in angs[1:] + angs[:1]:
                ctx.line_to(cx + rr * math.cos(a), cy + rr * math.sin(a))
            ctx.stroke()

    def _flores(self, ctx):
        """Flores sobre las ramas y hojas de verdad de los árboles de la hamaca (de su silueta)."""
        rng = np.random.default_rng([g.SEMILLA, 502])
        c = self.c
        if getattr(self, "flores_copa", None):
            for puntos in self.flores_copa.values():
                for x, y in puntos:
                    ctx.set_source_rgba(1., rng.uniform(.72, .93), .83, .8)
                    ctx.arc(x, y, rng.uniform(.7, 1.65) * self.k, 0, TAU)
                    ctx.fill()
            return
        for (x, b, h), n in ((self.t1, 90), (self.t2, 80)):
            x0, x1 = int(max(0, x - 0.55 * h)), int(min(c.W, x + 0.55 * h))
            y0, y1 = int(max(0, b - 1.05 * h)), int(b - 0.45 * h)
            ys, xs = np.nonzero(cl.visible_en(c, slice(y0, y1), slice(x0, x1)) < 0.4)
            if len(xs) == 0:
                continue
            for i_ in rng.choice(len(xs), min(n, len(xs)), replace=False):
                ctx.set_source_rgba(*((1.0, 0.82, 0.88), (1.0, 0.95, 0.96), (0.98, 0.7, 0.8))[int(rng.integers(3))], 0.95)
                ctx.arc(x0 + xs[i_] + 0.5, y0 + ys[i_] + 0.5, rng.uniform(1.0, 1.7) * self.k, 0, TAU)
                ctx.fill()

    def _hojarasca(self, ctx):
        rng = np.random.default_rng([g.SEMILLA, 503])
        for (x, b, h) in (self.t1, self.t2, self.grande):
            for _ in range(60):
                px = x + rng.normal(0, 22) * self.k
                py = b + rng.uniform(-1, 5) * self.k
                ctx.set_source_rgba(*((0.55, 0.25, 0.08), (0.62, 0.38, 0.1), (0.45, 0.16, 0.06))[int(rng.integers(3))], 0.9)
                ctx.save()
                ctx.translate(px, py)
                ctx.scale(1.0, 0.45)
                ctx.arc(0, 0, rng.uniform(1.0, 2.0) * self.k, 0, TAU)
                ctx.restore()
                ctx.fill()

    def _fijo(self, nombre, dibujar, caja, tono):
        """Un objeto con la luz de ahora: tono = factor de luz (silueta de día, algo de luz de la hoguera de noche)."""
        x0, y0, arr = self._objeto(nombre, dibujar, caja)
        clave = (nombre, round(tono, 2))
        if clave not in self.cache:
            for k_ in [k_ for k_ in self.cache if isinstance(k_, tuple) and k_[0] == nombre]:
                del self.cache[k_]
            if clave[1] == 1.0:
                self.cache[clave] = arr  # sin tinte: el mismo array (no una copia)
            else:
                self.cache[clave] = np.concatenate([arr[..., :3] * np.float16(tono), arr[..., 3:]], -1)
            if nombre != "flores":  # (las flores se reparten luego entre los árboles)
                self.cache[clave] = cl.en_8bits(self.cache[clave])
        return cl.Sprite(x0, y0, self.cache[clave])

    def _franja(self, nombre, dibujar, caja, tono):
        """Como _fijo, para lo que va de lado a lado y está casi vacío: solo los trozos con algo, en 8 bits."""
        clave = (nombre, round(tono, 2))
        if clave not in self.cache:
            if nombre not in self.cache:
                x0, y0, arr = self._objeto(nombre, dibujar, caja)
                self.cache[nombre] = [(x0 + x, y0 + y, t_) for x, y, t_ in cl.piezas(arr)]
            for k_ in [k_ for k_ in self.cache if isinstance(k_, tuple) and k_[0] == nombre]:
                del self.cache[k_]
            f = np.float16(tono)
            self.cache[clave] = [(x, y, cl.en_8bits(t_ if clave[1] == 1.0 else np.concatenate([t_[..., :3] * f, t_[..., 3:]], -1)))
                                 for x, y, t_ in self.cache[nombre]]
        return [cl.Sprite(x, y, t_) for x, y, t_ in self.cache[clave]]

    GRUPOS = 4
    COLORES = {"siempre": [(1.0, 0.85, 0.63)],  # #ffd9a0 (docs/estilo.md §4)
               "navidad": [(1.0, 0.84, 0.55), (1.0, 0.9, 0.7)], "nochevieja": [(1.0, 0.82, 0.45), (0.92, 0.94, 1.0)]}

    def _en_grupos(self, luces, cols, arboles):
        """Las luces repartidas en 4 grupos, cada uno dibujado una vez en una textura (luz sumada): en cada fotograma
        solo cambia la opacidad de cada grupo (parpadean por grupos, como las guirnaldas de verdad). Lo que cuelga de
        un árbol (de `arboles`) va aparte, para moverse con él."""
        k = self.k
        xs, ys = [l_[0] for l_ in luces], [l_[1] for l_ in luces]
        x0, y0 = int(min(xs) - 22 * k), int(min(ys) - 22 * k)  # el halo (7k, cortado a 3σ) cabe entero
        w, h = int(max(xs) + 22 * k) - x0, int(max(ys) + 22 * k) - y0
        capas = [np.zeros((h, w, 3), F32) for _ in range(self.GRUPOS)]
        for i, (x, y, b, halo) in enumerate(luces):
            capa, col = capas[i % self.GRUPOS], cols[i % len(cols)]
            if estilo.LUMBRE and arboles is not None:
                # Luz pequeña y cálida sobre el prado. El núcleo queda blanco.
                tono = tuple(a * f for a, f in zip(col, (1., .76, .52)))
                g.gauss(capa, x - x0, y - y0, 1.18 * k, 1.23 * b, col, corte=3)
                g.gauss(capa, x - x0, y - y0, 3.2 * k, .31 * b, tono, corte=3)
                if halo:
                    g.gauss(capa, x - x0, y - y0, 7 * k, .105 * b, tono, corte=3)
                continue
            g.gauss(capa, x - x0, y - y0, 1.35 * k, b, col, corte=3)
            if halo:
                g.gauss(capa, x - x0, y - y0, 7 * k, 0.2 * b, col, corte=3)
        grupos = []
        for cp in capas:
            arr = cl.rgba(np.clip(cp, 0, 1), np.zeros((h, w), F32)).astype(np.float16)
            grupos.append([(x0 + px, y0 + py, cl.en_8bits(parte), nombre) for px, py, parte, nombre in self._por_arbol(arr, x0, y0, arboles)])
        return grupos

    def _luces(self, nombre, modo, luces, cols, arboles):
        """Los grupos de luces de ese modo, hechos en otro hilo (d11: en la panorámica, medio segundo): mientras, las del
        modo de antes; al arrancar, nada hasta que estén."""
        clave = (nombre, modo)
        ap = self._aparte.setdefault(nombre, hilos.Aparte(nombre))
        for _ in range(2):
            hecho = ap.tomar()
            if hecho is not None:  # (solo las de un modo a la vez)
                for k_ in [k_ for k_ in self.cache if isinstance(k_, tuple) and k_[0] == nombre]:
                    del self.cache[k_]
                self.cache[hecho[0][0]] = hecho[0][1]
            if clave in self.cache:
                return self.cache[clave]
            ap.pedir(lambda: (clave, self._en_grupos(luces(), cols, arboles)))
        return next((v for k_, v in self.cache.items() if isinstance(k_, tuple) and k_[0] == nombre), [])

    def _guirnalda(self, modo):
        """Las bombillas de la guirnalda (siempre; en Navidad y Nochevieja, con sus colores): solo la de ese modo."""
        return self._luces("guirnalda", modo, lambda: [(x, y, 1.0, modo == "siempre" or i % 2 == 0) for i, (x, y, _, _) in enumerate(self.bombillas)],
                           self.COLORES[modo], (0, 1))  # (cuelga de los de la hamaca)

    def _ramas(self, nochevieja):
        """Las luces de las ramas de cada árbol (Navidad y Nochevieja)."""
        return self._luces("ramas", nochevieja, lambda: [(x, y, 0.85, i % 3 == 0) for i, (x, y, _, _) in enumerate(self.luces_ramas)],
                           self.COLORES["nochevieja" if nochevieja else "navidad"], None)

    def _caja_arbol(self, i):
        x, b, h = self.arboles[i]
        return x - 0.6 * h, b - 1.3 * h, x + 0.6 * h, b - 0.12 * h

    def _por_arbol(self, arr, x0, y0, arboles=None):
        """Parte un sprite en lo que cuelga de cada árbol (para que se mueva con él) y el resto (quieto):
        [(x relativo, y relativo, trozo, nombre del árbol o None)]. Con pesos suaves (caen a cero en ~24 px fuera de la
        copa y se reparten donde dos árboles se solapan): la suma de los trozos es el original, sin cortes al moverse."""
        h, w = arr.shape[:2]
        m = 24 * self.k
        xs, ys = np.arange(w, dtype=F32) + x0 + 0.5, np.arange(h, dtype=F32) + y0 + 0.5
        pesos = []
        for i in range(len(self.arboles)):
            if arboles is not None and i not in arboles:
                pesos.append(np.zeros((h, w), F32))
                continue
            a0, b0, a1, b1 = self._caja_arbol(i)
            px = np.clip(1 - np.maximum(a0 - xs, xs - a1) / m, 0, 1)
            py = np.clip(1 - np.maximum(b0 - ys, ys - b1) / m, 0, 1)
            pesos.append(np.outer(py, px).astype(F32))
        total = np.maximum(1.0, sum(pesos))
        out = []
        resto = np.asarray(arr, F32).copy()
        for nombre, p_ in zip(self.nombres_arboles, pesos):
            p_ = p_ / total
            fil, col = np.nonzero(p_.any(axis=1))[0], np.nonzero(p_.any(axis=0))[0]
            if len(fil) == 0 or len(col) == 0:
                continue
            sl = (slice(fil[0], fil[-1] + 1), slice(col[0], col[-1] + 1))
            trozo = np.asarray(arr[sl], F32) * p_[sl][..., None]
            if float(trozo.max()) <= 0:
                continue
            resto[sl] -= trozo
            out.append((col[0], fil[0], trozo.astype(arr.dtype), nombre))
        resto = np.clip(resto, 0, None).astype(arr.dtype)
        out += [(px, py, t_, None) for px, py, t_ in _teselas(resto)]  # lo quieto, solo donde hay algo
        return out

    def con_arbol(self, spr, nombre):
        """El sprite se mueve con ese árbol (sus franjas, viento.py)."""
        if spr is not None and self.vivos and nombre:
            spr.bandas = self.vivos.bandas(nombre, spr.y, spr.y + spr.arr.shape[0] * spr.escala)
        return spr

    def _punto(self, x, y, col, b, halo=True):
        out = [cl.punto(self.c, x, y, 1.35 * self.k, min(1.0, 1.3 * b), col)]
        if halo:
            out.append(cl.punto(self.c, x, y, 7 * self.k, 0.2 * b, col))
        return cl.limpiar(out)

    # lo que dibuja cada decoración (claves de self.cache): las que no tocan se sueltan
    PIEZAS = {"otoño": ("hojarasca",), "primavera": ("flores", "flores_partes"),
              "halloween": ("calabazas", "caras", "caras_luz", "telarana"), "reyes": ("zapatos",),
              "navidad": ("lazos", "poste", "regalos", "estrella", "ramas"),
              "nochevieja": ("lazos", "poste", "regalos", "estrella", "ramas")}

    def _soltar(self, cuales):
        """Libera lo dibujado de las decoraciones que ya no están (la Navidad, al acabar; la prueba, al quitarla)."""
        cuales = frozenset(cuales)
        if cuales == getattr(self, "_cuales", None):
            return
        self._cuales = cuales
        quedan = {p for n in cuales for p in self.PIEZAS.get(n, ())}
        sobran = {p for piezas in self.PIEZAS.values() for p in piezas} - quedan
        for k_ in list(self.cache):
            if (k_[0] if isinstance(k_, tuple) else k_) in sobran:
                del self.cache[k_]

    # — en vivo —
    def siempre(self, t, ta, sa, luz, cuales, ritmo=None):
        """La guirnalda y el farol (fase E, docs/estilo.md §4): siempre. La guirnalda, blanca cálida, se enciende de la
        hora azul a medianoche (de día, apagada: se ven las bombillas); en Navidad y Nochevieja, con sus colores y su
        parpadeo, todo el día. El farol se enciende al anochecer (en Navidad, siempre)."""
        k = self.k
        nav = "navidad" in cuales or "nochevieja" in cuales
        modo = ("nochevieja" if "nochevieja" in cuales else "navidad") if nav else "siempre"
        out = list(self._cable())
        if nav:
            vel = 2.6 if modo == "nochevieja" else 0.8
            b_base = 0.6 + 0.4 * (1 - luz)  # también de día se ven (como en la referencia)
            bs = [b_base * (ritmo[gi] if ritmo else 0.62 + 0.38 * math.sin(t * vel * (0.7 + 0.13 * gi) + gi * 1.9))
                  for gi in range(self.GRUPOS)]
        else:
            bs = [0.2 + 0.8 * encendida(ta, sa)] * self.GRUPOS
        for gi, partes in enumerate(self._guirnalda(modo)):
            for x0, y0, arr, nombre in partes:
                out.append(self.con_arbol(cl.Sprite(x0, y0, arr, opacidad=min(1.0, bs[gi])), nombre))
        f = 1.0 if nav else float(np.clip((1 - sa) / 4, 0, 1))  # el farol: del Sol a +1° (encendiéndose) a −3°
        self.intensidad_farol = f
        if f > 0.01:
            px, py = self.poste
            lx, ly = px + 19 * k, py - 47 * k
            out += cl.limpiar([cl.punto(self.c, lx, ly, 2.5 * k, 0.9 * f, (1.0, 0.75, 0.35), tapar=False),  # (el farol
                               cl.punto(self.c, lx, ly, 16 * k, 0.12 * (0.3 + 0.7 * (1 - luz)) * f, (1.0, 0.7, 0.3), tapar=False)])  # tapa el cielo)
        return out

    def sprites(self, t, cuales, luz, fuego_noche, ritmo=None, enc=0.0):
        """cuales: activas(); luz: 0…1 (día); fuego_noche: 0…1 (de noche la hoguera ilumina lo que tiene
        cerca); enc: 0…1 (la guirnalda de siempre, encendida)."""
        self._soltar(cuales)
        señalados = set(cuales) & dias.DIAS.keys()  # (fase G)
        if not señalados:
            self.dias = None  # se suelta con todo lo dibujado
        if not cuales:
            return []
        k = self.k
        out = []
        noche = 1 - luz
        cerca = 0.18 + 0.75 * fuego_noche  # lo de junto al fuego
        lejos = 0.12 + 0.3 * luz  # lo de lejos: casi silueta
        W, H = self.c.W, self.c.H
        if "otoño" in cuales:
            out += self._franja("hojarasca", self._hojarasca, (0, self.fy - 40 * k, W, 120 * k), lejos + 0.2 * luz)
        if "primavera" in cuales:
            (x1, b1, h1) = self.t1
            caja = (x1 - 80 * k, b1 - 210 * k, 300 * k, 200 * k)
            if estilo.LUMBRE:
                caja = (x1 - 185 * k, b1 - 355 * k, 510 * k, 300 * k)
            f_ = self._fijo("flores", self._flores, caja, 0.25 + 0.7 * luz)
            if self.vivos and self.vivos.moviendo():  # cada árbol de la hamaca, con sus flores
                cl_ = ("flores_partes", id(f_.arr))
                if cl_ not in self.cache:
                    for k_ in [k_ for k_ in self.cache if isinstance(k_, tuple) and k_[0] == "flores_partes"]:
                        del self.cache[k_]
                    self.cache[cl_] = [(px, py, cl.en_8bits(p_), n_) for px, py, p_, n_ in self._por_arbol(f_.arr, int(f_.x), int(f_.y))]
                for px, py, parte, nombre in self.cache[cl_]:
                    out.append(self.con_arbol(cl.Sprite(f_.x + px, f_.y + py, parte), nombre))
            else:
                out.append(f_)
        if "halloween" in cuales:
            out.append(self._fijo("calabazas", self._calabazas, (self.fx - 80 * k, self.fy - 10 * k, 160 * k, 45 * k), cerca * 0.9))
            x0, y0, caras = self._objeto("caras", self._caras, (self.fx - 80 * k, self.fy - 10 * k, 160 * k, 45 * k))
            parpadeo = 0.85 + 0.15 * math.sin(t * 7.3) * math.sin(t * 3.1)
            luz_c = np.concatenate([caras[..., :3], np.zeros(caras.shape[:2] + (1,), caras.dtype)], -1)
            self.cache.setdefault("caras_luz", luz_c)
            out.append(cl.Sprite(x0, y0, self.cache["caras_luz"], opacidad=min(1.0, (0.35 + 0.65 * noche) * parpadeo)))
            xt, yt = self.tela
            out.append(self.con_arbol(self._fijo("telarana", self._telarana, (xt - 22 * k, yt - 22 * k, 50 * k, 44 * k), 0.4 + 0.5 * luz), "t1"))
        if "reyes" in cuales:
            out.append(self._fijo("zapatos", self._zapatos, (self.fx - 45 * k, self.fy + 10 * k, 40 * k, 18 * k), cerca))
        if "navidad" in cuales or "nochevieja" in cuales:
            nochevieja = "nochevieja" in cuales
            out += self._franja("lazos", self._lazos, (0, self.fy - 120 * k, W, 140 * k), 0.35 + 0.6 * luz)
            px, py = self.poste
            out.append(self._fijo("poste", self._poste, (px - 12 * k, py - 70 * k, 44 * k, 75 * k), max(cerca, 0.3 + 0.6 * luz)))
            out.append(self._fijo("regalos", self._regalos, (self.fx - 90 * k, self.fy - 5 * k, 160 * k, 20 * k), max(cerca, 0.3 + 0.6 * luz)))
            # las luces de las ramas (las de la guirnalda van en siempre()), por grupos
            vel = 2.6 if nochevieja else 0.8
            b_base = 0.6 + 0.4 * noche
            for gi, partes in enumerate(self._ramas(nochevieja)):
                b = b_base * (ritmo[gi] if ritmo else 0.62 + 0.38 * math.sin(t * vel * (0.7 + 0.13 * gi) + gi * 1.9 + 0.7))
                for x0, y0, arr, nombre in partes:
                    out.append(self.con_arbol(cl.Sprite(x0, y0, arr, opacidad=min(1.0, b)), nombre))
            xg, bg, hg = self.grande
            out.append(self.con_arbol(self._fijo("estrella", self._estrella, (xg - 10 * k, bg - hg - 16 * k, 20 * k, 20 * k), 0.5 + 0.5 * noche), "grande"))
            out += [self.con_arbol(s_, "grande") for s_ in self._punto(xg, bg - hg - 6 * k, (1.0, 0.85, 0.45), 0.5 * noche + 0.15)]
        if señalados:
            if self.dias is None:
                self.dias = dias_deco.Deco(self)
            self.dias.soltar(señalados)
            out += self.dias.sprites(t, señalados, luz, fuego_noche, enc)
        return out

    def san_juan(self, cuales):
        return "san_juan" in cuales
