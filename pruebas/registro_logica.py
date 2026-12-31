#!/usr/bin/env python3
"""Avisos del registro. Se prueba con un estado temporal y sin abrir Panel Maestro."""
import datetime as dt
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import numpy as np  # noqa: E402

import avisos  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import panel  # noqa: E402
import registro  # noqa: E402


class Capa:
    """Como cielo_vivo.Capa: qué aviso tiene y cuántas veces se repinta."""

    def __init__(self):
        self.registro, self.pintadas = [], 0

    def queue_draw(self):
        self.pintadas += 1


def animacion_aparte(v, dia):
    """tic_registro: solo su textura, en los monitores que se ven; se para y se quita sola, también si algo falla."""
    capas = {m: Capa() for m in ("A", "B")}
    v.ventanas = {m: (None, c, "escena") for m, c in capas.items()}
    v.cielos, v.monitores = {"escena": SimpleNamespace(W=1920, H=1080)}, {"B": (True, False)}
    v.rects, v.desplaz, v.anchos = {}, {}, {}
    t0 = dt.datetime.combine(dia, dt.time(20)).timestamp()
    for opcion in registro.OPCIONES:
        for c in capas.values():
            c.pintadas = 0
        v.aviso_registro = (opcion, t0, True)
        with patch.object(cv.time, "time", side_effect=lambda: ahora):
            for ahora in (t0 + 3, t0 + 5):
                assert v.tic_registro() and v.registro_vivo and len(capas["A"].registro) == 1
            assert not capas["B"].registro and not capas["B"].pintadas  # (con algo a pantalla completa)
            ahora = t0 + registro.DURACION
            assert not v.tic_registro() and not v.registro_vivo and not capas["A"].registro and capas["A"].pintadas == 3
            assert not v.tic_registro() and capas["A"].pintadas == 3  # (ya no queda nada que repintar)
            ahora = t0 + 4
            assert v.tic_registro()
            with patch.object(registro, "dibujar", side_effect=ValueError("de prueba")):
                assert not v.tic_registro() and v.aviso_registro is None and not capas["A"].registro


def comprobar(estado):
    hoy = dt.date.today() + dt.timedelta(days=1)
    inicio = dt.datetime.combine(hoy, dt.time(19)).timestamp()
    cfg = {"nubes": {"activa": True}, "conocimiento": {"activa": False}, "racha": {"activa": False}}
    with (patch.object(panel, "pendientes", return_value=[]), patch.object(panel, "ultimo_id", return_value=0),
          patch.object(panel, "registro_escrito", return_value=False) as leer, patch.object(avisos, "config", return_value=cfg)):
        datos = avisos.Gestor.leer(None, hoy)
        leer.assert_called_once_with(hoy)
        assert datos[3] == (hoy, False)

    gestor = avisos.Gestor(estado / "avisos.json", np.random.default_rng(42))
    gestor.leido(inicio, *datos)
    assert gestor.recordar_registro(inicio - 1, False) is None
    vistos = []
    for h in range(5):
        t = inicio + h * 3600
        vistos.append(gestor.recordar_registro(t, False))
        assert gestor.recordar_registro(t + 3599, False) is None
        reinicio = avisos.Gestor(gestor.ruta)
        reinicio.registro = (hoy, False)
        assert reinicio.recordar_registro(t + 120, False) is None
    assert set(vistos) == set(registro.OPCIONES)
    assert gestor.recordar_registro(inicio + 5 * 3600, False) is None
    gestor.mostrados.clear()
    assert gestor.recordar_registro(inicio + 5 * 3600 - 4, False) is None
    for fecha, escrito in ((hoy, True), (hoy, None), (hoy - dt.timedelta(days=1), False)):
        gestor.registro = fecha, escrito
        assert gestor.recordar_registro(inicio, False) is None

    gestor.registro = hoy, False
    with patch.object(avisos, "registro_activo", return_value=False):
        assert gestor.recordar_registro(inicio, False) is None
    assert gestor.recordar_registro(inicio, True) == "diario"

    # Comprobar la misma ruta de órdenes que el menú, sin crear ventanas.
    v = cv.CieloVivo.__new__(cv.CieloVivo)
    v.gestor, v.aviso_registro = gestor, None
    v.leyendo, v.espera_lectura, v.cubierto = False, None, True
    v.modo, v.sin_eventos, v.registro_vivo = "animado", False, False
    v.otra_lectura, v.cono = False, {}
    t = v.t_lectura = inicio + 3600
    v.actualizar_registro(t, False)
    assert v.aviso_registro is None
    v.cubierto = False
    v.actualizar_registro(t, False)
    assert v.aviso_registro[0] in registro.OPCIONES
    # Una lectura fallida en medio ni corta el aviso ni se come la celebración.
    for fallida in (None, ([], [], 0, (hoy, None), {})):
        v.panel_leido(fallida)
        v.actualizar_registro(t + .5, False)
        assert v.aviso_registro and gestor.recordar_registro(t + 3600, False) is None
    v.panel_leido(([], [], 0, (hoy, True), {}))
    v.actualizar_registro(t + 1, False)
    assert v.aviso_registro is None and v.celebrar_registro
    for opcion in registro.OPCIONES:
        subprocess.run([RAIZ / "bin/outer-evento", "--registro", opcion], check=True,
                       env=dict(os.environ, XDG_STATE_HOME=str(estado.parent)))
        v.actualizar_registro(t, False)
        assert v.aviso_registro == (opcion, t, True)
        v.actualizar_registro(t + registro.DURACION, False)
        assert v.aviso_registro is None and gestor.mostrados["registro"] == t
        assert registro.dibujar(opcion, registro.DURACION) is None
        assert registro.dibujar(opcion, 0) is None or not registro.dibujar(opcion, 0)[0].any()
        dibujo = registro.dibujar(opcion, 5)
        imagen = dibujo[0]
        assert imagen[:, :, 3].max() > 200
        assert np.all(imagen[:, :, :3] <= imagen[:, :, 3:4])
        for vista in ((0, 402, 1, 1920, 1080), (2032, 0, 1.58, 1920, 1080)):
            x, y, z, w, h = vista
            s = registro.sprite(dibujo, opcion, vista)
            assert x <= s.x < s.x + s.escala * imagen.shape[1] <= x + z * w
            assert y <= s.y < s.y + s.escala * imagen.shape[0] <= y + z * h
    animacion_aparte(v, hoy)
    print("OK · 19–23 h, medianoche, sorteo, reinicio, discreto, registro guardado, pruebas y dos monitores")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        estado = Path(tmp) / "outer-wallpaper"
        estado.mkdir()
        with patch.object(cv, "ESTADO", estado), patch.object(avisos, "config", return_value={"nubes": {"activa": True}}):
            comprobar(estado)
