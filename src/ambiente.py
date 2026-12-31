"""
El sonido del fondo (K5): grabaciones reales con licencia libre (recursos/sonido/, origen y licencias en
docs/sonidos.md), mezcladas aquí.

- Bucles según el tiempo real: lluvia suave y fuerte, viento, grillos en las noches templadas de verano (el campestre y
  el arborícola, por turnos de 25 min) y la hoguera mientras se contempla. Cada uno tiene varias grabaciones: al empezar a sonar se elige
  una al azar y, si suena mucho rato seguido, cada pocos minutos se funde con otra (no se oye el mismo bucle de 60 s
  una y otra vez). El viento de antes (generado) es una de las del viento.
- Sueltos: el búho de vez en cuando de noche (cárabo todo el año; autillo de abril a septiembre, más a menudo), el
  trueno (cuanto más lejos, más sordo), la campanada y la melodía al contemplar (la del usuario si está en
  recursos/sonido/propios/melodia.*, si no, la original: melodia_original.py). Cada vez, una variante al azar y un
  sitio a izquierda o derecha.

Una sola mezcla en estéreo a 48 kHz, en su hilo, por una tubería a un solo «pw-play --raw -»: un proceso como mucho y
sin bloquear el dibujo. Solo se decodifica (ffmpeg, en otro hilo) lo que va a sonar, y se suelta de la memoria al rato
de callarse. El volumen va en la mezcla (cambia en vivo). Si la capa muere, la tubería se cierra y pw-play sale solo.
Se calla con un fundido si el fondo deja de verse (lo decide la capa).
"""

import math
import os
import shutil
import subprocess
import threading
import time
import zlib

import numpy as np

import rutas
import sonidos_reales as sr

SR = 48000
BLOQUE = 0.1  # s que se mandan cada vez
SUBIDA = 4.0  # s del fundido al cambiar (y al callarse)
CAMBIO = (180.0, 420.0)  # s entre grabaciones de un bucle que suena seguido
FUNDIDO_CAMBIO = 10.0
REINTENTO = 60.0  # s sin volver a probar una grabación que no se ha podido abrir
TURNO_GRILLOS = 1500.0  # s que canta cada grillo (el campestre y el arborícola, por turnos)
SOLTAR = 60.0  # s callado tras los que su grabación sale de la memoria
CARPETA = rutas.RECURSOS / "sonido"
PROPIOS = CARPETA / "propios"
PAD = 0.25  # s de relleno a cada lado de los bucles (pruebas/k5_instalar.py)
BUCLES = ("lluvia_suave", "lluvia_fuerte", "viento", "grillos", "grillo_arboreo", "hoguera", "retumbar")
# los bucles están a −26 dB RMS: lo que suben para quedar como sonaban los de antes (la mezcla de siempre)
GANANCIA_DB = {"lluvia_suave": 1.5, "lluvia_fuerte": 6.5, "viento": 6.0, "grillos": 4.0, "grillo_arboreo": 3.0,
               "hoguera": 3.0}
MELODIA_DB = -21.0  # RMS de la melodía (la propia se ajusta a esto)
EXT_PROPIA = (".ogg", ".opus", ".flac", ".mp3", ".wav", ".m4a", ".mp4", ".webm", ".mkv")  # (de un vídeo, su audio)
PROPIAS = ("silbido", "melodia")  # la del usuario: recursos/sonido/silbido.* (2026-12-07) o propios/melodia.*


_VARIANTES = {}  # nombre → (cuándo, lista): la mezcla las pide 10 veces por segundo


def variantes(nombre):
    """Las grabaciones de un sonido: recursos/sonido/<nombre>_*.ogg (+ el viento generado de antes). La carpeta se mira
    como mucho una vez por minuto."""
    t, out = _VARIANTES.get(nombre, (0.0, None))
    if out is None or time.monotonic() - t > 60:
        _VARIANTES[nombre] = (time.monotonic(), _variantes(nombre))
    return _VARIANTES[nombre][1]


