"""Calendario compartido entre la escena y el menú, sin dependencias gráficas."""
import datetime as dt
from typing import NamedTuple
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("Europe/Madrid")
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
SEMANA = ("pecho", "espalda", "pierna", "pecho", "espalda", "abdomen", "cardio")
ICONOS = frozenset(SEMANA) | {"descanso"}


class Entrada(NamedTuple):
    fecha: dt.date
    dia: str
    nombre: str
    icono: str


def entrada(fecha, cfg):
    i = fecha.weekday()
    dia = DIAS[i]
    dias = cfg.get("dias", {})
    dato = dias.get(dia, {}) if isinstance(dias, dict) else {}
    if not isinstance(dato, dict):
        dato = {}
    icono = dato.get("icono", SEMANA[i])
    if not isinstance(icono, str) or icono not in ICONOS:
        icono = SEMANA[i]
    nombre = dato.get("nombre")
    nombre = " ".join(nombre.split()) if isinstance(nombre, str) else ""
    return Entrada(fecha, dia, nombre or icono.capitalize(), icono)


def actual(t, cfg):
    local = dt.datetime.fromtimestamp(t, ZONA)
    try:
        hora, minuto = map(int, cfg.get("cambio", "04:00").split(":"))
        cambio = dt.time(hora, minuto)
    except (ValueError, AttributeError):
        cambio = dt.time(4)
    # Comparar horas de pared, también al cambiar al horario de verano o de invierno.
    fecha = local.date() - dt.timedelta(days=int(local.time() < cambio))
    return entrada(fecha, cfg)
