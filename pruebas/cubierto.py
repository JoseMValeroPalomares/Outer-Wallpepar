#!/usr/bin/env python3
"""Con ventanas encima, la lluvia y la nieve van a menos fps (cielo_vivo.mirar_ventanas): la cuenta de lo tapado, los escritorios
especiales escondidos (Hyprland 0.57 no les da «id») y el cambio de ritmo del reloj de lo que cae. Sin pantalla.
    LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so python3 pruebas/cubierto.py"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import cielo_vivo as cv  # noqa: E402

casi = lambda a, b: abs(a - b) < 0.03  # noqa: E731
assert cv.cubierta([], 1920, 1080) == 0
assert cv.cubierta([(5, 5, 1910, 1038)], 1920, 1080) >= cv.CUBIERTO  # una en mosaico, con sus huecos y Waybar
assert cv.cubierta([(5, 5, 952, 1038), (963, 5, 952, 1038)], 1920, 1080) >= cv.CUBIERTO  # dos
assert casi(cv.cubierta([(0, 0, 960, 1080)] * 3, 1920, 1080), 0.5)  # solapadas: no suman

LLENA, DOS = {"at": (5, 5), "size": (1910, 1038)}, {"at": (1925, 5), "size": (1910, 1038)}


def hypr(clientes, especial=""):
    mons = [{"id": i, "name": n, "x": i * 1920, "y": 0, "width": 1920, "height": 1080, "scale": 1, "dpmsStatus": True,
             "activeWorkspace": {"id": i + 1, "name": str(i + 1)}, "specialWorkspace": {"name": especial if i == 0 else ""}}
            for i, n in enumerate(("A", "B"))]
    return lambda q: {"monitors": mons, "clients": clientes}[q]


def mirar(clientes, especial="", pausado=()):
    cv.hypr = hypr(clientes, especial)
    cv._MONITORES[0] = cv.hypr("monitors")
    v = NS(ventanas={"A": 0, "B": 0}, monitores={m: (m in pausado, True) for m in "AB"})
    cv.CieloVivo.mirar_ventanas(v)
    return v


a = {**LLENA, "monitor": 0, "workspace": {"id": 1, "name": "1"}}
b = {**DOS, "monitor": 1, "workspace": {"id": 2, "name": "2"}}
esp = {**LLENA, "monitor": 0, "workspace": {"name": "special:dropterm"}}
assert mirar([a, b]).cubierto
assert not mirar([a]).cubierto  # un monitor enseña el escritorio
assert mirar([a], pausado="B").cubierto  # el otro no cuenta: está parado
assert not mirar([a, b], pausado="AB").cubierto  # (parados los dos: ya no se dibuja)
assert not mirar([esp, b]).cubierto and mirar([esp, b]).vent["A"] == []  # especial escondido: no tapa
assert mirar([esp, b], "special:dropterm").cubierto  # abierto: sí
cv.hypr = lambda q: (_ for _ in ()).throw(OSError())
v = NS(ventanas={"A": 0}, monitores={})
cv.CieloVivo.mirar_ventanas(v)
assert v.vent is None and not v.cubierto  # Hyprland no responde: al ritmo de siempre

pedidos = []
cv.GLib = NS(timeout_add=lambda ms, f: pedidos.append(ms))
v = NS(cubierto=False, fps_reloj=cv.FPS_RAPIDO, tic_rapido=lambda: True)
v.fps_rapido, v.reloj_rapido = (lambda: cv.CieloVivo.fps_rapido(v)), (lambda: cv.CieloVivo.reloj_rapido(v))
assert v.reloj_rapido() and not pedidos
v.cubierto = True
assert v.reloj_rapido() is False and pedidos == [50]  # uno nuevo a 20 fps, y el viejo se para: nunca dos
assert v.reloj_rapido() and pedidos == [50]
v.cubierto = False
assert v.reloj_rapido() is False and pedidos == [50, 33]
v.tic_rapido = lambda: False
assert v.reloj_rapido() is False and len(pedidos) == 2  # dejó de llover
print("todo bien")
