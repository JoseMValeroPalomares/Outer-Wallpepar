"""Cambio de paisaje y mapas tras soltar la memoria. No toca los servicios reales."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
os.environ.setdefault("OUTER_ESTILO", "lumbre")

import cielo
import figuras
import laguna
import lumbre
import rutas
import sendero
import sierra
import tienda
import viento


def selector():
    with tempfile.TemporaryDirectory() as d:
        entorno = dict(os.environ, XDG_STATE_HOME=d, PATH=d + os.pathsep + os.environ["PATH"])
        ctl = Path(d) / "systemctl"
        ctl.write_text('#!/bin/sh\ntest "$*" = "--user try-restart cielo-vivo.service" && test -z "$FALLAR"\n')
        ctl.chmod(0o700)

        def orden(nombre, falla=False):
            r = subprocess.run([rutas.BIN / "outer-estilo", nombre], capture_output=True, text=True,
                               env=dict(entorno, FALLAR="1" if falla else ""))
            assert (r.returncode != 0) == falla, r.stderr
            return r.stdout.strip()

        assert orden("estado") == "Paisaje lumbre"
        orden("original")
        assert orden("estado") == "Paisaje original"
        orden("sierra")
        assert orden("estado") == "Paisaje sierra"
        orden("sierra-viva")
        assert orden("estado") == "Paisaje sierra-viva"
        orden("lumbre")
        assert orden("estado") == "Paisaje lumbre"
        orden("original", falla=True)
        assert orden("estado") == "Paisaje lumbre"
        orden("sierra-viva")
        assert orden("estado") == "Paisaje sierra-viva"
        orden("sierra")
        assert orden("estado") == "Paisaje sierra"
        orden("original")
        assert orden("estado") == "Paisaje original"


def bruma():
    intensidad = laguna.bruma_orilla
    frio = {"temp": 7}
    assert 0 < intensidad(3, 280, .1, frio) < intensidad(3, 80, .1, frio)
    assert intensidad(3, 80, .1, {"temp": 30}) < intensidad(3, 80, .1, frio)
    for alt, viento in ((-10, .1), (30, .1), (3, .7)):
        assert intensidad(alt, 80, viento, frio) == 0
    for k in ("lluvia", "niebla", "nieve", "polvo"):
        assert intensidad(3, 80, .1, {k: 1}) == 0


def campamento(c, datos):
    for k in ("vivos_nombres", "vivos_meta", "figura_color", "fx", "fy", "valla"):
        setattr(c, k, datos[k])
    for k in datos.files:
        if k.startswith("vivo") and k[4].isdigit():
            setattr(c, k, datos[k])
    v = viento.Vivos(c)
    escena = lumbre.Campamento(c, v)
    senda = sendero.Sendero(c, sendero.tramo(c))
    assert any(np.allclose(sorted((a[0], b[0])), [senda.x - senda.ancho/2, senda.x + senda.ancho/2])
               for a, b in zip(c.valla, c.valla[1:]))
    assert 0 <= senda.x0 < senda.x0 + senda.base.shape[1] <= c.W
    assert senda.y0 + senda.base.shape[0] == c.H and senda.base[-1, :, 3].max() > 200
    assert 0 < senda.px < senda.x
    assert len(escena.arboles) == 4
    assert all(a[-1] is not None for a in escena.arboles[:2])
    assert not escena.anil(0, 0)
    halo, = escena.anil(-20, 0)
    assert halo.y >= c.perfil.min() - .22 * c.H - 4
    assert 0 < halo.arr[..., 2].max() * halo.opacidad <= 4
    assert not halo.arr[..., 3].any()
    luz = figuras.Luz(c, {}, np.zeros(3), np.zeros(3), 1)
    v.actualizar(15, {"viento_kmh": 38}, 4)
    def pintar(quieto=False, lluvia=0):
        return escena.sprites(luz, -15, {"lluvia": lluvia}, 15, quieto)
    arboles = pintar()
    assert arboles[0].bandas
    assert all(escena.flores[n] for n in ("t1", "t2"))
    assert any(s.arr is escena.chispa for s in arboles)
    assert all(s.arr is not escena.chispa for s in pintar(True) + pintar(lluvia=1))
    assert pintar()[0].arr is arboles[0].arr
    refugio = tienda.sprites(escena.pintor, luz)
    humo = cielo.Sprite(0, 0, np.zeros((60, 30, 4), np.uint8), escala=2)
    assert not tienda.chimenea(c, humo, 15)
    hilo, = tienda.chimenea(c, humo, -2)
    assert hilo.arr is humo.arr and 0 < hilo.escala < humo.escala
    assert hilo.y + hilo.arr.shape[0]*hilo.escala < c.fy
    for madera, ventana in ((True, tienda.ventanal()), (False, tienda.lampara())):
        luz.guirnalda = 0.
        dia = tienda.sprites(escena.pintor, luz, madera)
        assert (dia[0].arr is refugio[0].arr) == madera
        assert all(s.arr is not ventana for s in dia)
        invierno = tienda.sprites(escena.pintor, luz, madera, nieve=.8)
        assert (len(invierno) > len(dia)) == madera
        luz.guirnalda = 1.
        noche = tienda.sprites(escena.pintor, luz, madera)
        assert all(0 <= s.x < s.x + s.arr.shape[1]*s.escala < c.fx - 120*c.k for s in invierno + noche)
        assert len(noche) == len(dia) + 1
        lampara, = [s for s in noche if s.arr is ventana]
        assert not lampara.arr[..., 3].any() and lampara.arr[..., 0].max() > 0
        assert noche[0].arr is tienda.sprites(escena.pintor, luz, madera)[0].arr


def mapas(ruta):
    with np.load(ruta) as d:
        datos = cielo.proyectados(ruta, d, ("visible", "visible_fondo"))
        datos.update({k: d[k].item() for k in ("W", "H", "k", "y0")})
        datos.update(perfil=d["perfil"], cupula=d["cupula"])
        c = cielo.Cielo(datos)
        c._npz, c._sueltos = ruta, {"dia_lejos"}
        antes = c.visible_fondo[c.y0:].astype(np.float32) + c.dia_lejos[..., 0]
        sierra.montar(c)
        ahora = c.visible_fondo[c.y0:].astype(np.float32) + c.dia_lejos[..., 0]
        assert np.max(np.abs(antes - ahora)) < .001
        assert np.array_equal(c.perfil, d["perfil"])
        assert np.count_nonzero(c.visible_fondo != d["visible_fondo"]) > 1000
        assert np.array_equal(cielo.proyectados(ruta, d, ("visible_fondo",))["visible_fondo"], d["visible_fondo"])
        relieve = c.dia_lejos
        c.soltar("dia_lejos")
        assert np.array_equal(c.mapa("dia_lejos"), relieve)
        assert np.array_equal(c.dia_lejos, relieve)
        assert c.espigas.any()
        campamento(c, d)
        print(f"ok · {c.W} × {c.H}")


if __name__ == "__main__":
    selector()
    bruma()
    mapas(rutas.FRAMES / "uno/eDP-1/cielo.npz")
    mapas(rutas.FRAMES / "pano/cielo.npz")
