#!/usr/bin/env python3
"""K6.3a: el Yale Bright Star Catalogue (5.ª ed. revisada, Hoffleit y Warren; 9.110 estrellas hasta magnitud ~6,5) →
recursos/estrellas/bsc5.npz, lo que usa la capa (estrellas_reales.py): ascensión recta y declinación J2000 (grados),
movimiento propio (″/año), magnitud V, color B−V, número HR y la designación de Bayer («Alp Ori»; «Alp1 Cen») para
las líneas de las constelaciones.

Origen: NASA HEASARC, https://heasarc.gsfc.nasa.gov/FTP/heasarc/dbase/tdat_files/heasarc_bsc5p.tdat.gz (copia en
recursos/estrellas/; datos públicos). Bajado una vez con el permiso del usuario (2026-12-08); esto no usa la red.

  python3 src/catalogo_estrellas.py [ruta del .tdat.gz]
"""
import gzip
import re
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent.parent
ORIGEN = AQUI / "recursos/estrellas/heasarc_bsc5p.tdat.gz"
DESTINO = AQUI / "recursos/estrellas/bsc5.npz"
BAYER = re.compile(r"^\s*\d*\s*([A-Z][a-z]{1,2})\s*(\d?)\s*([A-Z][A-Za-z]{2})\s*$")


def convertir(origen=ORIGEN, destino=DESTINO):
    campos, filas = None, []
    with gzip.open(origen, "rt", encoding="latin-1") as f:
        datos = False
        for linea in f:
            if linea.startswith("line[1] = "):
                campos = linea.split("=", 1)[1].split()
            elif linea.startswith("<DATA>"):
                datos = True
            elif linea.startswith("<END>"):
                break
            elif datos and "|" in linea:
                filas.append(linea.rstrip("\n").split("|"))
    i = {c: campos.index(c) for c in ("hr", "alt_name", "ra", "dec", "vmag", "bv_color", "pmra", "pmdec")}

    def num(v, defecto=np.nan):
        try:
            return float(v)
        except ValueError:
            return defecto

    hr, ra, dec, v, bv, pa, pd, bayer = [], [], [], [], [], [], [], []
    for f in filas:
        r, d, m = num(f[i["ra"]]), num(f[i["dec"]]), num(f[i["vmag"]])
        if np.isnan(r) or np.isnan(d) or np.isnan(m):  # (unas pocas entradas sin posición: novas y no-estrellas)
            continue
        hr.append(int(num(f[i["hr"]], 0)))
        ra.append(r)
        dec.append(d)
        v.append(m)
        bv.append(num(f[i["bv_color"]], 0.6))
        pa.append(num(f[i["pmra"]], 0.0))
        pd.append(num(f[i["pmdec"]], 0.0))
        b = BAYER.match(f[i["alt_name"]])
        bayer.append(f"{b.group(1)}{b.group(2)} {b.group(3)}" if b else "")
    np.savez_compressed(destino, hr=np.array(hr, np.int16), ra=np.array(ra, np.float64), dec=np.array(dec, np.float64),
                        vmag=np.array(v, np.float32), bv=np.array(bv, np.float32), pmra=np.array(pa, np.float32),
                        pmdec=np.array(pd, np.float32), bayer=np.array(bayer))
    return len(hr)


if __name__ == "__main__":
    n = convertir(Path(sys.argv[1]) if len(sys.argv) > 1 else ORIGEN)
    print(f"{n} estrellas → {DESTINO}")
