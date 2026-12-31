"""
La hierba de las esquinas, muy cerca (revisión de E5, punto 2): grande, desenfocada, en dos capas por esquina, mecida
por el viento real (con viento.Vivos, como los árboles: franjas cizalladas, sin texturas nuevas) y con la luz de ahora:
el cuerpo, verde muy oscuro con la luz del cielo; el borde que mira al Sol, encendido (a contraluz, con el Sol bajo,
dorado) y, con el Sol bajo delante, algo de luz que la atraviesa. De noche, una silueta con un poco de añil (y la
hoguera, que alcanza un poco el borde de la izquierda).

generate.py (Escena.hierba_cerca) la deja en cielo.npz: hc<i> (alfa y tres bordes) y hc_meta.
"""

import time

import numpy as np

import cielo as cl
import cielofisico as cf
import hilos
from viento import LuzSuelta, sueltos
from generate import F32, LUZ_FUEGO

ALB = np.array((0.30, 0.42, 0.16), F32)  # el verde de la hierba (lo multiplica la luz)
NOCHE = np.array((0.010, 0.012, 0.022), F32)  # su silueta de noche, apenas añil
TRASLUZ = np.array((0.85, 1.0, 0.45), F32)  # la luz que atraviesa las hojas
REALCE = 1.0  # más filo a contraluz (efectos.py, calidad alta: mundo.arboles lo pone)


