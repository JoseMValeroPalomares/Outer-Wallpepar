"""Letras sincronizadas de Spotify. El lector local y el simulador comparten el mismo reloj."""
import bisect
import http.client
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlencode

from rutas import ESTADO

SERVICIO = "org.mpris.MediaPlayer2.spotify"
RELOJ = time.monotonic
MARCA = re.compile(r"\[(\d{1,3}):([0-5]\d(?:\.\d{1,3})?)\]")
CANTO = re.compile(r"<(\d{1,3}):([0-5]\d(?:\.\d{1,3})?)>")
ESTADO_MENU = ESTADO / "letras.json"
PERMISO = ESTADO / "letra_ok"
CARPETA = ESTADO / "letras"  # (K9 bis) las ya encontradas: 0700, archivos 0600, nombre = huella(pista)
CLIENTE = (f"OuterWallpaper/1.0 (local) Python-http.client/{sys.version_info.major}.{sys.version_info.minor}"
           " (https://docs.python.org/3/library/http.client.html)")
_esperar_hasta = 0.
_reintentos = {}  # huella → cuándo toca repetir la que falló; None: ya repetida
ESPERA_REINTENTO = 8.  # s
_llegadas = [0]  # cuántas respuestas se han guardado: otro lector sabe así que tiene que volver a mirar el disco
PLAZO_RED = 15  # s para que LRCLIB conteste (en su hilo: nadie espera por ella)
ESPERA_AUTO = 3.  # (K9 bis) s sonando antes de preguntar solo: al saltar canciones deprisa no sale ninguna petición
_preguntadas = set()  # huellas ya consultadas solas en esta sesión (el proceso), aunque fallase


@dataclass(frozen=True)
class Pista:
    titulo: str
    artista: str
    album: str
    duracion: int  # segundos

    def campos(self):
        return dict(track_name=self.titulo, artist_name=self.artista, album_name=self.album, duration=self.duracion)


@dataclass(frozen=True)
class Lectura:
    pista: Pista
    segundos: float
    sonando: bool
    instante: float

    def posicion(self, ahora):
        return self.segundos + (max(0., ahora-self.instante) if self.sonando else 0.)


def interpretar(nombre, datos, instante):
    """Una URL de pista positiva evita anuncios, episodios, archivos locales y metadatos de otros clientes."""
    if nombre != SERVICIO or datos.get("PlaybackStatus") not in ("Playing", "Paused"):
        return None
    m = datos.get("Metadata")
    if not isinstance(m, dict):
        return None
    uri = m.get("xesam:url") or m.get("mpris:trackid")
    if not isinstance(uri, str) or not re.fullmatch(
            r"(?:spotify:track:|/com/spotify/track/|https://open\.spotify\.com/track/)[A-Za-z0-9]{22}(?:\?[^\s]*)?", uri):
        return None
    artistas = m.get("xesam:artist")
    if not isinstance(artistas, (tuple, list)) or not artistas:
        return None
    valores = (m.get("xesam:title"), artistas[0], m.get("xesam:album"))
    if not all(isinstance(s, str) and s.strip() and len(s) <= 512 and s.isprintable() for s in valores):
        return None
    dur, pos = m.get("mpris:length"), datos.get("Position")
    if not isinstance(dur, int) or not isinstance(pos, int) or not 0 <= pos <= dur or dur < 1000000:
        return None
    pista = Pista(*valores, round(dur/1e6))
    return Lectura(pista, pos/1e6, datos["PlaybackStatus"] == "Playing", instante)


def spotify():
    """Solo el nombre de bus del cliente de escritorio. Nunca lo inicia."""
    from gi.repository import Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        datos, = bus.call_sync(SERVICIO, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties",
                               "GetAll", GLib.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)),
                               GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NO_AUTO_START, 450, None).unpack()
        return interpretar(SERVICIO, datos, RELOJ())
    except GLib.Error:
        return None


def desglosar(fila):
    """LRC ampliado. Los índices son de caracteres, aunque una marca caiga dentro de una palabra."""
    partes, notas = [], []
    inicio = 0
    for m in CANTO.finditer(fila):
        partes.append(fila[inicio:m.start()])
        prefijo = "".join(partes)
        i = len(" ".join(prefijo.split()))
        if i and prefijo[-1].isspace():
            i += 1
        notas.append((i, int(m[1])*60+float(m[2])))
        inicio = m.end()
        if i >= 512 or len(notas) > 512:
            return " ".join(CANTO.sub("", fila).split())[:512], []
    partes.append(fila[inicio:])
    texto = " ".join("".join(partes).split())[:512]
    return texto, [(i, t) for i, t in notas if i <= len(texto)]


