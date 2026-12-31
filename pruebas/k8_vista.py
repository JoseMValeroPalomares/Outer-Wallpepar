#!/usr/bin/env python3
"""Las ubicaciones de K8 con el mismo cielo y las mismas luces. Ejecutar mediante k8_vista.sh."""
import datetime as dt
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

modo, momento = sys.argv[1:]
sys.argv = [sys.argv[0], "k8.png"]
import foto
import avisos
import tiempo
import rutas
import rutina

SAL = rutas.SALIDAS / "k8" / "papel"
SITIOS = ("farola", "tronco", "roca")
if os.environ.get("K8_TELESCOPIO"):
    SAL = rutas.SALIDAS / "k8" / "telescopio"
    SITIOS = ("telescopio",)
HORAS = dict(dia="2027-03-24 13:30", crepusculo="2027-03-21 19:56", noche="2027-03-22 23:00", nieve="2027-01-16 13:30")


def main():
    SAL.mkdir(exist_ok=True, parents=True)
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.write_text("85 70 30 10 0 nieve=0.4 codigo=71 temp=-1" if momento == "nieve" else "0 0 0 5 250")
    v, c, real = vv = foto.restos.nueva()
    hora = dt.datetime.fromisoformat(HORAS[momento]).replace(tzinfo=rutina.ZONA).timestamp()
    t = time.time() // foto.g.SEGUNDOS_CICLO * foto.g.SEGUNDOS_CICLO + 700
    for i in range(3):
        foto.restos.foto(vv, t+.1*i, hora)
        foto.esperar_nubes(v)
        if momento == "nieve":
            v.mundos[real].clima.acum = 3.
    m = v.mundos[real]
    print(modo, momento, "altura solar", round(m.sa, 2), "escala", m.cartel.escala, flush=True)
    for sitio in SITIOS:
        avisos.config()["rutina"].update(ubicacion=sitio, activa=True)
        a = foto.restos.foto(vv, t+.4, hora)
        assert m.cartel.clave[0] == sitio
        if sitio == "telescopio":
            centro = m.cartel.x + 58*m.cartel.escala
            assert c.telescopio[0] < centro < c.grabado_xy[0]
            assert abs(m.cartel.y + 88*m.cartel.escala - c.fy - 43*c.k - 32*m.cartel.escala) < 1
        im = Image.fromarray((a*255+.5).astype(np.uint8))
        if modo == "pano":
            im = foto.en_la_mesa(im, real)
        ruta = SAL / f"{modo}_{momento}_{sitio}.png"
        im.save(ruta, compress_level=2)
        print(ruta.name, flush=True)


if __name__ == "__main__":
    main()
