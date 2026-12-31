#!/usr/bin/env python3
"""Fase R, R4: lo que se suelta y vuelve (a11 la escena sin monitor, b11 la onda, b17, c4 las nubes que vuelven a numpy, e6).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/r4_memoria.py"""
import datetime as dt
import subprocess
import sys
import tempfile
import time
import weakref
from pathlib import Path
from zoneinfo import ZoneInfo

import restos  # (la capa de verdad, sin pantalla)
import ambiente
import generate as g
import gpu
import numpy as np
import rutas
import tiempo

fallos = []


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que, flush=True)
    if not bien:
        fallos.append(que)


tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text("60 40 10 12 270")
hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=2), dt.time(12), ZoneInfo("Europe/Madrid")).timestamp()
v, c, real = restos.nueva()
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 2 * g.SEGUNDOS_CICLO + 700


def tics(n, paso=0.5):
    global t
    for _ in range(n):
        t += paso
        img = restos.foto((v, c, real), t, hora)
        for mu in v.mundos.values():
            h = mu.nubes_r.hilo
            if h is not None:
                h.join()
    return img


print("las nubes, de la GPU a numpy")
tics(4)
nr = next(iter(v.mundos.values())).nubes_r
mira("en la GPU, sin el grosor ni la densidad en la RAM", nr.campos[6] == "gpu" and all(x[1] is None and x[2] is None for x in nr.campos[3].values()))
antes = float(nr.campos[3]["bajas"][0].mean())
gpu.caer("nubes", RuntimeError("de prueba"))
tics(5)
mira(f"numpy las hace otra vez (cubierto {antes:.2f} → {float(nr.campos[3]['bajas'][0].mean()):.2f})",
     nr.campos[6] == "numpy" and abs(antes - float(nr.campos[3]["bajas"][0].mean())) < 0.05 and bool(nr.cache))

print("la escena de un monitor que se va")
G = gpu.obtener()
otra = Path("/otra/escena")
v.cielos[otra] = c2 = type(c)({**c.__dict__})
v.mundos[otra] = type("Mu", (), {})()
for k in ("plan", "anyo", "unicos"):
    getattr(v, k)[otra] = object()
G.fija(("de_prueba", id(c2)), lambda: np.zeros((4, 4, 4), np.float16))
G.lienzo(("de_prueba", id(c2)), 8, 8)
ref = weakref.ref(c2)
del c2
v.soltar_escenas(1000.0)
mira("recién quitado, aún no", otra in v.cielos)
v.soltar_escenas(1000.0 + v.SOLTAR_ESCENA + 1)
mira("a los dos minutos, fuera de todas partes", not any(otra in d for d in vars(v).values() if isinstance(d, dict)))
mira("y de la GPU", not any(k[0] == "de_prueba" for k in list(G.fijas) + list(G.lienzos) if isinstance(k, tuple)))
import gc  # noqa: E402
gc.collect()
mira("nadie más la tenía cogida", ref() is None)
mira("la que se ve, sigue", real in v.cielos and tics(2) is not None)
ven, v.ventanas = v.ventanas, {}
v.soltar_escenas(5000.0), v.soltar_escenas(9000.0)
mira("sin ninguna ventana (todo apagado), no se suelta nada", real in v.cielos)
v.ventanas = ven

print("la onda de la supernova")
V = c.vida
V.supernova(t, 12.0)
mira("durante la onda, su textura está", V._onda_tex is not None)
V.nebulosas(t, 100.0)
mira("después, no", V._onda_tex is None and "onda" not in V._muestras)

print("la melodía")
T = Path(tempfile.mkdtemp(prefix="r4-"))
rutas.SONIDO = T / "sonido"
ruta = T / "melodia.ogg"
subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "sine=frequency=440:duration=6", str(ruta)], check=True)
directa = ambiente.cargar_suelto(ruta)
veces = []
cargar = ambiente.cargar_suelto
ambiente.cargar_suelto = lambda *a: veces.append(1) or cargar(*a)
x, esc = ambiente.melodia_lista(ruta)
y, esc2 = ambiente.melodia_lista(ruta)
mira(f"se prepara una vez ({len(veces)})", len(veces) == 1)
mira("y suena igual", x.shape == directa.shape and float(np.abs(np.asarray(y) * np.float32(esc2) - directa).max()) < 3e-5)
ruta.write_bytes(ruta.read_bytes() + b" ")
ambiente.melodia_lista(ruta)
mira("si cambia el archivo, se rehace", len(veces) == 2)
import shutil  # noqa: E402
shutil.rmtree(T)
tiempo.PRUEBA.unlink()
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
