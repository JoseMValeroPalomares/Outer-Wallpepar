#!/usr/bin/env python3
"""Comprueba la meteorología de Lumbre con los dos motores de dibujo."""
import os

import numpy as np

os.environ["OUTER_ESTILO"] = "lumbre"
import gpu_vs_numpy as vista
import clima
import estilo
import gpu

c = vista.cargar("uno")
assert estilo.meteo({}) and not estilo.meteo({"meteo_detalle": False})
m = clima.Clima(c, {"niebla": False})
e = m.leer(dict(codigo=45, visib=250, temp=38), 30)
assert e["niebla"] == e["calima"] == 0
m.cfg["niebla"] = True
assert m.leer(dict(codigo=45, visib=250), 30)["niebla"] > .8

n = m.niebla
clima.NIEBLA_SUAVE = False


def banco(t, viento, detalle=True):
    return n.sprites(t, .78, .3, (.65, .65, .66), .7, viento, 0., detalle)[0]


os.environ["OUTER_SHADERS"] = "0"
base = banco(10, 2, False).arr
cpu = banco(10, 2).arr
assert cpu[..., 3][abs(n.altura - 1) < .3].mean() > 3 * cpu[..., 3][n.altura < -1].mean()
assert np.array_equal(banco(10, 2, False).arr, base)
os.environ["OUTER_SHADERS"] = "clima,lluvia"
sp = banco(10, 2)
assert isinstance(sp, gpu.SpriteGL)
np.testing.assert_allclose(sp.arr, cpu, atol=2/255)
assert np.array_equal(banco(10, -5).arr, sp.arr)
assert not n.sprites(11, 0., 0., (1., 1., 1.), 1., 0., 0.)
assert not m.lluvia.sprites(12., 0., 2., .8)


def lluvia(detalle, y=0.):
    capas = m.delante(12., .8, (.6, .6, .6), 0., ("cae",), (0., y, 1., 960, 540), detalle)
    assert capas
    return [s.arr.copy() for s in capas]


def brillo(capas):
    return sum(a[..., :3].mean() for a in capas)


# La misma intensidad que en el menú. Arriba solo hay gotas, abajo también hay charcos.
for motor in ("0", "lluvia"):
    os.environ["OUTER_SHADERS"] = motor
    m.mojado = 1.
    for codigo, mm in ((51, .25), (61, .6), (63, 3), (65, 9), (82, 9), (95, 9)):
        m.estado = m.leer(dict(codigo=codigo, lluvia=mm, temp=15), 30)
        anterior, actual = lluvia(False), lluvia(True)
        assert any(a[..., :3].any() for a in actual)
        assert any(not np.array_equal(a, b) for a, b in zip(anterior, actual, strict=True)), (motor, codigo)
        if codigo in (65, 82):
            assert .66 < brillo(actual) / brillo(anterior) < .83, (motor, codigo)
        if codigo == 63:
            # La luz de las gotas normales queda entre las dos versiones, con la misma lluvia.
            m.estado["suavidad_lluvia"] = 1.
            corta = lluvia(True)
            assert brillo(corta) < brillo(actual) < brillo(anterior), motor
    if motor == "lluvia":
        assert gpu.activa("lluvia") and actual[0].shape[:2] == (540, 960)
        m.estado = m.leer(dict(codigo=63, lluvia=3, temp=15), 30)
        assert not np.array_equal(lluvia(False, c.H-540)[0], lluvia(True, c.H-540)[0])
print("OK · niebla, lluvia normal y fuerte, llovizna, tormenta y ondas en los charcos")
