"""Modo manual (fase I): la hora y el clima que elijas desde el menú, sin caducidad.

Dos archivos en el estado, independientes (se combinan: cambiar la hora no quita la lluvia):
  manual_hora.json    {"momento": "dorada" | null, "hora": "HH:MM" | null, "fecha": "MM-DD" | null,
                       "modo": "congelada" | "corre", "desde": instante real en que se eligió}
  manual_tiempo.json  {"clima": "lluvia", "intensidad": "suave" | "normal" | "fuerte" | null}
No empiezan por «prueba_»: no caducan (caducar_pruebas) y siguen tras reiniciar, hasta «Volver a lo real». Las pruebas
sueltas de outer-evento (prueba_hora, prueba_tiempo, prueba_fecha) van por encima mientras duran.

Un momento con nombre (amanecer, hora dorada…) se calcula con la caché astronómica para la fecha que toque (vale en
cualquier estación); una fecha se lleva a su próxima vez desde el día en que se eligió (la caché cubre ~400 días).
"""

import datetime as dt
import json
import os
import sys
import time

import rutas

RUTA_HORA = rutas.ESTADO / "manual_hora.json"
RUTA_TIEMPO = rutas.ESTADO / "manual_tiempo.json"

# (clave, nombre, qué se ve, cómo se calcula): ("sol", grados, "sube"|"baja") · ("hora", HH, MM) · ("culmina",)
MOMENTOS = [
    ("madrugada", "Madrugada", "noche cerrada, 04:30", ("hora", 4, 30)),
    ("alba", "Alba", "el Sol a −6°: empieza a clarear", ("sol", -6.0, "sube")),
    ("amanecer", "Amanecer", "el Sol asoma", ("sol", 0.5, "sube")),
    ("manana", "Media mañana", "el Sol a 22°", ("sol", 22.0, "sube")),
    ("mediodia", "Mediodía", "el Sol en lo más alto", ("culmina",)),
    ("tarde", "Tarde", "el Sol a 18°, bajando", ("sol", 18.0, "baja")),
    ("dorada", "Hora dorada", "el Sol a 6°: luz cálida, sombras largas", ("sol", 6.0, "baja")),
    ("atardecer", "Atardecer", "el Sol se pone", ("sol", 0.5, "baja")),
    ("azul", "Hora azul", "el Sol a −5°", ("sol", -5.0, "baja")),
    ("anochecer", "Anochecer", "el Sol a −12°: las primeras estrellas", ("sol", -12.0, "baja")),
    ("noche", "Noche", "23:30", ("hora", 23, 30)),
]
NOMBRE_MOMENTO = {k: n for k, n, _, _ in MOMENTOS}

