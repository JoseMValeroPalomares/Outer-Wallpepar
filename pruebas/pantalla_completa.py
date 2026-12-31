#!/usr/bin/env python3
"""«Vivo a pantalla completa» (Ajustes): cuándo se pausa la capa en cada monitor, con un Hyprland de mentira.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/pantalla_completa.py"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.argv = ["cielo_vivo.py"]
import cielo_vivo as cv  # noqa: E402

fallos = 0
hypr = dict(workspaces=[dict(id=1, windows=1, hasfullscreen=True), dict(id=2, windows=1, hasfullscreen=False), dict(id=3, windows=1, hasfullscreen=True)],
            monitors=[dict(name="A", activeWorkspace=dict(id=1), dpmsStatus=True), dict(name="B", activeWorkspace=dict(id=2), dpmsStatus=True),
                      dict(name="C", activeWorkspace=dict(id=3), dpmsStatus=False)])
cv.hypr = lambda que: hypr[que]
for ajuste, bloqueo, espera in ((None, False, "A C"), (False, False, "A C"), (True, False, "C"), (True, True, "A B C")):
    cv.avisos.config = lambda a=ajuste: {} if a is None else {"general": {"pantalla_completa": a}}
    cv.HYPRLOCK.vivo = lambda b=bloqueo: b
    pausados = " ".join(m for m, (p, _v) in cv.estado_monitores().items() if p)
    fallos += pausados != espera
    print("ok   " if pausados == espera else "FALLA", f"ajuste {ajuste}, bloqueo {bloqueo}: en pausa {pausados} (A, a pantalla completa; C, apagada)")
print(fallos, "fallos", flush=True)
os._exit(bool(fallos))