def tiempos_canto(texto, notas, inicio, fin):
    """Instante de cada límite de carácter. Interpolar solo dentro de los tramos sin marcas."""
    pesos = [0.]
    for c in texto:
        pesos.append(pesos[-1]+(.28 if c.isspace() else 1. if c.isalnum() else .55))
    anclas = {0: inicio, len(texto): fin}
    anterior = inicio
    for i, t in notas:
        if anterior <= t <= fin:
            anclas[i] = anterior = t
    valores = [anclas[0]]
    a = 0
    for b in sorted(anclas)[1:]:
        for i in range(a+1, b+1):
            f = (pesos[i]-pesos[a])/(pesos[b]-pesos[a])
            valores.append(anclas[a]+(anclas[b]-anclas[a])*f)
        a = b
    return valores


class Letra:
    def __init__(self, lrc):
        lineas = {}
        for fila in lrc.splitlines():
            marcas = list(MARCA.finditer(fila))
            if not marcas or marcas[0].start():
                continue
            texto, notas = desglosar(fila[marcas[-1].end():][:16384])
            base = int(marcas[0][1])*60 + float(marcas[0][2])
            for m in marcas:
                inicio = int(m[1])*60 + float(m[2])
                lineas[inicio] = texto, [(i, t+(inicio-base)) for i, t in notas]
        self._cargar(lineas)

    def _cargar(self, lineas):
        self.tiempos = sorted(lineas)
        self.versos = [lineas[t][0] for t in self.tiempos]
        self.notas = [lineas[t][1] for t in self.tiempos]

    @classmethod
    def lyricsfile(cls, documento):
        """Lyricsfile 1.0. Respetar los silencios y las marcas de cada palabra en milisegundos."""
        lineas = {}
        for fila in documento.get("lines") or ():
            if not isinstance(fila, dict) or not isinstance(fila.get("start_ms"), int):
                continue
            inicio = fila["start_ms"]/1000
            fin = fila.get("end_ms")
            texto = " ".join((fila.get("text") or "").split())[:512]
            cursor, notas = 0, []
            for palabra in fila.get("words") or ():
                fragmento = " ".join(palabra["text"].split())
                i = texto.find(fragmento, cursor)
                if i < 0 or not fragmento:
                    continue
                cursor = i+len(fragmento)
                if isinstance(palabra.get("start_ms"), int):
                    notas.append((i, palabra["start_ms"]/1000))
                if isinstance(palabra.get("end_ms"), int):
                    notas.append((cursor, palabra["end_ms"]/1000))
            lineas[inicio] = texto, notas
            if isinstance(fin, int) and fin > fila["start_ms"]:
                lineas.setdefault(fin/1000, ("", []))
        letra = cls("")
        letra._cargar(lineas)
        return letra

    def par(self, posicion):
        i = bisect.bisect_right(self.tiempos, posicion)-1
        if i < 0 or not self.versos[i]:
            return "", ""
        return self.versos[i], self.versos[i+1] if i+1 < len(self.versos) else ""

    def siguiente(self, posicion, fin):
        i = bisect.bisect_right(self.tiempos, posicion)
        return min(fin, self.tiempos[i]) if i < len(self.tiempos) else fin

    def canto(self, i, fin):
        return tiempos_canto(self.versos[i], self.notas[i], self.tiempos[i], fin)

    def datos(self):
        """Lo ya interpretado (versos y tiempos), para guardarlo; nunca la respuesta entera."""
        return dict(tiempos=self.tiempos, versos=self.versos, notas=[[list(n) for n in fila] for fila in self.notas])

    @classmethod
    def desde(cls, datos):
        """Lo guardado por datos(). Cualquier cosa rara es ValueError: el archivo se tira."""
        tiempos, versos, notas = datos["tiempos"], datos["versos"], datos["notas"]
        if not (isinstance(tiempos, list) and isinstance(versos, list) and isinstance(notas, list)
                and len(tiempos) == len(versos) == len(notas) <= 5000):
            raise ValueError("forma")
        lineas = {}
        for t, verso, fila in zip(tiempos, versos, notas):
            if (not isinstance(t, (int, float)) or isinstance(t, bool) or not math.isfinite(t) or not 0 <= t < 86400
                    or not isinstance(verso, str) or len(verso) > 512 or not isinstance(fila, list) or t in lineas):
                raise ValueError("verso")
            marcas = []
            for n in fila:
                if not (isinstance(n, list) and len(n) == 2 and type(n[0]) is int and 0 <= n[0] <= len(verso)
                        and isinstance(n[1], (int, float)) and not isinstance(n[1], bool) and math.isfinite(n[1])):
                    raise ValueError("nota")
                marcas.append((n[0], float(n[1])))
            lineas[float(t)] = verso, marcas
        letra = cls("")
        letra._cargar(lineas)
        if not any(letra.versos):
            raise ValueError("vacía")
        return letra


