#!/usr/bin/env python3
"""(L5) Sombras de nubes, hierba, montaña y cúmulos, por dentro: cuándo salen, que se muevan sin saltos, que se apaguen y que un fallo no
tumbe la capa.   LD_PRELOAD=… XDG_STATE_HOME=<temporal> python3 pruebas/l5_logica.py"""
import datetime as dt
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402

import cielo as cl  # noqa: E402
import cielofisico as cf  # noqa: E402
import generate as g  # noqa: E402
import gpu  # noqa: E402
import nubes_reales as nr  # noqa: E402
import prado  # noqa: E402
import restos  # noqa: E402
import tiempo  # noqa: E402

fallos = 0


def ok(que, bien, extra=""):
    global fallos
    fallos += not bien
    print(("ok    " if bien else "FALLA ") + que + (f" · {extra}" if extra != "" else ""), flush=True)


tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
tiempo.PRUEBA.write_text("35 15 0 25 250 temp=8")
restos.componer = lambda n, bg: bg
png, fijo = cl.png_paso, {}
cl.png_paso = lambda *a: fijo[a] if a in fijo else fijo.setdefault(a, png(*a))
vv = restos.nueva()
v, c, real = vv
t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
hora = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=ZoneInfo("Europe/Madrid")).timestamp()  # noqa: E731
h = hora("2027-05-12 13:00")


def ver(seg, cuando=None):
    v.plan[real].eventos = []
    restos.foto(vv, t + seg, (cuando or h) + seg)


for i in range(3):
    ver(i * 0.5)
mu = v.mundos[real]
P = mu.prado
# las sombras
f = lambda *a: P.sombra(*a)[1]  # noqa: E731
ok("sombras: con Sol y nubes sueltas, sí", f(50, 0.35, 0.1, 0.4) > 0.3)
ok("sombras: despejado, cubierto, de noche o en un eclipse total, no", max(f(50, 0, 0, 0), f(50, 1, 1, 1), f(-5, 0.4, 0.1, 0.4), f(50, 0.4, 0.1, 0.4, 1.0)) < 0.003)
s0, o0 = list(P.som), P.ond
ver(2.0)
dx, dy = (np.array(P.som) - s0) / c.k
ok("sombras lentas con viento de 25 km/h", 0 < abs(dx) < 2.1 and 0 < abs(dy) < .84,
   f"{dx:.2f}, {dy:.2f} px en 1 s")
ok("las rachas de hierba, despacio (a 108 px/s parecían sombras de nubes corriendo)", 8 < abs(P.ond - o0) / c.k < 15, f"{abs(P.ond - o0) / c.k:.1f} px en 1 s")
ok("se pinta", bool(P.mueve))
if mu.lumbre:
    import prado_anual as anual

    camino = P.camino(mu)
    ok("el sendero reutiliza la tierra con la misma luz", camino and P.camino(mu)[0].arr is camino[0].arr)
    mu.cfg["sendero"] = False
    ok("ocultar el sendero deja el prado", not P.camino(mu) and P.sendero is None and bool(P.silvestre(mu)))
    mu.cfg["sendero"] = True
    ok("al recuperar el sendero se conserva el trazado", np.array_equal(P.camino(mu)[0].arr, camino[0].arr))

    pesos = [anual.mezcla(d) for d in range(1, 367)]
    ok("el prado cambia gradualmente y sigue en invierno al cambiar de año",
       pesos[0] == pesos[-1] == [(anual.INVIERNO, 1.)] and
       all(abs(sum(f for _, f in mezcla) - 1) < 1e-6 for mezcla in pesos) and
       all(abs(dict(a).get(i, 0) - dict(b).get(i, 0)) < .07
           for a, b in zip(pesos, pesos[1:]) for i in range(4)))
    ok("cada estación manual muestra su propia vegetación",
       all(anual.mezcla(d) == [(i, 1.)] for i, d in enumerate(anual.DIAS_MUESTRA)))
    original = mu.doy_prueba
    for i, d in enumerate(anual.DIAS_MUESTRA):
        mu.doy_prueba = d
        vista = P.silvestre(mu)
        ok(f"plantas de la estación {i}", any(s.arr is P.matas.bordes[i][0][2] for s in vista))
    mu.doy_prueba = original
    for opcion in ("prado_estacional", "flora", "estaciones"):
        mu.cfg[opcion] = False
        ok(f"sin {opcion} vuelve el prado fijo", any(s.arr is P.matas.bordes[anual.VERANO][0][2]
                                                    for s in P.silvestre(mu)))
        mu.cfg[opcion] = True
    matas = P.silvestre(mu)
    otra = P.silvestre(mu)
    ok("prado silvestre: reutiliza las texturas", bool(matas) and len(otra) == len(matas)
       and all(a.arr is b.arr for a, b in zip(matas, otra)))
    mecidas = [s for s in matas if s.bandas]
    ok("el viento solo dobla las puntas", bool(mecidas) and all(s.bandas[-1][-1] == 0 for s in mecidas))
    mu.cfg["hierba_viento"] = False
    ok("sin viento las espigas quedan quietas", not any(s.bandas for s in P.silvestre(mu)))
    mu.cfg["hierba_viento"] = True
    altura = mu.sa
    mu.sa = -12
    ok("de noche, ni matas ni cambios de desenfoque", not P.silvestre(mu) and P.primer_plano == 0)
    mu.sa = altura
    mu.cfg["prado_silvestre"] = False
    ok("el interruptor recupera Lumbre y libera las texturas", not P.silvestre(mu) and P.matas is None)
    mu.cfg["prado_silvestre"] = True
    ok("vuelve sin reiniciar", bool(P.silvestre(mu)))
