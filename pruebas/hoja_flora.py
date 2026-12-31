#!/usr/bin/env python3
"""La flora por temporada y la montaña (fase E, E11): la panorámica en fechas de todo el año (despejado, 13:00) y la
montaña a varias horas de diciembre (el Sol se esconde tras ella). Como pruebas/hoja_nubes.py:

  nice -n 19 python3 pruebas/hoja_flora.py SALIDA_DIR [caso …]   (con OUTER_FRAMES para otros fotogramas)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hoja_nubes as h  # noqa: E402

h.CASOS = {
    "a_enero_almendros": ("2027-02-08", "13:00", "10 0 0 10 270"),
    "b_marzo": ("2027-03-20", "13:00", "10 0 0 10 270"),
    "c_abril": ("2027-04-25", "13:00", "15 0 0 10 270"),
    "d_mayo": ("2027-05-20", "13:00", "15 0 0 10 270"),
    "e_julio": ("2027-07-15", "13:00", "5 0 0 10 270"),
    "f_octubre": ("2027-10-15", "13:00", "10 0 0 10 270"),
    "g_diciembre": ("2026-12-12", "13:00", "10 0 0 10 270"),
    "h_dic_dorada": ("2026-12-12", "dorada", "15 10 0 10 270"),
    "i_dic_puesta": ("2026-12-12", "17:35", "15 10 0 10 270"),
    "j_dic_noche": ("2026-12-26", "22:30", "0 0 0 10 270"),
}

if __name__ == "__main__":
    h.main()
