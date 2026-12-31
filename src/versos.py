"""La letra de la canción sobre el cielo, con la escala física del monitor de la izquierda (K9; K9 ter: al estilo de
Beautiful Lyrics). Los versos forman una columna que se desliza: el que suena, nítido; los demás, más tenues y
desenfocados cuanto más lejos. Cada palabra se llena de luz mientras se canta, crece un poco y resplandece; en los
silencios largos laten tres puntos. El color sale de la escena (tono.py)."""
import bisect
import json
import math
import re
from pathlib import Path

import cairo
import gi
import numpy as np
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

import cartel
import cielo
import temporada
import tono as tonos

# (2026-12-22, a petición del usuario: 5 px más a la derecha y 20 más abajo, a 1080p)
SITIOS = {"alto": (.0756, .1785), "medio": (.0756, .3285), "bajo": (.0756, .5085)}
ALTURAS = (.1185, .1785, .2485, .3285, .3885, .4385, .5085)  # adonde puede apartarse de los astros
TAM_MM = 5.8  # (6,8 al principio; el usuario la quiso un 15 % más pequeña)
ANCHO = .415  # de la pantalla: a partir de ahí, el verso sigue en otra fila
FILAS = 3
FUENTE = "Adwaita Sans Bold"
SIN_CANTAR = .5  # lo que se ve de una palabra antes de que le llegue la voz
SILENCIO = 3.  # s sin voz a partir de los que salen los tres puntos
ANTES = .16  # s que la columna se adelanta al verso
MUELLE = 9.5  # 1/s: la columna llega a su sitio en medio segundo, sin rebote
# Por distancia al verso que suena (en versos; negativa: ya cantados): opacidad y desenfoque (0 nítido, 1 y 2, los dos niveles)
LEJOS = (-2., -1., 0., 1., 2., 3., 4.)
OPACIDAD = (0., .26, 1., SIN_CANTAR, .31, .17, 0.)
DESENFOQUE = (2., 1.3, 0., .75, 1.5, 2., 2.)
VENTANA = (-2, 4)


def suave(a, b, x):
    x = min(1., max(0., (x-a)/(b-a))) if b > a else float(x >= a)
    return x*x*(3.-2.*x)


def componer_texto(texto, tam, limite, familia, filas=FILAS):
    """El verso en Pango, en las filas que haga falta (como mucho `filas`; si no cabe, algo menor y con puntos suspensivos)."""
    fuente = Pango.FontDescription.from_string(familia)
    lay = PangoCairo.create_layout(cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1)))
    lay.set_text(texto, -1)
    lay.set_width(int(limite*Pango.SCALE))
    lay.set_wrap(Pango.WrapMode.WORD_CHAR)
    for k in (1., .9, .8):
        fuente.set_absolute_size(tam*k*Pango.SCALE)
        lay.set_font_description(fuente)
        if lay.get_line_count() <= max(1, filas-1):
            break
    if lay.get_line_count() > filas:
        lay.set_height(-filas)
        lay.set_ellipsize(Pango.EllipsizeMode.END)
    return lay


class Trozo:
    """Una palabra (o la parte que cae en una fila): su recorte del verso y cuándo le llega la voz a cada columna."""
    __slots__ = ("x", "y", "w", "h", "ini", "fin", "f", "blando", "mitad", "alfa", "arr", "luz", "_brillo")

    def fuerza(self):
        """Las notas largas se levantan y brillan más; las sílabas rápidas, apenas."""
        return float(np.interp(self.fin-self.ini, [.1, .45, 1.4], [.4, .8, 1.2]))

    def relieve(self, pos):
        dur = self.fin-self.ini
        return suave(self.ini-.03, self.ini+min(.5, max(.12, .6*dur)), pos)*(1.-suave(self.fin, self.fin+.5, pos))


