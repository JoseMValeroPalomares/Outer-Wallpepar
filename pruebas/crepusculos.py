"""Prueba visual de Lumbre. Compara los colores del shader con NumPy en las mismas direcciones del cielo."""
import os

import numpy as np

os.environ["OUTER_ESTILO"] = "lumbre"
import gpu_vs_numpy as vista

import cielofisico as cf
import gpu


def probar():
    c = vista.cargar("uno")
    cfg = {"crepusculos": True}
    cielo, sol = cf.CieloFisico(c, cfg), cf.Sol(c)
    for h, az, cub in ((-12, 118, 0), (-6, 245, 0), (-3, 110, 0), (2, 110, 0),
                       (2, 250, 0), (5, 245, .5), (2, 110, 1), (12, 245, 0), (30, 180, 0)):
        cambia = -6 < h < 12 and cub < .95
        cielo.cubierto = cub
        for modo in ("0", "cielo"):
            os.environ["OUTER_SHADERS"] = modo

            def pintar(activa):
                cfg["crepusculos"] = activa
                spr = cielo.sprites(h, az)
                assert (cielo.rasante > 0) == (activa and cambia)
                if modo == "0":
                    return cielo.rgb
                assert isinstance(spr[0], gpu.SpriteGL)
                return spr[0].arr

            antes = pintar(False)
            despues = pintar(True)
            assert np.array_equal(antes, despues) == (not cambia)
            assert np.array_equal(pintar(False), antes)
            if modo == "cielo" and not cub:
                # Aplicar la misma máscara de terreno que usa el shader en cada centro de píxel.
                y, x = np.mgrid[4:despues.shape[0]:11, 4:c.W:17]
                alt, ang = cf.mirada(c, x + .5, y + .5)
                color = cf.color_cielo(alt, ang, h, az, paleta=cf.luz_rasante(h, az, cub, True))
                visible = np.asarray(c.visible_fondo[y, x], np.float32).reshape(*y.shape, 1)
                delta = despues[y, x, :3] - color * cielo.opacidad * visible
                error = np.max(np.abs(delta)) * 255
                assert error < 2, (h, az, error)
        if h == 2 and not cub:
            sol.sprites(h, az)
            disco = sol.cache[1]
            sol.sprites(h, az, rasante=cf.luz_rasante(h, az, cub, True)[0][0])
            assert np.array_equal(sol.cache[1][..., 3], disco[..., 3])
            assert sol.cache[1][..., 1].max() > disco[..., 1].max()
    print("ok · amanecer, puesta, nubes, noche, disco solar y vuelta al cielo anterior")


if __name__ == "__main__":
    probar()
