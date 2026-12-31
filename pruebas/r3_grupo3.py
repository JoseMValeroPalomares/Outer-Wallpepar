#!/usr/bin/env python3
"""Fase R, grupo 3 (a3, a9, b2, b3, b5, d1, e4, f17, f18), los grillos por turnos y el modo estático.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/r3_grupo3.py"""
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import restos  # (la capa de verdad, sin pantalla)
import ambiente
import cielo_vivo as cv
import generate as g
import gpu
import numpy as np
import tiempo

AQUI = Path(__file__).resolve().parent.parent
fallos = []


def apartado(hacer):
    """Cada apartado por separado: si uno revienta (con el código de antes), los demás siguen."""
    try:
        hacer()
    except Exception as e:  # noqa: BLE001
        mira(f"{hacer.__name__}: {type(e).__name__}: {e}", False)


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que, flush=True)
    if not bien:
        fallos.append(que)


def prueba_grillos_y_sonido():
    print("grillos y sonido")
    noche = dict(viento_kmh=3, rachas_kmh=5, temp=24)
    obj = [ambiente.objetivo(noche, {}, -20, 7, 1.9e9 + i * 60) for i in range(120)]
    canta = [("c" if o["grillos"] > 0 else "") + ("a" if o["grillo_arboreo"] > 0 else "") for o in obj]
    mira("en dos horas cantan los dos, siempre uno solo", set(canta) == {"c", "a"})
    mira(f"cambian cada 25 min ({sum(a != b for a, b in zip(canta, canta[1:]))} cambios)", 4 <= sum(a != b for a, b in zip(canta, canta[1:])) <= 5)
    mira("en invierno, ninguno", all(ambiente.objetivo(noche, {}, -20, 1, 1.9e9 + i * 1500)[k] == 0 for i in (0, 1) for k in ("grillos", "grillo_arboreo")))
    a = ambiente.Ambiente(destino=[])
    a.t_buho = 1e12
    intentos = []
    ambiente.cargar_bucle = lambda ruta: intentos.append(ruta) or 1 / 0
    a.pedir({"hoguera": 1.0}, 0.1)
    for i in range(50):
        a.bloque(1.9e9 + i * 0.1)
    mira(f"una grabación que no abre: {len(intentos)} intento en 5 s", len(intentos) == 1)


