#!/usr/bin/env python3
"""(L4) Quien vive en el campamento, los animales, el granizo y el polvo, por dentro: horarios, tiempo, andar sin saltos, la hamaca
vacía, los interruptores y que un fallo no tumbe la capa.

  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<carpeta temporal> python3 pruebas/l4_logica.py [reglas|capa]
"""
import datetime as dt
import math
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

AQUI = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(AQUI / "pruebas"), str(AQUI / "src")]
partes = sys.argv[1:] or ["reglas", "capa"]
sys.argv = [sys.argv[0]]
import numpy as np  # noqa: E402

import cielo as cl  # noqa: E402
import clima  # noqa: E402
import fauna  # noqa: E402
import generate as g  # noqa: E402
import manual  # noqa: E402
import menu_arbol  # noqa: E402
import persona  # noqa: E402

fallos = 0
Z = ZoneInfo("Europe/Madrid")
hora = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=Z).timestamp()  # noqa: E731


def ok(que, bien, extra=""):
    global fallos
    fallos += not bien
    print(("ok    " if bien else "FALLA ") + que + (f" · {extra}" if extra != "" else ""), flush=True)


def reglas():
    raso = dict(cubierto=0.1, lluvia=0, nieve=0, niebla=0, tormenta=False, viento=2, temp=18)
    es = {"13:59": None, "14:00": "cocina", "14:59": "cocina", "15:00": None, "16:30": "lee", "18:59": "lee", "19:15": None, "19:30": "toca",
          "20:59": "toca", "21:00": "cocina", "22:00": None, "23:00": "mira", "00:59": "mira", "01:00": None, "04:00": None}
    mal = {h: persona.toca(hora("2027-05-12 " + h), raso) for h, q in es.items() if persona.toca(hora("2027-05-12 " + h), raso) != q}
    ok("los horarios elegidos", not mal, mal or "")
    for nombre, cambio in (("lluvia", dict(lluvia=0.4)), ("nieve", dict(nieve=0.3)), ("tormenta", dict(tormenta=True)), ("granizo", dict(granizo=0.5))):
        ok(f"con {nombre}, en la hamaca", all(persona.toca(hora("2027-05-12 " + h), dict(raso, **cambio)) is None for h in ("14:30", "17:00", "20:00", "23:30")))
    ok("cubierto o con polvo no mira las estrellas", all(persona.toca(hora("2027-05-12 23:30"), dict(raso, **c)) is None for c in (dict(cubierto=0.9), dict(polvo=0.8))))
    ok("de madrugada (con sueño) duerme", persona.toca(hora("2027-05-12 00:30"), raso, 0.5) is None)
    for n in cl.ANIMALES:
        cuando = [(a, m) for a in range(-60, 71, 2) for m in range(1, 13) if fauna.su_hora(n, a, m)]
        alts, meses = {a for a, _ in cuando}, {m for _, m in cuando}
        bien = bool(cuando) and (max(alts) < 0 if n in ("zorro", "erizo") else min(alts) > -15 and max(alts) < 20)
        bien = bien and (meses.isdisjoint({12, 1, 2}) if n == "erizo" else len(meses) == 12)
        ok(f"{n}: a su hora", bien, f"Sol de {min(alts)}° a {max(alts)}°, {len(meses)} meses")
        ok(f"{n}: con tormenta, no; con buen tiempo, sí", cl.con_este_tiempo(n, dict(raso, tormenta=True)) == 0 and cl.con_este_tiempo(n, raso) == 1)
        ok(f"{n}: registrado", n in g.EVENTOS and n in cl.EVENTOS)
    ok("erizo: con frío, no", cl.con_este_tiempo("erizo", dict(raso, temp=2)) == 0)
    en_menu = {e[0] for grupo in menu_arbol.EVENTOS for e in grupo[2]}
    nuevos = [*cl.ANIMALES, "guitarra", "cocina", "lectura", "telescopio"]
    ok("en el menú", set(nuevos) <= en_menu, set(nuevos) - en_menu or "")
    ayuda = subprocess.run([str(AQUI / "bin/outer-evento"), "-h"], capture_output=True, text=True).stdout
    ok("en outer-evento", all(n in ayuda for n in nuevos))

    class C:
        cfg = {}
        leer = clima.Clima.leer
    base = dict(temp=5.0, codigo=96, lluvia=3.0, visib=30000.0)
    e = C().leer(base, 30)
    ok("tormenta con granizo (código 96): granizo, no nieve", e["granizo"] > 0 and e["nieve"] == 0 and e["tormenta"])
    ok("sin él, nada nuevo", C().leer(dict(temp=5.0, codigo=0, visib=3000.0), 30)["granizo"] == 0 == C().leer(dict(codigo=0, visib=3000.0), 30)["polvo"])
    for k in ("granizo", "polvo"):
        for i in manual.INTENSIDADES:
            ln = manual.linea_tiempo(dict(clima=k, intensidad=i))
            ok(f"clima a mano: {k} {i}", ln is not None and f"{k}=" in ln)

    import tiempo
    q = tiempo.Tiempo(dict(activo=True), None)
    url = tiempo.peticion_polvo(37.7796, -3.7849)
    ok("polvo real: se piden solo las coordenadas redondeadas y dust", url.split("?")[1] == "latitude=37.78&longitude=-3.78&current=dust", url)
    q.polvo = dict(ug=200.0, t=1000.0)
    ok("polvo real: se ve, y si el dato es viejo o está apagado, no", q.con_polvo({}, 1500.0)["polvo"] > 0.5 and "polvo" not in q.con_polvo({}, 1000.0 + 7 * 3600)
       and "polvo" not in tiempo.Tiempo.con_polvo(type("Q", (), dict(polvo=q.polvo, cfg=dict(polvo=False)))(), {}, 1500.0))
    ok("polvo real: un día normal, nada; más polvo, más ocre", tiempo.cuanto_polvo(40) == 0 < tiempo.cuanto_polvo(100) < tiempo.cuanto_polvo(300) == 1)


