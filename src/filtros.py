"""Los filtros de scipy.ndimage que usa la capa, sin cargar scipy entero (132 módulos y 19 MB para tres funciones): se abren
directamente sus dos bibliotecas en C (_nd_image y _ni_label) y aquí va lo poco que hace el envoltorio de Python. Mismos
números, bit a bit (pruebas/m_filtros.py). Si scipy cambia por dentro y no encajan, se usa scipy.ndimage como siempre."""

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import numpy as np

_C = None  # (_nd_image, _ni_label), o False: con scipy


def _abrir(nombre):
    for base in sys.path:
        for f in sorted(Path(base or ".").glob(f"scipy/ndimage/{nombre}.*so")):
            carga = importlib.machinery.ExtensionFileLoader(nombre, str(f))
            m = importlib.util.module_from_spec(importlib.util.spec_from_file_location(nombre, str(f), loader=carga))
            carga.exec_module(m)
            return m
    raise ImportError(nombre)


def _nucleo():
    global _C
    if _C is None:
        try:
            nd, ni = _abrir("_nd_image"), _abrir("_ni_label")
            a = np.zeros((3, 3), np.float32)  # (una prueba con la respuesta sabida)
            a[1, 1] = 1
            b = np.empty_like(a)
            nd.correlate1d(a, np.array([0.25, 0.5, 0.25]), 0, b, 2, 0.0, 0)
            e = np.empty((3, 3), np.int32)
            if b[0, 1] != 0.25 or b[1, 1] != 0.5 or ni._label(a > 0, _CRUZ, e) != 1 or e[1, 1] != 1 or e.sum() != 1:
                raise ImportError("no da lo esperado")
            _C = (nd, ni)
        except Exception as e:  # noqa: BLE001 (lo que sea: con scipy)
            print(f"filtros: con scipy entero ({type(e).__name__}: {e})", flush=True)
            _C = False
    return _C


_CRUZ = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)


def _scipy():
    from scipy import ndimage
    return ndimage


def gaussian_filter(a, sigma):
    """scipy.ndimage.gaussian_filter(a, sigma), con sus valores por defecto (reflejo en los bordes, corte a 4 σ)."""
    a = np.asarray(a)
    if not _nucleo():
        return _scipy().gaussian_filter(a, sigma)
    sigmas = [float(s) for s in (sigma if np.iterable(sigma) else (sigma,) * a.ndim)]
    out = np.zeros(a.shape, a.dtype.name)
    entra = a
    for eje, s in enumerate(sigmas):
        if s <= 1e-15:
            continue
        r = int(4.0 * s + 0.5)
        x = np.arange(-r, r + 1)
        p = np.exp(-0.5 / (s * s) * x**2)
        p = p / p.sum()
        _C[0].correlate1d(entra, p[::-1].astype(np.float64), eje, out, 2, 0.0, 0)
        entra = out
    if entra is a:
        out[...] = a
    return out


def shift(a, d):
    """scipy.ndimage.shift(a, d, order=1, mode="constant")."""
    a = np.asarray(a)
    if not _nucleo():
        return _scipy().shift(a, d, order=1, mode="constant")
    out = np.zeros(a.shape, a.dtype.name)
    _C[0].zoom_shift(a, None, np.asarray([-float(v) for v in d], np.float64), out, 1, 4, 0.0, 0, False)
    return out


def label(m):
    """scipy.ndimage.label(m): (cada trozo con su número, cuántos hay), en cruz."""
    m = np.asarray(m)
    if not _nucleo():
        return _scipy().label(m)
    e = np.empty(m.shape, np.int32)
    return e, _C[1]._label(m, _CRUZ, e)