def _variantes(nombre):
    out = [p for p in sorted(CARPETA.glob(f"{nombre}_*.ogg")) if p.stem.rsplit("_", 1)[0] == nombre
           or (p.stem.count("_") >= 2 and p.stem.rsplit("_", 2)[0] == nombre)]
    if nombre == "viento":
        out.append("generado")
    if nombre == "retumbar":  # (K6.1) la gigante roja: solo generado
        out = ["retumbar"]
    return out


def melodia_propia():
    """La melodía del usuario (fuera de git): recursos/sonido/silbido.* o recursos/sonido/propios/melodia.*."""
    for carpeta in (CARPETA, PROPIOS):
        for nombre in PROPIAS:
            for ext in EXT_PROPIA:
                p = carpeta / f"{nombre}{ext}"
                if p.exists():
                    return p
    return None


def _ruido(rng, n, forma):
    f = np.fft.rfftfreq(n, 1 / SR)
    esp = np.fft.rfft(rng.normal(0, 1, n)) * forma(np.maximum(f, 1.0))
    s = np.fft.irfft(esp, n)
    return s / (np.abs(s).max() + 1e-9)


def viento_generado(largo=16.0):
    """El viento de antes (el usuario se lo quedó como una de las variantes): ruido moldeado, periódico de verdad."""
    rng = np.random.default_rng([2211, 61, 2])
    n = int(SR * largo)
    t = np.arange(n) / SR
    ciclos = lambda k, f=0.0: np.sin(2 * np.pi * k * t / largo + f)  # noqa: E731
    grave = _ruido(rng, n, lambda f: 1 / (1 + (f / 180) ** 2) * (f > 25))
    silbo = _ruido(rng, n, lambda f: np.exp(-((f - 520) / 160) ** 2))
    rachas = np.clip(0.55 + 0.3 * ciclos(2, 0.3) + 0.2 * ciclos(5, 2.1) + 0.1 * ciclos(11, 4.0), 0.1, 1.2)
    s = grave * rachas + silbo * 0.12 * rachas ** 2
    x = np.stack([s, np.roll(s, int(0.007 * SR))], 1)  # (7 ms de retraso en un oído: algo de anchura)
    return sr.a_nivel(x.astype(np.float32), -26.0)


def retumbar_generado(largo=24.0):
    """(K6.1) La gigante roja que se hincha: un retumbar grave y lejano, como un trueno que no acaba. Ruido muy grave
    con oleadas lentas e irregulares y un zumbido sordo que late; periódico (bucle sin costura)."""
    rng = np.random.default_rng([2211, 61, 9])
    n = int(SR * largo)
    t = np.arange(n) / SR
    ciclos = lambda k, f=0.0: np.sin(2 * np.pi * k * t / largo + f)  # noqa: E731
    sordo = _ruido(rng, n, lambda f: 1 / (1 + (f / 45) ** 4) * (f > 18))
    cuerpo = _ruido(rng, n, lambda f: np.exp(-((f - 90) / 40) ** 2))
    olas = np.clip(0.55 + 0.25 * ciclos(3, 0.7) + 0.2 * ciclos(7, 2.2) + 0.12 * ciclos(13, 4.1), 0.15, 1.2)
    latido = 0.75 + 0.25 * ciclos(19, 1.0) * ciclos(2, 0.0)
    zumbido = (np.sin(2 * np.pi * 37 * t) + 0.6 * np.sin(2 * np.pi * 37.5 * t + 1)) * 0.25  # (37 y 37,5 Hz: un batido lento)
    s = (sordo * olas ** 1.5 + cuerpo * 0.25 * olas ** 2 + zumbido * latido) * olas
    x = np.stack([s, np.roll(s, int(0.011 * SR))], 1)
    return sr.a_nivel(x.astype(np.float32), -24.0)


