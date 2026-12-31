#!/usr/bin/env python3
"""(L1) La capa aplica la hora y el clima del panel en el siguiente fotograma, y lo que cuesta cada salto de hora al arrastrar
(la capa de verdad sin ventana, pruebas/restos.py; estado temporal).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<carpeta temporal> python3 pruebas/hora_al_momento.py"""
import sys
import time

sys.argv = sys.argv[:1]
import restos  # noqa: E402
import manual  # noqa: E402

v, c, real = restos.nueva()
del v.leer_pruebas_mundo  # (restos la quita: aquí es lo que se prueba)
v.monitores = {"eDP-1": (False, True)}
fallos = 0


def ver(ok, que):
    global fallos
    fallos += not ok
    print("ok  " if ok else "MAL ", que, flush=True)


for _ in range(3):
    v.tic()
ver(v.manual_hora is None, "de partida, la hora real")
costes = []
for minuto in range(600, 960, 30):  # de 10:00 a 15:30, como arrastrando
    manual.poner_hora(hora=f"{minuto // 60:02d}:{minuto % 60:02d}")
    a = time.perf_counter()
    v.tic()
    costes.append(1000 * (time.perf_counter() - a))
    if v.manual_hora is None or v.manual_hora["hora"] != f"{minuto // 60:02d}:{minuto % 60:02d}":
        ver(False, f"{minuto}: el fotograma siguiente no la lleva")
ver(True, "cada hora, en el fotograma siguiente")
costes.sort()
print(f"      un salto de 30 min: mediana {costes[len(costes) // 2]:.0f} ms, el peor {costes[-1]:.0f} ms")
manual.poner_tiempo("lluvia", "fuerte")
v.tic()
d = v.tiempo.ahora(time.time())
ver(bool(d) and d.get("lluvia") == 9, "el clima, también al momento")
manual.quitar()
v.tic()
ver(v.manual_hora is None, "volver a lo real, al momento")
print(f"\n{fallos} fallos", flush=True)
import os  # noqa: E402
os._exit(bool(fallos))
