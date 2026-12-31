#!/usr/bin/env python3
"""outer-mando (L1): el panel del fondo, un cajón a la derecha que deja ver lo que se cambia. Lo abre outer-menu.

  outer-mando                    abrirlo
  outer-mando --probar CARPETA   recorrer los apartados sin coger teclado ni ratón y guardar una captura de cada uno

Apartados (Ctrl+1…5): Escena (el día, que se arrastra; fecha, clima, volumen y campamento), Eventos (buscar escribiendo, favoritos),
Fechas, Ajustes y Estado. Esc o pinchar fuera: cerrar. La lógica es la de siempre: bin/outer-menu (de donde salen las listas, los
interruptores y las órdenes), manual.py y volumen.py; aquí solo está la ventana. Lo que se usa poco abre su pantalla de rofi y vuelve.
"""
import datetime as dt
import importlib.machinery
import importlib.util
import json
import math
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import estilo
import manual
import menu_arbol as arbol
import menu_datos
import rutas
import volumen as vol


def cargar_menu():
    c = importlib.machinery.SourceFileLoader("outer_menu", str(rutas.BIN / "outer-menu"))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader("outer_menu", c))
    c.exec_module(m)
    return m


m = cargar_menu()
ANCHO = 560
FAVORITOS = rutas.ESTADO / "favoritos.json"
ICONO_CLIMA = dict(real="\U000F034E", despejado="\U000F0599", pocas="\U000F0595", medias="\U000F0163", cubierto="\U000F0590",
                   lluvia="\U000F0597", tormenta="\U000F0593", nieve="\U000F0598", niebla="\U000F0591", escarcha="\U000F0717",
                   calor="\U000F050F", viento="\U000F059D", cirros="\U000F0F30",
                   granizo="\U000F0592", polvo="\U000F00B5")
CORTO = dict(polvo="Polvo", medias="A medias", viento="Viento", pocas="Unas nubes")
ESTRELLA, ESTRELLA_NO, OJO, CERRAR, PAPELERA = "\U000F04CE", "\U000F04D2", "\U000F06D0", "\U000F0156", "\U000F0A7A"
RELOJ, AHORA, REAL, MAS, ARCO, SEMANA, NOTA, REGLA = ("\U000F0150", "\U000F02DA", "\U000F054D", "\U000F0415", "\U000F0344", "\U000F0A33",
                                                      "\U000F0387", "\U000F0CC2")
ICONO_PESTAÑA = dict(escena="\U000F02F5", eventos="\U000F0674", fechas="\U000F0E17", ajustes="\U000F062E", estado="\U000F0430")
# El cielo de cada botón del clima (arriba, abajo): oscuros, para que el nombre en blanco se lea (≥ 4,5:1)
CIELO_CLIMA = dict(despejado=("1F4E9E", "3D73BD"), pocas=("2A5596", "50709B"), medias=("3C5778", "5B6F83"), cubierto=("454D58", "636B76"),
                   lluvia=("2A3A4E", "3F566E"), tormenta=("1E1B33", "45406A"), nieve=("4F617A", "66758A"), niebla=("55595F", "6C6E71"),
                   escarcha=("2F5670", "4A7789"), calor=("8E3B1C", "AD5B26"), viento=("2C5A5E", "457377"), cirros=("33508A", "5C6DA4"),
                   granizo=("2B3550", "566A82"), polvo=("8A5524", "A06A32"))

# El color del cielo según la altura del Sol (arriba, abajo): lo que se ve en la barra del día
CIELO = [(-18, "0a0c18", "10142a"), (-12, "10152c", "232a52"), (-6, "232b55", "6b4f7c"), (-1, "4a4a7e", "e0805a"), (3, "6f84b8", "f4b572"),
         (10, "4d7ecb", "b5cbe6"), (30, "2f62bd", "8db4ea"), (80, "2859b4", "82adea")]


def mezcla_cielo(alt):
    def rgb(h):
        return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    if alt <= CIELO[0][0]:
        return rgb(CIELO[0][1]), rgb(CIELO[0][2])
    for (a0, u0, d0), (a1, u1, d1) in zip(CIELO, CIELO[1:]):
        if alt <= a1:
            f = (alt - a0) / (a1 - a0)
            f = f * f * (3 - 2 * f)  # (sin esquinas: si no, el amanecer sale a rayas)
            return ([x + (y - x) * f for x, y in zip(rgb(u0), rgb(u1))], [x + (y - x) * f for x, y in zip(rgb(d0), rgb(d1))])
    return rgb(CIELO[-1][1]), rgb(CIELO[-1][2])


def leer_favoritos():
    validas = {a for _k, _n, li in arbol.EVENTOS for a, _t, _d in li}
    try:
        return [a for a in json.loads(FAVORITOS.read_text()) if a in validas]
    except (OSError, ValueError, TypeError):
        return []


def cambiar_favorito(accion):
    f = leer_favoritos()
    f = [a for a in f if a != accion] if accion in f else f + [accion]
    FAVORITOS.parent.mkdir(parents=True, exist_ok=True)
    tmp = FAVORITOS.with_suffix(".tmp")
    tmp.write_text(json.dumps(f, ensure_ascii=False))
    tmp.replace(FAVORITOS)
    return f


