#!/usr/bin/env python3
"""Fase R (e1, e5): el sonido se suelta de la memoria al callarse y lo que llega mientras se cierra, suena.
Con un pw-play de mentira (no se oye nada).   python3 pruebas/r3_ambiente.py"""
import os
import stat
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
tmp = Path(tempfile.mkdtemp(prefix="r3-ambiente-"))
falso = tmp / "pw-play"
falso.write_text("#!/bin/sh\ncat >/dev/null\nsleep ${CIERRE:-0}\n")  # (CIERRE: lo que tarda en cerrarse)
falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
os.environ["PATH"] = f"{tmp}:{os.environ['PATH']}"
import ambiente  # noqa: E402

fallos = []


def mira(que, bien):
    print(("  bien  " if bien else "  MAL   ") + que, flush=True)
    if not bien:
        fallos.append(que)


def espera(cond, s):
    fin = time.monotonic() + s
    while time.monotonic() < fin and not cond():
        time.sleep(0.05)
    return cond()


ambiente.SOLTAR = 2.0
nombre = next(n for n in ambiente.BUCLES if ambiente.variantes(n))
a = ambiente.Ambiente()
a.t_buho = 1e12
a.pedir({nombre: 1.0}, 0.12)
mira(f"«{nombre}» carga y suena", espera(lambda: a.bucles.get(nombre, {}).get("voces") and a.bucles[nombre]["gan"] > 0.05, 20))
a.pedir({}, 0.12)
mira("se calla solo y el hilo acaba", espera(lambda: not a.suena(), 30))
mira("recién callado, la grabación sigue (por si vuelve)", bool(a.bucles))
mira("un rato después, fuera de la memoria", espera(lambda: not a.bucles, 6))

os.environ["CIERRE"] = "1.5"  # tarda en cerrarse: lo que llegue entonces no puede quedarse en la lista
b = ambiente.Ambiente()
b.t_buho = 1e12
b.soltar("trueno", 0.5)
mira("un trueno suena", espera(lambda: b.suena() and b.sueltos, 10))
b.sueltos.clear()
cerrando = espera(lambda: b.suena() and b.proc is None, 10)
b.soltar("trueno", 0.5)
mira("(llega otro justo mientras se cierra)", cerrando)
mira("y también suena", espera(lambda: b.proc is not None and any(s[1] > 0 for s in list(b.sueltos)), 10))
b.sueltos.clear()
mira("y acaba", espera(lambda: not b.suena(), 10))
mira("sin hilos de más", espera(lambda: sum(h.name == "ambiente" for h in threading.enumerate()) == 0, 3))
falso.unlink()
tmp.rmdir()
print("FALLOS:", len(fallos))
sys.exit(bool(fallos))