class SinLetra:
    """LRCLIB contestó, pero no hay letra sincronizada: 404, instrumental o sin tiempos (no un fallo de red)."""
    def __repr__(self):
        return "SIN"


SIN = SinLetra()


# Versos de Gustavo Adolfo Bécquer, Rima LIII (dominio público).
class Simulado:
    letra = Letra("""[00:00.00]<00:00.00>Vol<00:00.37>ve<00:00.78>rán <00:01.55>las <00:01.95>oscuras <00:03.07>golon<00:03.78>drinas<00:04.76>
[00:05.00]<00:05.00>en <00:05.39>tu <00:05.72>balcón <00:06.92>sus <00:07.33>nidos <00:08.34>a <00:08.62>colgar,<00:09.80>
[00:10.00]y otra vez con el ala a sus cristales
[00:15.00]jugando llamarán.
[00:20.00]""")
    pista = Pista("Rima LIII", "Gustavo Adolfo Bécquer", "Rimas", 21)

    def __init__(self, ahora=0.):
        self.saltar(0., ahora)

    def saltar(self, posicion, ahora, sonando=True):
        self.dato = Lectura(self.pista, posicion, sonando, ahora)

    def detener(self):
        pass

    def leer(self, ahora):
        return self.dato, self.letra


def huella(pista):
    """El estado del menú se vincula a los cuatro valores sin escribirlos en disco."""
    import hashlib
    return hashlib.sha256(json.dumps(pista.campos(), ensure_ascii=False).encode()).hexdigest()


