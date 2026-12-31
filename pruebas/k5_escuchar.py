#!/usr/bin/env python3
"""K5: archivos para escuchar y elegir. Por cada candidato bajado (cache/sonido_k5/originales, k5_bajar.py):

- bucles: 40 s ya procesados (src/sonidos_reales.py), con la costura del bucle en el s 20: si se oye un corte ahí,
  el bucle no vale;
- sueltos: los golpes que se usarían (truenos, ululatos, campanadas), uno tras otro con un silencio.

Y el de hoy (generado), al mismo volumen, como «_0_hoy». Salida: pruebas/salidas/k5/escuchar/<sonido>_<n>.ogg y
lista.m3u (todos, por orden). También guarda los procesados enteros en cache/sonido_k5/procesados/ (para no repetir).

  python3 pruebas/k5_escuchar.py [sonido …]
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import sonidos_reales as sr  # noqa: E402

ORIG = AQUI / "cache" / "sonido_k5" / "originales"
SAL = AQUI / "pruebas" / "salidas" / "k5" / "escuchar"
HOY = AQUI / "cache" / "sonido"
NIVEL = -26.0
BUCLES = ("lluvia_suave", "lluvia_fuerte", "viento", "grillos", "grillo_arboreo", "hoguera")
SUELTOS = {  # n, antes, después, separación, cuánto sobre el fondo (dB)
    "trueno": (4, 0.8, 12.0, 20.0, 9.0),
    "buho": (3, 0.5, 5.0, 8.0, 9.0),
    "autillo": (1, 0.5, 12.0, 12.0, 8.0),
    "campanada": (3, 0.05, 5.0, 3.0, 4.0),
}
HOY_WAV = {"lluvia_suave": "amb_lluvia_suave.wav", "lluvia_fuerte": "amb_lluvia_fuerte.wav", "viento": "amb_viento.wav",
           "grillos": "amb_grillos.wav", "buho": "amb_buho.wav", "trueno": "trueno.wav", "campanada": "campanada.wav",
           "hoguera": "contemplacion.wav"}


def leer_wav(ruta):
    with wave.open(str(ruta), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
        x = x.reshape(-1, w.getnchannels())
        sr_ = w.getframerate()
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    if sr_ != sr.SR:  # (remuestreo lineal: solo para comparar)
        t = np.arange(int(len(x) * sr.SR / sr_)) * sr_ / sr.SR
        x = np.stack([np.interp(t, np.arange(len(x)), x[:, c]) for c in range(2)], 1).astype(np.float32)
    return x


def silencio(s):
    return np.zeros((int(s * sr.SR), 2), np.float32)


def escucha_bucle(x):
    m = min(20 * sr.SR, len(x) // 2)
    return np.concatenate([x[-m:], x[:m]])


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    fichas = json.loads((ORIG / "fichas.json").read_text())
    quienes = sys.argv[1:] or sorted({k.rsplit("_", 1)[0] for k in fichas})
    lista = []
    for son in quienes:
        if son in HOY_WAV and (HOY / HOY_WAV[son]).exists():
            x = leer_wav(HOY / HOY_WAV[son])
            x = sr.a_nivel(x, NIVEL) if son in BUCLES else (x * (0.7 / (np.abs(x).max() + 1e-9))).astype(np.float32)
            r = SAL / f"{son}_0_hoy.ogg"
            sr.guardar(r, np.concatenate([x[: 40 * sr.SR]] * (2 if len(x) < 20 * sr.SR and son in BUCLES else 1)))
            lista.append(r)
        for clave in sorted(k for k in fichas if k.rsplit("_", 1)[0] == son):
            orig = AQUI / fichas[clave]["archivo"]
            if not orig.exists():
                continue
            try:
                if son in BUCLES:
                    dur = sr.duracion(orig)
                    x, desde = sr.hacer_bucle(orig, largo=min(60.0, dur - 6.0), db=NIVEL)
                    sr.guardar(AQUI / "cache" / "sonido_k5" / "procesados" / f"{clave}.flac", x, "flac")
                    sale = escucha_bucle(x)
                    nota = f"bucle de {len(x) / sr.SR:.0f} s desde el s {desde:.0f}"
                elif son == "autillo":  # (una tanda de su «tiu» repetido: los 12 s con más canto)
                    env, paso = sr.envolvente(orig, 0.5)
                    k = min(len(env), int(12 / paso))
                    i = int(np.argmax(np.convolve(env, np.ones(k), "valid")))
                    g = sr.decodificar(orig, desde=i * paso, largo=k * paso)
                    g = sr.paso_alto_fft(g)
                    f = int(0.3 * sr.SR)
                    g[:f] *= np.linspace(0, 1, f, dtype=np.float32)[:, None]
                    g[-f:] *= np.linspace(1, 0, f, dtype=np.float32)[:, None]
                    g = (g * (0.7 / (np.abs(g).max() + 1e-9))).astype(np.float32)
                    sr.guardar(AQUI / "cache" / "sonido_k5" / "procesados" / f"{clave}_1.flac", g, "flac")
                    sale, nota = g, f"{len(g) / sr.SR:.0f} s desde el s {i * paso:.0f}"
                else:
                    n, a, d, sep, b = SUELTOS[son]
                    golpes = sr.hacer_sueltos(orig, n, a, d, sep, b)
                    if not golpes:
                        print(f"{clave}: ningún golpe claro")
                        continue
                    for i, (g, _t) in enumerate(golpes, 1):
                        sr.guardar(AQUI / "cache" / "sonido_k5" / "procesados" / f"{clave}_{i}.flac", g, "flac")
                    sale = np.concatenate(sum([[g, silencio(1.5)] for g, _t in golpes], []))
                    nota = f"{len(golpes)} golpes (s {', '.join(f'{t:.0f}' for _g, t in golpes)})"
            except Exception as e:  # noqa: BLE001
                print(f"{clave}: falló ({e})")
                continue
            r = SAL / f"{clave}.ogg"
            sr.guardar(r, sale)
            lista.append(r)
            print(f"{clave}: {nota} · {fichas[clave]['licencia']} · {fichas[clave]['titulo'][5:60]}", flush=True)
    (SAL / "lista.m3u").write_text("\n".join(p.name for p in sorted(SAL.glob("*.ogg"))) + "\n")
    print(SAL)


if __name__ == "__main__":
    main()
