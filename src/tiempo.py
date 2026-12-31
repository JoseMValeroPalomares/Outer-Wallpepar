"""
El tiempo real del lugar (Open-Meteo, sin clave), con caché: nubes bajas, medias y altas y el viento.

- Una sola petición GET a api.open-meteo.com cada `cada_min` minutos (30 por defecto, nunca menos de 15), solo con las
  coordenadas del lugar (las de ajustes.toml [lugar], redondeadas a 2 decimales) y las variables de abajo. Nada más sale
  del equipo. Sin red, o si la respuesta cambia de formato, se sigue con la última caché (o despejado) y se anota en
  ~/.local/state/outer-wallpaper/tiempo.log; el fondo nunca falla por esto.
- El polvo del Sáhara (aprobada por el usuario el 23-12-2026): GET a air-quality-api.open-meteo.com con las mismas coordenadas y solo
  `current=dust`, una vez por hora como mucho (POLVO_CADA), con su caché (polvo.json) y sus fallos aparte. Se quita con [tiempo] polvo = false
  (menú, Ajustes → «Polvo del Sáhara»). El dato, µg/m³ junto al suelo; cuánto se ve, `cuanto_polvo`.
- APAGADO mientras [tiempo] activo no sea true (la red solo se usa si se enciende a propósito).
- Clima manual (menú, Escena → Clima, manual.py): como una prueba, pero sin caducidad; una prueba suelta va por encima.
- Pruebas sin red: ~/.local/state/outer-wallpaper/prueba_tiempo con «bajas medias altas [viento_kmh dirección]
  [clave=valor…]» (0–100 %; la dirección, de dónde sopla, en grados; claves: lluvia y nieve en mm/h y cm/h, temp en °C,
  codigo WMO, visib en m, rachas en km/h), p. ej. «60 30 20 15 250 lluvia=2 temp=8».
- Un claro para un evento (menú, «despejar el cielo mientras dure»; outer-evento --claro): el archivo «claro» del estado quita las
  nubes y lo que cae, por encima de todo lo demás y sin tocarlo. Lo borra la capa cuando acaba el evento (cielo_vivo.cuidar_claro).
"""

import json
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "outer-wallpaper"
CACHE = ESTADO / "tiempo.json"
LOG = ESTADO / "tiempo.log"
PRUEBA = ESTADO / "prueba_tiempo"
CLARO = ESTADO / "claro"
CLARO_MAX = 900.0  # s: por si nadie lo borra
URL = "https://api.open-meteo.com/v1/forecast"
VARIABLES = ["cloud_cover", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "wind_speed_10m", "wind_direction_10m",
             "wind_gusts_10m", "temperature_2m", "precipitation", "rain", "snowfall", "weather_code", "visibility"]
URL_POLVO = "https://air-quality-api.open-meteo.com/v1/air-quality"
CACHE_POLVO = ESTADO / "polvo.json"
POLVO_CADA = 3600.0  # s (el modelo, el europeo CAMS, da un valor por hora)
BASE = dict(viento_kmh=10.0, viento_dir=270.0, rachas_kmh=0.0, temp=15.0, lluvia=0.0, nieve=0.0, codigo=0, visib=30000.0)


def peticion(lat, lon):
    """La URL exacta que se pide (para enseñarla antes)."""
    q = dict(latitude=f"{lat:.2f}", longitude=f"{lon:.2f}", current=",".join(VARIABLES), timezone="Europe/Madrid")
    return URL + "?" + urllib.parse.urlencode(q, safe=",/")


def peticion_polvo(lat, lon):
    """La URL exacta del polvo: las coordenadas y nada más."""
    return URL_POLVO + "?" + urllib.parse.urlencode(dict(latitude=f"{lat:.2f}", longitude=f"{lon:.2f}", current="dust"))


def cuanto_polvo(ug):
    """De µg/m³ a lo que se ve, 0…1: por debajo de 50, un día normal; 100, calima; a partir de 300, el cielo ocre."""
    return min(1.0, max(0.0, (float(ug) - 50.0) / 250.0)) ** 0.8


_ultimo = None


