"""Todas las rutas del fondo «Párate a mirar» en un solo sitio (ver README.md → Carpetas).

  config/    lo que se toca a mano (ajustes.toml, fechas.toml)
  bin/       lo que se ejecuta          src/      el código
  cache/     todo lo regenerable (fotogramas, caché astronómica, sonidos)
  recursos/  lo que no se regenera sin red (efemérides de421, Skyfield)
  ~/.local/state/outer-wallpaper/   el estado (interruptores del menú, pruebas, registros)
"""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "src"
BIN = RAIZ / "bin"
CONFIG = RAIZ / "config"
AJUSTES = CONFIG / "ajustes.toml"
FECHAS = CONFIG / "fechas.toml"
CACHE = RAIZ / "cache"
FRAMES = Path(os.environ.get("OUTER_FRAMES", CACHE / "frames"))  # otra carpeta: probar fotogramas nuevos
ASTRO_NPZ, ASTRO_JSON = CACHE / "astro.npz", CACHE / "astro.json"
SONIDO = CACHE / "sonido"
RECURSOS = RAIZ / "recursos"
EFEMERIDES = RECURSOS / "efemerides"
VENDOR = RECURSOS / "vendor"
ROFI = RAIZ / "rofi"
PRUEBAS = RAIZ / "pruebas"
SALIDAS = PRUEBAS / "salidas"  # lo que dejan las pruebas (fuera de git)
ESTADO = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper"