def sin_tildes(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


class Dia:
    """El Sol de un día (manual._sol_del_dia; sin caché astronómica, una curva razonable) y los momentos con nombre."""

    def __init__(self, dia):
        self.dia = dia
        s = manual._sol_del_dia(dia)
        if s is None:
            self.alt = [45 * math.sin((i / 144 - 0.30) * 2 * math.pi) for i in range(145)]
        else:
            ini = dt.datetime.combine(dia, dt.time(0)).timestamp()
            pares = [((t - ini) / 600, a) for t, a in zip(*s)]
            self.alt = [min(pares, key=lambda p: abs(p[0] - i))[1] for i in range(145)]
        self.momentos = [(k, n, *manual.hora_de_momento(k, dia)) for k, n, _d, _c in manual.MOMENTOS]

    def altura(self, minuto):
        x = min(143.999, max(0.0, minuto / 10))
        i = int(x)
        return self.alt[i] + (self.alt[i + 1] - self.alt[i]) * (x - i)

    def cruces(self):
        """Minutos en que el Sol sale y se pone."""
        out = []
        for i in range(144):
            a, b = self.alt[i] + 0.83, self.alt[i + 1] + 0.83
            if (a < 0) != (b < 0):
                out.append(round(10 * (i + a / (a - b))))
        return out

    def cerca(self, minuto, margen=9):
        """El momento con nombre más cercano, si está a menos de `margen` minutos."""
        k = min(self.momentos, key=lambda x: abs(x[2] * 60 + x[3] - minuto))
        return k if abs(k[2] * 60 + k[3] - minuto) <= margen else None


# Los controles: superficies con un filo de luz arriba; lo elegido, teñido del color del escritorio y con borde; lo que se escribe o se
# desliza, hundido. El ámbar, solo para lo que no es de verdad (la hora o el clima puestos a mano) y los favoritos.
CSS = """
.cajon, .cajon * {{ all: unset; }}
window.mando {{ background: transparent; }}
.cajon {{ background: linear-gradient(to bottom, #11141B, #0B0B0E 260px); color: #E6EBF2; border: 1px solid alpha({color13}, 0.75);
  border-radius: 18px; box-shadow: 0 10px 30px rgba(0,0,0,0.55); font-family: "Adwaita Sans", sans-serif; font-size: 14px; }}
.cajon label {{ color: inherit; }}
.cajon .icono, .cajon .icono label {{ font-family: "JetBrainsMono Nerd Font Propo", "JetBrainsMono Nerd Font"; font-size: 20px; }}
.cajon .icono.chico {{ font-size: 16px; }}
.cajon .titulo {{ font-size: 20px; font-weight: 700; }}
.cajon .suave {{ color: #A3AEBD; font-size: 13px; }}
.cajon .seccion {{ font-weight: 700; font-size: 15px; margin-top: 12px; }}
.cajon .seccion.primera {{ margin-top: 0; }}
.cajon .hora {{ font-size: 36px; font-weight: 700; font-feature-settings: "tnum"; }}
.cajon .cambiado {{ color: #F2B25C; }}
/* Solo en lo que se maneja: GTK marca también como :focus-visible todas las cajas que contienen el foco. La barra del día no va aquí:
   su foco se pinta en el sol */
.cajon button:focus-visible, .cajon switch:focus-visible, .cajon scale:focus-visible slider {{ outline: 2px solid {color15}; outline-offset: 2px; }}

.cajon button {{ border-radius: 11px; padding: 8px 14px; background: linear-gradient(to bottom, #232833, #1A1E26);
  box-shadow: inset 0 0 0 1px rgba(255,255,255,0.07), inset 0 1px 0 rgba(255,255,255,0.07), 0 1px 3px rgba(0,0,0,0.45);
  transition: background 150ms ease-out, box-shadow 150ms ease-out, color 150ms ease-out, filter 150ms ease-out; }}
.cajon button:hover {{ background: linear-gradient(to bottom, #2D3441, #232833);
  box-shadow: inset 0 0 0 1px alpha({color15}, 0.38), inset 0 1px 0 rgba(255,255,255,0.08), 0 2px 6px rgba(0,0,0,0.5); }}
.cajon button:active {{ background: #161920; box-shadow: inset 0 0 0 1px alpha({color15}, 0.38), inset 0 2px 4px rgba(0,0,0,0.5); }}
.cajon button:checked, .cajon button.puesto {{ background: mix(#14171E, {color13}, 0.46); color: #FFFFFF;
  box-shadow: inset 0 0 0 1.5px alpha({color15}, 0.85), 0 1px 3px rgba(0,0,0,0.45); }}
.cajon button:checked:hover, .cajon button.puesto:hover {{ background: mix(#14171E, {color13}, 0.58); }}
.cajon button:disabled {{ opacity: 0.42; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.07); }}
.cajon button.principal {{ background: linear-gradient(to bottom, mix({color15}, #FFFFFF, 0.18), {color15}); color: #0B0B0E; font-weight: 700;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.45), 0 1px 4px rgba(0,0,0,0.5); }}
.cajon button.principal:hover {{ background: mix({color15}, #FFFFFF, 0.32); }}
.cajon button.principal:active {{ background: mix({color15}, #000000, 0.12); }}
.cajon button.peligro {{ background: linear-gradient(to bottom, #A8413F, #8E3331); color: #FFFFFF; font-weight: 700; }}
.cajon button.peligro:hover {{ background: #B94A47; }}
.cajon button.volver {{ background: #2B2114; color: #FFC677; font-weight: 700; padding: 10px 14px;
  box-shadow: inset 0 0 0 1px rgba(242,178,92,0.55), 0 1px 3px rgba(0,0,0,0.45); }}
.cajon button.volver:hover {{ background: #3B2C17; color: #FFD9A0; box-shadow: inset 0 0 0 1px #F2B25C, 0 2px 6px rgba(0,0,0,0.5); }}
.cajon button.volver:active {{ background: #1F180E; }}
.cajon button.redondo {{ border-radius: 18px; padding: 0; min-width: 36px; min-height: 36px; }}
.cajon button.papelera {{ background: transparent; box-shadow: none; color: #A3AEBD; border-radius: 17px; padding: 0; min-width: 34px; min-height: 34px; }}
.cajon button.papelera:hover {{ background: #3A1F20; color: #FFA9A3; }}

.cajon .pista {{ background: #07080A; border-radius: 13px; padding: 3px;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,0.06), inset 0 1px 3px rgba(0,0,0,0.7); }}
.cajon .pista button {{ background: transparent; box-shadow: none; color: #A3AEBD; border-radius: 10px; padding: 6px 11px; }}
.cajon .pista button:hover {{ background: rgba(255,255,255,0.06); color: #E6EBF2; }}
.cajon .pista button:checked, .cajon .pista button:checked:hover {{ background: linear-gradient(to bottom, mix(#1A1E26, {color13}, 0.60), mix(#14171E, {color13}, 0.46));
  color: #FFFFFF; box-shadow: inset 0 0 0 1px alpha({color15}, 0.55), inset 0 1px 0 rgba(255,255,255,0.12), 0 1px 4px rgba(0,0,0,0.6); }}
.cajon .pista button:focus-visible {{ outline-offset: -2px; }}
.cajon .pista.junta button {{ padding: 6px 4px; font-size: 13px; }}
.cajon .pestanas {{ margin: 6px 20px 12px 20px; }}
.cajon .pestanas button {{ padding: 8px 6px; font-size: 13px; }}

.cajon button.cielo {{ padding: 9px 2px 8px 2px; font-size: 12px; color: #FFFFFF; }}
.cajon button.cielo .icono {{ font-size: 25px; }}
.cajon button.cielo:hover {{ filter: brightness(1.14); }}
.cajon button.cielo:active {{ filter: brightness(0.88); }}
.cajon button.cielo.puesto {{ font-weight: 700; box-shadow: 0 0 0 2px #0B0B0E, 0 0 0 4px {color15}; }}
{climas}

.cajon .ficha {{ padding: 4px; border-radius: 13px; background: transparent; box-shadow: none; }}
.cajon .fichas {{ margin-left: -4px; margin-right: -4px; }}
.cajon .ficha picture {{ border-radius: 10px; background: #1A1E26; }}
.cajon .ficha label {{ font-size: 12px; }}
.cajon .ficha:hover {{ background: #20242E; box-shadow: inset 0 0 0 1px alpha({color15}, 0.38); }}
.cajon .ficha:active {{ background: #161920; }}
.cajon .ficha.puesto {{ font-weight: 700; }}
.cajon button.estrella {{ background: rgba(11,11,14,0.72); box-shadow: none; border-radius: 13px; padding: 0; min-width: 26px; min-height: 26px; }}
.cajon button.estrella label {{ font-size: 15px; }}
.cajon button.estrella:hover {{ background: #0B0B0E; color: #F2B25C; }}
.cajon button.estrella.fija {{ color: #F2B25C; }}

.cajon entry {{ background: #07080A; border-radius: 11px; padding: 8px 12px; caret-color: {color15}; min-height: 20px;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,0.10), inset 0 1px 3px rgba(0,0,0,0.7); transition: box-shadow 150ms ease-out; }}
.cajon entry:hover {{ box-shadow: inset 0 0 0 1px alpha({color15}, 0.38), inset 0 1px 3px rgba(0,0,0,0.7); }}
.cajon entry:focus-within {{ outline: 2px solid {color15}; outline-offset: -1px; }}
.cajon entry image {{ -gtk-icon-size: 16px; color: #A3AEBD; margin-right: 9px; }}
.cajon entry placeholder {{ color: #A3AEBD; }}
.cajon entry selection {{ background: {color13}; color: #FFFFFF; }}

.cajon switch {{ background: #07080A; border-radius: 13px; min-width: 46px; min-height: 26px; transition: background 150ms ease-out;
  box-shadow: inset 0 0 0 1px rgba(255,255,255,0.16), inset 0 1px 3px rgba(0,0,0,0.7); }}
.cajon switch:hover {{ box-shadow: inset 0 0 0 1px alpha({color15}, 0.5), inset 0 1px 3px rgba(0,0,0,0.7); }}
.cajon switch:checked {{ background: {color13}; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.14), inset 0 1px 2px rgba(0,0,0,0.3); }}
.cajon switch slider {{ background: #8A94A3; border-radius: 10px; min-width: 20px; min-height: 20px; margin: 3px; box-shadow: 0 1px 3px rgba(0,0,0,0.6); }}
.cajon switch:checked slider {{ background: #FFFFFF; }}
.cajon switch image {{ opacity: 0; -gtk-icon-size: 1px; }}
.cajon scale {{ min-height: 24px; padding: 4px 10px; }}
.cajon scale trough {{ background: #07080A; min-height: 8px; border-radius: 4px; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.12); }}
.cajon scale highlight {{ background: linear-gradient(to right, {color13}, {color15}); min-height: 8px; border-radius: 4px; }}
.cajon scale slider {{ background: linear-gradient(to bottom, #FFFFFF, #D5DCE5); min-width: 20px; min-height: 20px; margin: -6px; border-radius: 10px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.65); }}
.cajon .callado scale highlight {{ background: #5B6472; }}
.cajon scrollbar {{ background: transparent; }}
.cajon scrollbar slider {{ background: #4A5160; border-radius: 4px; min-width: 6px; min-height: 6px; margin: 3px; }}
.cajon scrollbar slider:hover {{ background: #6B7484; }}

.cajon .grupo {{ background: #13161D; border-radius: 14px; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.06); }}
.cajon .grupo > * {{ padding: 10px 14px; border-top: 1px solid rgba(255,255,255,0.06); }}
.cajon .grupo > *:first-child {{ border-top-color: transparent; }}
.cajon .pie {{ border-top: 1px solid rgba(255,255,255,0.07); padding: 12px 20px; }}
"""


class Mando:
    def __init__(self, probar=None):
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("Gtk4LayerShell", "1.0")
        from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango
        from gi.repository import Gtk4LayerShell as LS
        self.Gdk, self.GdkPixbuf, self.GLib, self.Gtk, self.LS, self.Pango = Gdk, GdkPixbuf, GLib, Gtk, LS, Pango
        self.probar = probar
        self.win = None
        self.callando = False  # rellenando los controles con lo que hay: sus señales no cuentan
        self.muestra = vol.Muestra()
        self.escritorio = None  # (monitor, escritorio de antes) mientras se ve el fondo
        self.pend_hora = self.pend_vol = 0
        self.t_toast = 0.0
        self.pregunta = None
        self.d_mias, self.d_estado = [], []
        self.fotos = []  # miniaturas que esperan a que la ventana esté pintada
        self.app = Gtk.Application(application_id="es.parate.mando" + (".prueba" if probar else ""),
                                   flags=Gio.ApplicationFlags.NON_UNIQUE if probar else Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.app.connect("activate", self.activar)

    # ─── piezas ───
    def etiqueta(self, texto="", clase=None, **kw):
        kw.setdefault("xalign", 0)
        if (kw.get("wrap") or "ellipsize" in kw) and "width_chars" not in kw:  # un texto largo se parte o se corta: que no ensanche el cajón
            kw.setdefault("max_width_chars", 1)
        la = self.Gtk.Label(label=texto, **kw)
        for c in (clase or "").split():
            la.add_css_class(c)
        return la

    def caja(self, *hijos, vertical=True, sep=8, **kw):
        b = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL if vertical else self.Gtk.Orientation.HORIZONTAL, spacing=sep, **kw)
        for h in hijos:
            b.append(h)
        return b

    def con_icono(self, icono, texto, sep=8):
        return self.caja(self.etiqueta(icono, "icono chico"), self.etiqueta(texto), vertical=False, sep=sep, halign=self.Gtk.Align.CENTER)

    def boton(self, texto, f, clase=None, ayuda=None, icono=None, **kw):
        b = self.Gtk.Button(child=self.con_icono(icono, texto), **kw) if icono else self.Gtk.Button(label=texto, **kw)
        if icono and not ayuda:
            b.update_property([self.Gtk.AccessibleProperty.LABEL], [texto])
        for c in (clase or "").split():
            b.add_css_class(c)
        if ayuda:
            b.set_tooltip_text(ayuda)
            b.update_property([self.Gtk.AccessibleProperty.LABEL], [ayuda])
        b.connect("clicked", lambda *_: f())
        return b

    def segmentos(self, opciones, elegir, nombre):
        """Una pista con botones, uno puesto. opciones: [(clave, texto)]. → (caja, poner(clave))."""
        caja = self.caja(vertical=False, sep=0)
        caja.add_css_class("pista")
        caja.update_property([self.Gtk.AccessibleProperty.LABEL], [nombre])
        botones = {}
        for k, t in opciones:
            b = self.Gtk.ToggleButton(label=t)
            if botones:
                b.set_group(next(iter(botones.values())))
            b.connect("toggled", lambda b_, k_=k: not self.callando and b_.get_active() and elegir(k_))
            botones[k] = b
            caja.append(b)

        def poner(k):
            for k_, b in botones.items():
                b.set_active(k_ == k)
        return caja, poner

    def fila(self, titulo, control, que=""):
        textos = self.caja(self.etiqueta(titulo, wrap=True), sep=1, hexpand=True, valign=self.Gtk.Align.CENTER)
        if que:
            textos.append(self.etiqueta(que, "suave", wrap=True))
        control.set_valign(self.Gtk.Align.CENTER)
        return self.caja(textos, control, vertical=False, sep=12)

    def grupo(self, *filas):
        """Filas juntas sobre una misma superficie, con una raya entre ellas."""
        g = self.caja(*filas, sep=0)
        g.add_css_class("grupo")
        return g

    def interruptor(self, titulo, que, leer, poner):
        s = self.Gtk.Switch()
        s.update_property([self.Gtk.AccessibleProperty.LABEL], [titulo])
        s.connect("notify::active", lambda s_, _p: not self.callando and (poner(s_.get_active()), self.refrescar()))
        self.refrescos.append(lambda: s.set_active(bool(leer())))
        return self.fila(titulo, s, que)

    def rodar(self, hijo, horizontal=False):
        P = self.Gtk.PolicyType
        s = self.Gtk.ScrolledWindow(child=hijo, hscrollbar_policy=P.AUTOMATIC if horizontal else P.NEVER,
                                    vscrollbar_policy=P.NEVER if horizontal else P.AUTOMATIC, vexpand=not horizontal)
        s.set_overlay_scrolling(not horizontal)
        return s

    def pagina(self, *hijos):
        b = self.caja(*hijos, sep=10)
        for lado in ("start", "end"):
            getattr(b, f"set_margin_{lado}")(20)
        b.set_margin_top(8)
        b.set_margin_bottom(18)
        return b

    def foto(self, ruta, ancho, alto):
        """La miniatura sin su rótulo de abajo (menu_datos._etiqueta: el 28 %), del tamaño que toca."""
        pic = self.Gtk.Picture(content_fit=self.Gtk.ContentFit.COVER, can_shrink=True, width_request=ancho, height_request=alto)
        pic.set_overflow(self.Gtk.Overflow.HIDDEN)
        if ruta and self.fotos is not None:  # (aún no se ha pintado la ventana: después)
            self.fotos.append((pic, ruta))
        elif ruta:
            self.cargar_foto(pic, ruta)
        return pic

    def cargar_foto(self, pic, ruta):
        try:
            pb = self.GdkPixbuf.Pixbuf.new_from_file(str(ruta))
            pb = pb.new_subpixbuf(0, 0, pb.get_width(), int(pb.get_height() * 0.72))
            datos = self.GLib.Bytes.new(pb.get_pixels())
            formato = self.Gdk.MemoryFormat.R8G8B8A8 if pb.get_has_alpha() else self.Gdk.MemoryFormat.R8G8B8
            pic.set_paintable(self.Gdk.MemoryTexture.new(pb.get_width(), pb.get_height(), formato, datos, pb.get_rowstride()))
        except self.GLib.Error:
            pass

    def ficha(self, texto, ruta, f, ancho=144, alto=96, ayuda=None):
        la = self.etiqueta(texto, xalign=0.5, ellipsize=self.Pango.EllipsizeMode.END, max_width_chars=1, hexpand=True)
        la.set_margin_bottom(5)
        b = self.Gtk.Button(child=self.caja(self.foto(ruta, ancho, alto), la, sep=4))
        b.add_css_class("ficha")
        b.set_tooltip_text(f"{texto}: {ayuda}" if ayuda else texto)
        b.update_property([self.Gtk.AccessibleProperty.LABEL], [texto])
        b.connect("clicked", lambda *_: f())
        return b

    # ─── hacer cosas ───
    def decir(self, texto):
        self.t_toast = time.monotonic()
        self.toast.set_label(texto)
        self.toast.set_visible(bool(texto))

    def aparte(self, f, luego=None):
        """Lo que llama a un comando, en otro hilo; su última línea, al pie."""
        def correr():
            try:
                out = f()
            except Exception as e:  # noqa: BLE001 (que un comando falle no cierra el panel)
                out = f"no se pudo: {e}"
            self.GLib.idle_add(acabar, out)

        def acabar(out):
            lineas = (out or "").strip().splitlines() if isinstance(out, str) else []
            if lineas:
                self.decir(lineas[-1].split(" Luego:")[0].split(" Para volver:")[0])
            if luego:
                luego()
            self.refrescar()
            return False
        threading.Thread(target=correr, daemon=True).start()

    def con_rofi(self, f):
        """Una pantalla de las de siempre: el panel se aparta y vuelve al cerrarla."""
        if self.probar:
            return
        self.win.set_visible(False)

        def volver():
            self.win.set_visible(True)
            self.t_uso = time.monotonic()
        self.aparte(f, volver)

    def preguntar(self, texto, opciones):
        """Una pregunta al pie: [(texto del botón, qué hacer)]."""
        self.quitar_pregunta()
        fila = self.caja(vertical=False, sep=8)
        for i, (t, f) in enumerate(opciones):
            fila.append(self.boton(t, lambda f_=f: (self.quitar_pregunta(), f_ and f_()), None if i else "peligro" if t == "Borrar" else "principal"))
        self.pregunta = self.caja(self.etiqueta(texto, wrap=True), fila, sep=8)
        self.pie.prepend(self.pregunta)
        self.pie.set_visible(True)
        fila.get_first_child().grab_focus()

    def quitar_pregunta(self):
        if self.pregunta is not None:
            self.pie.remove(self.pregunta)
            self.pregunta = None
            self.refrescar()

    def ajuste(self, clave, v):
        menu_datos.ajuste(clave, "true" if v is True else "false" if v is False else str(v))

    # ─── Escena ───
    def minuto_visto(self):
        """→ (fecha, minuto del día) de lo que enseña el fondo."""
        h = manual.leer_hora()
        t = manual.hora_astro(time.time(), h) if h else time.time()
        lt = time.localtime(t)
        return dt.date(lt.tm_year, lt.tm_mon, lt.tm_mday), lt.tm_hour * 60 + lt.tm_min

    def pagina_escena(self):
        Gtk = self.Gtk
        self.barra = Gtk.DrawingArea(accessible_role=Gtk.AccessibleRole.SLIDER, focusable=True, content_height=132, hexpand=True)
        self.barra.add_css_class("dia")
        self.barra.connect("state-flags-changed", lambda b, _f: b.queue_draw())
        self.barra.set_overflow(Gtk.Overflow.HIDDEN)
        self.barra.set_cursor(self.Gdk.Cursor.new_from_name("pointer"))
        self.barra.update_property([Gtk.AccessibleProperty.LABEL], ["Hora del cielo"])
        self.barra.set_draw_func(self.pintar_dia)
        self.barra.set_tooltip_text("Arrastra para cambiar la hora · ← → 10 min · Mayús: 1 min · RePág y AvPág: el momento siguiente")
        g = Gtk.GestureDrag()
        g.connect("drag-begin", lambda _g, x, _y: (self.barra.grab_focus(), self.arrastrar(x)))
        g.connect("drag-update", lambda g_, dx, _dy: self.arrastrar(g_.get_start_point()[1] + dx))
        g.connect("drag-end", lambda g_, dx, _dy: self.arrastrar(g_.get_start_point()[1] + dx, soltar=True))
        self.barra.add_controller(g)
        c = Gtk.EventControllerKey()
        c.connect("key-pressed", self.tecla_dia)
        self.barra.add_controller(c)
        self.l_hora, self.l_momento = self.etiqueta("", "hora"), self.etiqueta("", "suave", wrap=True)
        self.b_corre = Gtk.ToggleButton(child=self.con_icono(RELOJ, "El reloj corre"), valign=Gtk.Align.CENTER)
        self.b_corre.update_property([Gtk.AccessibleProperty.LABEL], ["El reloj corre"])
        self.b_corre.connect("toggled", self.correr_reloj)
        self.b_ahora = self.boton("Ahora", self.hora_real, valign=Gtk.Align.CENTER, ayuda="Volver a la hora real", icono=AHORA)
        horas = self.caja(self.caja(self.l_hora, self.l_momento, sep=0, hexpand=True), self.b_corre, self.b_ahora, vertical=False)

        self.fechas_fila = self.caja(vertical=False, sep=4)
        self.fichas_fecha = {}
        for k, n, f in [("hoy", "Hoy", "hoy")] + arbol.fechas():
            b = self.ficha(n, m.mini_manual("fecha", k, False), lambda f_=f: self.poner_fecha(f_), 104, 70,
                           None if f == "hoy" else f"{f[3:]}-{f[:2]}")
            b.set_size_request(104, -1)
            self.fichas_fecha[f] = b
            self.fechas_fila.append(b)
        self.fechas_fila.set_margin_bottom(14)  # (la barra, por debajo de los nombres)
        roll = self.rodar(self.fechas_fila, horizontal=True)
        roll.set_propagate_natural_height(True)
        roll.set_min_content_height(112)
        rueda = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        rueda.connect("scroll", lambda _c, _x, dy: roll.get_hadjustment().set_value(roll.get_hadjustment().get_value() + 90 * dy) or True)
        rueda.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        roll.add_controller(rueda)
        roll.add_css_class("fichas")
        self.roll_fechas = roll
        self.e_fecha = Gtk.Entry(placeholder_text="Otra: DD-MM", width_chars=11, max_length=5)
        self.e_fecha.update_property([Gtk.AccessibleProperty.LABEL], ["Otra fecha, día y mes"])
        self.e_fecha.connect("activate", self.escribir_fecha)
        cab_fecha = self.caja(self.etiqueta("Fecha y temporada", "seccion primera", hexpand=True), self.e_fecha, vertical=False, margin_top=8)

        self.climas = Gtk.Grid(column_homogeneous=True, column_spacing=9, row_spacing=9)
        self.b_clima = {}
        for i, (k, n, d) in enumerate([("real", "El de Jaén", "el de verdad")] + [(k, n, d) for k, n, d, _l in manual.CLIMAS]):
            b = self.boton("", lambda k_=k: self.poner_clima(k_), clase=f"cielo c-{k}", ayuda=f"{n}: {d}")
            b.set_child(self.caja(self.etiqueta(ICONO_CLIMA.get(k, ICONO_CLIMA["pocas"]), "icono", xalign=0.5), self.etiqueta(CORTO.get(k, n), xalign=0.5), sep=2))
            self.b_clima[k] = b
            self.climas.attach(b, i % 5, i // 5, 1, 1)
        self.intensidad, self.poner_intensidad = self.segmentos([(i, i.capitalize()) for i in manual.INTENSIDADES],
                                                               lambda i: self.poner_clima((manual.leer_tiempo() or {}).get("clima"), i), "Intensidad")
        libre = -(i + 1) % 5  # (los huecos de la última fila; si no cabe, en una suya)
        self.climas.attach(self.intensidad, *((5 - libre, i // 5, libre, 1) if libre >= 2 else (0, i // 5 + 1, 5, 1)))
        self.intensidad.set_valign(Gtk.Align.CENTER)
        self.intensidad.add_css_class("junta")
        for b in self.hijos(self.intensidad):
            b.set_hexpand(True)

        self.b_mudo = self.boton("", self.silenciar, "redondo icono", ayuda="Silenciar o encender el sonido")
        self.escala = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.escala.set_draw_value(False)
        self.escala.set_increments(5, 10)
        self.escala.set_hexpand(True)
        self.escala.update_property([Gtk.AccessibleProperty.LABEL], ["Volumen del fondo"])
        self.escala.connect("value-changed", self.mover_volumen)
        self.l_vol = self.etiqueta("", width_chars=8, xalign=1)
        self.f_vol = self.caja(self.b_mudo, self.escala, self.l_vol, vertical=False, sep=6)

        def seg(nombre, prueba, orden, ops):
            c_, poner = self.segmentos(ops, lambda k: self.aparte(lambda: m.prueba_fija(prueba, orden, k)), nombre)

            def leer():
                v = m.leer(rutas.ESTADO / f"prueba_{prueba}")
                poner(next((k for k, _t in ops if v and k != "real" and v.split()[0] == {"enchufar": "-1"}.get(k, k)), None if v else "real"))
            self.refrescos.append(leer)
            return self.fila(nombre, c_)
        campamento = self.grupo(
            seg("Batería", "bateria", "--bateria", [("real", "La real"), ("8", "8 %"), ("enchufar", "Enchufar")]),
            self.fila("Probar aviso del registro", self.caja(
                self.boton("Diario", lambda: self.aparte(lambda: m.cmd("outer-evento", "--registro", "diario"))),
                self.boton("Luciérnagas", lambda: self.aparte(lambda: m.cmd("outer-evento", "--registro", "luciernagas"))),
                vertical=False), "9 segundos"),
            seg("Agujero negro", "agujero", "--agujero-edad", [("real", "El real"), ("1", "1 año"), ("3", "3"), ("10", "10 años")]))
        otros = self.caja(self.boton("Arco iris, 10 min", lambda: self.aparte(lambda: m.cmd("outer-evento", "--arcoiris", "10")), icono=ARCO),
                          self.boton("Rutina semanal…", lambda: self.con_rofi(m.vista_rutina), icono=SEMANA), vertical=False)
        self.b_letra = self.boton("Letra…", lambda: self.con_rofi(m.autorizar_letra), ayuda="Autorizar la letra de esta canción", icono=NOTA)
        otros.append(self.b_letra)
        return self.rodar(self.pagina(self.barra, horas, cab_fecha, roll, self.etiqueta("Clima", "seccion"), self.climas,
                                      self.etiqueta("Volumen del fondo", "seccion"), self.f_vol,
                                      self.etiqueta("El campamento", "seccion"), campamento, otros))

    def hijos(self, w):
        h = w.get_first_child()
        while h is not None:
            yield h
            h = h.get_next_sibling()

    def pintar_dia(self, _a, cr, w, h):
        import cairo
        clave = (self.dia.dia, w, h)
        if getattr(self, "_dia_pintado", (None,))[0] != clave:
            sup = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
            c = cairo.Context(sup)
            for x in range(w):
                arriba, abajo = mezcla_cielo(self.dia.altura(1440 * x / w))
                gr = cairo.LinearGradient(0, 0, 0, h * 0.80)
                gr.add_color_stop_rgb(0, *arriba)
                gr.add_color_stop_rgb(1, *abajo)
                c.set_source(gr)
                c.rectangle(x, 0, 1, h)
                c.fill()
            rnd = random.Random(7)
            for _ in range(150):
                x, y, b = rnd.random() * w, rnd.random() * h * 0.66, rnd.random()
                a = min(1.0, max(0.0, (-8 - self.dia.altura(1440 * x / w)) / 8))
                c.set_source_rgba(1, 1, 1, a * (0.25 + 0.6 * b))
                c.arc(x, y, 0.5 + 0.7 * b * b, 0, 7)
                c.fill()
            c.set_source_rgba(1, 1, 1, 0.22)  # el camino del Sol (y, de noche, el de la Luna de adorno)
            c.set_line_width(1)
            for x in range(0, w + 1, 3):
                c.line_to(x, self.y_astro(1440 * x / w, h))
            c.stroke()
            c.set_source_rgb(0.043, 0.055, 0.047)  # la loma
            c.move_to(0, h)
            for x in range(0, w + 1, 4):
                c.line_to(x, h * (0.80 - 0.035 * math.sin(x / w * 4.2 + 0.6) - 0.012 * math.sin(x / w * 13)))
            c.line_to(w, h)
            c.fill()
            c.select_font_face("Adwaita Sans")
            c.set_font_size(12)
            for minuto in self.dia.cruces():
                txt = f"{minuto // 60}:{minuto % 60:02d}"
                e = c.text_extents(txt)
                c.set_source_rgb(0.72, 0.77, 0.83)
                c.move_to(min(w - e.width - 6, max(6, w * minuto / 1440 - e.width / 2)), h - 6)
                c.show_text(txt)
            self._dia_pintado = (clave, sup)
        cr.save()
        r = 14
        for cx, cy, a in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90), (r, r, 180)):
            cr.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        cr.close_path()
        cr.clip()
        cr.set_source_surface(self._dia_pintado[1], 0, 0)
        cr.paint()
        x, y = w * self.minuto / 1440, self.y_astro(self.minuto, h)
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.set_line_width(1.5)
        cr.move_to(x, 0)
        cr.line_to(x, h)
        cr.stroke()
        de_dia = self.dia.altura(self.minuto) > -1
        col = (1.0, 0.90, 0.62) if de_dia else (0.86, 0.89, 0.95)
        gr = cairo.RadialGradient(x, y, 4, x, y, 34)
        gr.add_color_stop_rgba(0, *col, 0.55 if de_dia else 0.28)
        gr.add_color_stop_rgba(1, *col, 0)
        cr.set_source(gr)
        cr.arc(x, y, 34, 0, 7)
        cr.fill()
        cr.set_source_rgb(*col)
        cr.arc(x, y, 10, 0, 7)
        cr.fill()
        if self.barra.get_state_flags() & self.Gtk.StateFlags.FOCUS_VISIBLE:  # moviéndose con el teclado: un aro alrededor del sol
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(2.5)
            cr.arc(x, y, 15, 0, 7)
            cr.stroke()
        if manual.leer_hora():  # la hora de verdad, una marca pequeña abajo
            lt = time.localtime()
            xr = w * (lt.tm_hour * 60 + lt.tm_min) / 1440
            cr.set_source_rgb(0.95, 0.70, 0.36)
            cr.move_to(xr - 5, h)
            cr.line_to(xr, h - 8)
            cr.line_to(xr + 5, h)
            cr.fill()
        cr.restore()

    def y_astro(self, minuto, h):
        return h * 0.76 - abs(self.dia.altura(minuto)) / 78 * h * 0.60

    def arrastrar(self, x, soltar=False):
        w = max(1, self.barra.get_width())
        self.elegir_minuto(1440 * x / w, soltar, imán=True)

    def elegir_minuto(self, minuto, ya=False, imán=False):
        self.minuto = min(1439, max(0, round(minuto)))
        k = self.dia.cerca(self.minuto) if imán else None
        self.momento = k[0] if k and ya else None
        if self.momento:
            self.minuto = k[2] * 60 + k[3]
        self.pintar_hora()
        if ya and self.pend_hora:
            self.GLib.source_remove(self.pend_hora)
            self.pend_hora = 0
        if ya:
            self.guardar_hora()
        elif not self.pend_hora:
            self.pend_hora = self.GLib.timeout_add(120, self.guardar_hora)

    def guardar_hora(self):
        self.pend_hora = 0
        m.quitar_pruebas("hora")
        if self.momento:
            manual.poner_hora(momento=self.momento)
        else:
            manual.poner_hora(hora=f"{self.minuto // 60:02d}:{self.minuto % 60:02d}")
        self.refrescar(hora=False)
        return False

    def tecla_dia(self, _c, kv, _code, mod):
        k = self.Gdk.keyval_name(kv) or ""
        paso = 1 if mod & self.Gdk.ModifierType.SHIFT_MASK else 10
        if k in ("Right", "Up", "Left", "Down"):
            self.elegir_minuto((self.minuto + (paso if k in ("Right", "Up") else -paso)) % 1440, True)
        elif k in ("Page_Up", "Page_Down"):
            lista = sorted((h * 60 + mi, k_) for k_, _n, h, mi in self.dia.momentos)
            if k == "Page_Up":
                self.minuto, self.momento = next((x for x in lista if x[0] > self.minuto), lista[0])
            else:
                self.minuto, self.momento = next((x for x in reversed(lista) if x[0] < self.minuto), lista[-1])
            self.guardar_hora()
            self.pintar_hora()
        elif k in ("Home", "End"):
            self.elegir_minuto(0 if k == "Home" else 1439, True)
        else:
            return False
        return True

    def pintar_hora(self):
        h = manual.leer_hora()
        cerca = self.dia.cerca(self.minuto)
        self.l_hora.set_label(f"{self.minuto // 60}:{self.minuto % 60:02d}")
        partes = [cerca[1].lower()] if cerca else []
        f = self.dia.dia
        partes.append("la hora real" if not h else f"{f.day} {manual.MESES[f.month - 1]} · " + ("el reloj corre" if h.get("modo") == "corre" else "congelada"))
        self.l_momento.set_label(" · ".join(partes))
        A = self.Gtk.AccessibleProperty
        self.barra.update_property([A.VALUE_MIN, A.VALUE_MAX, A.VALUE_NOW, A.VALUE_TEXT],
                                   [0.0, 1439.0, float(self.minuto), f"{self.minuto // 60}:{self.minuto % 60:02d}"])
        self.barra.queue_draw()

    def correr_reloj(self, b):
        if not self.callando:
            manual.poner_hora(modo="corre" if b.get_active() else "congelada")
            self.refrescar()

    def hora_real(self):
        m.quitar_pruebas("hora")
        fecha = (manual.leer_hora() or {}).get("fecha")
        manual.quitar("hora")
        if fecha:  # la fecha elegida se queda
            manual.poner_fecha(fecha)
        self.refrescar()

    def poner_fecha(self, f):
        m.quitar_pruebas("fecha", "estacion", "temporada")
        d = manual.poner_fecha(f)
        self.decir("Fecha: " + (manual.texto_hora(d) if d else "hoy"))
        self.refrescar()

    def escribir_fecha(self, e):
        v = e.get_text().strip()
        f = manual.fecha_valida("-".join(reversed(v.replace("/", "-").split("-"))))
        if not f:
            self.decir(f"«{v}» no es una fecha: escribe día y mes, por ejemplo 21-06")
            return
        e.set_text("")
        self.poner_fecha(f)

    def poner_clima(self, k, inten=None):
        m.quitar_pruebas("tiempo")
        if k in (None, "real"):
            manual.quitar("tiempo")
        else:
            con = isinstance(next(c[3] for c in manual.CLIMAS if c[0] == k), dict)
            manual.poner_tiempo(k, (inten or "normal") if con else None)
        self.refrescar()

    def pintar_volumen(self):
        v = round(self.escala.get_value())
        self.b_mudo.set_label(vol.icono(v, self.sonido))
        self.l_vol.set_label(f"{v} %" if self.sonido else "apagado")
        (self.f_vol.remove_css_class if self.sonido else self.f_vol.add_css_class)("callado")

    def mover_volumen(self, *_):
        if self.callando:
            return
        v = round(self.escala.get_value())
        self.sonido = self.sonido or v > 0
        self.pintar_volumen()
        if not self.probar:
            self.muestra.mover(vol.a_volumen(v))
        if not self.pend_vol:
            self.pend_vol = self.GLib.timeout_add(120, self.guardar_volumen)

    def guardar_volumen(self):
        self.pend_vol = 0
        vol.poner(round(self.escala.get_value()), self.sonido)
        return False

    def silenciar(self):
        self.sonido = not self.sonido
        self.pintar_volumen()
        self.guardar_volumen()
        if not self.sonido:
            self.muestra.callar()

    # ─── Eventos ───
    def pagina_eventos(self):
        Gtk = self.Gtk
        self.buscar = Gtk.Entry(placeholder_text="Buscar un evento", hexpand=True)
        self.buscar.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search-symbolic")
        self.buscar.set_icon_activatable(Gtk.EntryIconPosition.PRIMARY, False)
        self.buscar.update_property([Gtk.AccessibleProperty.LABEL], ["Buscar un evento"])
        self.buscar.connect("changed", lambda *_: self.filtrar())
        self.buscar.connect("activate", lambda *_: self.lanzar_primero())
        self.lista_ev = self.caja(sep=8)
        self.nada_ev = self.etiqueta("", "suave", wrap=True, visible=False)
        self.hechos_ev = False
        arriba = self.caja(self.buscar)
        for lado in ("start", "end"):
            getattr(arriba, f"set_margin_{lado}")(20)
        arriba.set_margin_top(8)
        cuerpo = self.pagina(self.nada_ev, self.lista_ev)
        cuerpo.set_margin_top(4)
        return self.caja(arriba, self.rodar(cuerpo), sep=6)

    def hacer_eventos(self):
        """Los grupos con sus fichas; las miniaturas, de pocas en pocas para que la pestaña abra al momento."""
        if self.hechos_ev:
            return
        self.hechos_ev = True
        self.grupos_ev, self.fichas_ev = [], []
        self.g_favoritos = self.grupo_ev("Favoritos")
        cola = []
        for _k, n, li in arbol.EVENTOS:
            g = self.grupo_ev(n)
            for a, t, d in li:
                cola.append((g, a, t, d))

        def poner():
            for _ in range(6):
                if not cola:
                    self.pintar_favoritos()
                    self.filtrar()
                    return False
                g, a, t, d = cola.pop(0)
                self.ficha_ev(g, a, t, d)
            return True
        while self.probar and poner():
            pass
        if not self.probar:
            poner()
            self.GLib.idle_add(poner)

    def grupo_ev(self, titulo):
        t = self.etiqueta(titulo, "seccion")
        f = self.Gtk.FlowBox(selection_mode=self.Gtk.SelectionMode.NONE, column_spacing=4, row_spacing=6, homogeneous=True,
                             min_children_per_line=3, max_children_per_line=3)
        f.add_css_class("fichas")
        self.lista_ev.append(t)
        self.lista_ev.append(f)
        g = dict(titulo=t, flujo=f, fichas=[])
        self.grupos_ev.append(g)
        return g

    def ficha_ev(self, g, a, t, d):
        b = self.ficha(t, m.mini_evento(a), lambda: self.lanzar(a, t), 140, 92, d)
        capa = self.Gtk.Overlay(child=b)
        fija = a in leer_favoritos()
        e = self.boton(ESTRELLA if fija else ESTRELLA_NO, lambda: self.favorito(a), "estrella icono" + (" fija" if fija else ""),
                       halign=self.Gtk.Align.END, valign=self.Gtk.Align.START, margin_top=9, margin_end=9,
                       ayuda=f"{'Quitar' if fija else 'Poner'} {t} en favoritos")
        capa.add_overlay(e)
        hijo = self.Gtk.FlowBoxChild(child=capa, focusable=False)
        hijo.datos = (a, t, sin_tildes(f"{t} {d} {g['titulo'].get_label()}"), e)
        g["fichas"].append(hijo)
        g["flujo"].append(hijo)

    def pintar_favoritos(self):
        g = self.g_favoritos
        for h in g["fichas"]:
            g["flujo"].remove(h)
        g["fichas"] = []
        que = {a: (t, d) for _k, _n, li in arbol.EVENTOS for a, t, d in li}
        favs = leer_favoritos()
        for a in favs:
            self.ficha_ev(g, a, *que[a])
        for gr in self.grupos_ev[1:]:
            for h in gr["fichas"]:
                a, t, _x, e = h.datos
                fija = a in favs
                e.set_label(ESTRELLA if fija else ESTRELLA_NO)
                (e.add_css_class if fija else e.remove_css_class)("fija")

    def favorito(self, a):
        cambiar_favorito(a)
        self.pintar_favoritos()
        self.filtrar()

    def filtrar(self):
        if not self.hechos_ev:
            return
        q = sin_tildes(self.buscar.get_text().strip())
        hay = 0
        for i, g in enumerate(self.grupos_ev):
            n = 0
            for h in g["fichas"]:
                ve = all(p in h.datos[2] for p in q.split()) and not (q and i == 0)  # (buscando, los favoritos no se repiten)
                h.set_visible(ve)
                n += ve
            g["titulo"].set_visible(n > 0)
            g["flujo"].set_visible(n > 0)
            hay += n
        self.nada_ev.set_label(f"Ningún evento con «{self.buscar.get_text()}»")
        self.nada_ev.set_visible(hay == 0)

    def lanzar_primero(self):
        if self.buscar.get_text().strip():
            for g in self.grupos_ev[1:]:
                for h in g["fichas"]:
                    if h.get_visible():
                        return self.lanzar(h.datos[0], h.datos[1])

    def lanzar(self, a, nombre):
        """Lanza el evento; si con el tiempo que hace no se vería, lo dice y ofrece despejar mientras dure."""
        if a in ("@examen", "@entrega", "@cumpleaños", "@constelacion"):  # preguntan algo: su pantalla de siempre
            return self.con_rofi(lambda: m.accion_evento(a, nombre))
        que = m.lo_tapa(a)

        def ya(claro):
            args = m.orden_evento(a, claro)
            self.aparte(lambda: m.cmd("outer-evento", *(["--claro"] if claro else []), *args))
        if que:
            self.preguntar(f"Con {que} no se vería «{nombre}».", [("Despejar mientras dure", lambda: ya(True)),
                                                               ("Que salga igual", lambda: ya(False)), ("Cancelar", None)])
        else:
            ya(False)

    # ─── Fechas ───
    def pagina_fechas(self):
        Gtk = self.Gtk
        self.n_nombre = Gtk.Entry(placeholder_text="Nombre, p. ej. Ana", hexpand=True)
        self.n_dia = Gtk.Entry(placeholder_text="DD-MM", width_chars=6, max_width_chars=6, max_length=5)
        for e, t in ((self.n_nombre, "Nombre de la fecha"), (self.n_dia, "Día y mes")):
            e.update_property([Gtk.AccessibleProperty.LABEL], [t])
            e.connect("activate", lambda *_: self.añadir_fecha())
        self.n_tipo = "cumpleaños"
        tipos, poner = self.segmentos([("cumpleaños", "Cumpleaños"), ("especial", "Especial"), ("aniversario", "Aniversario")],
                                      lambda k: setattr(self, "n_tipo", k), "Tipo de fecha")
        for b in self.hijos(tipos):
            b.set_hexpand(True)
        self.callando = True
        poner("cumpleaños")
        self.callando = False
        self.mias, self.agenda = self.grupo(), self.grupo()
        return self.rodar(self.pagina(self.etiqueta("Añadir una fecha", "seccion primera"),
                                      self.caja(self.n_nombre, self.n_dia, vertical=False),
                                      self.caja(self.caja(tipos, hexpand=True), self.boton("Añadir", self.añadir_fecha, "principal", icono=MAS), vertical=False),
                                      self.etiqueta("Tus fechas", "seccion"), self.mias,
                                      self.etiqueta("Lo que va a pasar", "seccion"), self.agenda))

    def pintar_fechas(self):
        def leer():
            try:
                self.d_mias = [(l_.strip(), n) for l_, n in json.loads(m.cmd("outer-fecha", "list", "--json") or "[]")]
            except ValueError:
                self.d_mias = []

        def pintar():
            for c in (self.mias, self.agenda):
                for h in list(self.hijos(c)):
                    c.remove(h)
            for l_, n in self.d_mias:
                x = re.match(r"(\d\d)-(\d\d)\s+(.+)\s+(cumpleaños|especial|aniversario)\s+(\S.*)$", l_)
                que = f"{int(x[1])} {manual.MESES[int(x[2]) - 1]} · {x[4]} · {x[5]}" if x else ""
                self.mias.append(self.fila(x[3] if x else l_, self.boton(PAPELERA, lambda n_=n: self.borrar_fecha(n_), "papelera icono", ayuda=f"Borrar {n}"), que))
            if not self.d_mias:
                self.mias.append(self.etiqueta("Aún no hay ninguna. Añade un cumpleaños y ese día habrá farolillos junto al fuego.", "suave", wrap=True))
            ag = m.leer_json(m.MENU / "agenda.json", [])
            for e in ag[:40] + [e for e in ag[40:] if e.get("tipo") == "eclipse_luna"]:
                cuando = self.etiqueta(e["cuando"], "suave", width_chars=13, wrap=True, valign=self.Gtk.Align.START)
                textos = self.caja(self.etiqueta(e["titulo"], wrap=True), self.etiqueta(e.get("que", ""), "suave", wrap=True), sep=1, hexpand=True)
                self.agenda.append(self.caja(cuando, textos, vertical=False, sep=10))
            if not ag:
                self.agenda.append(self.etiqueta("Se está preparando la agenda: vuelve en unos segundos.", "suave", wrap=True))
        self.aparte(leer, pintar)

    def añadir_fecha(self):
        n, d = self.n_nombre.get_text().strip(), self.n_dia.get_text().strip().replace("/", "-")
        if not n or not manual.fecha_valida("-".join(reversed(d.split("-")))):
            self.decir("Faltan el nombre o el día: escribe día y mes, por ejemplo 14-03")
            return
        self.aparte(lambda: m.cmd("outer-fecha", "add", n, d, self.n_tipo),
                    lambda: (self.n_nombre.set_text(""), self.n_dia.set_text(""), self.pintar_fechas()))

    def borrar_fecha(self, n):
        self.preguntar(f"¿Borrar «{n}» de tus fechas?", [
            ("Borrar", lambda: self.aparte(lambda: m.cmd("outer-fecha", "rm", n), self.pintar_fechas)), ("Cancelar", None)])

    # ─── Ajustes ───
    def pagina_ajustes(self):
        def elegir(nombre, ops, leer, poner):
            c, marcar = self.segmentos(ops, lambda k: self.aparte(lambda: poner(k)), nombre)
            self.refrescos.append(lambda: marcar(leer()))
            for b in self.hijos(c):
                b.set_hexpand(True)
            return self.caja(self.etiqueta(nombre), c, sep=8)
        solos = [("eDP-1", "Solo portátil"), ("HDMI-A-1", "Solo HDMI")]
        bloques = [self.etiqueta("Versión del fondo", "seccion primera"), self.grupo(
            elegir("Pantallas", [("panoramica", "Panorámica"), ("uno", "Igual en las dos")] + solos,
                   lambda: self.a["solo"] or ("panoramica" if self.a["pref"] == "panoramica" else "uno"),
                   lambda k: m.cmd("outer-disposicion", *(["solo", k] if k in dict(solos) else [k]))),
            elegir("Paisaje", list(estilo.PAISAJES.items()),
                   estilo.elegido, lambda k: m.cmd("outer-estilo", k)),
            elegir("Animación y texto", [("normal", "Normal"), ("discreto", "Sin texto"), ("estatico", "Quieto")],
                   lambda: {"estático": "estatico"}.get(self.a["modo"], self.a["modo"]), m.modo),
            elegir("Al usar el ordenador", [("contemplativa", "Discreto hasta que paras"), ("normal", "Siempre igual")],
                   lambda: self.a["version"], lambda k: m.cmd("outer-version", k)),
            self.interruptor("Vivo a pantalla completa", "Se mueve detrás de las ventanas transparentes; gasta más",
                             lambda: m.valor(self.cfg, "general.pantalla_completa", False), lambda v: self.ajuste("general.pantalla_completa", v)),
            elegir("Cielo", [("real", "Día y noche real"), ("noche", "Siempre de noche")],
                   lambda: "noche" if self.a["tiempo"] == "siempre de noche" else "real", lambda k: self.ajuste("mundo.dia_noche", k == "real")),
            elegir("Calidad gráfica", [(k, n) for k, n, _d in m.CALIDADES], lambda: str(m.valor(self.cfg, "grafica.calidad", "alta")),
                   lambda k: self.ajuste("grafica.calidad", k)),
            self.interruptor("Con batería, un nivel menos", "Vuelve al enchufar", lambda: m.valor(self.cfg, "grafica.bajar_con_bateria", True),
                             lambda v: self.ajuste("grafica.bajar_con_bateria", v)))]

        def apartado(titulo, filas):
            bloques.extend([self.etiqueta(titulo, "seccion"), self.grupo(*filas)])
        for titulo, items in m.INTERRUPTORES:
            filas = []
            for clave, n, d, defecto in items:
                filas.append(self.interruptor(n, d[:1].upper() + d[1:], lambda k=clave, x=defecto: m.valor(self.cfg, k, x),
                                              lambda v, k=clave: self.ajuste(k, v)))
                if clave == "tiempo.activo":
                    c, marcar = self.segmentos([(str(x), str(x)) for x in (0, 2, 5, 8, 10)], lambda k: self.ajuste("tiempo.nieve_bajo", k), "Nieve por debajo de")
                    self.refrescos.append(lambda f=marcar: f(str(m.valor(self.cfg, "tiempo.nieve_bajo", 10))))
                    filas.append(self.fila("Nieve por debajo de… °C", c, "Si la precipitación llega fría"))
            apartado(titulo, filas)
        filas = []
        for k, n, d, desde in m.EFECTOS_LUZ:
            filas.append(self.interruptor(n, f"{d[:1].upper() + d[1:]} · desde calidad {desde}", lambda k_=k: m.valor(self.cfg, f"grafica.{k_}", True),
                                          lambda v, k_=k: self.ajuste(f"grafica.{k_}", v)))
        apartado("Efectos de luz", filas)
        filas = [self.interruptor("Animaciones de temporada", "Salen solas de vez en cuando, y el momento de cada día",
                                  lambda: self.temp.get("eventos", {}).get("activos", True), lambda v: self.ajuste("temporada_eventos.activos", v))]
        for titulo, lista in (("Temporada", arbol.TEMPORADAS), ("Días señalados", arbol.SEÑALADOS)):
            for k, n, d in lista:
                filas.append(self.interruptor(n, d[:1].upper() + d[1:], lambda k_=k: self.temp.get(k_, {}).get("activa", True),
                                              lambda v, k_=k: self.ajuste(f"temporada_deco.{k_}", v)))
            apartado(titulo, filas)
            filas = []
        bloques.append(self.etiqueta("Más", "seccion"))
        bloques.append(self.caja(self.boton("Calibrar la panorámica…", lambda: self.con_rofi(m.calibrar), icono=REGLA),
                               self.boton("Borrar letras guardadas…", lambda: self.con_rofi(m.borrar_letras), icono=PAPELERA), vertical=False))
        return self.rodar(self.pagina(*bloques))

    # ─── Estado ───
    def pagina_estado(self):
        self.l_estado = self.grupo()
        return self.rodar(self.pagina(self.l_estado))

    def pintar_estado(self):
        def leer():
            self.d_estado = m.filas_estado()

        def pintar():
            for h in list(self.hijos(self.l_estado)):
                self.l_estado.remove(h)
            for f in self.d_estado:
                nombre, _, resto = f.replace("Rutina · ", "Rutina: ", 1).replace("Spotify · ", "Spotify: ", 1).partition(": ")
                la = self.etiqueta("", wrap=True, hexpand=True, selectable=False)
                la.set_markup(resto)
                fila = self.caja(self.etiqueta(nombre, "suave", width_chars=17, max_width_chars=17, wrap=True, valign=self.Gtk.Align.START), la, vertical=False, sep=10)
                self.l_estado.append(fila)
        self.aparte(leer, pintar)

    # ─── la ventana ───
    def ver_fondo(self, b):
        """Un escritorio vacío en este monitor mientras el panel está abierto."""
        if self.callando or self.probar:
            return
        if b.get_active():
            try:
                mon = next(x for x in m.json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True, timeout=3).stdout)
                           if x["focused"])
            except (OSError, ValueError, StopIteration, subprocess.TimeoutExpired):
                return
            self.escritorio = mon["activeWorkspace"]["id"]
            self.ir('"emptym"')
        else:
            self.volver_escritorio()

    def ir(self, a):
        subprocess.run(["hyprctl", "dispatch", f"hl.dsp.focus({{ workspace = {a} }})"], capture_output=True, timeout=3)

    def volver_escritorio(self):
        if self.escritorio is not None:
            e, self.escritorio = self.escritorio, None
            self.ir(int(e))

    def encender(self, s, _p):
        if not self.callando:
            self.aparte(lambda: m.cmd("outer-fondo", "on" if s.get_active() else "off"))

    def lo_real(self):
        def f():
            m.VOLCAR = None
            m.volver_a_lo_real()
            return "Todo vuelve a ser lo de verdad"
        self.b_real.set_sensitive(False)
        self.aparte(f, lambda: self.b_real.set_sensitive(True))

    def refrescar(self, hora=True):
        """Los controles, con lo que hay puesto de verdad."""
        self.callando = True
        try:
            self.a = dict(self.a, modo="estático" if m.leer(rutas.ESTADO / "modo") == "fijo" else "discreto" if (rutas.ESTADO / "discreto").exists() else "normal",
                          solo=m.leer(rutas.ESTADO / "solo"), pref=m.leer(rutas.ESTADO / "disposicion", "uno"),
                          version=m.leer(rutas.ESTADO / "version", "contemplativa"))
            self.cfg, self.temp = m.config(), m.config_temporada()
            self.a["tiempo"] = "día y noche real" if self.cfg.get("mundo", {}).get("dia_noche", True) else "siempre de noche"
            for f in self.refrescos:
                f()
            h, ti = manual.leer_hora(), manual.leer_tiempo()
            if hora and not self.pend_hora:
                dia, self.minuto = self.minuto_visto()
                if dia != self.dia.dia:
                    self.dia = Dia(dia)
            self.pintar_hora()
            self.b_corre.set_active(not h or h.get("modo") == "corre")
            self.b_corre.set_sensitive(bool(h))
            self.b_ahora.set_sensitive(bool(h) and not h.get("solo_fecha"))
            for f, b in self.fichas_fecha.items():
                (b.add_css_class if f == ((h or {}).get("fecha") or "hoy") else b.remove_css_class)("puesto")
            puesto = (ti or {}).get("clima") or "real"
            for k, b in self.b_clima.items():
                (b.add_css_class if k == puesto else b.remove_css_class)("puesto")
            con = ti and isinstance(next(c[3] for c in manual.CLIMAS if c[0] == ti["clima"]), dict)
            self.intensidad.set_visible(bool(con))
            if con:
                self.poner_intensidad(ti.get("intensidad") or "normal")
            if not self.pend_vol:
                pct, self.sonido = vol.leer()
                self.escala.set_value(pct)
            self.pintar_volumen()
            self.b_letra.set_visible(bool(m.valor(self.cfg, "letras.activa", False)) and not m.valor(self.cfg, "letras.automatica", False))
            otro = m.cambiado()
            tt, _ = m.tiempo_ahora()
            self.sub.set_label("A tu gusto: " + otro if otro else "Jaén: " + tt)
            (self.sub.add_css_class if otro else self.sub.remove_css_class)("cambiado")
            self.b_real.set_visible(bool(otro))
            if time.monotonic() - self.t_toast > 6:
                self.toast.set_visible(False)
            self.pie.set_visible(bool(otro) or self.toast.get_visible() or self.pregunta is not None)
        finally:
            self.callando = False
        return True

    def ir_a(self, k):
        if k in self.paginas:  # la primera vez, se monta
            hueco = self.pila.get_child_by_name(k)
            pagina = self.paginas.pop(k)()
            pagina.set_vexpand(True)
            hueco.append(pagina)
            self.refrescar()
        self.pila.set_visible_child_name(k)
        self.pestanas[k].set_active(True)
        if k == "eventos":
            self.hacer_eventos()
            self.buscar.grab_focus()
        elif k == "fechas":
            self.pintar_fechas()
        elif k == "estado":
            self.pintar_estado()

    def tecla(self, _c, kv, _code, mod):
        k = self.Gdk.keyval_name(kv) or ""
        if k == "Escape":
            if self.pregunta is not None:
                self.quitar_pregunta()
            elif self.pila.get_visible_child_name() == "eventos" and self.buscar.get_text():
                self.buscar.set_text("")
            else:
                self.cerrar()
            return True
        if mod & self.Gdk.ModifierType.CONTROL_MASK and k in "12345" and k:
            self.ir_a(list(self.pestanas)[int(k) - 1])
            return True
        return False

    def cerrar(self, *_):
        if self.pend_hora:
            self.GLib.source_remove(self.pend_hora)
            self.guardar_hora()
        if self.pend_vol:
            self.GLib.source_remove(self.pend_vol)
            self.guardar_volumen()
        self.volver_escritorio()
        self.app.quit()

    def activar(self, app):
        if self.win is not None:  # (abierto otra vez con el mismo atajo: se cierra)
            return self.cerrar()
        Gtk, LS = self.Gtk, self.LS
        css = Gtk.CssProvider()
        climas = "\n".join(f".cajon button.c-{k}, .cajon button.c-{k}:hover, .cajon button.c-{k}:active "
                           f"{{ background: linear-gradient(to bottom, #{a}, #{b}); }}" for k, (a, b) in CIELO_CLIMA.items())
        css.load_from_string(CSS.format(climas=climas, **vol.colores()))
        Gtk.StyleContext.add_provider_for_display(self.Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        win = self.win = Gtk.Window(application=app, title="Párate a mirar")
        win.set_css_classes(["mando"])
        LS.init_for_window(win)
        LS.set_layer(win, LS.Layer.OVERLAY)
        LS.set_namespace(win, "outer-mando")
        for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(win, b, True)
        LS.set_exclusive_zone(win, -1)
        LS.set_keyboard_mode(win, LS.KeyboardMode.NONE if self.probar else LS.KeyboardMode.EXCLUSIVE)
        self.refrescos = []
        self.a = dict(fondo="", solo="", pref="", modo="", version="", tiempo="")  # (refrescar lo rellena)
        self.dia = Dia(self.minuto_visto()[0])
        self.minuto, self.momento = self.minuto_visto()[1], None

        self.s_fondo = Gtk.Switch(valign=Gtk.Align.CENTER, active=True)
        self.s_fondo.set_tooltip_text("Poner o quitar el fondo")
        self.s_fondo.update_property([Gtk.AccessibleProperty.LABEL], ["Fondo puesto"])
        self.s_fondo.connect("notify::active", self.encender)
        self.b_ver = Gtk.ToggleButton(label=OJO, valign=Gtk.Align.CENTER)
        self.b_ver.set_tooltip_text("Ver el fondo: un escritorio vacío mientras el panel está abierto")
        self.b_ver.update_property([Gtk.AccessibleProperty.LABEL], ["Ver el fondo"])
        for c in ("redondo", "icono"):
            self.b_ver.add_css_class(c)
        self.b_ver.connect("toggled", self.ver_fondo)
        self.sub = self.etiqueta("", "suave", ellipsize=self.Pango.EllipsizeMode.END)
        cabeza = self.caja(self.caja(self.etiqueta("Párate a mirar", "titulo"), self.sub, sep=2, hexpand=True), self.b_ver, self.s_fondo,
                           self.boton(CERRAR, self.cerrar, "redondo icono", ayuda="Cerrar", valign=Gtk.Align.CENTER), vertical=False, sep=10)
        for lado, v in (("start", 20), ("end", 20), ("top", 18), ("bottom", 8)):
            getattr(cabeza, f"set_margin_{lado}")(v)

        self.pila = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120, vexpand=True)
        nav = self.caja(vertical=False, sep=2)
        nav.add_css_class("pista")
        nav.add_css_class("pestanas")
        self.pestanas, self.paginas = {}, {}
        for k, n, f in (("escena", "Escena", self.pagina_escena), ("eventos", "Eventos", self.pagina_eventos), ("fechas", "Fechas", self.pagina_fechas),
                        ("ajustes", "Ajustes", self.pagina_ajustes), ("estado", "Estado", self.pagina_estado)):
            self.pila.add_named(f() if k == "escena" else self.caja(), k)
            self.paginas[k] = f
            b = Gtk.ToggleButton(child=self.con_icono(ICONO_PESTAÑA[k], n, 6), hexpand=True)
            b.update_property([Gtk.AccessibleProperty.LABEL], [n])
            if self.pestanas:
                b.set_group(self.pestanas["escena"])
            b.connect("toggled", lambda b_, k_=k: b_.get_active() and self.pila.get_visible_child_name() != k_ and self.ir_a(k_))
            self.pestanas[k] = b
            nav.append(b)
        del self.paginas["escena"]
        self.pestanas["escena"].set_active(True)

        self.toast = self.etiqueta("", wrap=True, visible=False)
        self.b_real = self.boton("Volver a lo real", self.lo_real, "volver", ayuda="Volver a lo real: la hora, la fecha y el clima de verdad", icono=REAL)
        self.pie = self.caja(self.toast, self.b_real)
        self.pie.add_css_class("pie")

        cajon = self.caja(cabeza, nav, self.pila, self.pie, sep=0, halign=Gtk.Align.END, width_request=ANCHO)
        cajon.set_overflow(Gtk.Overflow.HIDDEN)
        cajon.add_css_class("cajon")
        for lado, v in (("top", 12), ("bottom", 40), ("end", 12)):  # (abajo, la barra de tareas)
            getattr(cajon, f"set_margin_{lado}")(v)
        self.cajon = cajon
        win.set_child(cajon)

        c = Gtk.EventControllerKey()
        c.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        c.connect("key-pressed", self.tecla)
        win.add_controller(c)
        fuera = Gtk.GestureClick()

        def pinchar(_g, _n, x, y):
            ok, r = cajon.compute_bounds(win)
            if ok and not (r.get_x() <= x <= r.get_x() + r.get_width() and r.get_y() <= y <= r.get_y() + r.get_height()):
                self.cerrar()
        fuera.connect("pressed", pinchar)
        win.add_controller(fuera)
        self.refrescar()
        win.present()
        self.GLib.timeout_add(60, self.despues)
        if self.probar:
            import cairo
            win.get_surface().set_input_region(cairo.Region())
        else:
            self.barra.grab_focus()  # (para las flechas)
            win.set_focus_visible(False)  # el contorno, solo al moverse con el teclado: al abrir rodeaba media pantalla y se iba a los 3 s
            threading.Thread(target=m.refrescar_datos, daemon=True).start()
        self.GLib.timeout_add_seconds(2, self.refrescar)

    def despues(self):
        """Lo que no hace falta para la primera imagen: las miniaturas y si el fondo está puesto."""
        def correr():
            fondo = m.cmd("outer-fondo", "estado")
            self.GLib.idle_add(poner, fondo)

        def poner(fondo):
            self.a["fondo"] = fondo
            self.callando = True
            self.s_fondo.set_active(fondo == "activo")
            self.callando = False
            return False

        def fotos():
            for _ in range(3):
                if not cola:
                    return False
                self.cargar_foto(*cola.pop(0))
            return True
        cola, self.fotos = self.fotos, None
        self.GLib.idle_add(fotos)
        threading.Thread(target=correr, daemon=True).start()
        return False

    def captura(self, ruta):
        """El cajón, tal como se ve, sin capturar la pantalla."""
        p = self.Gtk.WidgetPaintable(widget=self.cajon)
        s = self.Gtk.Snapshot()
        w, h = p.get_intrinsic_width(), p.get_intrinsic_height()
        p.snapshot(s, w, h)
        nodo = s.to_node()
        self.win.get_renderer().render_texture(nodo, None).save_to_png(str(ruta))


def recorrer(mando, carpeta):
    """Una captura de cada apartado (--probar)."""
    G = mando.GLib
    pasos = [(k, k) for k in ("escena", "eventos", "fechas", "ajustes", "estado")]

    def ir():
        if not pasos:
            mando.cerrar()
            return False
        k, nombre = pasos.pop(0)
        mando.ir_a(k)
        G.timeout_add(700, lambda: (mando.captura(Path(carpeta) / f"mando_{nombre}.png"), ir()) and False)
        return False
    G.timeout_add(600, ir)


def main(args):
    if args and args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    probar = args[1] if len(args) > 1 and args[0] == "--probar" else None
    try:
        mando = Mando(probar)
    except (ImportError, ValueError) as e:  # (sin GTK 4 o sin la capa: outer-menu sigue con rofi)
        print(f"outer-mando: {e}", file=sys.stderr)
        return 3
    if probar:
        recorrer(mando, probar)
    mando.app.run([])
    return 0 if mando.win is not None or not probar else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
