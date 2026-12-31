#!/usr/bin/env python3
"""R8: en qué se va la CPU de cada evento o clima, cada uno solo, en la panorámica y al ritmo (fps) que pide la capa.
Sin la capa real: proceso aparte, con el estado en una carpeta temporal.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d -p pruebas/salidas) \
      python3 pruebas/r8_perfil.py [caso…] [--perfil] [--seg 30] [--tc 700]

CPU del «tic» (sin lo que tarda GTK en pintar los nodos). --perfil: además, las funciones que más gastan. --tc: en qué
segundo del ciclo de 22 min empieza (la supernova, en 1290)."""
import argparse
import cProfile
import datetime as dt
import io
import pstats
import random
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("casos", nargs="*")
ap.add_argument("--perfil", action="store_true")
ap.add_argument("--seg", type=float, default=30)
ap.add_argument("--tc", type=float, default=700)
ap.add_argument("--real", action="store_true", help="a ritmo de reloj (para la GPU y los picos: sin esto, la cola de la GPU se llena)")
ap.add_argument("--cambios", action="store_true", help="solo los picos: pasa de un caso al siguiente con la misma capa, a ritmo real")
ap.add_argument("--src", default=None, help="otro árbol de código (git worktree) para comparar")
ap.add_argument("--lineas", type=int, default=16)
A = ap.parse_args()
AQUI = Path(__file__).resolve().parent.parent
sys.argv = ["cielo_vivo.py"]
sys.path.insert(0, str(Path(A.src) / "src" if A.src else AQUI / "src"))
import cielo_vivo as cv  # noqa: E402
import generate as g  # noqa: E402
import numpy as np  # noqa: E402
import tiempo as tiempo_  # noqa: E402

MON = ["eDP-1", "HDMI-A-1"]
cv.estado_monitores = lambda: {m: (False, False) for m in MON}
cv.modo = lambda: "animado"
cv.ventanas_por_monitor = lambda: {m: [] for m in MON}
reloj = time.time
DESP = "0 0 0 5 270"
NEVADA = "95 85 40 18 0 nieve=3 codigo=75 temp=-3"
CASOS = {  # nombre: (hora, tiempo, evento, evento de temporada)
    "reposo_dia": ((13, 0), DESP, None, None), "reposo_noche": ((23, 30), DESP, None, None),
    **{e: ((23, 30), DESP, e, None) for e in ("bolido", "aurora", "lluvia", "cometa", "disrupcion", "constelacion",
                                                       "protuberancia", "llamarada", "cme")},
    **{e: ((23, 30), DESP, None, e) for e in ("dragon", "arbol_vida")},
    "reposo_alba": ((7, 50), DESP, None, None), "llamarada_alba": ((7, 50), DESP, "llamarada", None), "cme_alba": ((7, 50), DESP, "cme", None),
    "nubes_dia": ((13, 0), "45 30 20 15 260", None, None), "nubes_noche": ((23, 30), "45 30 20 15 260", None, None),
    "lloviendo_dia": ((13, 0), "90 80 20 20 250 lluvia=3 codigo=63", None, None), "lloviendo_noche": ((23, 30), "90 80 20 20 250 lluvia=3 codigo=63", None, None),
    "tormenta": ((23, 30), "95 90 40 35 250 lluvia=8 codigo=95 rachas=60", None, None),
    "nieve": ((23, 30), "90 80 10 10 300 nieve=2 codigo=73 temp=-1", None, None),
    # la nieve fuerte del menú, de día, sola y con eventos encima (aniversario×N: N pulsaciones seguidas)
    "nieve_fuerte": ((14, 47), NEVADA, None, None), "nieve_nave": ((14, 47), NEVADA, "nave", None),
    "nieve_aniversario": ((14, 47), NEVADA, "aniversario×1", None), "nieve_aniversarios": ((14, 47), NEVADA, "aniversario×5", None),
    "aniversarios": ((14, 47), DESP, "aniversario×5", None), "nieve_remolino": ((14, 47), NEVADA, None, "remolino"),
}


def gpu_ns():
    """ns del motor de render de la GPU de este proceso (por cliente DRM: cada uno sale en varios descriptores)."""
    c = {}
    for f in Path("/proc/self/fdinfo").iterdir():
        try:
            d = dict(l_.split(":", 1) for l_ in f.read_text().splitlines() if l_.startswith("drm-"))
        except (OSError, ValueError):
            continue
        if "drm-engine-render" in d:
            c[d["drm-client-id"].strip()] = int(d["drm-engine-render"].split()[0])
    return sum(c.values())


class CapaFalsa:
    nodos = []

    def queue_draw(self):
        pass


