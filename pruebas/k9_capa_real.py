#!/usr/bin/env python3
"""La capa de verdad, en pantalla, con la canción que esté sonando en Spotify (MPRIS) y una letra inventada de su misma duración:
así se ve la letra mucho rato sin pedir nada a la red. Con el estado aparte (XDG_STATE_HOME) y sin tocar el real.
  systemd-run --user --scope -p MemoryMax=4G env LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> \\
      python3 pruebas/k9_capa_real.py
Para medirla desde fuera: pruebas/k9_vigilar.sh PID. K9_MONITOR=HDMI-A-1: la letra en ese monitor.
K9_SIMULADO=1: sin Spotify, un reproductor simulado que no para."""
import sys
from pathlib import Path

sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import os  # noqa: E402
import letras  # noqa: E402

PALABRAS = ("caminos de luz que vuelven sobre el agua y la noche se queda quieta entre las ramas del olivo mientras "
            "el fuego cuenta historias viejas a las estrellas que pasan despacio por encima del monte").split()


def inventada(duracion, paso=3.6):
    filas = []
    for i in range(int(duracion // paso)):
        t = i * paso
        trozo = [PALABRAS[(i * 7 + k) % len(PALABRAS)] for k in range(5 + i % 6)]
        d = (paso - .4) / len(trozo)
        s = "".join(f"<{int((t + k * d) // 60):02d}:{(t + k * d) % 60:05.2f}>{p} " for k, p in enumerate(trozo))
        filas.append(f"[{int(t // 60):02d}:{t % 60:05.2f}]{s}")
    return letras.Letra("\n".join(filas))


class ConLetra(letras.Lector):
    def __init__(self):
        super().__init__()
        self.t0 = letras.RELOJ()

    def leer(self, ahora):
        if os.environ.get("K9_SIMULADO"):  # sin Spotify: una canción de 200 s que se repite (cada vuelta, otra pista)
            vuelta, pos = divmod(max(0., ahora - self.t0), 200.)
            dato = letras.Lectura(letras.Pista(f"Prueba {int(vuelta)}", "Nadie", "Ninguno", 200), pos, True, ahora)
        else:
            dato, _ = super().leer(ahora)
        if not dato:
            return None, None
        if getattr(self, "_pista", None) != dato.pista:
            self._pista, self._letra = dato.pista, inventada(dato.pista.duracion)
        return dato, self._letra


letras.Lector = ConLetra
import avisos  # noqa: E402
_config = avisos.config


def config():
    c = _config()
    c.setdefault("letras", {})["activa"] = True
    return c


avisos.config = config
MONITOR = os.environ.get("K9_MONITOR")  # la letra en otro monitor de la panorámica (si el suyo está tapado a pantalla completa)
if MONITOR:
    import json  # noqa: E402
    import versos  # noqa: E402

    class EnOtro(versos.Versos):
        def __init__(self, c, carpeta):
            super().__init__(c, carpeta)
            x, y, z, w, h = json.loads((Path(carpeta) / "disposicion.json").read_text())["rect"][MONITOR]
            self.x, self.y, self.w, self.h = x, y, z * w, z * h
    versos.Versos = EnOtro
import cielo_vivo  # noqa: E402
cielo_vivo.main()
