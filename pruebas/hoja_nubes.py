#!/usr/bin/env python3
"""Las nubes en varias horas y coberturas (fase E, E9): una foto de la panorámica por caso (pruebas/foto.py, cada una
en su estado temporal) y una hoja de contacto, más recortes al 100 % del cielo.

  nice -n 19 python3 pruebas/hoja_nubes.py SALIDA_DIR [caso …]

Para comparar antes y después: la misma orden con el código de antes y el de ahora, y `pruebas/antes_despues.py`.
"""
import datetime as dt
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))

# caso: (fecha, hora o momento, «bajas medias altas viento dir» en %)
CASOS = {
    "mediodia_mixto": ("2026-12-12", "13:00", "40 50 40 15 270"),
    "mediodia_pocas": ("2026-12-12", "13:00", "20 0 15 10 270"),
    "mediodia_cumulos": ("2026-12-12", "13:00", "65 15 0 15 250"),
    "mediodia_cirros": ("2026-12-12", "13:00", "0 10 70 20 300"),
    "cubierto": ("2026-12-12", "13:00", "100 60 0 20 250"),
    "dorada": ("2026-12-12", "dorada", "30 50 30 15 270"),
    "atardecer": ("2026-12-12", "atardecer", "40 40 20 15 270"),
    "noche_luna": ("2026-12-26", "22:30", "40 30 10 10 270"),
}


def hora(fecha, momento):
    if ":" in momento:
        return momento
    import manual
    hh, mm = manual.hora_de_momento(momento, dt.date.fromisoformat(fecha))
    return f"{hh:02d}:{mm:02d}"


def main():
    sal = Path(sys.argv[1])
    sal.mkdir(parents=True, exist_ok=True)
    casos = sys.argv[2:] or list(CASOS)
    env = dict(os.environ, LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so")
    for caso in casos:
        fecha, mom, tiempo = CASOS[caso]
        with tempfile.TemporaryDirectory(dir=AQUI / "pruebas/salidas") as est:
            env["XDG_STATE_HOME"] = est
            subprocess.run(["nice", "-n", "19", "ionice", "-c", "3", sys.executable, str(AQUI / "pruebas/foto.py"),
                            str(sal / f"{caso}.png"), "--fecha", fecha, "--hora", hora(fecha, mom), "--tiempo", tiempo],
                           env=env, check=True, stdout=subprocess.DEVNULL)
        print(caso, flush=True)
    from PIL import Image
    ims = [(c_, Image.open(sal / f"{c_}.png").convert("RGB")) for c_ in casos]
    w = 1600
    filas = []
    for c_, im in ims:
        filas.append(im.resize((w, int(w * im.height / im.width)), Image.LANCZOS))
    hoja = Image.new("RGB", (w, sum(f.height + 4 for f in filas)))
    y = 0
    for f in filas:
        hoja.paste(f, (0, y))
        y += f.height + 4
    hoja.save(sal / "hoja.jpg", quality=90)


if __name__ == "__main__":
    main()
