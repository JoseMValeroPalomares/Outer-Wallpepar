"""K5: de una grabación real (Wikimedia Commons, licencia libre: docs/sonidos.md) a lo que suena en el fondo.

- Bucles (lluvia, viento, grillos, hoguera): el tramo más uniforme de la grabación (sin golpes ni voces sueltas: el
  que menos varía su volumen en 0,5 s), un paso alto suave, el volumen igualado y la costura con un fundido de igual
  potencia (el final se funde sobre el principio): suena en bucle sin corte.
- Sueltos (trueno, búho, autillo, campanada): los N golpes más claros, separados, cada uno con su cola y fundidos.

Todo con ffmpeg (decodifica cualquier formato; solo se le pasan rutas). Primero una envolvente de la grabación entera a
8 kHz en mono (barata aunque dure una hora) y después solo los tramos elegidos, a SR en estéreo.
"""
import json
import subprocess

import numpy as np

SR = 48000
SR_ENV = 8000
MAX_ANALISIS = 1800.0  # s de grabación que se miran como mucho


def decodificar(ruta, sr=SR, canales=2, desde=0.0, largo=None):
    """Muestras float32 (n, canales) de ruta[desde : desde + largo]."""
    orden = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{desde:.3f}", "-i", str(ruta)]
    if largo is not None:
        orden += ["-t", f"{largo:.3f}"]
    orden += ["-ac", str(canales), "-ar", str(sr), "-f", "f32le", "-"]
    datos = subprocess.run(orden, capture_output=True, check=True).stdout
    return np.frombuffer(datos, np.float32).reshape(-1, canales).copy()


