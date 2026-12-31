#!/usr/bin/env python3
"""Fase J (J4): qué eventos salen solos con cada tiempo y a cada hora. Hace correr el planificador (sin dibujar) miles de
horas simuladas y cuenta; comprueba que no salga lo que no pega.

  XDG_STATE_HOME=$(mktemp -d) OUTER_FRAMES=…/frames_k63 python3 pruebas/j_coherencia.py
"""
import collections
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI / "src"))
import numpy as np  # noqa: E402

import avisos  # noqa: E402
import cielo as cl  # noqa: E402
import fisica  # noqa: E402,F401
import agujero  # noqa: E402,F401
import temporada_eventos as te  # noqa: E402

BIEN = dict(cubierto=0.0, lluvia=0.0, nieve=0.0, niebla=0.0, tormenta=False, viento=2.0, temp=18.0, suelo_nevado=0.0)
TIEMPOS = {"despejado": {}, "a medias": dict(cubierto=0.4), "cubierto": dict(cubierto=0.95), "lluvia": dict(cubierto=0.9, lluvia=0.5),
           "tormenta": dict(cubierto=1.0, lluvia=0.9, tormenta=True, viento=12.0), "nieve": dict(cubierto=0.9, nieve=0.5, temp=0, suelo_nevado=0.8),
           "niebla": dict(niebla=0.8, cubierto=0.3), "vendaval": dict(viento=20.0)}
SOLES = {"día": 30.0, "crepúsculo": -8.0, "noche": -40.0}
PROHIBIDO = {"cubierto": {"fugaz", "satelite", "lluvia", "cometa", "aurora", "cme", "llamarada"}, "lluvia": {"fugaz", "satelite", "pajaros", "cometa"},
             "tormenta": {"nave", "pajaros", "fugaz", "bolido"}, "nieve": {"pajaros", "satelite"}, "niebla": {"fugaz", "bolido", "nave"},
             "vendaval": {"pajaros"}}


class Ev:  # en vez de construir el evento de verdad (dibuja cosas)
    def __init__(self, nombre, t):
        self.nombre, self.t0, self.dur = nombre, t, 30.0
        self.grande = cl.g.EVENTOS[nombre].get("grande", False)

    def fin(self):
        return self.t0 + self.dur


class C:
    def actividad(self, tc):
        return 1.0


def main():
    fallos = 0
    for sol_n, sol in SOLES.items():
        for tn, extra in TIEMPOS.items():
            p = cl.Planificador(C(), None, np.random.default_rng(5))
            p.sol_alt, p.tiempo = sol, {**BIEN, **extra}
            cuenta = collections.Counter()

            def empezar(nombre, t, p=p, cuenta=cuenta):
                ev = Ev(nombre, t)
                p.eventos.append(ev)
                p.ultimo[nombre] = t
                cuenta[nombre] += 1
                if nombre == "cme":
                    p.aurora_en = t + 240
                return ev
            p.empezar = empezar
            for i in range(120 * 360):  # 120 h a pasos de 10 s
                p.actualizar(1.8e9 + i * 10.0)
            mal = set(cuenta) & PROHIBIDO.get(tn, set())
            if sol > 0:
                mal |= set(cuenta) & {"fugaz", "satelite", "lluvia", "cometa", "aurora", "sonda", "disrupcion"}
            if sol < -24:
                mal |= set(cuenta) & {"satelite"}
            fallos += bool(mal)
            print(f"{sol_n:<11}{tn:<10}", " ".join(f"{n}:{c}" for n, c in sorted(cuenta.items())), "  ← MAL: " + ", ".join(mal) if mal else "")
    print("\nCelebraciones y temporada que no salen:")
    nombres = sorted({n for l_ in te.POR_TEMPORADA.values() for n, _ in l_})
    for tn, extra in TIEMPOS.items():
        tt = {**BIEN, **extra}
        print(f"  {tn:<10} noche: {sorted(avisos.celebraciones_que_no(tt, -40))} · temporada: {[n for n in nombres if cl.con_este_tiempo(n, tt) <= 0]}")
    print("  de día:", sorted(avisos.celebraciones_que_no(BIEN, 30)))
    rng = np.random.default_rng(1)
    for _ in range(2000):  # nunca sale una de las que no (y siempre sale alguna)
        n = avisos.elegir_celebracion(rng, None, False, 1, avisos.celebraciones_que_no(BIEN, 30))
        if n in avisos.celebraciones_que_no(BIEN, 30):
            fallos += 1
    print(f"\n{fallos} fallos")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