def anotar(msg):
    """Al registro, sin repetir el mismo mensaje seguido y sin pasar de ~256 KB (el viejo queda en tiempo.log.1)."""
    global _ultimo
    if msg == _ultimo:
        return
    _ultimo = msg
    try:
        ESTADO.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 256_000:
            LOG.replace(LOG.with_suffix(".log.1"))
        with LOG.open("a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def edad_claro():
    """Cuántos segundos lleva abierto el claro de un evento, o None si no lo hay. (Con el reloj del sistema: las pruebas cambian
    time.time)."""
    try:
        edad = time.clock_gettime(time.CLOCK_REALTIME) - CLARO.stat().st_mtime
    except OSError:
        return None
    return edad if edad < CLARO_MAX else None


def despejar(d):
    """El mismo tiempo sin nubes ni nada que caiga (el viento y la temperatura, los que haya)."""
    return dict(d, bajas=0.0, medias=0.0, altas=0.0, total=0.0, lluvia=0.0, nieve=0.0, precipitacion=0.0, codigo=0,
                visib=max(30000.0, float(d.get("visib", 30000.0))), polvo=0.0, granizo=0.0, origen="claro")


def visto(cfg):
    """El tiempo que enseña el fondo ahora, para el menú (sin pedir nada a la red), o None. cfg: la sección [tiempo]."""
    q = Tiempo(cfg, None)
    d = q._leer_prueba(time.time())
    if d is None and q.activo() and q.datos and time.time() - float(q.datos.get("t", 0)) <= 6 * 3600:
        d = q.con_polvo(q.datos, time.time())
    return despejar(d) if d is not None and edad_claro() is not None else d


class Tiempo:
    """tiempo.ahora() → dict(bajas, medias, altas, total en 0–1, viento_kmh, viento_dir, origen) o None."""

    def __init__(self, cfg, lugar):
        self.cfg, self.lugar = cfg if cfg is not None else {}, lugar
        self.datos = None
        self.t_leido = 0.0
        self.fallos = 0  # seguidos: sin red, se pregunta cada vez menos (2, 4, 8, 16 y 30 min)
        self.hilo = None
        self.prueba = None
        self.t_prueba = 0.0
        self.claro, self.t_claro = False, 0.0
        self.polvo, self.t_polvo, self.fallos_polvo, self.hilo_polvo = None, 0.0, 0, None
        self._cargar()

    def activo(self):
        return bool(self.cfg.get("activo", False))

    def _cargar(self):
        try:
            self.datos = json.loads(CACHE.read_text())
        except (OSError, ValueError):
            self.datos = None
        try:
            d = json.loads(CACHE_POLVO.read_text())
            self.polvo = dict(ug=float(d["ug"]), t=float(d["t"]))
        except (OSError, ValueError, KeyError, TypeError):
            self.polvo = None

    def _pedir_polvo(self):
        try:
            req = urllib.request.Request(peticion_polvo(self.lugar["lat"], self.lugar["lon"]), headers={"User-Agent": "parate-a-mirar-fondo/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                d = dict(ug=float(json.loads(r.read().decode())["current"]["dust"]), t=time.time())
            tmp = CACHE_POLVO.with_suffix(".tmp")
            tmp.write_text(json.dumps(d))
            os.replace(tmp, CACHE_POLVO)
            self.polvo, self.fallos_polvo = d, 0
        except Exception as e:  # noqa: BLE001 (sin el dato no hay polvo, y lo demás sigue)
            self.fallos_polvo += 1
            anotar(f"no se pudo leer el polvo ({type(e).__name__}: {e})")

    def con_polvo(self, d, t):
        """El tiempo real d con el polvo que haya (0…1), si se sabe y no es viejo."""
        p = self.polvo
        if d is None or not self.cfg.get("polvo", True) or p is None or t - p["t"] > 6 * 3600:
            return d
        return dict(d, polvo=cuanto_polvo(p["ug"]))

    def _leer_prueba(self, t):
        if t - self.t_prueba < 3:
            return self.prueba
        self.t_prueba = t
        origen = "prueba"
        try:
            try:
                partes = PRUEBA.read_text().split()
            except OSError:  # sin prueba suelta: el clima manual del menú (Escena → Clima), si lo hay
                import manual
                linea = manual.linea_tiempo(manual.leer_tiempo() or {})
                if linea is None:
                    raise
                partes, origen = linea.split(), "manual"
            v = [float(x) for x in partes if "=" not in x]
            extra = {k_: float(v_) for k_, v_ in (x.split("=", 1) for x in partes if "=" in x)}
            self.prueba = dict(BASE, bajas=v[0] / 100, medias=v[1] / 100, altas=v[2] / 100, origen=origen)
            if len(v) > 3:
                self.prueba["viento_kmh"] = v[3]
            if len(v) > 4:
                self.prueba["viento_dir"] = v[4]
            for k_, v_ in extra.items():
                self.prueba[{"rachas": "rachas_kmh"}.get(k_, k_)] = v_
            self.prueba["total"] = 1 - (1 - self.prueba["bajas"]) * (1 - self.prueba["medias"]) * (1 - self.prueba["altas"])
        except (OSError, ValueError, IndexError):
            self.prueba = None
        return self.prueba

    def _pedir(self):
        url = peticion(self.lugar["lat"], self.lugar["lon"])
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "parate-a-mirar-fondo/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                j = json.loads(r.read().decode())
            cur = j["current"]
            num = lambda k_, defecto: float(cur[k_]) if cur.get(k_) is not None else defecto  # noqa: E731
            d = dict(bajas=num("cloud_cover_low", 0) / 100, medias=num("cloud_cover_mid", 0) / 100,
                     altas=num("cloud_cover_high", 0) / 100, total=num("cloud_cover", 0) / 100,
                     viento_kmh=num("wind_speed_10m", 0), viento_dir=num("wind_direction_10m", 270),
                     rachas_kmh=num("wind_gusts_10m", 0), temp=num("temperature_2m", 15), lluvia=num("rain", 0),
                     precipitacion=num("precipitation", 0), nieve=num("snowfall", 0), codigo=int(num("weather_code", 0)),
                     visib=num("visibility", 30000), hora=cur.get("time"), t=time.time(), origen="open-meteo")
            tmp = CACHE.with_suffix(".tmp")
            tmp.write_text(json.dumps(d))
            os.replace(tmp, CACHE)
            self.datos = d
            if self.fallos:
                anotar(f"el tiempo vuelve a leerse bien (tras {self.fallos} intentos)")
            self.fallos = 0
        except Exception as e:  # sin red, otro formato…: se sigue con lo que hubiera
            self.fallos += 1
            anotar(f"no se pudo leer el tiempo ({type(e).__name__}: {e}); sigo con la caché")

    def ahora(self, t=None):
        t = time.time() if t is None else t
        d = self._sin_claro(t)
        if abs(t - self.t_claro) > 1:
            self.t_claro, self.claro = t, edad_claro() is not None
        return despejar(d) if self.claro and d is not None else d

    def _sin_claro(self, t):
        p = self._leer_prueba(t)
        if p is not None:
            return p
        if not self.activo():
            return None
        cada = max(15, float(self.cfg.get("cada_min", 30))) * 60
        viejo = self.datos is None or t - float(self.datos.get("t", 0)) > cada
        espera = min(1800, 120 * 2 ** min(self.fallos, 4))  # si falla: 2, 4, 8, 16 y luego cada 30 min
        if viejo and (self.hilo is None or not self.hilo.is_alive()) and t - self.t_leido > espera:
            self.t_leido = t  # si va bien, una petición cada `cada_min`
            self.hilo = threading.Thread(target=self._pedir, daemon=True)
            self.hilo.start()
        if (self.cfg.get("polvo", True) and (self.polvo is None or t - self.polvo["t"] > POLVO_CADA)
                and (self.hilo_polvo is None or not self.hilo_polvo.is_alive()) and t - self.t_polvo > min(3600, 300 * 2 ** min(self.fallos_polvo, 4))):
            self.t_polvo = t
            self.hilo_polvo = threading.Thread(target=self._pedir_polvo, daemon=True)
            self.hilo_polvo.start()
        if self.datos is not None and t - float(self.datos.get("t", 0)) > 6 * 3600:
            return None  # demasiado vieja: mejor despejado que inventar
        return self.con_polvo(self.datos, t)


if __name__ == "__main__":
    import astro
    L = astro.lugar()
    print(peticion(L["lat"], L["lon"]))
    print(peticion_polvo(L["lat"], L["lon"]))