def medir(nombre):
    (hh, mm), tiempo, evento, temporada = CASOS[nombre]
    random.seed(5)
    np.random.seed(5)
    T = reloj() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + A.tc
    cv.time.time = lambda: T
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text(tiempo)
    v = cv.CieloVivo(None)
    paso = [0.1]
    v.programar = lambda s: paso.__setitem__(0, max(s, 1 / 30))
    falsas = {m: CapaFalsa() for m in MON}
    v.capa_lluvia, v.esconder_lluvia, v.rapido_vivo = falsas.get, lambda: None, True
    v.gestor.cumple_hoy = lambda t: []
    v.leer_pruebas_mundo = lambda t: None
    for m in MON:
        _, real = v.cielo_de(m)
        v.ventanas[m] = (None, CapaFalsa(), real)
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
    v.constelaciones_solas = lambda *a, **k: None
    v.prueba_hora, v.t_prueba_hora = dt.datetime.combine(dt.date.today(), dt.time(hh, mm)).timestamp(), T
    t = T

    def correr(seg):
        nonlocal t
        fin, n, peor = t + seg, 0, 0.0
        while t < fin:
            cv.time.time = lambda t=t: t
            a = time.perf_counter()
            v.tic()
            dur = time.perf_counter() - a
            peor = max(peor, dur)
            fin_, t1 = t + max(paso[0], dur if A.real else 0.0), t  # (si tarda más de lo que toca, se pierden fotogramas, como de verdad)
            while v.rapidos and t1 + 1 / 30 < fin_:  # lo que cae, con su reloj de 30 fps entre medias (cielo_vivo.tic_rapido)
                t1 += 1 / 30
                cv.time.time = lambda t1=t1: t1
                if A.real:
                    time.sleep(max(0.0, t1 - t - (time.perf_counter() - a)))
                v.tic_rapido()
            if A.real:
                time.sleep(max(0.0, fin_ - t - (time.perf_counter() - a)))
            t = fin_
            n += 1
        return n, peor

    correr(4)
    for mu in v.mundos.values():
        h = getattr(getattr(mu, "nubes_r", None), "hilo", None)
        if h is not None:
            h.join()
    if evento and evento.startswith("aniversario×"):
        for _ in range(int(evento.split("×")[1])):
            (cv.ESTADO / "forzar_aniversario").touch()
            correr(1.2)
    elif evento:
        (cv.ESTADO / "forzar").write_text(evento)
    if temporada:
        (cv.ESTADO / "forzar_temporada").write_text(temporada)
    correr(3)
    pr = cProfile.Profile()
    if A.perfil:
        pr.enable()
    a, g0 = time.process_time(), gpu_ns()
    n, peor = correr(A.seg)
    gpu_ = (gpu_ns() - g0) / 1e9 / A.seg * 100
    cpu = (time.process_time() - a) / A.seg * 100
    if A.perfil:
        pr.disable()
    print(f"{nombre:<14} {cpu:5.1f} % de un núcleo · {n / A.seg:4.1f} fps · {cpu * 10 * A.seg / n:5.1f} ms/fotograma · peor {peor * 1000:4.0f} ms · GPU {gpu_:4.1f} % ({gpu_ * 10 * A.seg / n:4.1f} ms/fotograma)", flush=True)
    if A.perfil:
        for orden in ("tottime", "cumulative"):
            s = io.StringIO()
            pstats.Stats(pr, stream=s).strip_dirs().sort_stats(orden).print_stats(A.lineas)
            print("\n".join("    " + l_ for l_ in s.getvalue().splitlines()[7:] if l_.strip()), flush=True)
    cv.time.time = reloj


def cambios(nombres):
    """Los fotogramas más lentos al pasar de un clima y una hora a otros (como outer-evento), con lo que tardó cada parte."""
    v = cv.CieloVivo(None)
    paso = [0.1]
    v.programar = lambda s: paso.__setitem__(0, max(s, 1 / 30))
    v.gestor.cumple_hoy = lambda t: []
    for m in MON:
        _, real = v.cielo_de(m)
        v.ventanas[m] = (None, CapaFalsa(), real)
    for p in v.plan.values():
        p.actualizar = lambda *a, **k: []
    v.constelaciones_solas = lambda *a, **k: None
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    for nombre in nombres:
        (hh, mm), tiempo, *_ = CASOS[nombre]
        (cv.ESTADO / "prueba_hora").write_text(f"{hh:02d}:{mm:02d}")
        tiempo_.PRUEBA.write_text(tiempo)
        ini, res = reloj(), []
        while reloj() - ini < A.seg:
            pr = cProfile.Profile()
            a = time.perf_counter()
            if A.perfil:
                pr.enable()
            v.tic()
            pr.disable()
            d = time.perf_counter() - a
            res.append((d, reloj() - ini, pr))
            time.sleep(max(0.0, paso[0] - d))
        res.sort(key=lambda r: -r[0])
        print(f"→ {nombre:<13} {sum(r[0] > 0.15 for r in res)} de más de 150 ms · los peores: "
              + ", ".join(f"{r[0] * 1000:.0f} ms (a los {r[1]:.1f} s)" for r in res[:4]), flush=True)
        if A.perfil and res[0][0] > 0.15:
            s = io.StringIO()
            pstats.Stats(res[0][2], stream=s).strip_dirs().sort_stats("cumulative").print_stats(A.lineas)
            print("\n".join("    " + l_ for l_ in s.getvalue().splitlines()[7:] if l_.strip()), flush=True)


if A.cambios:
    cambios(A.casos or ["reposo_dia", "nubes_dia", "nubes_noche", "tormenta", "nieve", "reposo_noche", "reposo_dia"])
    sys.exit()
for caso in A.casos or CASOS:
    medir(caso)
