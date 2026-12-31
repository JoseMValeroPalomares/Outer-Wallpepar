#!/usr/bin/env python3
"""K4: lo que hace cada pantalla del menú, sin rofi (se responde por él) y con un estado temporal: la hora, la fecha y el
clima se ponen y se quitan por separado, lo del campamento no caduca, «Volver a lo real» lo quita todo, y probar una fecha
no gasta lo de ese día de verdad.   python3 pruebas/k4_menu.py"""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

AQUI = Path(__file__).resolve().parent.parent
tmp = tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"] = tmp.name
sys.path.insert(0, str(AQUI / "src"))
sys.dont_write_bytecode = True
c = importlib.machinery.SourceFileLoader("outer_menu", str(AQUI / "bin" / "outer-menu"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("outer_menu", c))
c.exec_module(m)
m.avisar = lambda t: avisos.append(t)
avisos, guion, fallos = [], [], 0


def rofi(lineas, *a, **kw):
    """Responde con lo siguiente del guion: un trozo del texto de la fila, o «=texto» escrito; sin guion, Esc."""
    if not guion:
        return None, None
    q = guion.pop(0)
    if q is None:
        return None, None
    if q.startswith("="):
        return -1, q[1:]
    for i, l in enumerate(lineas):
        if q in l:
            return i, l
    raise SystemExit(f"MAL: «{q}» no está en {lineas}")


m.rofi = rofi
E = m.ESTADO
E.mkdir(parents=True, exist_ok=True)


def hacer(pantalla, *pasos):
    guion[:] = list(pasos)
    pantalla()


def ver(ok, que):
    global fallos
    fallos += not ok
    print("ok  " if ok else "MAL ", que)


man = m.manual
hacer(m.escena, "Hora…", "Hora dorada")
ver(man.leer_hora()["momento"] == "dorada" and man.leer_hora()["modo"] == "congelada", "hora dorada, quieta")
hacer(m.escena, "Fecha y temporada", "Halloween")
ver(man.leer_hora()["fecha"] == "10-31" and man.leer_hora()["momento"] == "dorada", "Halloween conserva la hora dorada")
hacer(m.escena, "Hora…", "La hora real")
h = man.leer_hora()
ver(h["fecha"] == "10-31" and h["solo_fecha"] and h["modo"] == "corre", "hora real, pero sigue Halloween y el reloj corre")
hacer(m.escena, "Fecha y temporada", "Hoy")
ver(man.leer_hora() is None, "fecha de hoy: todo real")
hacer(m.escena, "Fecha y temporada", "Día de Pi", None, "Hora…", "Noche")
h = man.leer_hora()
ver(h["fecha"] == "03-14" and h["momento"] == "noche" and h["modo"] == "congelada" and not h.get("solo_fecha"), "Día de Pi y luego, de noche")
hacer(m.escena, "El reloj sigue")
ver(man.leer_hora()["modo"] == "corre", "el reloj corre")
hacer(m.escena, "Fecha y temporada", "Otra fecha", "=21-06")
ver(man.leer_hora()["fecha"] == "06-21", "otra fecha, escrita como DD-MM")
hacer(m.escena, "Hora…", "Otra hora", "=19.42")
ver(man.leer_hora()["hora"] == "19:42", "otra hora, escrita")
(E / "prueba_tiempo").write_text("0 0 0 5 250")
hacer(m.escena, "Clima", "Nieve", "fuerte")
ver(man.leer_tiempo() == {"clima": "nieve", "intensidad": "fuerte"} and not (E / "prueba_tiempo").exists(), "nieve fuerte, y fuera la prueba suelta")
hacer(m.escena, "Batería", "8 %")
ver((E / "prueba_bateria").exists() and (E / "fijas" / "prueba_bateria").exists(), "batería al 8 %, fija")
(E / "prueba_uso").write_text("95")
for n in ("prueba_bateria", "prueba_uso"):  # como si llevaran un día puestas
    for f in (E / n, E / "fijas" / n):
        if f.exists():
            os.utime(f, (1.7e9, 1.7e9))
import cielo_vivo  # noqa: E402
cielo_vivo.caducar_pruebas()
ver((E / "prueba_bateria").exists() and not (E / "prueba_uso").exists(), "la del menú no caduca; la de la terminal, sí")
ver(all(x in m.cambiado() for x in ("19:42", "nieve", "batería")), f"lo cambiado: {m.cambiado()}")
m.volver_a_lo_real()
ver(m.cambiado() is None and not list((E / "fijas").glob("*")), "volver a lo real lo quita todo")
hacer(m.eventos, "Luna roja")
h = man.leer_hora()
ver(h and man.hora_astro(0, h) == man.fecha_luna_roja().timestamp(), "Luna roja fija la fecha completa y la hora")
hacer(m.escena, "Hora…", "Otra hora", "=04.00")
ver(man.leer_hora().get("anio") == h["anio"], "se puede recorrer el eclipse cambiando la hora")
m.volver_a_lo_real()
ver(man.leer_hora() is None, "salir de la prueba de Luna roja")
hacer(m.eventos, "Días señalados", "Día de Pi")
ver((E / "forzar_temporada").read_text().split() == ["pi"], "lanza el momento de Pi")
hacer(m.eventos, "Todos", "Cometa")
ver((E / "forzar").read_text().split() == ["cometa"], "lanza el cometa desde «Todos»")
hacer(m.interruptores, "Calendario de rutina")
ver(m.config()["rutina"]["activa"] is False, "apagar el cartel desde el menú")
hacer(m.interruptores, "Calendario de rutina")
ver(m.config()["rutina"]["activa"] is True, "encender el cartel")
hacer(m.estado, "Rutina · ")
ver(not guion, "Estado incluye el día y la rutina")
hacer(m.escena, "Rutina semanal", "miércoles")
ver(not guion and not man.leer_hora(), "la vista semanal no cambia la fecha")
hacer(m.interruptores, "Letra de Spotify")
ver(m.config()["letras"]["activa"] is True, "encender letras desde Interruptores")
hacer(m.estado, "Spotify · ")
ver(not guion, "Estado incluye Spotify")
import letras  # noqa: E402
with patch.object(letras, "estado_menu", return_value=(letras.Simulado.pista, False)):
    hacer(m.escena, "Autorizar letra de Spotify", "Cancelar")
    ver(not letras.PERMISO.exists(), "cancelar no autoriza la pista")
    hacer(m.escena, "Autorizar letra de Spotify", "OK · enviar una vez")
    ver(letras.consumir_permiso(letras.Simulado.pista) and not letras.consumir_permiso(letras.Simulado.pista),
        "un permiso exclusivo de la canción vista, de un solo uso")
with patch.object(letras, "estado_menu", return_value=(letras.Simulado.pista, "disco")):
    ver(m.estado_letra().endswith("· letra guardada"), "Estado: letra guardada")
with patch.object(letras, "estado_menu", return_value=(letras.Simulado.pista, "red")):
    ver(m.estado_letra().endswith("· letra de LRCLIB"), "Estado: letra de LRCLIB")
with patch.object(letras, "estado_menu", return_value=(letras.Simulado.pista, "sin")):
    ver("ya consultada" in m.estado_letra(), "Estado: sin letra, ya consultada")
    hacer(m.escena, "Autorizar letra de Spotify")
    ver(not letras.PERMISO.exists(), "ya consultada sin letra: no se vuelve a autorizar")
hacer(m.interruptores, "Buscar la letra sin preguntar")
ver(m.config()["letras"]["automatica"] is True, "encender la búsqueda automática")
filas_escena = []
m.VOLCAR = filas_escena
m.escena()
m.VOLCAR = None
ver(not any("Autorizar letra" in f for _, _, fs in filas_escena for f in fs), "con ella, Escena no ofrece autorizar")
hacer(m.interruptores, "Buscar la letra sin preguntar")
ver(m.config()["letras"]["automatica"] is False, "apagarla")
g = letras.Guardadas()
g.guardar(letras.Simulado.pista, letras.SIN)
hacer(m.interruptores, "Borrar letras guardadas", "Cancelar")
ver(g.cuantas() == 1, "cancelar no borra las letras")
hacer(m.interruptores, "Borrar letras guardadas", "Borrar la canción")
ver(g.cuantas() == 0 and avisos[-1] == "Letras guardadas borradas", "borrar letras guardadas vacía la carpeta")
hacer(m.interruptores, "Letra de Spotify")
ver(m.estado_letra() == "letras apagadas", "apagar letras")
hacer(m.interruptores, "Temporada y días", "San Lucas")
ver(m.leer_json(E / "ajustes.json", {}).get("temporada_deco", {}).get("san_lucas") is False, "San Lucas, apagado")
hacer(m.interruptores, "Lluvia → nieve", "2")
ver(m.leer_json(E / "ajustes.json", {}).get("tiempo", {}).get("nieve_bajo") == 2, "umbral de nieve")

import temporada_eventos as te  # noqa: E402
ev = te.EventosTemporada.__new__(te.EventosTemporada)
ev.estado, ev.de_verdad = {"campanadas": 2025}, None
ev.simular(True)
ev.estado["campanadas"] = 2026
ev.guardar()
ev.simular(False)
ver(ev.estado == {"campanadas": 2025} and not te.GUARDADO.exists(), "ver Nochevieja antes de tiempo no gasta las campanadas")
print(f"\n{fallos} fallos")
sys.exit(bool(fallos))
