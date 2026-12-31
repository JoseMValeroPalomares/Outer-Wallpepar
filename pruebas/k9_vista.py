#!/usr/bin/env python3
"""Seis escenarios con el reproductor simulado. No abre Spotify ni conecta a Internet."""
import datetime as dt
import os
import sys
import time

import numpy as np
from PIL import Image

modo, momento = sys.argv[1:]
sys.argv = [sys.argv[0], "k9.png"]
import foto
import avisos
import tiempo
import rutas
import letras
import tono as tonos
import versos

SAL = rutas.SALIDAS / "k9"
HORAS = dict(dia="2027-03-24 13:30", crepusculo="2027-03-21 19:56", noche="2027-03-22 23:00", amanecer="2027-03-24 07:22",
             tarde="2027-03-24 18:40", azul="2027-03-21 20:14", nublado="2027-03-24 13:30", nieve="2027-01-24 12:30")
TIEMPOS = dict(nublado="95 60 20 12 250", nieve="100 80 20 8 250")  # el resto, despejado
FUENTE = os.environ.get("K9_FUENTE", versos.FUENTE)


def main():
    SAL.mkdir(exist_ok=True, parents=True)
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.write_text(TIEMPOS.get(momento, "0 0 0 5 250"))
    v, c, real = vv = foto.restos.nueva()
    hora = dt.datetime.fromisoformat(HORAS[momento]).replace(tzinfo=foto.Z).timestamp()
    t = time.time() // foto.g.SEGUNDOS_CICLO * foto.g.SEGUNDOS_CICLO + 700
    v.lector = letras.Simulado()
    ajustes = avisos.config()
    avisos.config = lambda: ajustes
    cfg = ajustes["letras"]
    assert cfg["ubicacion"] == "alto"
    cfg.update(activa=True, fuente=FUENTE)
    for i in range(3):
        letras.RELOJ = lambda: .3*i
        foto.restos.foto(vv, t+.1*i, hora)
        foto.esperar_nubes(v)
    print(modo, momento, "sol", round(v.mundos[real].sa, 2), "letra", v.versos[real].tam, flush=True)
    for i in range(10):  # hasta la mitad del segundo verso, como en vivo: la columna ya se ha deslizado
        letras.RELOJ = lambda: 4.5+.27*i
        v.tic_letra()  # (solo la letra: la escena no hace falta componerla)
    tono = v.versos[real].tono
    print("contraste", round(tonos.contraste(tono.texto, tono.fondo), 1), "detrás", tono.fondo.round(2), "texto", tono.texto.round(2),
          "brillo", tono.brillo.round(2), "sombra", round(tono.peso, 2), flush=True)
    for sitio in os.environ.get("K9_SITIOS", " ".join(versos.SITIOS)).split():
        cfg["ubicacion"] = sitio
        a = foto.restos.foto(vv, t+.4, hora)
        assert len(v.ventanas["eDP-1"][1].versos) > 6 and v.mundos[real].cartel.clave[0] == ajustes["rutina"]["ubicacion"]
        im = Image.fromarray((a*255+.5).astype(np.uint8))
        if modo == "pano":
            im = foto.en_la_mesa(im, real)
        ruta = SAL / f"{modo}_{momento}_{sitio}.png"
        im.save(ruta, compress_level=2)
        print(ruta.name, v.versos[real].fy, flush=True)
    if modo == "uno" and momento == "noche":
        # Para la película corta, el mismo cielo quieto y el texto animado con su reloj propio.
        cfg["activa"] = False
        sin_letra = foto.restos.foto(vv, t+.4, hora)
        np.save(SAL/"fondo_versos.npy", sin_letra[:600, :1000].copy())
    # compartiendo pantalla, la letra se queda (y lo demás, discreto); con el discreto puesto a mano, se va
    cfg["activa"] = True
    v.lector = v.lector or letras.Simulado()
    v.al_compartir(True)
    v.confirmar_compartir()
    for i in range(2):
        letras.RELOJ = lambda: 7.+.5*i
        foto.restos.foto(vv, t+.5+.1*i, hora)
    assert v.discreto() and v.lector is not None and v.ventanas["eDP-1"][1].versos
    (rutas.ESTADO/"discreto").touch()
    foto.restos.foto(vv, t+.7, hora)
    assert not v.ventanas["eDP-1"][1].versos and v.lector is None


if __name__ == "__main__":
    main()
