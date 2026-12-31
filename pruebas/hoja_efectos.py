#!/usr/bin/env python3
"""Los efectos de luz de la fase E, paso E12 (efectos.py), en las horas en que se ven: una foto por caso y una hoja.

  OUTER_CALIDAD=baja  nice -n 19 python3 pruebas/hoja_efectos.py SALIDA_ANTES
  OUTER_CALIDAD=ultra nice -n 19 python3 pruebas/hoja_efectos.py SALIDA_DESPUES
  python3 pruebas/antes_despues.py SALIDA_ANTES SALIDA_DESPUES COMPARATIVA
"""
import hoja_nubes as h

h.CASOS = {
    "a_manana_baja": ("2026-12-12", "08:40", "10 10 20 5 270"),
    "b_dorada": ("2026-12-12", "dorada", "15 20 20 5 270"),
    "c_puesta": ("2026-12-12", "17:30", "15 20 20 5 270"),
    "d_crepusculo": ("2026-12-12", "18:05", "10 10 10 5 270"),
    "e_navidad_noche": ("2026-12-22", "21:30", "0 0 0 5 270"),
    "f_luna_llena": ("2026-12-24", "23:30", "0 0 10 5 270"),
    "g_verano_dorada": ("2027-07-15", "dorada", "10 10 20 5 270"),
}

if __name__ == "__main__":
    h.main()