def duracion(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(ruta)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def envolvente(ruta, paso=0.05):
    """dB RMS de la grabación (mono, a 8 kHz) en ventanas de `paso` s, y lo mismo solo de 300 Hz a 3 kHz (voz, golpes)."""
    x = decodificar(ruta, SR_ENV, 1, 0.0, MAX_ANALISIS)[:, 0]
    n = int(paso * SR_ENV)
    m = len(x) // n
    x = x[: m * n]
    rms = np.sqrt(np.mean(x.reshape(m, n) ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms), paso


def tramo_uniforme(ruta, largo):
    """El comienzo (s) del tramo de `largo` s más uniforme: el que menos varía su volumen (percentil 95 − mediana de la
    envolvente a 0,5 s) y sin silencios largos."""
    env, paso = envolvente(ruta, 0.5)
    k = max(1, int(largo / paso))
    if len(env) <= k:
        return 0.0, min(largo, len(env) * paso)
    mejor, ini = None, 0
    for i in range(0, len(env) - k, max(1, k // 8)):
        v = env[i : i + k]
        coste = (np.percentile(v, 95) - np.median(v)) + 0.5 * np.std(v) + 0.3 * (v.max() - np.median(v)) \
            + max(0.0, -45 - np.median(v)) * 0.5
        if i < 2 or i + k > len(env) - 2:  # (lejos del principio y del final: arranques y cortes de la grabación)
            coste += 3
        if mejor is None or coste < mejor:
            mejor, ini = coste, i
    return ini * paso, largo


def paso_alto_fft(x, fc=35.0):
    """Paso alto suave en frecuencia (toda la señal de una vez: para tramos de un par de minutos como mucho)."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(np.fft.rfft(x, axis=0) * g[:, None], n, axis=0).astype(np.float32)


def nivel_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def limitar(x, techo):
    """Limitador de picos suave: la ganancia baja lo justo donde |x| pasa de `techo` (bloques de 2 ms, con 6 ms de
    margen a cada lado y la ganancia interpolada: sin chasquidos ni distorsión). Quita las gotas que caen junto al
    micrófono y los golpes sueltos de los bucles."""
    b = 96
    n = len(x) // b * b
    if n == 0:
        return x
    pico = np.abs(x[:n]).max(axis=1).reshape(-1, b).max(axis=1)
    k = 3
    p = np.pad(pico, k, mode="edge")
    pico = np.max(np.stack([p[i : i + len(pico)] for i in range(2 * k + 1)]), axis=0)
    g = np.minimum(1.0, techo / (pico + 1e-9))
    gs = np.convolve(np.pad(g, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    g = np.minimum(g, gs)  # (suavizada, sin dejar pasar nada por encima)
    centro = (np.arange(len(g)) + 0.5) * b
    gm = np.interp(np.arange(len(x)), centro, g).astype(np.float32)
    return (x * gm[:, None]).astype(np.float32)


def a_nivel(x, db, cresta_db=None):
    """Al volumen RMS `db` (dBFS). Con cresta_db, los picos de más de cresta_db sobre el RMS se limitan (bucles);
    sin ella, solo se evita pasar de −1 dBFS (si no cabe, se queda más bajo)."""
    if cresta_db is not None:
        for _ in range(3):  # (limitar baja un poco el RMS: se reajusta)
            x = limitar(x * 10 ** ((db - nivel_db(x)) / 20), 10 ** ((db + cresta_db) / 20))
        x = x.astype(np.float32)
    g = 10 ** ((db - nivel_db(x)) / 20) if cresta_db is None else 1.0
    pico = np.abs(x).max() * g
    if pico > 0.89:
        g *= 0.89 / pico
    return (x * g).astype(np.float32)


def bucle(x, cruce=4.0):
    """Un bucle sin costura: los últimos `cruce` s se funden (igual potencia) sobre los primeros, y se quitan del final.
    El resultado dura len(x) − cruce y empalma consigo mismo."""
    c = int(cruce * SR)
    t = np.linspace(0, np.pi / 2, c, dtype=np.float32)[:, None]
    out = x[:-c].copy()
    out[:c] = x[:c] * np.sin(t) + x[-c:] * np.cos(t)
    return out


def hacer_bucle(ruta, largo=60.0, db=-24.0, cruce=4.0, cresta_db=16.0):
    desde, largo = tramo_uniforme(ruta, largo + cruce)
    x = decodificar(ruta, desde=desde, largo=largo)
    x = paso_alto_fft(x)
    return a_nivel(bucle(x, cruce), db, cresta_db), desde


def golpes(ruta, n=4, antes=0.5, despues=8.0, separacion=12.0, banda_min_db=12.0):
    """Los comienzos (s) de los n golpes más claros: subidas de la envolvente de más de banda_min_db sobre su fondo (la
    mediana de los 10 s de alrededor), separados al menos `separacion` s."""
    env, paso = envolvente(ruta, 0.05)
    k = int(10 / paso)
    fondo = np.array([np.median(env[max(0, i - k) : i + k]) for i in range(0, len(env), 10)])
    fondo = np.repeat(fondo, 10)[: len(env)]
    sobre = env - fondo
    orden = np.argsort(-sobre)
    elegidos = []
    for i in orden:
        if sobre[i] < banda_min_db or len(elegidos) >= n:
            break
        t = i * paso
        if t < antes + 1 or all(abs(t - e) >= separacion for e in elegidos):
            if t >= antes + 1:
                elegidos.append(t)
    return sorted(elegidos)


def hacer_sueltos(ruta, n=4, antes=0.5, despues=8.0, separacion=12.0, banda_min_db=12.0, pico_db=-3.0):
    """[(muestras, segundo de la grabación)] de los n golpes, cada uno con antes/después y fundidos."""
    out = []
    for t in golpes(ruta, n, antes, despues, separacion, banda_min_db):
        x = decodificar(ruta, desde=t - antes, largo=antes + despues)
        x = paso_alto_fft(x)
        fi = min(int(0.15 * SR), len(x) // 4)
        fo = min(int(min(2.0, despues / 3) * SR), len(x) // 3)
        x[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
        x[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None] ** 2
        x = (x * (10 ** (pico_db / 20) / (np.abs(x).max() + 1e-9))).astype(np.float32)
        out.append((x, t))
    return out


def guardar(ruta, x, calidad="ogg"):
    """A Opus (en un .ogg; 128 kbit/s en estéreo) o FLAC, con ffmpeg."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cod = ["-c:a", "libopus", "-b:a", "128k"] if calidad == "ogg" else ["-c:a", "flac"]
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[1]),
                    "-i", "-", *cod, str(ruta)], input=np.ascontiguousarray(x, np.float32).tobytes(), check=True)
