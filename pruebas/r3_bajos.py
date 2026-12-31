#!/usr/bin/env python3
"""Fase R, los fallos bajos de R3 (a4, b18, d2, d19, e8, f5, f7, f8).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/r3_bajos.py"""
import contextlib
import datetime as dt
import io
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import restos  # (la capa de verdad, sin pantalla)
import avisos
import cielo_vivo as cv
import cielofisico as cf
import generate as g
import manual
import numpy as np
import rutas
import temporada
import temporada_eventos as te

fallos = []
T = Path(tempfile.mkdtemp(prefix="r3-bajos-"))


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que, flush=True)
    if not bien:
        fallos.append(que)


def a4():
    cv.ESTADO.mkdir(parents=True, exist_ok=True)
    cv.subprocess = type("S", (), dict(run=staticmethod(lambda *a, **k: None)))  # (sin avisar al rotar.sh de verdad)
    v, c, real = restos.nueva()
    restos.foto((v, c, real), time.time() + 1000, time.time() + 2 * 86400)
    brasas = cv.ESTADO / "brasas"
    v.prueba_bateria = 2
    v.leer_bateria(time.time())
    mira("batería al 2 %: en brasas", brasas.exists())
    de_verdad = avisos.config
    cfg = json.loads(json.dumps(de_verdad(), default=str))
    cfg.setdefault("mundo", {})["bateria"] = False
    avisos.config = lambda: cfg
    v.leer_bateria(time.time())
    avisos.config = de_verdad
    mira("al quitar el interruptor, la hoguera vuelve", not brasas.exists())
    brasas.unlink(missing_ok=True)


def b18():
    veces, obj = [], type("Luz", (), {})()

    def calcular():
        veces.append(1)
        raise ValueError("no sale")
    cf.EN_HILO = True
    sal = io.StringIO()
    with contextlib.redirect_stdout(sal):
        for _ in range(40):
            cf.rehacer_aparte(obj, False, calcular)
            obj._hilo.join()
    mira(f"un cálculo que falla: {len(veces)} intento y {sal.getvalue().count('no sale')} línea en 40 fotogramas",
         len(veces) == 1 and sal.getvalue().count("no sale") == 1)
    obj._falla = ("ValueError: no sale", time.monotonic() - 100)
    bien = []
    cf.rehacer_aparte(obj, False, lambda: bien.append(1))
    obj._hilo.join()
    mira("pasado un rato se vuelve a intentar", bien == [1])


def d2():
    e = te.EventosTemporada.__new__(te.EventosTemporada)
    mu = type("M", (), {})()
    mu.eventos_t = e
    c = restos.nueva()[1]
    e.__init__(c, mu, None)
    e.estado = {}
    import cielo
    cielo.fechas_anuales = lambda: [dict(nombre="A", tipo="cumpleaños", dia="05-10"), dict(nombre="B", tipo="cumpleaños", dia="05-11")]
    velas = lambda d: len(e._cosas(d, 1.0, 1.0)[0])  # noqa: E731
    uno, otro = dt.date(2027, 5, 10), dt.date(2027, 5, 11)
    encendidas = velas(uno)
    ev = te.VelasSopladas(c, np.random.default_rng(1), 1000.0, mu)
    ev.sprites(1001.5)
    apagadas = velas(uno)
    mira(f"al soplar se apagan ({encendidas} → {apagadas} piezas)", apagadas < encendidas)
    mira("y la tarta del siguiente cumpleaños las trae encendidas", velas(otro) == encendidas)


def d19():
    ruta, n = T / "ajustes.toml", []
    ruta.write_text("mal = = \n")
    de_verdad, temporada.RUTA = temporada.RUTA, ruta
    cargar = temporada.tomllib.load
    temporada.tomllib = type("X", (), dict(load=staticmethod(lambda f: n.append(1) or cargar(f)), TOMLDecodeError=ValueError))
    temporada._CFG[0], temporada._MIRADO[0] = None, 0.0
    t0 = time.monotonic()
    while time.monotonic() - t0 < 0.3:
        temporada.config()
    mira(f"ajustes.toml con un error: {len(n)} lectura en 0,3 s", len(n) == 1)
    ruta.write_text("[temporada.verano]\nactiva = true\n")
    time.sleep(0.55)
    mira("y al arreglarlo, se lee", temporada.config().get("verano", {}).get("activa") is True)
    temporada.RUTA = de_verdad


def e8():
    de_verdad, rutas.ASTRO_NPZ = rutas.ASTRO_NPZ, T / "astro.npz"
    d = dict(momento="amanecer", modo="congelada")
    _, sin = manual.base(d)
    abre, cargar = [], np.load
    np.load = lambda *a, **k: abre.append(1) or cargar(*a, **k)
    for _ in range(20):
        manual.base(d)
    mira(f"sin caché astronómica, no se intenta abrir sin parar ({len(abre)} veces en 20)", len(abre) == 0)
    np.load = cargar
    os.symlink(de_verdad, rutas.ASTRO_NPZ)
    _, con = manual.base(d)
    buena = dt.datetime.fromtimestamp(con)
    manual._SOL.clear(), manual._BASE.clear(), getattr(manual, "_SIN_SOL", {}).clear()
    mira(f"cuando llega, la hora buena ({dt.datetime.fromtimestamp(sin):%H:%M} → {buena:%H:%M})", con == manual.base(d)[1] and con != sin)
    rutas.ASTRO_NPZ = de_verdad


def f7_f8():
    (T / "ciclo.json").write_text(json.dumps(dict(supernova=43)))
    sn = lambda: json.loads((T / "ciclo.json").read_text())["supernova"]  # noqa: E731
    g.escribir_ciclo(T, g.MONITORES, [1, 2, 3])
    mira("al rehacer otros pasos, ciclo.json sigue como estaba", sn() == 43)
    g.escribir_ciclo(T, g.MONITORES, list(range(g.PASOS)))
    mira("al rehacer el último, al día", sn() == -1)
    ruta, medias, parar = T / "paso_00.png", [], []
    img = np.random.default_rng(1).random((900, 1600, 3)).astype(np.float32)
    g.guardar_png(img, ruta)

    def leer():
        from PIL import Image
        while not parar:
            try:
                Image.open(ruta).load()
            except Exception as e:  # noqa: BLE001
                medias.append(e)
    h = threading.Thread(target=leer)
    h.start()
    for _ in range(3):
        g.guardar_png(img, ruta)
    parar.append(1)
    h.join()
    mira(f"un PNG que se reescribe nunca se lee a medias ({len(medias)} veces)", not medias)
    mira("ni quedan temporales", not list(T.glob(".*.tmp")))
    fuente = Path(g.__file__).read_text()
    mira("cielo.npz, siempre de golpe", fuente.count("np.savez_compressed(") == 1)


for hacer in (a4, b18, d2, d19, e8, f7_f8):
    print(hacer.__name__)
    try:
        hacer()
    except Exception as e:  # noqa: BLE001
        mira(f"{type(e).__name__}: {e}", False)
import shutil  # noqa: E402
shutil.rmtree(T)
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