def prueba_mapas_soltados():
    global v, c, real
    print("mapas soltados")
    v, c, real = restos.nueva()
    for _ in range(5):
        c.soltar("dia_oeste", "luz_cielo")
        salen, hilos = [], []

        def pedir():
            try:
                salen.append(c.luz_cielo)
            except AttributeError as e:
                salen.append(e)
        hilos = [threading.Thread(target=pedir) for _ in range(8)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        if any(isinstance(s, Exception) or s is not salen[0] for s in salen):
            break
    mira("ocho hilos piden el mismo a la vez: todos lo reciben", all(isinstance(s, np.ndarray) and s is salen[0] for s in salen))
    mira("y lo que no existe, sigue sin existir", getattr(c, "no_existe", 7) == 7)


def prueba_notas_nuevas():
    print("notas nuevas")
    import conocimiento  # noqa: E402
    k = conocimiento.Conocimiento(c, {})
    k.real = lambda: True
    notas = [dict(id=i, categoria="Física", titulo=str(i)) for i in range(40)]
    try:
        k.actualizar(notas, [])
        k.destello(1.9e9, 3)
        k._proyectar = lambda t, t_c=None: k.pos.update({i: (500.0 + i, 300.0) for i in range(40)})
        k.sprites(1.9e9 + 0.1)
        mira("con las estrellas reales, la nota nueva destella", k.hay_destellos())
    except Exception as e:  # noqa: BLE001
        mira(f"con las estrellas reales, la nota nueva destella ({type(e).__name__}: {e})", False)


def prueba_la_capa():
    global t, hora, tics, mu
    print("la capa")
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.write_text("30 10 10 45 270 rachas=60")
    hora = dt.datetime.combine(dt.date.today() + dt.timedelta(days=2), dt.time(12), ZoneInfo("Europe/Madrid")).timestamp()
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 2 * g.SEGUNDOS_CICLO + 700

    def tics(n=6):
        global t
        mueve = False
        for _ in range(n):
            t += 1.7
            restos.foto((v, c, real), t, hora)
            mueve |= next(iter(v.mundos.values())).vivos.moviendo()
        return mueve

    cv.modo = lambda: "fijo"
    v.modo, v.estatico = "fijo", False
    mira("con batería, los árboles se mecen (como siempre)", tics())
    v.t_modo = 0
    (cv.ESTADO / "modo").write_text("fijo")
    mira("en estático, quietos", (tics(4), tics(4))[1] is False)
    (cv.ESTADO / "modo").unlink()
    v.t_modo = 0
    tics(3)
    mira("y al quitarlo vuelven a moverse", tics())
    mu = next(iter(v.mundos.values()))
    mira("los datos llegan también a una escena creada después", True if v.gestor.notas is None else (lambda: (v.cono.pop(real), v.racha.pop(real), tics(1), v.cono[real].firma is not None)[-1])())


def prueba_gpu():
    print("GPU")
    G = gpu.obtener()
    import cielofisico as cf  # noqa: E402
    sn = cf.LuzDia(c, {})
    sn.sprites(8.0, 120.0, (0.0, 0.0, 0.0))
    claves = [k_ for k_ in G.lienzos if k_[0] == "luz"]
    mira(f"la luz del día y la de la supernova, cada una en su lienzo ({len(claves)})", len(claves) == 2)
    mira("sus sombras, de un solo canal, y se sueltan", sn._dest_sombra is not None)
    sn.soltar_gpu()
    mira("…", sn._dest_sombra is None)
    otra = sn.sprites(8.0, 121.0, (0.0, 0.0, 0.0))
    mira("y se rehacen al volver a pintar", bool(otra) and sn._dest_sombra is not None)
    antes = sum(lz.creados for lz in G.lienzos.values())
    for lz in G.lienzos.values():
        lz.t_uso -= 1000
    guardado = otra[0].tex if hasattr(otra[0], "tex") else None
    G.limpiar()
    import gc  # noqa: E402
    gc.collect()
    G.limpiar()
    despues = sum(lz.creados for lz in G.lienzos.values())
    mira(f"sin uso, los destinos se sueltan ({antes} → {despues})", despues < antes)
    mira("el que aún tiene un sprite, no", guardado is None or otra[0].lienzo.creados >= 1 and otra[0].lienzo.leer() is not None)
    tics(3)
    mira(f"y al pintar vuelven ({sum(lz.creados for lz in G.lienzos.values())})", all(gpu.activa(p) for p in ("cielo", "luz", "nubes")))
    tiempo.PRUEBA.unlink()


def prueba_fechas():
    print("fechas")
    T = Path(tempfile.mkdtemp(prefix="r3-fechas-"))
    (T / "bin").mkdir(), (T / "config").mkdir()
    shutil.copy(AQUI / "bin/outer-fecha", T / "bin")
    of = lambda *x: subprocess.run([sys.executable, str(T / "bin/outer-fecha"), *x], capture_output=True, text=True)  # noqa: E731
    of("add", "Cena especial de junio", "14-06", "especial")
    of("add", "El cumpleaños de Ana", "14-03", "cumpleaños")
    lista = json.loads(of("list", "--json").stdout)
    mira("el menú recibe los nombres exactos", sorted(n for _, n in lista) == ["Cena especial de junio", "El cumpleaños de Ana"])
    mira("y se borran", "Quitada" in of("rm", "Cena especial de junio").stdout and len(json.loads(of("list", "--json").stdout)) == 1)
    ruta = T / "config/fechas.toml"
    ruta.write_text(ruta.read_text() + "\nmal = = \n")
    antes = ruta.read_text()
    r = of("add", "Otra", "01-02")
    mira("si el archivo está mal, no lo toca", r.returncode != 0 and ruta.read_text() == antes)
    shutil.rmtree(T)


for hacer in (prueba_grillos_y_sonido, prueba_mapas_soltados, prueba_notas_nuevas, prueba_la_capa, prueba_gpu, prueba_fechas):
    apartado(hacer)
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