class Verso:
    """Un verso ya dibujado. Se guardan las máscaras; el color se pone aparte (vestir), que cambia con la escena."""
    def __init__(self, texto, tiempos, tam, limite, familia):
        from filtros import gaussian_filter
        self.tam = tam
        lay = componer_texto(texto, tam, limite, familia)
        self.w, self.h = lay.get_pixel_size()
        self.m = m = round(.72*tam)
        W, H = self.w+2*m, self.h+2*m
        surf, ctx = temporada._lienzo(W, H)
        ctx.move_to(m, m)
        ctx.set_source_rgb(1., 1., 1.)
        PangoCairo.show_layout(ctx, lay)
        nitida = temporada._arr(surf, W, H)[..., 3]
        self.nitida = nitida
        self.borrosas = [gaussian_filter(nitida, tam*s) for s in (.042, .10)]
        # la sombra: un borde ceñido y una nube ancha (a la mitad de tamaño: es suave)
        chica = nitida[:H//2*2, :W//2*2].reshape(H//2, 2, W//2, 2).mean(axis=(1, 3))
        self.velo = np.clip(.75*gaussian_filter(chica, tam*.045)+1.25*gaussian_filter(chica, tam*.17), 0, 1)
        self.trozos = self._trozos(texto, lay, tiempos) if tiempos else []
        self.tono = None

    def _trozos(self, texto, lay, tiempos):
        m, H, W = self.m, *self.nitida.shape
        indices = np.cumsum([0]+[len(c.encode()) for c in texto])  # (Pango cuenta bytes UTF-8)
        filas = {}
        for palabra in re.finditer(r"\S+", texto):
            a, b = palabra.span()
            anterior = None
            for i in range(a, b):
                r = lay.index_to_pos(int(indices[i]))
                sitio = r.x, r.y, r.width
                if not r.width or sitio == anterior:  # dentro de una ligadura, o ya en los puntos suspensivos
                    continue
                anterior = sitio
                x0, x1 = m+r.x/Pango.SCALE, m+(r.x+r.width)/Pango.SCALE
                fila = filas.setdefault(r.y, dict(y1=r.y+r.height, palabras={}))
                fila["palabras"].setdefault(a, []).append((x0, x1, tiempos[i], tiempos[i+1]))
        trozos = []
        alturas = sorted(filas)
        for n, y in enumerate(alturas):
            ya = 0 if n == 0 else m+round(y/Pango.SCALE)
            yb = H if n == len(alturas)-1 else m+round(alturas[n+1]/Pango.SCALE)
            # de izquierda a derecha en la pantalla, se lea hacia donde se lea
            puestos = sorted((min(min(c[:2]) for c in cs), max(max(c[:2]) for c in cs), cs)
                             for cs in filas[y]["palabras"].values())
            limpios = []
            for p in puestos:
                if not limpios or p[0] >= limpios[-1][1]-1:
                    limpios.append(p)
            cortes = [0]+[round((p[1]+q[0])/2) for p, q in zip(limpios, limpios[1:])]+[W]
            for (x0, x1, cs), xa, xb in zip(limpios, cortes, cortes[1:]):
                if xb <= xa:
                    continue
                t = Trozo()
                t.x, t.y, t.w, t.h = xa, ya, xb-xa, yb-ya
                t.ini, t.fin = min(c[2] for c in cs), max(c[3] for c in cs)
                t.fin = max(t.fin, t.ini+.05)
                puntos = sorted([(c[0], c[2]) for c in cs]+[(c[1], c[3]) for c in cs])
                cuando = np.interp(np.arange(xa, xb)+.5, [p[0] for p in puntos], [p[1] for p in puntos])
                t.f = ((cuando-t.ini)/(t.fin-t.ini)).astype(np.float32)
                t.blando = min(1., max(.2, .95*self.tam/(x1-x0)))  # lo ancho del borde de luz, en partes de la palabra
                t.mitad = (x0+x1)/2-xa, m+(y+.62*(filas[y]["y1"]-y))/Pango.SCALE-ya
                t.alfa = self.nitida[ya:yb, xa:xb].copy()
                t.arr = t.luz = t._brillo = None
                trozos.append(t)
        return trozos

    def vestir(self, tono):
        """El color de ahora sobre las máscaras, en 8 bits: lo quieto conserva su textura mientras no cambie."""
        if self.tono is tono:
            return
        self.tono = tono
        self.niveles = [cielo.en_8bits(tinta(a, tono.texto)) for a in (self.nitida, *self.borrosas)]
        self.sombra = cielo.en_8bits(tinta(self.velo, tono.sombra))
        for t in self.trozos:
            t.arr = cielo.en_8bits(tinta(t.alfa, tono.texto))
            t.luz = None

    def resplandor(self, t):
        """La luz que desprende una palabra: casi todo suma, sin tapar el cielo."""
        if t.luz is None:
            from filtros import gaussian_filter
            if t._brillo is None:
                m = round(.9*self.tam)
                a = np.pad(t.alfa, m)
                # (las filas vecinas no brillan con esta: solo entra lo de la palabra)
                t._brillo = m, np.clip(.55*gaussian_filter(a, self.tam*.09)+.95*gaussian_filter(a, self.tam*.27), 0, 1)
            t.luz = cielo.en_8bits(tinta(t._brillo[1], self.tono.brillo, .35))
        return t._brillo[0], t.luz

    def cantando(self, t, p):
        """La palabra a medias: la luz entra por su lado y avanza con un borde ancho y suave."""
        m = np.clip((p*(1.+t.blando)-t.f)/t.blando, 0., 1.)
        m = m*m*(3.-2.*m)
        return cielo.en_8bits(tinta(t.alfa*(SIN_CANTAR+(1.-SIN_CANTAR)*m), self.tono.texto))

    def sprites(self, x, y, u, pos, op, peso):
        """x, y: la esquina del texto. u: a cuántos versos está del que suena."""
        x, y = x-self.m, y-self.m
        a = op*float(np.interp(u, LEJOS, OPACIDAD))
        if a < .004:
            return []
        d = float(np.interp(u, LEJOS, DESENFOQUE))
        out = [cielo.Sprite(x, y, self.sombra, escala=2, opacidad=op*peso*min(1., a/max(op, .01)*1.3))]
        n = min(1, int(d))
        for nivel, parte in ((n, 1.-(d-n)), (n+1, d-n)):
            if parte < .01:
                continue
            if nivel or not self.trozos or u >= .98:
                # (mientras llega a su sitio no se aclara: de eso se encarga la voz)
                out.append(cielo.Sprite(x, y, self.niveles[nivel], opacidad=(op*SIN_CANTAR if 0 < u < 1 else a)*parte))
                continue
            # (el verso nítido, palabra a palabra)
            base = op*parte*float(np.interp(u, (-1., 0.), (OPACIDAD[1], 1.)))
            luces, palabras = [], []
            for t in self.trozos:
                p = (pos-t.ini)/(t.fin-t.ini)
                e = t.relieve(pos)
                k = t.fuerza()*e
                arr = t.arr if p <= 0 or p >= 1 else self.cantando(t, p)
                escala = 1.+.032*k*min(1., 5.*self.tam/t.w)
                px = x+t.x-t.mitad[0]*(escala-1.)
                py = y+t.y-t.mitad[1]*(escala-1.)-.06*self.tam*k
                palabras.append(cielo.Sprite(px, py, arr, escala=escala, opacidad=base*(SIN_CANTAR if p <= 0 else 1.)))
                if e > .01:
                    m, luz = self.resplandor(t)
                    luces.append(cielo.Sprite(px-m*escala, py-m*escala, luz, escala=escala, opacidad=min(1., base*.62*k)))
            out += luces+palabras
        return out


def tinta(alfa, color, tapa=1.):
    """RGBA premultiplicado. tapa < 1: luz que suma más de lo que cubre."""
    out = np.empty(alfa.shape+(4,), np.float32)
    out[..., :3] = alfa[..., None]*np.asarray(color, np.float32)
    out[..., 3] = alfa*tapa
    return out


class Puntos:
    """Un silencio largo: tres puntos que se encienden uno a uno y laten despacio; al volver la voz, se recogen."""
    def __init__(self, ini, fin, tam):
        self.ini, self.fin, self.tam = ini, fin, tam
        self.w, self.h = round(1.6*tam), round(1.21*tam)
        self.r = .17*tam
        n = 2*math.ceil(self.r*3.4)+1
        yy, xx = np.mgrid[0:n, 0:n]-n//2
        d = np.hypot(yy, xx)
        self.n = n
        self.disco = np.clip(self.r+.5-d, 0, 1).astype(np.float32)
        self.halo = np.exp(-.5*(d/(self.r*1.15))**2).astype(np.float32)*(1-np.clip(d/(n/2), 0, 1)**4)
        self.tono = None

    def vestir(self, tono):
        if self.tono is not tono:
            self.tono = tono
            self.arr = cielo.en_8bits(tinta(self.disco, tono.texto))
            self.luz = cielo.en_8bits(tinta(self.halo, tono.brillo, .35))
            self.sombra = cielo.en_8bits(tinta(self.halo, tono.sombra))

    def abierto(self, pos):
        """El sitio que ocupa en la columna: se abre al empezar el silencio y se cierra al volver la voz (0…1)."""
        return suave(self.ini-ANTES, self.ini+.45, pos)*(1.-suave(self.fin-.5, self.fin, pos))

    def sprites(self, x, y, u, pos, op, peso):
        sale = suave(self.ini, self.ini+.5, pos)*(1.-suave(self.fin-.45, self.fin-.05, pos))
        a = op*sale*max(0., 1.-abs(u))
        if a < .004:
            return []
        parte = (pos-self.ini)/max(.1, self.fin-.5-self.ini)*3
        late = (1.+.07*math.sin((pos-self.ini)*2.2))*(.55+.45*sale)
        out = []
        cx, cy = x+self.r*3.7, y+.62*self.h
        for i in range(3):
            lleno = suave(0., 1., parte-i)
            e = late*(1.+.12*lleno)
            px, py = cx+(i-1)*self.tam*.56*late-self.n/2*e, cy-self.n/2*e
            out += [cielo.Sprite(px, py, self.sombra, escala=e, opacidad=a*peso*.7),
                    cielo.Sprite(px, py, self.luz, escala=e, opacidad=a*.6*lleno),
                    cielo.Sprite(px, py, self.arr, escala=e, opacidad=a*(.3+.7*lleno))]
        return out


def columna(letra, duracion):
    """Lo que forma la columna: (inicio, fin, índice del verso; None: un silencio). Los silencios cortos no cuentan."""
    out = []
    n = len(letra.tiempos)
    primero = next((i for i in range(n) if letra.versos[i]), None)
    if primero is None:
        return out
    if letra.tiempos[primero] >= SILENCIO:
        out.append((0., letra.tiempos[primero], None))
    i = primero
    while i < n:
        fin = letra.tiempos[i+1] if i+1 < n else duracion
        if letra.versos[i]:
            out.append((letra.tiempos[i], max(fin, letra.tiempos[i]+.05), i))
            i += 1
            continue
        j = i
        while j < n and not letra.versos[j]:
            j += 1
        if j < n and letra.tiempos[j]-letra.tiempos[i] >= SILENCIO:
            out.append((letra.tiempos[i], letra.tiempos[j], None))
        i = j
    return out


class Versos:
    def __init__(self, c, carpeta):
        self.c = c
        self.tam = TAM_MM/cartel.mm_por_pixel(c, carpeta)
        self.x, self.y, self.w, self.h = 0, 0, c.W, c.H
        try:
            rect = json.loads((Path(carpeta)/"disposicion.json").read_text())["rect"]
            self.x, self.y, z, w, h = min(rect.values(), key=lambda r: r[0])
            self.w, self.h = z*w, z*h
        except (OSError, KeyError, ValueError, TypeError):
            pass
        self.borrar()

    def altura(self, mundo, sitio):
        """Reservar sitio al Sol, a la Luna y a la banda central de la Vía Láctea: el verso que suena no les cae encima."""
        import cielofisico as cf
        import escena
        fx, fy = SITIOS[sitio]
        x = self.x + fx*self.w
        astros = []
        if mundo.cfg.get("luna", True) and mundo.luna.ultima:
            astros.append(mundo.luna.ultima[:3])
        if mundo.sa > 0 and mundo.cfg.get("sol", True):
            sx, sy = escena.a_pantalla(mundo.c, mundo.sa+cf.ALT_PUESTA, mundo.sz)
            astros.append((sx, sy+16*mundo.c.k, 32*mundo.c.k))
        alturas = sorted({fy, *ALTURAS}, key=lambda v: (abs(v-fy), v))
        via = mundo.via
        penalizacion = .45*np.abs(np.array(alturas)-fy)
        yy = self.y + np.array(alturas)*self.h + .65*self.tam
        if mundo.f_dia < .9 and via.ok and mundo.cfg.get("via_lactea", True):
            xs = np.linspace(x, x+.7*ANCHO*self.w, 12)[None, :]
            alt, az = cf.mirada(mundo.c, xs, yy[:, None])
            a, z = np.radians(alt), np.radians(az-via.giro)
            sl, cl = np.sin(via.lat), np.cos(via.lat)
            sd = sl*np.sin(a)+cl*np.cos(a)*np.cos(z)
            ha = np.arctan2(-np.sin(z)*np.cos(a), cl*np.sin(a)-sl*np.cos(a)*np.cos(z))
            ra = via._lst(mundo.t_astro)-ha
            cd = np.sqrt(np.maximum(0, 1-sd*sd))
            seno = np.stack((cd*np.cos(ra), cd*np.sin(ra), sd), -1) @ cf._ecu_a_gal()[2]
            penalizacion += np.maximum(0, .13-np.abs(seno)).mean(axis=1)
        for ax, ay, r in astros:
            if x-r-self.tam < ax < x+ANCHO*self.w+r+self.tam:
                penalizacion += (np.abs(yy-ay) < r+1.9*self.tam)
        return alturas[int(np.argmin(penalizacion))]

    def _tono(self, mundo, ahora):
        """El color de la escena, cada 2 s (o ya, si la hora del cielo salta). Solo cambia de objeto si se nota."""
        if mundo is None:
            self.tono = self.tono or tonos.NEUTRO
            return
        if self.tono and 0 <= ahora-self.t_tono < 2. and abs(mundo.t_astro-self.hora_tono) < 60:
            return
        self.t_tono, self.hora_tono = ahora, mundo.t_astro
        try:
            import time
            import generate as g
            estrella = self.c.color(time.time() % g.SEGUNDOS_CICLO)
        except (AttributeError, KeyError, ValueError, TypeError):
            estrella = None
        fx = SITIOS["alto"][0]
        nuevo = tonos.de_la_escena(mundo, self.x+fx*self.w, self.y+self.fy*self.h-self.tam, .8*ANCHO*self.w, 7*self.tam, estrella)
        if tonos.distinto(self.tono, nuevo) or abs(self.tono.peso-nuevo.peso) > .04:
            self.tono = nuevo

    def _pieza(self, k, letra, fuente):
        pieza = self.piezas.get(k)
        if pieza is None:
            ini, fin, i = self.columna[k]
            if i is None:
                pieza = Puntos(ini, fin, self.tam)
            else:
                pieza = Verso(letra.versos[i], letra.canto(i, fin), self.tam, ANCHO*self.w, fuente)
            self.piezas[k] = pieza
        return pieza

    def sprites(self, ahora, lectura, letra, sitio, mensaje, mundo=None, fuente=FUENTE):
        if not lectura or not letra or sitio not in SITIOS:
            self.borrar()
            return []
        pos = self.pos = lectura.posicion(ahora)
        dt = max(0., ahora-self.anterior) if self.anterior is not None else 0.
        self.anterior = ahora
        clave = (lectura.pista, id(letra), fuente)
        if clave != self.clave:
            self.clave, self.letra = clave, letra  # (la letra, guardada: que su id no lo herede otra)
            self.columna = columna(letra, lectura.pista.duracion)
            self.inicios = [c[0] for c in self.columna]
            self.piezas, self.foco, self.opacidad = {}, None, 0.
        if not self.columna:
            return []
        foco = max(0, bisect.bisect_right(self.inicios, pos+ANTES)-1)
        salto = self.foco is None or abs(foco-self.foco) > 2
        if salto:  # otra canción o un salto largo: entrar fundiendo en el sitio nuevo, sin recorrer la letra entera
            self.opacidad = 0.
            self.y_foco = self.vel = 0.
        elif foco != self.foco:  # el verso nuevo está debajo (o encima): la columna se desliza hasta él
            paso = 1 if foco > self.foco else -1
            for k in range(self.foco, foco, paso):
                self.y_foco += paso*self._alto(min(k, k+paso), letra, fuente)
        self.foco = foco
        # muelle con amortiguamiento crítico, exacto con cualquier dt
        b = self.vel+MUELLE*self.y_foco
        e = math.exp(-MUELLE*dt)
        self.y_foco, self.vel = (self.y_foco+b*dt)*e, (self.vel-MUELLE*b*dt)*e
        if abs(self.y_foco) < .05 and abs(self.vel) < 1.:
            self.y_foco = self.vel = 0.
        acaba = self.columna[-1][1] if self.columna[-1][1] < lectura.pista.duracion else lectura.pista.duracion-.6
        objetivo = (.18 if mensaje else 1.) if lectura.sonando and pos < acaba+.4 else 0.
        if not salto:
            self.opacidad += min(max(-dt/.85, objetivo-self.opacidad), dt/.38)
        if mundo:
            if self.sitio != sitio or abs(mundo.t_astro-self.hora) > 15:
                nueva = self.altura(mundo, sitio)
                if self.sitio != sitio or self.opacidad < .003:
                    self.fy = nueva
                self.sitio, self.hora, self.fy_meta = sitio, mundo.t_astro, nueva
            self.fy += (self.fy_meta-self.fy)*(1.-math.exp(-dt/.6))
            if abs(self.fy-self.fy_meta)*self.h < .3:
                self.fy = self.fy_meta
        else:
            self.fy = self.fy_meta = SITIOS[sitio][1]
        self._tono(mundo, ahora)
        if self.opacidad < .003:
            return []
        # Dónde cae cada verso respecto al sitio del que suena, y a cuántos versos está (con la columna en marcha, a medias).
        y = {foco: self.y_foco}
        a, b = max(0, foco+VENTANA[0]-1), min(len(self.columna)-1, foco+VENTANA[1])
        for k in range(foco-1, a-1, -1):
            y[k] = y[k+1]-self._alto(k, letra, fuente)
        for k in range(foco+1, b+1):
            y[k] = y[k-1]+self._alto(k-1, letra, fuente)
        orden = range(a, b+1)
        centro = float(np.interp(0., [y[k] for k in orden], list(orden)))
        x = round(self.x+SITIOS[sitio][0]*self.w)
        arriba = self.y+self.fy*self.h-.6*self.tam
        if self.fy == self.fy_meta:
            arriba = round(arriba)
        sombras, out = [], []
        for k in orden:
            pieza = self._pieza(k, letra, fuente)
            pieza.vestir(self.tono)
            s = pieza.sprites(x, arriba+y[k], k-centro, pos, self.opacidad, self.tono.peso)
            sombras += s[:1]  # las sombras, debajo de todos los versos
            out += s[1:]
        for k in [k for k in self.piezas if not a <= k <= b]:
            del self.piezas[k]
        return sombras+out

    def _alto(self, k, letra, fuente):
        pieza = self._pieza(k, letra, fuente)
        alto = pieza.h+round(.46*self.tam)
        return max(1., alto*pieza.abierto(self.pos)) if isinstance(pieza, Puntos) else alto

    def borrar(self):
        self.sitio = self.clave = self.letra = self.foco = self.tono = self.anterior = None
        self.columna, self.inicios, self.piezas = [], [], {}
        self.pos = self.y_foco = self.vel = self.opacidad = self.hora = self.t_tono = self.hora_tono = 0.
        self.fy = self.fy_meta = SITIOS["alto"][1]
