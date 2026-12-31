#!/usr/bin/env python3
"""K5: busca grabaciones en Wikimedia Commons (la única red aprobada para K5, el usuario, 2026-12-07) y guarda solo los
METADATOS (nombre, duración, tamaño, licencia, autor, descripción, enlace) en pruebas/salidas/k5/candidatos.json.
No descarga audio: eso, k5_bajar.py, solo de los elegidos.

  python3 pruebas/k5_buscar.py [sonido …]

Peticiones: GET https://commons.wikimedia.org/w/api.php (action=query, generator=search en el espacio de archivos,
prop=imageinfo con url|size|mime|extmetadata|metadata). Sin cuenta ni datos del usuario.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = "parate-a-mirar-fondo/1.0 (fondo de escritorio personal; python-urllib)"
SAL = Path(__file__).resolve().parent / "salidas" / "k5"
BUSQUEDAS = {  # sonido: términos (en inglés y castellano; filetype:audio)
    "lluvia_suave": ["light rain", "gentle rain", "rain ambience", "lluvia"],
    "lluvia_fuerte": ["heavy rain", "rain storm", "downpour", "lluvia fuerte"],
    "trueno": ["thunder", "thunderstorm", "trueno"],
    "viento": ["wind", "wind blowing", "wind howling", "viento"],
    "grillos": ["crickets", "cricket night", "Gryllus campestris", "grillos"],
    "buho": ["Strix aluco", "tawny owl", "owl hooting", "cárabo"],
    "hoguera": ["campfire sound", "fireplace sound", "burning wood sound", "Kaminfeuer", "feu de bois", "chimenea fuego",
                "Lagerfeuer"],
    "grillo_arboreo": ["Oecanthus pellucens", "tree cricket"],
    "autillo": ["Otus scops", "scops owl"],
    "campanada": ["church bell", "bell toll", "campana"],
}
LIBRES = re.compile(r"^(cc0|cc[- ]by(-sa)?[- ]?\d|public domain|pd)", re.I)


def pedir(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2, "maxlag": 5})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for intento in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or intento == 4:
                raise
            espera = float(e.headers.get("Retry-After") or 30 * (intento + 1))
            print(f"  (429: espero {espera:.0f} s)", flush=True)
            time.sleep(espera)


def limpio(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def duracion(meta):
    for m in meta or []:
        if m.get("name") in ("length", "playtime_seconds", "duration"):
            try:
                return float(m["value"])
            except (TypeError, ValueError):
                pass
    return None


def buscar(termino):
    d = pedir({"action": "query", "generator": "search", "gsrnamespace": 6, "gsrlimit": 40,
               "gsrsearch": f"{termino} filetype:audio", "prop": "imageinfo",
               "iiprop": "url|size|mime|extmetadata|metadata", "iiextmetadatafilter":
               "LicenseShortName|Artist|ImageDescription|LicenseUrl|AttributionRequired"})
    out = []
    for p in d.get("query", {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = limpio(em.get("LicenseShortName", {}).get("value"))
        out.append({"titulo": p["title"], "url": ii.get("url"), "pagina": ii.get("descriptionurl"),
                    "mime": ii.get("mime"), "bytes": ii.get("size"), "segundos": duracion(ii.get("metadata")),
                    "licencia": lic, "libre": bool(LIBRES.match(lic)), "autor": limpio(em.get("Artist", {}).get("value"))[:120],
                    "descripcion": limpio(em.get("ImageDescription", {}).get("value"))[:300]})
    return out


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    ruta = SAL / "candidatos.json"
    todo = json.loads(ruta.read_text()) if ruta.exists() else {}
    for son in sys.argv[1:] or [s_ for s_ in BUSQUEDAS if s_ not in todo]:
        vistos = {}
        for t in BUSQUEDAS[son]:
            for c in buscar(t):
                vistos.setdefault(c["titulo"], c)
            time.sleep(5)  # (con calma: Wikimedia limita)
        todo[son] = sorted(vistos.values(), key=lambda c: -(c["segundos"] or 0))
        print(f"{son}: {len(vistos)} archivos ({sum(c['libre'] for c in vistos.values())} con licencia libre)", flush=True)
        ruta.write_text(json.dumps(todo, ensure_ascii=False, indent=1))  # (tras cada sonido: se puede seguir)
    print(ruta)


if __name__ == "__main__":
    main()