# Climas: «bajas medias altas viento dirección clave=valor…» (como prueba_tiempo; ver tiempo.py). Con intensidad, un
# dict; sin ella, una línea. HORA_MUESTRA: a qué momento se ve mejor (para su miniatura).
CLIMAS = [
    ("despejado", "Despejado", "cielo limpio, casi sin viento", "0 0 0 5 250"),
    ("pocas", "Unas nubes", "nubes sueltas", "15 8 6 8 250"),
    ("medias", "Nubes a medias", "nubes por capas y claros", "30 30 25 12 250"),
    ("cubierto", "Cubierto", "gris; el Sol no se ve", "95 80 40 15 250 codigo=3"),
    ("lluvia", "Lluvia", "se oye si el sonido está puesto",
     {"suave": "80 60 30 12 250 lluvia=0.6 codigo=61", "normal": "85 70 30 20 250 lluvia=3 codigo=63",
      "fuerte": "95 85 40 28 250 lluvia=9 codigo=65"}),
    ("tormenta", "Tormenta", "rayos (y trueno con sonido)", "95 85 40 35 250 lluvia=9 codigo=95 rachas=60"),
    ("granizo", "Granizo", "rebota y deja el suelo blanco un rato",
     {"suave": "85 70 30 20 250 lluvia=1 codigo=96 granizo=0.35 temp=13", "normal": "95 85 40 25 250 lluvia=3 codigo=96 granizo=0.7 temp=12",
      "fuerte": "95 85 40 35 250 lluvia=5 codigo=99 granizo=1 temp=11 rachas=60"}),
    ("nieve", "Nieve", "copos; el suelo se va cubriendo",
     {"suave": "80 60 30 6 0 nieve=0.4 codigo=71 temp=-1", "normal": "85 70 30 10 0 nieve=1.2 codigo=73 temp=-1",
      "fuerte": "95 85 40 18 0 nieve=3 codigo=75 temp=-3"}),
    ("niebla", "Niebla", "baja; la hoguera la ilumina de noche",
     {"suave": "90 20 0 3 250 visib=900 codigo=45", "normal": "100 20 0 3 250 visib=250 codigo=45",
      "fuerte": "100 30 0 2 250 visib=60 codigo=45"}),
    ("escarcha", "Escarcha", "el suelo blanco de noche y por la mañana", "0 0 0 3 250 temp=-3"),
    ("calor", "Calor", "calima junto al horizonte (con el Sol alto)", "0 0 10 8 250 temp=38"),
    ("polvo", "Polvo del Sáhara", "calima fuerte: el cielo ocre y el Sol pálido",
     {"suave": "5 5 15 15 170 polvo=0.7 temp=24", "normal": "5 10 20 22 170 polvo=0.85 temp=26", "fuerte": "5 10 20 30 170 polvo=1 temp=28"}),
    ("viento", "Viento fuerte", "los árboles y la hamaca se mecen",
     {"suave": "15 10 5 25 270 rachas=40", "normal": "20 20 10 45 270 rachas=75", "fuerte": "25 20 10 60 270 rachas=95"}),
    ("cirros", "Cirros", "el halo de 22° alrededor del Sol o de la Luna", "0 0 85 10 250"),
]
NOMBRE_CLIMA = {k: n for k, n, _, _ in CLIMAS}
INTENSIDADES = ("suave", "normal", "fuerte")
HORA_MUESTRA = {"escarcha": "alba", "tormenta": "atardecer", "niebla": "manana", "nieve": "manana", "calor": "mediodia",
                "cirros": "mediodia", "polvo": "mediodia"}  # los demás, a media mañana


# ─────────────────────────── leer y guardar ───────────────────────────


def _leer(ruta):
    try:
        d = json.loads(ruta.read_text())
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _guardar(ruta, d):
    rutas.ESTADO.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False))
    os.replace(tmp, ruta)


def leer_hora():
    d = _leer(RUTA_HORA)
    if not d or not (d.get("momento") in NOMBRE_MOMENTO or _hhmm(d.get("hora"))):
        return None
    return d


def leer_tiempo():
    d = _leer(RUTA_TIEMPO)
    return d if d and d.get("clima") in NOMBRE_CLIMA else None


def marca():
    """Cambia en cuanto se elige otra hora u otro clima: la capa la mira en cada fotograma (dos stat) y lo aplica al momento,
    para que el fondo siga a la barra del día mientras se arrastra."""
    out = []
    for r in (RUTA_HORA, RUTA_TIEMPO):
        try:
            out.append(os.stat(r).st_mtime_ns)
        except OSError:
            out.append(0)
    return tuple(out)


def _ahora():
    return time.clock_gettime(time.CLOCK_REALTIME)  # el reloj del sistema (las pruebas cambian time.time)