def cargar_bucle(ruta):
    if ruta == "generado":
        return viento_generado()
    if ruta == "retumbar":
        return retumbar_generado()
    x = sr.decodificar(ruta)
    p = int(PAD * SR)
    return np.ascontiguousarray(x[p:-p] if len(x) > 4 * p else x)


def cargar_suelto(ruta, sordo=0.0):
    """Un golpe (o la melodía), con el filtro de la distancia: sordo 0 (cerca) … 1 (muy lejos: sin agudos)."""
    x = sr.decodificar(ruta)
    if ruta.parent == PROPIOS or ruta.stem in PROPIAS or ruta.stem.startswith("melodia"):
        x = sr.a_nivel(x, MELODIA_DB, 14.0)
        f, f0 = min(int(1.5 * SR), len(x) // 4), min(int(0.3 * SR), len(x) // 8)
        x[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
        x[:f0] *= np.linspace(0, 1, f0, dtype=np.float32)[:, None]  # (empieza sonando: sin chasquido)
    if sordo > 0.01:
        fc = 9000.0 * (1 - sordo) ** 2 + 350.0
        fr = np.fft.rfftfreq(len(x), 1 / SR)
        g = 1 / np.sqrt(1 + (fr / fc) ** 4)
        x = np.fft.irfft(np.fft.rfft(x, axis=0) * g[:, None], len(x), axis=0).astype(np.float32)
    return x


def en_16bits(x):
    """(muestras int16, lo que vale cada paso): la mitad de memoria, a toda la escala (R4)."""
    esc = max(float(np.abs(x).max(initial=0.0)), 1e-6) / 32767
    out = np.empty(x.shape, np.int16)
    for i in range(0, len(x), SR):
        out[i : i + SR] = np.rint(x[i : i + SR] / np.float32(esc))
    return out, esc


def melodia_lista(ruta):
    """La melodía ya decodificada e igualada, de cache/sonido (se hace una vez; otra si cambia el archivo), proyectada en
    memoria: (muestras int16, lo que vale cada paso). R4: prepararla eran 120 MB y un rato cada vez que se contemplaba."""
    e = ruta.stat()
    firma = zlib.crc32(f"{ruta}|{e.st_mtime_ns}|{e.st_size}|{MELODIA_DB}|1".encode())
    lista = rutas.SONIDO / f"melodia_{firma:08x}.npy"
    try:
        if not lista.exists():
            x = cargar_suelto(ruta)  # (a_nivel la deja por debajo de 0,89: cabe en 16 bits)
            rutas.SONIDO.mkdir(parents=True, exist_ok=True)
            tmp = lista.with_name(f".{lista.name}.{os.getpid()}.tmp")
            with open(tmp, "wb") as f:
                np.save(f, np.rint(x * 32767).astype(np.int16))
            os.replace(tmp, lista)
            for otra in rutas.SONIDO.glob("melodia_????????.npy"):  # las de antes; la propia y la original conviven
                if otra != lista and time.time() - otra.stat().st_atime > 30 * 86400:
                    otra.unlink(missing_ok=True)
        return np.load(lista, mmap_mode="r"), 1 / 32767
    except OSError:  # (sin sitio donde dejarla: como antes)
        return en_16bits(cargar_suelto(ruta))


def objetivo(tiempo, clima_estado, sol_alt, mes, ahora=None):
    """Del tiempo a cuánto suena cada cosa (0…1). ahora: la hora, para el turno de los grillos."""
    if not tiempo:
        return {}
    e = clima_estado or {}
    ll = float(e.get("lluvia", 0.0))  # 0…1 (ya cuenta llovizna, chubascos y tormenta)
    if e.get("tormenta"):
        ll = max(ll, 0.6)
    v = float(tiempo.get("viento_kmh", 0.0))
    r = float(tiempo.get("rachas_kmh", 0.0))
    fuerza_v = float(np.clip((max(v, 0.7 * r) - 14) / 36, 0, 1))
    noche = sol_alt is not None and sol_alt < -6
    temp = float(tiempo.get("temp", 15.0))
    grillos_ = 1.0 if noche and 5 <= mes <= 9 and temp > 15 and ll < 0.05 and v < 25 else 0.0
    if grillos_:
        grillos_ *= float(np.clip((temp - 15) / 6, 0.4, 1.0))
    arboreo = int((time.time() if ahora is None else ahora) // TURNO_GRILLOS) % 2 == 1
    return {"lluvia_suave": float(np.clip(ll * 2.2, 0, 1)) * (1 - float(np.clip((ll - 0.35) / 0.4, 0, 1)) * 0.6),
            "lluvia_fuerte": float(np.clip((ll - 0.25) / 0.5, 0, 1)),
            "viento": fuerza_v * (0.5 if ll > 0.05 else 1.0),
            "grillos": 0.0 if arboreo else grillos_ * 0.6,
            "grillo_arboreo": grillos_ * 0.6 if arboreo else 0.0,
            "_noche": 1.0 if noche and ll < 0.05 else 0.0,
            "_mes": float(mes)}


def _pan(p):
    """Ganancias (izquierda, derecha) de igual potencia; 1 en el centro."""
    a = (float(np.clip(p, -1, 1)) + 1) * math.pi / 4
    return math.cos(a) * math.sqrt(2), math.sin(a) * math.sqrt(2)


class Ambiente:
    """El que suena. pedir() y soltar() desde la capa (baratos); la carga, la mezcla y pw-play, en sus hilos."""

    def __init__(self, destino=None):
        self.obj = {}
        self.volumen = 0.12
        self.vol_antes = None  # el del bloque anterior: al mover la barra, sube o baja sin chasquidos
        self.bucles = {}  # nombre → {"voces": [[x, pos, peso, peso_obj, ruta, paso]], "gan", "t_cambio", "t_callado"}
        self.sueltos = []  # [x, pos, gan, sigue, lados]
        self.cargando = set()
        self.fallos = {}  # {clave: cuándo falló}: ese sonido no se reintenta en REINTENTO s
        self.proc = None
        self.cerrojo = threading.Lock()
        self.hilo = None
        self.rng = np.random.default_rng()
        self.t_buho = time.time() + float(self.rng.uniform(300, 900))
        self.t_melodia = 0.0
        self.campana = None  # la misma campana toda la sesión (doce campanadas de la misma)
        self.destino = destino  # (pruebas: una lista donde dejar los bloques, sin pw-play y sin esperar)
        self.reloj = time.time()  # la hora del último bloque (en las pruebas, la simulada)

    # ── desde la capa ──
    def pedir(self, obj, volumen):
        """obj: {sonido: 0…1, "_noche", "_melodia", "_mes"} (vacío = callarse con fundido). Una vez por segundo."""
        with self.cerrojo:
            self.obj, self.volumen = dict(obj), float(volumen)
        if any(v > 0.01 for k, v in obj.items() if not k.startswith("_")) or obj.get("_melodia") or \
                (obj.get("_noche") and time.time() > self.t_buho):
            self._arrancar()

    def soltar(self, nombre, gan=1.0, sordo=0.0, pan=None, sigue=None, ruta=None):
        """Un sonido suelto: una variante al azar de <nombre> (o ruta), con su ganancia, lo sordo que llega (la
        distancia) y su sitio (−1 izquierda … 1 derecha; None: al azar). sigue: la clave de obj cuyo valor lo funde."""
        if ruta is None:
            ruta = self._elegir_suelto(nombre)
        if ruta is None:
            return
        pan = float(self.rng.uniform(-0.6, 0.6)) if pan is None else pan
        self._cargar(("suelto", nombre), lambda: self._poner_suelto(
            *(melodia_lista(ruta) if nombre == "melodia" else en_16bits(cargar_suelto(ruta, sordo))), gan, pan, sigue))
        self._arrancar()

    def suena(self):
        h = self.hilo  # (una sola lectura: el hilo lo pone a None al acabar)
        return h is not None and h.is_alive()

    # ── por dentro ──
    def _elegir_suelto(self, nombre):
        vs = [p for p in variantes(nombre) if p != "generado"]
        if not vs:
            return None
        if nombre == "campanada":
            grabs = sorted({p.stem.rsplit("_", 1)[0] for p in vs})
            if self.campana not in grabs:
                self.campana = grabs[int(self.rng.integers(len(grabs)))]
            vs = [p for p in vs if p.stem.rsplit("_", 1)[0] == self.campana]
        return vs[int(self.rng.integers(len(vs)))]

    def _poner_suelto(self, x, esc, gan, pan, sigue):
        lados = np.array(_pan(pan), np.float32) * np.float32(gan * esc)
        with self.cerrojo:
            self.sueltos.append([x, 0, 0.0 if sigue else 1.0, sigue, lados])

    def _cargar(self, clave, hacer):
        """hacer() en otro hilo (decodificar tarda: no se para la mezcla); en las pruebas, aquí mismo."""
        if clave in self.cargando or time.monotonic() - self.fallos.get(clave, -1e9) < REINTENTO:
            return
        self.cargando.add(clave)

        def correr():
            try:
                hacer()
                self.fallos.pop(clave, None)
            except Exception as e:  # noqa: BLE001 (un sonido que no carga no tumba nada)
                self.fallos[clave] = time.monotonic()
                print(f"ambiente: {clave}: {type(e).__name__}: {e}", flush=True)
            finally:
                self.cargando.discard(clave)

        if self.destino is not None:
            correr()
        else:
            threading.Thread(target=correr, daemon=True, name="ambiente-carga").start()

    def _poner_bucle(self, nombre, ruta, entra):
        x, esc = en_16bits(cargar_bucle(ruta))
        esc *= 10 ** (GANANCIA_DB.get(nombre, 0.0) / 20)
        with self.cerrojo:
            b = self.bucles.setdefault(nombre, {"voces": [], "gan": 0.0, "t_cambio": 0.0, "t_callado": None})
            for v in b["voces"]:
                v[3] = 0.0
            b["voces"].append([x, int(self.rng.integers(len(x))), 0.0 if entra else 1.0, 1.0, ruta, np.float32(esc)])
            b["t_cambio"] = self.reloj + float(self.rng.uniform(*CAMBIO))

    def _arrancar(self):
        if self.destino is not None:
            return
        with self.cerrojo:  # (al callarse, _correr pone self.hilo a None con el cerrojo: nada pedido se queda sin sonar)
            if self.suena():
                return
            self.hilo = threading.Thread(target=self._correr, daemon=True, name="ambiente")
            self.hilo.start()

    def _abrir(self):
        rep = shutil.which("pw-play")
        if rep:
            return subprocess.Popen([rep, "--raw", "--rate", str(SR), "--channels", "2", "--format", "s16",
                                     "--media-role", "Game", "--volume=1",
                                     *(["--target", "0"] if os.environ.get("AMBIENTE_MUDO") else []), "-"],
                                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rep = shutil.which("pacat")
        if rep:
            return subprocess.Popen([rep, "--playback", "--raw", f"--rate={SR}", "--channels=2", "--format=s16le"],
                                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None

    def _eventos(self, obj, ahora):
        """Lo que decide la mezcla por su cuenta: qué grabación carga, el búho y la melodía."""
        for nombre in BUCLES:
            g = obj.get(nombre, 0.0)
            b = self.bucles.get(nombre)
            vs = variantes(nombre)
            if not vs:
                continue
            if g > 0.01 and (b is None or not b["voces"]):
                ruta = vs[int(self.rng.integers(len(vs)))]
                self._cargar(("bucle", nombre), lambda n=nombre, r=ruta: self._poner_bucle(n, r, False))
            elif b is not None and b["voces"] and b["gan"] > 0.01 and len(vs) > 1 and ahora > b["t_cambio"]:
                actual = b["voces"][-1][4]
                otras = [v for v in vs if v != actual]
                ruta = otras[int(self.rng.integers(len(otras)))]
                b["t_cambio"] = ahora + REINTENTO  # (al cargar, _poner_bucle pone el siguiente; si falla, se prueba otra vez)
                self._cargar(("bucle", nombre), lambda n=nombre, r=ruta: self._poner_bucle(n, r, True))
        if obj.get("_noche") and ahora > self.t_buho:  # un búho, de tarde en tarde
            verano = 4 <= int(obj.get("_mes", 1)) <= 9
            autillo = verano and self.rng.random() < 0.75
            self.soltar("autillo" if autillo else "buho", float(self.rng.uniform(0.3, 0.55)))
            self.t_buho = ahora + float(self.rng.uniform(*((180, 720) if autillo else (600, 1800))))
        if obj.get("_melodia"):
            suena = any(s[3] == "_melodia" for s in self.sueltos) or ("suelto", "melodia") in self.cargando
            if not suena and ahora > self.t_melodia:
                propia = melodia_propia()
                self.soltar("melodia", 1.0, pan=0.0, sigue="_melodia",
                            ruta=propia or CARPETA / "melodia_original.ogg")
                self.t_melodia = ahora + 1e9
            elif suena:
                self.t_melodia = max(self.t_melodia, 0.0)
        elif self.t_melodia > 1e8 and not any(s[3] == "_melodia" for s in self.sueltos):
            self.t_melodia = ahora + 8.0  # la próxima vez que se contemple, a los pocos segundos

    def bloque(self, ahora=None):
        """El siguiente bloque (n, 2) float32 ya con el volumen, o None si todo calla."""
        ahora = time.time() if ahora is None else ahora
        self.reloj = ahora
        n = int(SR * BLOQUE)
        paso = BLOQUE / SUBIDA
        with self.cerrojo:
            obj, vol = dict(self.obj), self.volumen
        self._eventos(obj, ahora)
        mezcla = np.zeros((n, 2), np.float32)
        hay = False
        with self.cerrojo:
            for nombre, b in list(self.bucles.items()):
                g0 = b["gan"]
                g1 = obj.get(nombre, 0.0) if b["voces"] else 0.0
                g1 = g0 + max(-paso, min(paso, g1 - g0))
                b["gan"] = g1
                if g0 < 1e-3 and g1 < 1e-3:
                    if obj.get(nombre, 0.0) < 0.01:
                        b["t_callado"] = b["t_callado"] or ahora
                        if ahora - b["t_callado"] > SOLTAR:
                            del self.bucles[nombre]  # fuera de la memoria (la próxima vez, otra grabación)
                    continue
                b["t_callado"] = None
                hay = True
                rampa = np.linspace(g0, g1, n, dtype=np.float32)[:, None]
                for v in b["voces"]:
                    x, pos, w0 = v[0], v[1], v[2]
                    w1 = w0 + max(-BLOQUE / FUNDIDO_CAMBIO, min(BLOQUE / FUNDIDO_CAMBIO, v[3] - w0))
                    v[2] = w1
                    idx = (pos + np.arange(n)) % len(x)
                    v[1] = (pos + n) % len(x)
                    pw = np.sin(np.linspace(w0, w1, n, dtype=np.float32) * np.float32(math.pi / 2))[:, None]
                    mezcla += x[idx] * v[5] * rampa * pw
                b["voces"] = [v for v in b["voces"] if v[2] > 0 or v[3] > 0]
            vivos = []
            for s in self.sueltos:
                x, pos, g0, sigue, lados = s
                g1 = g0 if sigue is None else g0 + max(-paso, min(paso, obj.get(sigue, 0.0) - g0))
                s[2] = g1
                trozo = x[pos : pos + n] * lados
                mezcla[: len(trozo)] += trozo * np.linspace(g0, g1, n, dtype=np.float32)[: len(trozo), None]
                s[1] = pos + n
                hay = hay or len(trozo) > 0
                if s[1] < len(x) and not (sigue is not None and g1 < 1e-3 and obj.get(sigue, 0.0) < 0.01):
                    vivos.append(s)
            self.sueltos = vivos
        if not hay and not self.cargando:
            return None
        k = np.float32(vol / 0.12 * 0.8)  # (0,12 es el volumen de siempre: ahí suena como antes)
        if self.vol_antes not in (None, vol):
            k = np.linspace(self.vol_antes / 0.12 * 0.8, k, n, dtype=np.float32)[:, None]
        self.vol_antes = vol
        m = mezcla * k
        return np.tanh(m * 1.1) / 1.1  # (sin recortar a lo bruto si se juntan muchos)

    def _correr(self):
        while self._sonar():
            with self.cerrojo:
                if self.sueltos or self.cargando:  # ha llegado algo (un trueno, un búho) mientras se cerraba
                    continue
                self.hilo = None
            break
        if self.bucles:
            reloj = threading.Timer(SOLTAR + 1, self._soltar_callados)
            reloj.daemon = True
            reloj.start()

    def _soltar_callados(self):
        """Un rato después de callarse del todo: las grabaciones, fuera de la memoria (la próxima vez, otras)."""
        with self.cerrojo:
            if not self.suena():
                self.bucles.clear()

    def _sonar(self):
        """Suena hasta que todo calla (True) o falla el reproductor (False)."""
        try:
            self.proc = self._abrir()
            if self.proc is None:
                return False
            callado = 0.0
            inicio = time.monotonic()
            enviados = 0
            while True:
                b = self.bloque()
                callado = callado + BLOQUE if b is None else 0.0
                if callado > 1.0:  # todo a cero un rato: se cierra (y el hilo acaba)
                    return True
                if b is None:
                    b = np.zeros((int(SR * BLOQUE), 2), np.float32)
                pcm = (np.clip(b, -1, 1) * 32767).astype(np.int16).tobytes()
                try:
                    self.proc.stdin.write(pcm)
                    self.proc.stdin.flush()
                except (BrokenPipeError, OSError, ValueError):
                    return False
                enviados += 1
                adelanto = enviados * BLOQUE - (time.monotonic() - inicio)
                if adelanto > 0.4:  # sin llenar de más la tubería: los fundidos responden enseguida
                    time.sleep(adelanto - 0.3)
        finally:
            self.cerrar()

    def cerrar(self):
        p, self.proc = self.proc, None
        if p is not None:
            try:
                p.stdin.close()
            except OSError:
                pass
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.terminate()
        with self.cerrojo:
            for b in self.bucles.values():
                b["gan"] = 0.0


_MEZCLA = None


def mezcla():
    """La mezcla de la capa (una sola: el ambiente, el trueno, la campanada y la contemplación suenan juntos)."""
    global _MEZCLA
    if _MEZCLA is None:
        _MEZCLA = Ambiente()
    return _MEZCLA


if __name__ == "__main__":  # prueba: ambiente.py [lluvia_suave|…|buho|autillo|trueno|campanada|melodia] [segundos]
    import sys
    que = sys.argv[1] if len(sys.argv) > 1 else "lluvia_suave"
    seg = float(sys.argv[2]) if len(sys.argv) > 2 else 8
    vol = float(sys.argv[3]) if len(sys.argv) > 3 else 0.12
    a = mezcla()
    if que in BUCLES:
        a.pedir({que: 1.0}, vol)
    elif que == "melodia":
        a.t_melodia = 0
        a.pedir({"_melodia": 1.0}, vol)
    else:
        a.volumen = vol
        a.soltar(que)
    time.sleep(seg)
    a.pedir({}, vol)
    h = a.hilo
    if h is not None:
        h.join(timeout=10)
    print("hecho")