s0 = list(P.som)
P.sprites(t + 3, mu, v.tiempo.ahora(t + 3), quieto=True)
ok("sin animación, quietas", P.som == s0 and not P.mueve)
if mu.lumbre:
    ok("modo quieto también en primer plano", not any(s.bandas for s in P.silvestre(mu)))
mu.cfg.update(sombras_nubes=False, hierba_viento=False)
ver(4.0)
ok("apagadas en el menú, nada", not P.mueve)
mu.cfg.update(sombras_nubes=True, hierba_viento=True)
pintar, P._pintar = P._pintar, lambda *a: 1 / 0
ver(5.0)
ok("si falla, la capa sigue y la pieza se apaga", not gpu.activa("prado") and not P.mueve)
gpu._estado["caidas"].discard("prado")
P._pintar = pintar
# la montaña
C = mu.clima
al = lambda temp: C.nieve_monte(t, dict(temp=temp, origen="prueba"))  # noqa: E731
C.de_verdad = False
ok("nieve: más baja cuanto más frío, y en verano no", al(-3) < al(6) < al(13) and al(27) is None, f"{al(-3):.0f}, {al(6):.0f}, {al(13):.0f} m")
C.de_verdad, C.temp_media, C.t_temp = True, None, None
a = C.nieve_monte(1000.0, dict(temp=10.0))
b = C.nieve_monte(1000.0 + 3600, dict(temp=0.0))
ok("nieve real: no sube y baja con la hora del día", a > b > a - 200, f"{a:.0f} → {b:.0f} m en una hora 10 °C más fría")
C.cfg = dict(C.cfg, **{"nieve_montaña": False})
ok("nieve: se puede apagar", C.nieve_monte(5000.0, dict(temp=-5)) is None)
ok("luz rasante: el Sol de la tarde da en la cara izquierda; el de la mañana, no", cf.lado_lejos(c, 5, 240) < -0.5 and cf.lado_lejos(c, 5, 100) > -0.5,
   f"{cf.lado_lejos(c, 5, 240):.2f} y {cf.lado_lejos(c, 5, 100):.2f}")
ok("la montaña, encontrada en el mapa", c._filas_monte is not None and c._filas_monte[1] - c._filas_monte[0] > 100, c._filas_monte)
# los cúmulos: las migas (trozos muy pequeños) y cuánta nube hay
N = mu.nubes_r


def migas():
    from scipy import ndimage  # (solo aquí)
    a_ = np.asarray(N._campos(0.0, 0.0, dict(bajas=0.4, medias=0.0, altas=0.0), 0.0)["bajas"][0], np.float32) > 0.05
    # (0,05: donde se separa del cielo; más arriba se cuentan los grumos de dentro de una nube, que no son migas)
    e, n = ndimage.label(a_[: int(N.h * 0.75)])
    return int((np.bincount(e.ravel())[1:] < 60).sum()), float(a_.mean())


con = migas()
cuerpo, nr.CUERPO = nr.CUERPO, 0.0
sin = migas()
nr.CUERPO = cuerpo
ok("cúmulos: menos de la mitad de migas y la misma nube", con[0] < sin[0] / 2 and 0.75 < con[1] / sin[1] < 1.3, f"{sin[0]} → {con[0]} migas; cubren {sin[1]:.3f} → {con[1]:.3f}")
print(f"{fallos} fallos")
import os  # noqa: E402
sys.stdout.flush()
os._exit(1 if fallos else 0)
