#!/usr/bin/env python3
"""outer-mando (L1): se mueven sus controles por código y se mira lo que queda escrito en un estado temporal. La ventana sale unos
segundos sin coger el teclado ni el ratón; nada toca el fondo de verdad (las órdenes a otros programas se apuntan, no se lanzan).
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so python3 pruebas/mando.py [CARPETA para las capturas]"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
real = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "outer-wallpaper"
tmp = tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"] = tmp.name
os.environ["AMBIENTE_MUDO"] = "1"
E = Path(tmp.name) / "outer-wallpaper"
E.mkdir()
(E / "ajustes.json").write_text('{"contemplacion": {"sonido": true}}')
if (real / "menu").exists():
    (E / "menu").symlink_to(real / "menu")
shutil.copy(real / "disposicion", E) if (real / "disposicion").exists() else None
sys.path.insert(0, str(AQUI / "src"))
import mando as ma  # noqa: E402
import manual  # noqa: E402

fallos, llamadas = 0, []


def ver(ok, que):
    global fallos
    fallos += not ok
    print("ok  " if ok else "MAL ", que, flush=True)


cmd_de_verdad = ma.m.cmd
ma.m.cmd = lambda *a, **k: (cmd_de_verdad(*a) if a[:2] == ("outer-fecha", "list") else (llamadas.append(a), "hecho")[1])
ma.m.avisar = lambda t: None
correr = ma.subprocess.run


def run(a, **k):
    if a[0] in ("hyprctl", "systemctl", "rofi"):
        return llamadas.append(tuple(a))
    return correr(a, **k)


ma.subprocess.run = run
sal = Path(sys.argv[1]) if len(sys.argv) > 1 else None
w = ma.Mando("prueba")
Gdk = w.Gdk
nada = Gdk.ModifierType(0)


def foto(n):
    if sal:
        fin_ = time.monotonic() + 0.3  # (que GTK pinte lo que se acaba de cambiar)
        while time.monotonic() < fin_:
            w.GLib.MainContext.default().iteration(False)
        w.captura(sal / f"mando_{n}.png")


def aj(clave):
    s, k = clave.split(".")
    return json.loads((E / "ajustes.json").read_text()).get(s, {}).get(k)


def arrastrar():
    ancho = w.barra.get_width()
    t0 = time.perf_counter()
    w.arrastrar(ancho * 0.5)
    w.arrastrar(ancho * 0.6)
    ver(manual.leer_hora() is None and w.minuto == 864, "arrastrando: 14:24 en el panel, y se guarda en seguida")
    w.guardar_hora() if not w.pend_hora else None
    w.arrastrar(ancho * 0.62, soltar=True)
    h = manual.leer_hora()
    ver(h["hora"] == "14:53" and h["modo"] == "congelada" and not w.pend_hora, f"al soltar, 14:53 y quieta ({h['hora']}; {1000 * (time.perf_counter() - t0):.0f} ms)")
    ocaso = next(k[2] * 60 + k[3] for k in w.dia.momentos if k[0] == "atardecer")
    w.arrastrar(ancho * (ocaso + 4) / 1440, soltar=True)
    ver(manual.leer_hora()["momento"] == "atardecer", "cerca del atardecer, se queda con el momento")
    foto("atardecer")
    w.tecla_dia(None, Gdk.KEY_Right, 0, Gdk.ModifierType.SHIFT_MASK)
    ver(manual.leer_hora()["hora"] == f"{(ocaso + 1) // 60:02d}:{(ocaso + 1) % 60:02d}", "Mayús+→: un minuto más")
    w.tecla_dia(None, Gdk.KEY_Page_Down, 0, nada)
    ver(manual.leer_hora()["momento"] == "atardecer", "AvPág: el momento anterior")


def reloj_y_fecha():
    w.b_corre.set_active(True)
    ver(manual.leer_hora()["modo"] == "corre", "el reloj corre")
    w.poner_fecha("10-31")
    ver(manual.leer_hora()["fecha"] == "10-31" and w.dia.dia.month == 10 and w.fichas_fecha["10-31"].has_css_class("puesto"),
        "Halloween: la fecha, y el Sol de ese día en la barra")
    w.hora_real()
    ver(manual.leer_hora()["fecha"] == "10-31" and manual.leer_hora()["solo_fecha"], "«Ahora» conserva la fecha")
    w.e_fecha.set_text("31-02")
    w.e_fecha.emit("activate")
    ver(manual.leer_hora()["fecha"] == "10-31" and "no es una fecha" in w.toast.get_label(), "31-02 no vale, y lo dice")
    w.e_fecha.set_text("21-06")
    w.e_fecha.emit("activate")
    ver(manual.leer_hora()["fecha"] == "06-21", "otra fecha, escrita")
    w.poner_fecha("hoy")
    ver(manual.leer_hora() is None, "hoy: todo real")


def clima_y_volumen():
    w.b_clima["lluvia"].emit("clicked")
    ver(manual.leer_tiempo() == {"clima": "lluvia", "intensidad": "normal"} and w.intensidad.get_visible(), "lluvia, con su intensidad")
    list(w.hijos(w.intensidad))[2].set_active(True)
    ver(manual.leer_tiempo()["intensidad"] == "fuerte" and w.b_real.get_visible(), "fuerte, y sale «Volver a lo real»")
    foto("lluvia")
    w.b_clima["real"].emit("clicked")
    ver(manual.leer_tiempo() is None and not w.b_real.get_visible(), "el de Jaén")
    w.escala.set_value(70)
    w.guardar_volumen()
    ver(aj("contemplacion.volumen") == ma.vol.a_volumen(70), "volumen al 70 %")
    w.silenciar()
    ver(aj("contemplacion.sonido") is False and w.l_vol.get_label() == "apagado", "silenciar")
    w.silenciar()


def eventos():
    w.ir_a("eventos")
    n = sum(len(g["fichas"]) for g in w.grupos_ev[1:])
    ver(n == sum(len(li) for _k, _n, li in ma.arbol.EVENTOS), f"los {n} eventos")
    w.buscar.set_text("halcon")
    ver(w.nada_ev.get_visible(), "buscar algo que no hay: lo dice")
    w.buscar.set_text("ciguenas")
    ver([h.datos[1] for g in w.grupos_ev for h in g["fichas"] if h.get_visible()] == ["Cigüeñas"], "buscar sin tildes")
    w.buscar.set_text("")
    w.favorito("aurora")
    w.favorito("+dragon")
    ver(ma.leer_favoritos() == ["aurora", "+dragon"] and len(w.g_favoritos["fichas"]) == 2, "dos favoritos, arriba")
    w.favorito("+dragon")
    ver(ma.leer_favoritos() == ["aurora"], "quitar uno")
    ma.m.lo_tapa = lambda a: None
    w.lanzar("aurora", "Aurora")


def tapado():
    ver(("outer-evento", "aurora") in llamadas, "lanzar la aurora")
    ma.m.lo_tapa = lambda a: "esta lluvia"
    w.lanzar("cometa", "Cometa")
    ver(w.pregunta is not None and ("outer-evento", "cometa") not in llamadas, "si no se vería, pregunta antes")
    foto("pregunta")
    w.pregunta.get_last_child().get_first_child().emit("clicked")


def ir_ajustes():
    w.ir_a("ajustes")


def ajustes():
    ver(("outer-evento", "--claro", "cometa") in llamadas and w.pregunta is None, "despejar mientras dure")
    foto("ajustes")
    sw, paisajes = [], {}

    def busca(x):
        while x is not None:
            if isinstance(x, w.Gtk.Switch):
                sw.append(x)
            if isinstance(x, w.Gtk.ToggleButton) and x.get_label() in ma.estilo.PAISAJES.values():
                paisajes[x.get_label()] = x
            busca(x.get_first_child())
            x = x.get_next_sibling()
    busca(w.pila.get_visible_child().get_first_child())
    esperados = 2 + sum(len(i) for _t, i in ma.m.INTERRUPTORES) + len(ma.m.EFECTOS_LUZ) + 1 + len(ma.arbol.TEMPORADAS) + len(ma.arbol.SEÑALADOS)
    ver(len(sw) == esperados, f"los {esperados} interruptores del menú de rofi y los dos de la versión, todos")
    antes = json.loads((E / "ajustes.json").read_text())
    w.refrescar()
    ver(json.loads((E / "ajustes.json").read_text()) == antes, "abrir Ajustes no cambia nada")
    ver(paisajes["Lumbre"].get_active(), "sin preferencia se ve Lumbre")
    ver("Sierra" in paisajes, "se conserva el primer paisaje Sierra")
    ver("Sierra viva" in paisajes, "se puede recuperar Sierra viva")
    paisajes["Original"].set_active(True)
    for s in sw:
        s.set_active(not s.get_active())
    for s in sw:
        s.set_active(not s.get_active())
    d = json.loads((E / "ajustes.json").read_text())
    n = sum(isinstance(v, bool) for s in d.values() for v in s.values())
    ver(n == esperados, f"cada uno guarda lo suyo ({n})")
    w.ir_a("fechas")


def fin():
    ver(("outer-estilo", "original") in llamadas, "el selector permite volver al original")
    foto("fechas")
    w.n_nombre.set_text("Prueba")
    w.n_dia.set_text("99-99")
    w.añadir_fecha()
    ver("Faltan" in w.toast.get_label(), "una fecha mal escrita no se añade")
    w.n_dia.set_text("14-03")
    w.añadir_fecha()


def ultimo():
    ver(("outer-fecha", "add", "Prueba", "14-03", "cumpleaños") in llamadas, "añadir una fecha")
    w.lo_real()


def cerrar():
    ver(manual.resumen() is None, "volver a lo real")
    ver(not any("hyprctl" in a for a in llamadas), "sin tocar los escritorios")
    w.cerrar()


def ancho():
    """El cajón mide siempre lo mismo: ni un aviso largo ni una pregunta lo ensanchan."""
    def mide():
        fin_ = time.monotonic() + 0.3
        while time.monotonic() < fin_:
            w.GLib.MainContext.default().iteration(False)
        return round(w.cajon.compute_bounds(w.win)[1].get_width())  # (get_width no cuenta el borde)
    w.decir("eDP-1 y HDMI-A-1: panorámica. " * 4)
    con_aviso = mide()
    w.decir("")
    w.preguntar("Con nubes al 100 % y lluvia no se vería «Lluvia de estrellas de las Gemínidas».",
                [("Despejar mientras dure", None), ("Que salga igual", None), ("Cancelar", None)])
    con_pregunta = mide()
    w.quitar_pregunta()
    ver({con_aviso, con_pregunta, mide()} == {ma.ANCHO}, f"el cajón no cambia de ancho ({con_aviso}, {con_pregunta}, {mide()})")


pasos = [ancho, arrastrar, reloj_y_fecha, clima_y_volumen, eventos, tapado, ir_ajustes, ajustes, fin, ultimo, cerrar]


def siguiente():
    global fallos
    f = pasos.pop(0)
    try:
        f()
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        fallos += 1
    if pasos:
        w.GLib.timeout_add(450, siguiente)
    else:
        w.app.quit()
    return False


w.GLib.timeout_add(500, siguiente)
w.app.run([])
print(f"\n{fallos} fallos", flush=True)
os._exit(bool(fallos))