def poner_hora(momento=None, hora=None, fecha=None, modo=None, mantener=True):
    """Cambia lo que se pide y conserva lo demás (si mantener): elegir otra hora deja la fecha y el modo."""
    d = (leer_hora() or {}) if mantener else {}
    if momento is not None or hora is not None:
        d["momento"], d["hora"] = (momento, None) if momento else (None, hora)
    if fecha is not None:
        d.pop("anio", None)
        d["fecha"] = None if fecha == "hoy" else fecha
    if modo is not None:
        d["modo"] = modo
    if d.pop("solo_fecha", None) and (momento is not None or hora is not None) and modo is None:
        d["modo"] = "congelada"  # (elegir una hora la deja quieta, como siempre)
    d.setdefault("modo", "congelada")
    d.setdefault("fecha", None)
    if not (d.get("momento") or d.get("hora")):  # solo la fecha o el modo: a la hora real de ahora
        d["hora"] = time.strftime("%H:%M", time.localtime(_ahora()))
    d["desde"] = _ahora()  # corriendo: desde ahora
    d.pop("base", None)
    d["base"] = base(d)[1]  # para el menú (que no carga numpy): la hora que sale, sin el reloj que corre
    _guardar(RUTA_HORA, d)
    return d


def fecha_luna_roja():
    """Una totalidad visible dentro del encuadre. Está en la ventana extra de astro.npz."""
    try:
        eventos = json.loads(rutas.ASTRO_JSON.read_text())["eventos"]
        return next((dt.datetime.fromtimestamp(e["muestra"]) for e in eventos if e.get("muestra")), None)
    except (OSError, KeyError, ValueError):
        return None


def poner_luna_roja():
    fecha = fecha_luna_roja()
    if not fecha:
        return None
    d = dict(hora=fecha.strftime("%H:%M"), fecha=fecha.strftime("%m-%d"), anio=fecha.year,
             modo="congelada", desde=_ahora(), base=fecha.timestamp())
    _guardar(RUTA_HORA, d)
    for prueba in ("prueba_hora", "prueba_fecha"):
        (rutas.ESTADO / prueba).unlink(missing_ok=True)
    return d


def poner_fecha(f):
    """(K4) Solo la fecha, desde el menú: si no había una hora elegida, el reloj sigue corriendo con la de ahora (y «hoy»
    vuelve a lo real)."""
    h = leer_hora()
    if h and not h.get("solo_fecha"):
        return poner_hora(fecha=f)
    if f == "hoy":
        quitar("hora")
        return None
    d = poner_hora(hora=time.strftime("%H:%M", time.localtime(_ahora())), fecha=f, modo="corre", mantener=False)
    d["solo_fecha"] = True
    _guardar(RUTA_HORA, d)
    return d


def _quitar_claro():
    """Elegir otro clima (o volver a lo real) quita el claro que se hubiera abierto para un evento (tiempo.CLARO)."""
    try:
        (rutas.ESTADO / "claro").unlink()
    except OSError:
        pass


def poner_tiempo(clima, intensidad=None):
    _quitar_claro()
    _guardar(RUTA_TIEMPO, {"clima": clima, "intensidad": intensidad})


def quitar(que="ambos"):
    """Volver a lo real: «hora», «tiempo» o «ambos»."""
    for q, r in (("hora", RUTA_HORA), ("tiempo", RUTA_TIEMPO)):
        if que in (q, "ambos"):
            try:
                r.unlink()
            except OSError:
                pass
            if q == "tiempo":
                _quitar_claro()


# ─────────────────────────── cálculo ───────────────────────────


def _hhmm(s):
    try:
        hh, mm = map(int, str(s).split(":"))
        return (hh, mm) if 0 <= hh < 24 and 0 <= mm < 60 else None
    except (ValueError, AttributeError):
        return None


def fecha_valida(s):
    try:
        mm, dd = map(int, str(s).split("-"))
        dt.date(2028, mm, dd)  # (bisiesto: vale el 29-02)
        return f"{mm:02d}-{dd:02d}"
    except (ValueError, AttributeError):
        return None


_SOL = {}
_SIN_SOL = {}  # {día: fecha del archivo cuando no lo cubría}: hasta que cambie no se vuelve a abrir


