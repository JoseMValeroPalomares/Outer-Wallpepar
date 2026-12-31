#!/usr/bin/env python3
"""K6.5: la lógica de las constelaciones que se dibujan solas (sin mirar las fotos). Con fotogramas con estrellas reales:

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=$(mktemp -d) OUTER_FRAMES=…/frames_k63 \
      python3 pruebas/k65_logica.py
"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402

import restos  # noqa: E402
import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import cielo_vivo as cv  # noqa: E402
import constelacion_viva as cvv  # noqa: E402
import generate as g  # noqa: E402

cf.EN_HILO = False
Z = ZoneInfo("Europe/Madrid")
fallos = 0


def mal(cond, texto):
    global fallos
    fallos += not cond
    print(("ok  " if cond else "MAL ") + texto, flush=True)


def dibujos(v, real, t):
    return [e for e in v.plan[real].eventos if isinstance(e, cvv.Dibujo) and e.t0 <= t <= e.fin()]


def main():
    import tiempo as tiempo_
    tiempo_.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo_.PRUEBA.write_text("0 0 0 5 250")
    v, c, real = restos.nueva()
    del v.constelaciones_solas  # (restos.nueva las apaga: aquí se prueban)
    # el próximo 14 de diciembre (la caché astronómica empieza ayer: el pasado sale de noche), el cielo para el que se
    # escribió: a las 22:00, Orión a la vista y Escorpio bajo el horizonte
    hoy = dt.date.today()
    fecha = dt.date(hoy.year + (hoy >= dt.date(hoy.year, 12, 13)), 12, 14)
    noche = dt.datetime.combine(fecha, dt.time(22, 0), Z).timestamp()
    dia = dt.datetime.combine(fecha, dt.time(13, 0), Z).timestamp()
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    restos.foto((v, c, real), t, noche)
    viv = v.vivas(real)
    mal(viv is not None and viv.cielo is not None, "hay constelaciones vivas (con estrellas reales)")
    # 1. lanzada a mano, con nombre (como el menú)
    (cv.ESTADO / "forzar").write_text("constelacion=Orión\n")
    restos.foto((v, c, real), t + 1, noche + 1)
    d = dibujos(v, real, t + 1)
    mal(len(d) == 1 and d[0].f.nombre == "Orión" and d[0].nocturno == 0.0, "forzada «Orión» se dibuja (también de día)")
    mal(d and d[0].grande, "es grande (nada grande a la vez)")
    # 2. una que no se ve ahora: no
    (cv.ESTADO / "forzar").write_text("constelacion=Escorpio\n")
    restos.foto((v, c, real), t + 2, noche + 2)
    mal(all(e.f.nombre != "Escorpio" for e in dibujos(v, real, t + 2)), "forzada «Escorpio» (bajo el horizonte): no")
    # 3. sola, de noche, cuando le toca (y no mientras hay otra)
    v.plan[real].eventos = []
    restos.foto((v, c, real), t + 3, noche + 3)
    viv.proxima = t + 3.5
    restos.foto((v, c, real), t + 4, noche + 4)
    d = dibujos(v, real, t + 4)
    mal(len(d) == 1, f"sale sola de noche cuando le toca ({d[0].f.nombre if d else '—'})")
    ult = d[0].f.nombre if d else None
    pr = viv.proxima - (t + 4)
    a, b = cvv.AJUSTES["cada_min"]
    mal(a * 60 - 1 <= pr <= b * 60 + 1, f"la siguiente, en {pr / 60:.1f} min (entre {a} y {b})")
    # 4. no repite la última ni una reciente
    rng = np.random.default_rng(3)
    elegidas = {viv.elegir(c.t_cielo, rng, t=t + 10) for _ in range(40)}
    mal(ult not in elegidas, f"no repite la última ({ult}): {sorted(x for x in elegidas if x)}")
    # 5. de día, no sale sola
    v.plan[real].eventos = []
    restos.foto((v, c, real), t + 30, dia)
    viv.proxima = t + 30.5
    restos.foto((v, c, real), t + 31, dia + 1)
    mal(not dibujos(v, real, t + 31), "de día no sale sola")
    # 6. contemplando: antes de «Párate a mirar», sí; cuando va a salir o está, no
    import mensajes
    T0 = mensajes.ajuste("estrellas_tras_min") * 60
    for desde, espera in ((60.0, True), (T0 - 20, False), (T0 + 30, False)):
        v.plan[real].eventos = []
        viv.recientes = []
        tt = t + 100 + desde
        restos.foto((v, c, real), tt, noche + 100)
        viv.t_ant = tt
        v.nivel_contemplacion = lambda t_, d_=desde: (setattr(v, "cont_inicio", t_ - d_), 1.0)[1]
        viv.proxima = tt + 0.5
        restos.foto((v, c, real), tt + 1, noche + 101)
        sale = bool(dibujos(v, real, tt + 1))
        mal(sale == espera, f"contemplando {desde:.0f} s: {'sale' if sale else 'no sale'}")
    # 7. con nubes delante, no elige las tapadas
    v.nivel_contemplacion = lambda t_: (setattr(v, "cont_inicio", None), 0.0)[1]
    lista = viv.cielo.visibles(c.t_cielo, nubes=True)
    mal(len(lista) >= 3, f"se ven {len(lista)}: {', '.join(n for n, *_ in lista)}")
    c.nubes_tapa = lambda xs, ys: np.ones(np.shape(xs), np.float32)
    mal(viv.elegir(c.t_cielo, rng, t=t + 10) is None, "todo cubierto: ninguna")
    # 8. el estado para el menú
    est = v.lista_constelaciones(t)
    mal(isinstance(est, list) and all(len(r) == 3 for r in est), f"estado.json: {est}")
    print(f"{fallos} fallos")
    return fallos


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
