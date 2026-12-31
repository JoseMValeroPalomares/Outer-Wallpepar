#!/usr/bin/env python3
"""K5 paso 2: los sonidos que el usuario se quedó (2026-12-07: los de pruebas/salidas/k5/escuchar/ que no tiró a la
papelera) → recursos/sonido/ en Opus (en git). De los procesados de k5_escuchar.py (cache/sonido_k5/procesados/), que
son exactamente lo que escuchó.

- Bucles: <sonido>_<n>.ogg con PAD s del propio bucle a cada lado (el final delante y el principio detrás): el códec
  estropea las primeras muestras; ambiente.py quita el relleno al cargar y el bucle empalma limpio.
- Sueltos: <sonido>_<grabación>_<golpe>.ogg, cada golpe por separado.

  python3 pruebas/k5_instalar.py
"""
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import sonidos_reales as sr  # noqa: E402

PROC = AQUI / "cache" / "sonido_k5" / "procesados"
DEST = AQUI / "recursos" / "sonido"
PAD = 0.25
KBPS = "96k"
BUCLES = ["lluvia_suave_1", "lluvia_suave_2", "lluvia_suave_3", "lluvia_fuerte_1", "lluvia_fuerte_2", "viento_2",
          "viento_3", "grillos_1", "grillos_2", "grillo_arboreo_1", "grillo_arboreo_2", "hoguera_1"]
SUELTOS = ["buho_1_1", "buho_1_2", "buho_1_3", "buho_3_1", "buho_3_2", "buho_3_3", "autillo_1_1", "autillo_2_1",
           "campanada_2_1", "campanada_2_2", "campanada_2_3", "campanada_3_1", "campanada_3_2", "campanada_3_3",
           "trueno_1_1", "trueno_1_2", "trueno_1_3", "trueno_1_4"]


def guardar(ruta, x):
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "f32le", "-ar", str(sr.SR), "-ac", "2", "-i", "-",
                    "-c:a", "libopus", "-b:a", KBPS, str(ruta)], input=np.ascontiguousarray(x, np.float32).tobytes(),
                   check=True)


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    for clave in BUCLES:
        x = sr.decodificar(PROC / f"{clave}.flac")
        p = int(PAD * sr.SR)
        guardar(DEST / f"{clave}.ogg", np.concatenate([x[-p:], x, x[:p]]))
        print(f"{clave}: bucle de {len(x) / sr.SR:.1f} s", flush=True)
    for clave in SUELTOS:
        x = sr.decodificar(PROC / f"{clave}.flac")
        guardar(DEST / f"{clave}.ogg", x)
        print(f"{clave}: {len(x) / sr.SR:.1f} s", flush=True)


if __name__ == "__main__":
    main()
