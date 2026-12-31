#!/usr/bin/env python3
"""El aviso del menú (lo que no se ve con este tiempo): con rofi y outer-evento de mentira, qué dice y qué lanza en cada caso.
  XDG_STATE_HOME=<temporal> python3 pruebas/menu_claro.py"""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ld = importlib.machinery.SourceFileLoader("outer_menu", str(RAIZ / "bin" / "outer-menu"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("outer_menu", ld))
sys.argv = ["outer-menu"]
ld.exec_module(m)
m.ESTADO.mkdir(parents=True, exist_ok=True)
(m.ESTADO / "estado.json").write_text('{"constelaciones": [["Orión", 40, true]]}')
pasos, elige = [], [0]
m.cmd = lambda *a, **k: pasos.append("LANZA " + " ".join(a)) or ""
m.avisar = lambda t: pasos.append("AVISA " + t)


def rofi(lineas, mensaje=None, **k):
    pasos.append(f"PREGUNTA [{k.get('marcador')}] {mensaje} → {lineas}")
    return (None, None) if elige[0] is None else (min(elige[0], len(lineas) - 1), "")


m.rofi = rofi
NOMBRE = {a: n for _k, _n, li in m.arbol.EVENTOS for a, n, _d in li}
fallos = 0
for clima, inten in (("tormenta", None), ("nieve", "suave"), ("niebla", "normal"), ("lluvia", "normal"), ("cubierto", None), ("medias", None), ("pocas", None), ("cirros", None), ("despejado", None)):
    m.manual.poner_tiempo(clima, inten)
    dice = {a: m.lo_tapa(a) for a in NOMBRE}
    print(f"{clima}: " + (", ".join(sorted({v for v in dice.values() if v})) or "no avisa") + f" · {sum(1 for v in dice.values() if v)} eventos")
m.manual.poner_tiempo("tormenta")
for a, j, espera in (("cometa", 0, "LANZA outer-evento --claro cometa"), ("cometa", 1, "LANZA outer-evento cometa"), ("cometa", None, None), ("bolido", 0, "LANZA outer-evento --claro bolido"),
                     ("+dragon", 0, "LANZA outer-evento --temporada-evento dragon"), ("@constelacion", 0, "LANZA outer-evento --claro --constelacion Orión"),
                     ("@anyo", 0, "LANZA outer-evento --estrella-del-anyo explota"), ("~brindis", 0, "LANZA outer-evento --celebrar brindis"),
                     ("~cohete_tic", 0, "LANZA outer-evento --claro --celebrar cohete_tic"), ("@aniversario", 0, "LANZA outer-evento --claro --aniversario")):
    pasos.clear()
    elige[0] = j
    m.accion_evento(a, NOMBRE[a])
    ultimo = next((p for p in reversed(pasos) if p.startswith("LANZA")), None)
    ok = ultimo == espera
    fallos += not ok
    print("ok " if ok else "MAL", a, j, *pasos, sep="\n     ")
m.manual.poner_tiempo("tormenta")
(m.ESTADO / "claro").touch()
print("con el claro ya abierto:", m.lo_tapa("cometa") or "no avisa")
fallos += m.lo_tapa("cometa") is not None
m.manual.poner_tiempo("tormenta")
print("al elegir otro clima, el claro se quita:", not (m.ESTADO / "claro").exists())
fallos += (m.ESTADO / "claro").exists()
print(fallos, "fallos")