def _sol_del_dia(dia):
    """(instantes, altura del Sol) de ese día local, de la caché astronómica (cada 10 min). None si no lo cubre."""
    if dia in _SOL:
        return _SOL[dia]
    try:
        fecha = os.stat(rutas.ASTRO_NPZ).st_mtime
    except OSError:
        fecha = None
    if dia in _SIN_SOL and _SIN_SOL[dia] == fecha:
        return None
    if len(_SIN_SOL) > 32:
        _SIN_SOL.clear()
    _SIN_SOL[dia] = fecha
    import numpy as np
    try:
        d = np.load(rutas.ASTRO_NPZ)
        t0, paso, alt = float(d["t0"]), float(d["paso"]), d["sol_alt"]
        n = int(d.get("normales", len(alt)))
        if "extra" in d and dt.datetime.combine(dia, dt.time()).timestamp() >= float(d["extra"]):
            t0, alt = float(d["extra"]), alt[n:]
        else:
            alt = alt[:n]
    except (OSError, KeyError, ValueError):
        return None
    ini = dt.datetime.combine(dia, dt.time(0)).timestamp()
    i0, i1 = int((ini - t0) // paso), int((ini + 86400 - t0) // paso) + 1
    if i0 < 0 or i1 > len(alt):
        return None
    r = (t0 + np.arange(i0, i1) * paso, np.asarray(alt[i0:i1], float))
    if len(_SOL) > 32:
        _SOL.clear()
    _SOL[dia] = r
    _SIN_SOL.pop(dia, None)
    return r


def hora_de_momento(momento, dia):
    """(HH, MM) del momento ese día (con el Sol real del lugar)."""
    como = next((m[3] for m in MOMENTOS if m[0] == momento), None)
    if como is None:
        return None
    if como[0] == "hora":
        return como[1], como[2]
    s = _sol_del_dia(dia)
    respaldo = {"culmina": (14, 0)}.get(como[0])
    if s is None:  # sin caché: unas horas razonables
        respaldo = respaldo or {"alba": (7, 30), "amanecer": (8, 15), "manana": (11, 0), "tarde": (16, 30), "dorada": (17, 45),
                                "atardecer": (18, 30), "azul": (18, 50), "anochecer": (19, 30)}.get(momento, (12, 0))
        return respaldo
    import numpy as np
    ts, alt = s
    if como[0] == "culmina":
        i = int(np.argmax(alt))
        t = ts[i]
    else:
        objetivo, sentido = como[1], como[2]
        i_max = int(np.argmax(alt))
        if sentido == "sube":
            seg_t, seg_a = ts[: i_max + 1], alt[: i_max + 1]
        else:
            seg_t, seg_a = ts[i_max:], alt[i_max:]
        cruza = np.nonzero(np.diff(np.sign(seg_a - objetivo)))[0]
        if len(cruza) == 0:  # el Sol no llega ahí ese día (en invierno, 22° casi a mediodía): lo más cerca
            j = int(np.argmin(np.abs(seg_a - objetivo)))
            t = seg_t[j]
        else:
            j = int(cruza[0] if sentido == "sube" else cruza[-1])
            a0, a1 = seg_a[j], seg_a[j + 1]
            f = (objetivo - a0) / (a1 - a0) if a1 != a0 else 0.0
            t = seg_t[j] + f * (seg_t[j + 1] - seg_t[j])
    lt = time.localtime(float(t))
    return lt.tm_hour, lt.tm_min


def dia_base(d, hoy=None):
    """El día de la hora manual: la fecha elegida (su próxima vez desde el día en que se eligió, si corre; desde hoy, si
    está congelada) o, sin fecha, ese mismo día."""
    hoy = hoy or dt.date.fromtimestamp(_ahora())
    desde = dt.date.fromtimestamp(float(d.get("desde", _ahora()))) if d.get("modo") == "corre" else hoy
    f = fecha_valida(d.get("fecha")) if d.get("fecha") else None
    if not f:
        return desde
    import cielo
    mm, dd = map(int, f.split("-"))
    return dt.date(d["anio"], mm, dd) if d.get("anio") else cielo.proxima_fecha(mm, dd, desde)


_BASE = {}


def base(d):
    """(día, instante Unix) de la hora manual d sin el reloj que corre. En caché: la capa la pide varias veces por
    fotograma, y solo cambia con el archivo o con el día."""
    dia = dia_base(d)
    k = (json.dumps(d, sort_keys=True), dia)
    if k not in _BASE:
        hm = hora_de_momento(d["momento"], dia) if d.get("momento") else _hhmm(d.get("hora"))
        hm = hm or (12, 0)
        b = dt.datetime.combine(dia, dt.time(*hm)).timestamp()
        if d.get("momento") and dia in _SIN_SOL:  # (la hora de respaldo: en cuanto haya caché astronómica, la buena)
            return dia, b
        if len(_BASE) > 16:
            _BASE.clear()
        _BASE[k] = b
    return dia, _BASE[k]


def hora_astro(t_real, d):
    """El instante (Unix) que ve el cielo con la hora manual d, siendo t_real el reloj de verdad."""
    _, base_ = base(d)
    if d.get("modo") == "corre":
        return base_ + max(0.0, t_real - float(d.get("desde", t_real)))
    return base_


def fecha_calendario(d, t_real=None):
    """«MM-DD» del día que ve el cielo, para el calendario (fechas especiales, lluvias de estrellas, temporada) si la
    hora manual lleva fecha; None si no (entonces manda el reloj)."""
    if not d or not d.get("fecha"):
        return None
    return time.strftime("%m-%d", time.localtime(hora_astro(_ahora() if t_real is None else t_real, d)))


def linea_tiempo(d):
    """La línea de tiempo (formato de prueba_tiempo) del clima manual d."""
    c = next((x for x in CLIMAS if x[0] == d.get("clima")), None)
    if c is None:
        return None
    lineas = c[3]
    if isinstance(lineas, dict):
        return lineas.get(d.get("intensidad") or "normal", lineas["normal"])
    return lineas


def texto_hora(d, t_real=None):
    """«Hora dorada (17:42) · 21 jun · congelada»."""
    t_real = _ahora() if t_real is None else t_real
    ta = hora_astro(t_real, d)
    hh = time.strftime("%H:%M", time.localtime(ta))
    quien = f"{NOMBRE_MOMENTO[d['momento']]} ({hh})" if d.get("momento") else hh
    partes = [quien]
    if d.get("fecha"):
        lt = time.localtime(ta)
        partes.append(f"{lt.tm_mday} {MESES[lt.tm_mon - 1]}" + (f" {lt.tm_year}" if d.get("anio") else ""))
    partes.append("el reloj corre" if d.get("modo") == "corre" else "congelada")
    return " · ".join(partes)


def texto_tiempo(d):
    n = NOMBRE_CLIMA.get(d.get("clima"), "?")
    c = next((x for x in CLIMAS if x[0] == d.get("clima")), None)
    if c and isinstance(c[3], dict) and d.get("intensidad") and d["intensidad"] != "normal":
        n += f" {d['intensidad']}"
    return n


MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def texto_rapido(d, t_real=None):
    """Como texto_hora, pero sin numpy (para el menú, que abre al instante): con la hora guardada al elegirla."""
    if d.get("base") is None:
        return texto_hora(d, t_real)
    t_real = _ahora() if t_real is None else t_real
    ta = float(d["base"]) + (max(0.0, t_real - float(d.get("desde", t_real))) if d.get("modo") == "corre" else 0.0)
    hh = time.strftime("%H:%M", time.localtime(ta))
    partes = [f"{NOMBRE_MOMENTO[d['momento']]} ({hh})" if d.get("momento") in NOMBRE_MOMENTO else hh]
    if d.get("fecha"):
        lt = time.localtime(ta)
        partes.append(f"{lt.tm_mday} {MESES[lt.tm_mon - 1]}" + (f" {lt.tm_year}" if d.get("anio") else ""))
    partes.append("el reloj corre" if d.get("modo") == "corre" else "congelada")
    return " · ".join(partes)


def resumen():
    """«19:42 · congelada · lluvia fuerte», o None si todo es lo real."""
    h, ti = leer_hora(), leer_tiempo()
    partes = ([texto_rapido(h)] if h else []) + ([texto_tiempo(ti).lower()] if ti else [])
    return " · ".join(partes) or None


# ─────────────────────────── órdenes (outer-evento --manual …) ───────────────────────────

AYUDA = """Uso: outer-evento --manual ORDEN…   (la hora y el clima a tu gusto, sin caducidad, hasta «real»)
  hora MOMENTO|HH:MM      momentos: {momentos}
  fecha MM-DD|hoy         otra fecha (estación, fecha especial); se lleva a su próxima vez
  modo congelada|corre    la hora quieta o el reloj corriendo desde la elegida
  tiempo CLIMA [suave|normal|fuerte]   climas: {climas}
  real [hora|tiempo|ambos]   volver a lo de verdad (por defecto, ambos)
  estado                  lo que hay puesto
Una prueba suelta (--hora, --tiempo, --fecha) va por encima mientras dura (3 h)."""


def main(args):
    ayuda = AYUDA.format(momentos=" ".join(k for k, *_ in MOMENTOS), climas=" ".join(k for k, *_ in CLIMAS))
    if not args or args[0] in ("-h", "--help"):
        print(ayuda)
        return 0 if args else 1
    orden, resto = args[0], args[1:]
    if orden == "luna-roja" and not resto:
        d = poner_luna_roja()
        if not d:
            print("Falta una totalidad en la caché. Regenera con python src/astro.py --calcular", file=sys.stderr)
            return 1
        print(f"Luna roja · {texto_hora(d)} · salir con --manual real hora")
    elif orden == "hora" and len(resto) == 1:
        v = resto[0]
        if v in NOMBRE_MOMENTO:
            d = poner_hora(momento=v)
        elif _hhmm(v):
            d = poner_hora(hora="%02d:%02d" % _hhmm(v))
        else:
            print(f"hora: un momento ({' '.join(NOMBRE_MOMENTO)}) o HH:MM", file=sys.stderr)
            return 1
        print(f"hora manual: {texto_hora(d)} (en ~3 s)")
    elif orden == "fecha" and len(resto) == 1:
        f = "hoy" if resto[0] == "hoy" else fecha_valida(resto[0])
        if not f:
            print("fecha: MM-DD (p. ej. 06-21) o hoy", file=sys.stderr)
            return 1
        d = poner_hora(fecha=f)
        print(f"hora manual: {texto_hora(d)} (en ~3 s)")
    elif orden == "modo" and len(resto) == 1 and resto[0] in ("congelada", "corre"):
        d = poner_hora(modo=resto[0])
        print(f"hora manual: {texto_hora(d)} (en ~3 s)")
    elif orden == "tiempo" and resto and resto[0] in NOMBRE_CLIMA and (len(resto) == 1 or resto[1] in INTENSIDADES):
        poner_tiempo(resto[0], resto[1] if len(resto) > 1 else None)
        print(f"clima manual: {texto_tiempo(leer_tiempo())} (en ~3 s)")
    elif orden == "real" and len(resto) <= 1 and (not resto or resto[0] in ("hora", "tiempo", "ambos")):
        quitar(resto[0] if resto else "ambos")
        print({"hora": "hora: la real", "tiempo": "tiempo: el real"}.get(resto[0] if resto else "", "todo real: hora y tiempo")
              + " (en ~3 s)")
    elif orden == "estado" and not resto:
        print(resumen() or "todo real (sin hora ni clima manual)")
    else:
        print(ayuda, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

