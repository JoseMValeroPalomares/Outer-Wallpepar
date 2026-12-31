#!/usr/bin/env python3
"""Fechas de Jaén, cambio de día, escala y vista de una semana completa más descanso."""
import datetime as dt
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import cartel
import rutina
import rutas

SAL = rutas.SALIDAS / "k8/papel"


def main():
    SAL.mkdir(exist_ok=True, parents=True)
    cfg = tomllib.loads(rutas.AJUSTES.read_text())["rutina"]

    def fecha(s, ajustes=None):
        t = dt.datetime.fromisoformat(s).replace(tzinfo=rutina.ZONA).timestamp()
        return rutina.actual(t, ajustes or cfg)

    assert fecha("2027-01-01 03:59").fecha == dt.date(2026, 12, 31)
    assert fecha("2027-01-01 04:00").fecha == dt.date(2027, 1, 1)
    assert fecha("2027-03-28 03:59").dia == "sábado"
    assert fecha("2027-10-31 04:00").dia == "domingo"
    assert fecha("2027-06-02 02:00", {"cambio": "01:59"}).dia == "miércoles"
    assert fecha("2027-06-02 02:00", {"cambio": "55:01"}).dia == "martes"
    assert fecha("2027-06-02 09:00", {"dias": {"miércoles": {"icono": "descanso"}}}).nombre == "Descanso"
    assert fecha("2027-06-02 09:00", {"dias": {"miércoles": {"icono": []}}}).icono == "pierna"

    semana = Image.new("RGB", (4*256, 2*256), "#11151c")
    for i in range(8):
        dia = dt.date(2027, 3, 22) + dt.timedelta(days=i)
        dato = rutina.entrada(dia, cfg if i < 7 else {"dias": {"lunes": {"icono": "descanso"}}})
        assert dato.icono == (rutina.SEMANA + ("descanso",))[i]
        ruta = SAL / f"icono_{i}.png"
        cartel.miniatura(dato, ruta)
        with Image.open(ruta) as im:
            semana.paste(im.resize((256, 256), Image.Resampling.LANCZOS), (i%4*256, i//4*256))
        # La tinta de la hoja es idéntica aunque se cambie el nombre en Estado.
        imagen = ruta.read_bytes()
        cartel.miniatura(dato._replace(nombre="Otra cosa"), ruta)
        assert imagen == ruta.read_bytes()
    semana.save(SAL / "semana.png")
    c = SimpleNamespace(W=1920, k=1.)
    for modo in ("uno/eDP-1", "uno/HDMI-A-1", "pano"):
        p = rutas.FRAMES / modo
        mm = cartel.mm_por_pixel(c, p)
        ancho = cartel.Cartel(c, p).escala * cartel.ANCHO
        assert abs(ancho * mm - cartel.ANCHO_MM) < .001
        print(f"{modo} · {ancho:.1f} px, {ancho*mm:.1f} mm")
    print("Rutina y vista semanal correctas")


if __name__ == "__main__":
    main()
