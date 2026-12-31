#!/usr/bin/env python3
"""Cambiar de nubes en vivo y recuperar el mismo cielo sin tocar la meteorología."""
import os
import time

import numpy as np

os.environ["OUTER_ESTILO"] = "lumbre"
import gpu_vs_numpy as vista
import gpu
import nubes_reales as nr

c = vista.cargar("uno")
tiempo = dict(bajas=.45, medias=.15, altas=.25)
luz = dict(h=2., xs=c.W * .8, ys=c.H * .8, B=.28, luna=None, clave=0)
for motor in ("0", "nubes"):
    os.environ["OUTER_SHADERS"] = motor
    n = nr.NubesReales(c)
    assert n.cine and not n.sprites(1., None, luz)
    alturas = []
    for i, activo in enumerate((False, True, False)):
        n.cfg = {"nubes_cine": activo}
        n.sprites(1., tiempo, luz)
        n.hilo.join()
        assert n.campos.cine == activo and n.campos.cobertura == tiempo
        if i:
            assert n.dura_fundido == 3 and n.anteriores.cine != activo
            n.t_fundido = time.time() - 1.5
            mezcla = n.sprites(1., tiempo, luz)
            assert len(mezcla) == 2 and all(.4 < s.opacidad < .6 for s in mezcla)
        n.t_fundido = 0.
        s, = n.sprites(1., tiempo, luz)
        assert isinstance(s, gpu.SpriteGL) == (motor == "nubes")
        assert n.anteriores is None and s.opacidad == 1.
        alturas.append(s.arr.copy())
    assert np.abs(alturas[0] - alturas[1]).mean() > .001
    np.testing.assert_allclose(alturas[0], alturas[2], atol=1/255)
    print("OK · cambio, fundido y vuelta al cielo inicial en", "GPU" if motor == "nubes" else "NumPy")