def capa():
    import restos
    import tiempo
    tiempo.ESTADO.mkdir(parents=True, exist_ok=True)
    tiempo.PRUEBA.write_text("10 0 0 5 270")
    restos.componer = lambda n, bg: bg
    png, fijo = cl.png_paso, {}
    cl.png_paso = lambda *a: fijo[a] if a in fijo else fijo.setdefault(a, png(*a))
    vv = restos.nueva()
    v, c, real = vv
    t = time.time() // g.SEGUNDOS_CICLO * g.SEGUNDOS_CICLO + 700
    ver = lambda t_, h: (setattr(v.plan[real], "eventos", evs), restos.foto(vv, t_, h))  # noqa: E731
    evs = []
    h = hora("2027-05-12 12:00")
    ver(t, h)
    ver(t + 1, h + 1)
    mu = v.mundos[real]
    p = mu.persona
    o = mu.vivos.obj[mu.vivos.indice["hamaca"]]
    ok("hay hamaca vacía", p.levanta)
    ok("a mediodía, en la hamaca", p.que is None and p.en_hamaca() and not o["sin_nadie"])
    # a mano: se levanta, anda sin saltos, toca y vuelve
    t += 2
    h += 2
    e = cl.EVENTOS["guitarra"](c, np.random.default_rng(1), t)
    e.forzado = True
    evs = [e]
    ant, salto, vistos, vacia = None, 0.0, set(), True
    paso = 0.25
    for i in range(int(11 / paso)):
        ver(t + i * paso, h + i * paso)
        vistos.add("anda" if p.viaje else p.que)
        if p.viaje:
            t0, pts, _, _ = p.viaje
            (x, y), _ = p.por(pts, (t + i * paso - t0) * persona.VELOCIDAD * c.k)
            if ant is not None:
                salto = max(salto, math.dist(ant, (x, y)))
            ant = (x, y)
            vacia = vacia and o["sin_nadie"]
    ok("se levanta, anda y toca", {"anda", "toca"} <= vistos, vistos)
    ok("anda sin saltos", 0 < salto <= persona.VELOCIDAD * c.k * paso * 1.05, f"{salto:.1f} px en {paso} s")
    ok("mientras, la hamaca vacía", vacia and o["sin_nadie"])
    t, h, evs = t + 12, h + 12, []
    ver(t, h)
    ok("al acabar, vuelve andando", p.viaje is not None and p.viaje[3] is None)
    for i in range(1, 60):
        ver(t + i * paso, h + i * paso)
        if p.viaje is None:
            break
    ok("y se tumba", p.que is None and not o["sin_nadie"], f"{i * paso:.1f} s")
    # a su hora ya está puesta, sin venir andando
    t += 100
    ver(t, hora("2027-05-12 21:30"))
    ok("a otra hora de golpe: ya cocinando", p.que == "cocina" and p.viaje is None)
    ver(t + 1, hora("2027-05-12 21:30") + 1)
    ok("y nadie más en el tronco", c.sin_visita)
    mu.cfg["persona"] = False
    ver(t + 100, hora("2027-05-12 21:30") + 100)
    ok("apagado en el menú: en la hamaca", p.que is None and not o["sin_nadie"])
    mu.cfg["persona"] = True
    levanta, p.levanta = p.levanta, False
    ver(t + 200, hora("2027-05-12 21:30") + 200)
    ok("sin hamaca.npz no se levanta", p.que is None and not o["sin_nadie"])
    p.levanta = levanta
    # los animales: cada uno se pinta y se va
    for n in cl.ANIMALES:
        t += 300
        e = cl.EVENTOS[n](c, np.random.default_rng(4), t)
        medio = len(fauna.sprites([e], t + e.dur / 2, mu.luz_figuras))
        pies = [s.y + s.arr.shape[0] * getattr(s, "escala", 1) for s in fauna.sprites([e], t + e.dur / 2, mu.luz_figuras)]
        xs = [s.x + s.arr.shape[1] / 2 for s in fauna.sprites([e], t + e.dur / 2, mu.luz_figuras)]
        flota = [round(float(c.cupula[int(min(max(x, 0), c.W - 1))]) - p_) for x, p_ in zip(xs, pies) if p_ < c.cupula[int(min(max(x, 0), c.W - 1))] - 4 * c.k]
        ok(f"{n}: con los pies en el suelo", not flota, flota or "")
        ok(f"{n}: se pinta y al acabar no queda nada", medio > 0 and not fauna.sprites([e], t + e.dur + 1, mu.luz_figuras), f"{medio} sprites")
    pl = v.plan[real]
    pl.fauna = True
    ver(t, hora("2027-05-12 23:30"))
    ok("la fauna se puede apagar", pl.fauna is True and (mu.cfg.__setitem__("fauna", False), ver(t + 1, hora("2027-05-12 23:30") + 1), pl.fauna)[2] is False)
    mu.cfg["fauna"] = True
    # el granizo se queda en el suelo un rato
    tiempo.PRUEBA.write_text(manual.linea_tiempo(dict(clima="granizo", intensidad="normal")))
    t += 100
    for i in range(3):
        ver(t + i, h + i)
    lleno = mu.clima.granizado
    tiempo.PRUEBA.write_text("10 0 0 5 270")
    for i in range(3, 10):
        ver(t + i * 2, h + i * 2)
    ok("el granizo cuaja y se va poco a poco", lleno > 0.6 and 0 < mu.clima.granizado < lleno, f"{lleno:.2f} → {mu.clima.granizado:.3f}")


for x in partes:
    globals()[x]()
print(f"{fallos} fallos")
import os  # noqa: E402
sys.stdout.flush()
os._exit(1 if fallos else 0)