class HierbaCerca:
    def __init__(self, c, vivos):
        self.capas = []
        self.luz_cielo = LuzSuelta(0.01)
        meta = getattr(c, "hc_meta", None)
        if meta is None:
            return
        for i, m in enumerate(np.asarray(meta, F32)):
            arr = getattr(c, f"hc{i}", None)
            if arr is None:
                continue
            x0, y0, b, al, f, amp, tono, lado = (float(v) for v in m)
            nombre = f"hierba{i}"
            arr = np.asarray(arr)
            if vivos is not None:
                vivos.anadir(nombre, x0, y0, x0 + arr.shape[1] / 2, b, al, f, amp, arr.shape[0], arr.shape[1])
            self.capas.append(dict(nombre=nombre, x0=x0, y0=y0, arr=arr, tono=tono, lado=lado, cache=None, canales=None,
                                   aparte=hilos.Aparte(nombre)))
        self.vivos = vivos

    def __bool__(self):
        return bool(self.capas)

    @staticmethod
    def _pintar(o, amb, directo, rim, tras, cielo_rgb, wi, wd):
        """(la mata con esas luces, cuánto cabe de la suelta). cielo_rgb None: esa va suelta."""
        A = o["arr"].astype(F32)
        a, bi, bd, ar = A[..., 0], A[..., 1], A[..., 2], A[..., 3]
        cuerpo = ALB * (amb * F32(1.6) + directo * F32(0.08)) * F32(o["tono"]) + NOCHE  # (a contraluz: vemos su sombra)
        if cielo_rgb is not None:
            cuerpo = cuerpo + np.asarray(cielo_rgb, F32) * F32(0.25)
        rgb = a[..., None] * (cuerpo + tras)
        rgb += (bi * F32(wi) + bd * F32(wd) + ar * F32(0.4))[..., None] * rim
        tope = LuzSuelta.tope(a[..., None] * F32(0.25), rgb, a) if cielo_rgb is None else o.get("tope")
        return cl.en_8bits(cl.rgba(np.minimum(rgb, a[..., None]), a)), tope

    def _poner(self, o, clave, luces):
        """o["cache"] y o["tope"] con esas luces. Si solo ha cambiado un poco la del día, en otro hilo (~28 ms por mata, y son
        dos o tres a la vez): mientras, la de antes. Con un salto (otra hora, un relámpago), ya."""
        ant = o["cache"]
        poco = ant is not None and ant[0][1] == clave[1] and all(
            abs(a - b) <= 8 for x, y in zip(ant[0][0][:4], clave[0][:4]) for a, b in zip(x, y)) and abs(ant[0][0][4] - clave[0][4]) <= 0.1
        if poco and cf.EN_HILO:
            o["aparte"].pedir(lambda: (ant, clave, *self._pintar(o, *luces)))
            return
        arr, o["tope"] = self._pintar(o, *luces)
        o["cache"] = (clave, arr)

    def sprites(self, luz, cielo_rgb, fuego_op, t=None):
        """luz: cielofisico.LuzDia (su coef y su sol); cielo_rgb: luces del cielo (relámpagos…); fuego_op: la hoguera."""
        coef = getattr(luz, "coef", {}) or {}
        sol = getattr(luz, "sol", None)
        amb = np.asarray(coef.get("ambiente", (0, 0, 0)), F32)
        directo = sum((np.asarray(coef.get(n, (0, 0, 0)), F32) for n in ("este", "oeste", "arriba")), np.zeros(3, F32))
        if sol is not None:
            h_s, _, col, lado_sol = sol
            col = np.asarray(col, F32)
        else:
            h_s, col, lado_sol = -20.0, np.zeros(3, F32), 0.0
        bajo = float(np.clip(1 - h_s / 22, 0, 1) * np.clip((h_s + 2) / 3, 0, 1))  # Sol bajo y aún fuera
        rim = col * F32((0.3 + 2.2 * bajo) * (1 + (REALCE - 1) * bajo))  # (el filo es fino y luego se desenfoca)
        tras = col * TRASLUZ * F32(0.05 * bajo)
        q = lambda v, p=0.004: tuple(round(float(x) / p) for x in np.ravel(v))  # noqa: E731
        t = time.time() if t is None else t
        suelta = self.luz_cielo.mirar(t, cielo_rgb)
        fija = (q(amb), q(directo), q(rim), q(tras), round(lado_sol, 2))
        wi = 0.1 + 0.9 * max(0.0, -lado_sol)  # el filo que mira al Sol
        wd = 0.1 + 0.9 * max(0.0, lado_sol)
        out = []
        for o in self.capas:
            aparte = suelta
            lista = o["aparte"].tomar()
            if lista is not None and lista[0][0] is o["cache"]:  # (si entretanto se pintó aquí mismo, esa es la buena)
                o["cache"], o["tope"] = lista[0][1:3], lista[0][3]
            if o["cache"] is None or o["cache"][0] not in ((fija, None if suelta else self.luz_cielo.q), (fija, self.luz_cielo.q)):
                self._poner(o, (fija, None if suelta else self.luz_cielo.q), (amb, directo, rim, tras, None if suelta else cielo_rgb, wi, wd))
            if o["cache"][0][1] is not None:
                aparte = False
            elif max(np.asarray(cielo_rgb) * o["tope"]) > 1:  # (una luz muy fuerte, que se pasaría de la silueta: como siempre)
                aparte = False
                o["cache"] = ((fija, self.luz_cielo.q), self._pintar(o, amb, directo, rim, tras, cielo_rgb, wi, wd)[0])
            bandas = self.vivos.bandas(o["nombre"]) if self.vivos is not None else None
            s = cl.Sprite(o["x0"], o["y0"], o["cache"][1])
            s.bandas = bandas
            out.append(s)
            if aparte:
                if o["canales"] is None:
                    o["canales"] = LuzSuelta.canales(np.repeat(o["arr"][..., :1].astype(F32) * F32(0.25), 3, -1))
                out += sueltos(o, o["canales"], cielo_rgb, bandas)
            elif o["canales"] is not None and not 0 <= t - self.luz_cielo.t < 60:
                o["canales"] = None  # (ya hace rato que no cambia)
            if fuego_op > 0.01:  # la hoguera en el borde que la mira: luz que se suma (alfa 0), siempre la misma
                if o.get("fuego") is None:  # textura; su fuerza (parpadea) va en la opacidad, sin rehacer nada
                    A = o["arr"].astype(F32)
                    borde = np.minimum(A[..., 2] if o["lado"] < 0.5 else A[..., 1], A[..., 0])
                    o["fuego"] = cl.en_8bits(cl.rgba(borde[..., None] * np.asarray(LUZ_FUEGO, F32) * F32(0.05), np.zeros_like(borde)))
                f = cl.Sprite(o["x0"], o["y0"], o["fuego"], opacidad=min(1.0, float(fuego_op)))
                f.bandas = bandas
                out.append(f)
        return out