def estado_menu():
    """Solo se lee el título por D-Bus si la capa confirma que sigue visible esa canción. (pista, encontrada), con
    encontrada: «disco» (guardada), «red» (de LRCLIB), «sin» (ya consultada: no la tiene sincronizada) o False."""
    try:
        info = json.loads(ESTADO_MENU.read_text())
        if not 0 <= RELOJ()-info["instante"] < 3 or (ESTADO/"discreto").exists():
            return None, False
        dato = spotify()
        if dato and huella(dato.pista) == info["pista"]:
            return dato.pista, info["encontrada"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None, False


def autorizar(pista):
    """Un único OK explícito del menú, válido solo para los cuatro valores que se mostraron."""
    if estado_menu() != (pista, False):
        return
    tmp = PERMISO.with_suffix(".tmp")
    try:
        tmp.write_text(huella(pista))
        tmp.chmod(0o600)
        tmp.replace(PERMISO)
    except OSError:
        return


def consumir_permiso(pista):
    try:
        ahora = time.clock_gettime(time.CLOCK_REALTIME)
        edad = ahora-PERMISO.stat().st_mtime
        valor = PERMISO.read_text()
        PERMISO.unlink()
        return (pista is not None and 0 <= edad < 10 and valor == huella(pista)
                and not (ESTADO/"discreto").exists())
    except OSError:
        return False


def interpretar_respuesta(datos):
    if not isinstance(datos, dict) or datos.get("instrumental"):
        return None
    lrc = datos.get("syncedLyrics")
    yaml = datos.get("lyricsfile")
    if isinstance(yaml, str) and (datos.get("hasWordSync") or not lrc):
        try:
            # Conversión local con libfyaml. Sin cargar objetos de Python ni guardar la letra.
            r = subprocess.run(["fy-dump", "-mjson", "-"], input=yaml.encode(), stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=2, check=True)
            letra = Letra.lyricsfile(json.loads(r.stdout))
            if any(letra.versos):
                return letra
        except (OSError, ValueError, RecursionError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
            pass
    if isinstance(lrc, str):
        letra = Letra(lrc)
        if any(letra.versos):
            return letra
    return None


def sincronizada(pista, con_album=True):
    """Consulta autorizada de una pista. Sin cookies, redirecciones, búsqueda adicional ni texto plano.
    La Letra; SIN si LRCLIB contesta que no la tiene sincronizada (404, instrumental, sin tiempos); None si falla."""
    global _esperar_hasta
    campos = pista.campos()
    if not con_album:
        del campos["album_name"]
    if RELOJ() < _esperar_hasta:
        return None
    try:
        con = http.client.HTTPSConnection("lrclib.net", timeout=PLAZO_RED)
        try:
            con.request("GET", "/api/get?"+urlencode(campos),
                        headers={"User-Agent": CLIENTE, "Accept": "application/json"})
            respuesta = con.getresponse()
            if respuesta.status in (429, 503):
                demora = respuesta.getheader("Retry-After", "60")
                _esperar_hasta = RELOJ()+60
                if demora.isdecimal():
                    _esperar_hasta = RELOJ()+int(demora)
                else:
                    from email.utils import parsedate_to_datetime
                    _esperar_hasta = RELOJ()+max(0., parsedate_to_datetime(demora).timestamp()-time.time())
                return None
            if respuesta.status == 404:
                return SIN
            if respuesta.status != 200:
                print(f"letra: LRCLIB contestó {respuesta.status}", flush=True)
                return None
            datos = json.loads(respuesta.read(524288))
        finally:
            con.close()
        if not isinstance(datos, dict):
            return None
        return interpretar_respuesta(datos) or SIN
    except (OSError, ValueError, RecursionError, http.client.HTTPException) as e:
        print(f"letra: LRCLIB no contestó bien ({type(e).__name__})", flush=True)  # (sin el título: el registro no lo dice)
    return None


class Guardadas:
    """(K9 bis) Las letras encontradas, en disco: se lee la RAM, luego aquí y solo después la red. También «sin letra»
    (30 días), para no volver a preguntar. Tope de 1000 canciones o 20 MB: se van las menos usadas (mtime, que se
    renueva al leer). Escritura atómica; un archivo roto se ignora y se borra."""
    TOPE = 1000
    BYTES = 20 << 20
    PLAZO_SIN = 30*86400
    MAYOR = 1 << 20  # un archivo más grande no lo ha escrito esto

    def __init__(self, carpeta=None):
        self.carpeta = carpeta or CARPETA

    def ruta(self, pista):
        return self.carpeta / f"{huella(pista)}.json"

    @staticmethod
    def _ahora():
        return time.clock_gettime(time.CLOCK_REALTIME)  # el reloj de verdad, también con la hora simulada

    def leer(self, pista):
        """La Letra, SIN o None (no está, caducó o estaba rota)."""
        ruta = self.ruta(pista)
        try:
            if ruta.stat().st_size > self.MAYOR:
                raise ValueError("grande")
            datos = json.loads(ruta.read_bytes())
            if not isinstance(datos, dict) or datos.get("v") != 1:
                raise ValueError("versión")
            if datos.get("sin") is True:
                guardada = datos["guardada"]
                if not isinstance(guardada, (int, float)) or not 0 <= self._ahora()-guardada < self.PLAZO_SIN:
                    self._tirar(ruta)
                    return None
                resultado = SIN
            else:
                resultado = Letra.desde(datos)
            os.utime(ruta)  # la última usada, la última en irse
            return resultado
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            self._tirar(ruta)
            return None

    def guardar(self, pista, resultado):
        if resultado is SIN:
            datos = dict(v=1, sin=True, guardada=self._ahora())
        elif isinstance(resultado, Letra) and any(resultado.versos):
            datos = dict(v=1, **resultado.datos())
        else:
            return False
        ruta = self.ruta(pista)
        tmp = ruta.with_name(f".{ruta.stem}.{os.getpid()}.tmp")
        try:
            self.carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chmod(self.carpeta, 0o700)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as f:
                os.fchmod(f.fileno(), 0o600)
                f.write(json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode())
            os.replace(tmp, ruta)
        except OSError:
            self._tirar(tmp)
            return False
        self.recortar()
        return True

    def recortar(self):
        """Por encima del tope, fuera las menos usadas."""
        try:
            archivos = []
            for e in os.scandir(self.carpeta):
                if e.is_file(follow_symlinks=False) and e.name.endswith(".json"):
                    st = e.stat(follow_symlinks=False)
                    archivos.append((st.st_mtime, st.st_size, e.path))
        except OSError:
            return
        archivos.sort()
        total = sum(a[1] for a in archivos)
        while archivos and (len(archivos) > self.TOPE or total > self.BYTES):
            _, tam, camino = archivos.pop(0)
            total -= tam
            self._tirar(camino)

    def vaciar(self):
        """«Borrar letras guardadas…»: todo lo de la carpeta (también lo que quedase a medio escribir)."""
        n = 0
        try:
            for e in os.scandir(self.carpeta):
                if e.is_file(follow_symlinks=False) or e.is_symlink():
                    n += self._tirar(e.path)
        except OSError:
            pass
        return n

    def cuantas(self):
        try:
            return sum(1 for e in os.scandir(self.carpeta) if e.name.endswith(".json"))
        except OSError:
            return 0

    @staticmethod
    def _tirar(camino):
        try:
            os.unlink(camino)
            return 1
        except OSError:
            return 0


class Cache:
    """En RAM, las dos últimas. MPRIS de escritorio normalmente solo anuncia la pista en curso."""
    PLAZO = 7*86400

    def __init__(self):
        self.items = {}

    def conservar(self, ahora, actual, siguiente=None):
        self.items = {p: v for p, v in self.items.items()
                      if p in (actual, siguiente) and ahora < v[0]}

    def guardar(self, ahora, pista, letra, origen="red"):
        if pista and isinstance(letra, Letra) and any(letra.versos):
            if pista not in self.items and len(self.items) >= 2:
                del self.items[next(iter(self.items))]
            self.items[pista] = (ahora+self.PLAZO, letra, origen)

    def obtener(self, pista):
        return self.items.get(pista, (0, None))[1]

    def origen(self, pista):
        """«disco» (guardada) o «red» (de LRCLIB en esta sesión)."""
        return self.items.get(pista, (0, None, None))[2]


class Lector:
    """D-Bus en segundo plano. El dibujo nunca espera al reproductor. automatica (K9 bis, lo pone la capa en cada tic):
    sin esperar al OK del menú, una consulta por pista nueva cuando lleva ESPERA_AUTO s sonando."""
    def __init__(self, automatica=False, hilo=True):
        self.automatica = automatica
        self.anterior, self.renovar = None, 0.  # lo último escrito para el menú
        self.actual, self.sonada, self.visto = None, 0., RELOJ()  # la pista y los s que lleva sonando
        self.fin = threading.Event()
        self.resultado = (None, None)
        self.cache = Cache()
        self.guardadas = Guardadas()
        self.en_disco = (None, None)  # (pista, lo leído de disco): una lectura por pista…
        self.llegadas = _llegadas[0]  # …y otra si entretanto llega una respuesta que pidió un lector ya parado
        self.pendiente = None
        self.recibida = None
        self.hilo = threading.Thread(target=self.vigilar, name="spotify-local", daemon=True)
        if hilo:  # (sin hilo, las pruebas llaman a paso())
            self.hilo.start()

    def detener(self):
        self.fin.set()
        self.resultado = (None, None)
        try:
            ESTADO_MENU.unlink(missing_ok=True)
            PERMISO.unlink(missing_ok=True)
        except OSError:
            pass

    def leer(self, ahora):
        dato, letra = self.resultado
        if not dato or ahora-dato.instante > 2.:
            return None, None
        return dato, letra

    def consultar(self, pista, auto=False):
        """En su hilo. La respuesta se guarda siempre, también si el fondo se pausó mientras llegaba (entonces la recoge
        del disco el lector siguiente): en esta sesión ya no se vuelve a pedir.
        auto (sin el OK del menú, que vale por una sola petición): si no la tiene, otra sin el álbum; si falla la primera, un
        reintento. Tres peticiones por canción como mucho (aprobado por el usuario, 2026-12-22)."""
        h = huella(pista)
        try:
            if self.fin.is_set():  # no ha llegado a salir: no gasta su turno
                _preguntadas.discard(h)
                return
            letra = sincronizada(pista)
            if letra is None and auto:
                _reintentos.setdefault(h, RELOJ()+ESPERA_REINTENTO)
            elif letra is SIN and auto and not self.fin.is_set():
                letra = sincronizada(pista, con_album=False)  # (si esta falla, no se apunta nada: otra sesión lo intentará)
            self.recibida = pista, letra
            if letra is not None and self.guardadas.guardar(pista, letra):  # (un fallo de red no se guarda)
                _llegadas[0] += 1
        finally:
            self.pendiente = None

    def automatica_toca(self, pista, sonada):
        """Preguntar sola: con el interruptor, sin modo discreto, sin respuesta ya (RAM o disco, también «sin letra»),
        tras ESPERA_AUTO s sonando y una vez por pista y sesión (dos, si la primera falló). Durante un Retry-After, espera sin gastar su turno."""
        if not (self.automatica and pista and sonada >= ESPERA_AUTO) or self.pendiente:
            return False
        if self.cache.obtener(pista) or self.en_disco != (pista, None) or RELOJ() < _esperar_hasta:
            return False
        h = huella(pista)
        if (ESTADO/"discreto").exists():
            return False
        if h in _preguntadas:
            cuando = _reintentos.get(h)
            if cuando is None or RELOJ() < cuando:
                return False
            _reintentos[h] = None
        if len(_preguntadas) >= 5000:
            _preguntadas.clear()
            _reintentos.clear()
        _preguntadas.add(h)
        return True

    def vigilar(self):
        while not self.fin.is_set():
            espera = self.paso()
            if espera is None:
                break
            self.fin.wait(espera)

    def paso(self):
        """Una vuelta: leer Spotify, recoger lo descargado, RAM → disco → red, y el estado para el menú. La espera hasta
        la siguiente (None: parar)."""
        dato = spotify()
        pista = dato.pista if dato else None
        ahora = RELOJ()
        if pista != self.actual:
            self.actual, self.sonada = pista, 0.
        elif dato and dato.sonando:
            self.sonada += min(1., max(0., ahora-self.visto))  # (un salto del reloj, p. ej. al suspender, no cuenta)
        self.visto = ahora
        self.cache.conservar(ahora, pista)
        if self.fin.is_set():
            return None
        if self.recibida is not None:
            anterior_pista, letra = self.recibida
            self.recibida = None
            if letra is not None and anterior_pista == pista:  # (en disco ya la ha dejado consultar)
                self.en_disco = (pista, letra)
            if anterior_pista == pista:
                self.cache.guardar(RELOJ(), pista, letra)
        if self.llegadas != _llegadas[0]:
            self.llegadas = _llegadas[0]
            if self.en_disco[1] is None:
                self.en_disco = (None, None)
        if pista and self.en_disco[0] != pista and not self.cache.obtener(pista):
            self.en_disco = (pista, self.guardadas.leer(pista))
            self.cache.guardar(RELOJ(), pista, self.en_disco[1], "disco")
        auto = self.automatica_toca(pista, self.sonada)
        if auto or (
                not self.pendiente and consumir_permiso(pista) and not self.cache.obtener(pista)):
            self.pendiente = threading.Thread(target=self.consultar, args=(pista, auto), daemon=True)
            self.pendiente.start()
        self.resultado = dato, self.cache.obtener(pista)
        estado = (pista, self.cache.origen(pista) if self.resultado[1] else "sin" if self.en_disco == (pista, SIN) else False)
        if estado != self.anterior or (pista and RELOJ() >= self.renovar):
            self.anterior, self.renovar = estado, RELOJ()+1.5
            try:
                if pista:
                    tmp = ESTADO_MENU.with_suffix(".tmp")
                    tmp.write_text(json.dumps(dict(instante=RELOJ(), pista=huella(pista), encontrada=estado[1])))
                    tmp.chmod(0o600)
                    if not self.fin.is_set():
                        tmp.replace(ESTADO_MENU)
                else:
                    ESTADO_MENU.unlink(missing_ok=True)
            except OSError:
                pass
        # la posición precisa solo hace falta con letra que seguir; sin ella, basta con saber la canción y el estado
        # (para el menú y para contar los segundos que lleva sonando)
        return .35 if dato and dato.sonando and self.resultado[1] else .85
