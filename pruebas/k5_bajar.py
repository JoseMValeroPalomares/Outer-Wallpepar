#!/usr/bin/env python3
"""K5: baja de upload.wikimedia.org SOLO los candidatos elegidos (ELEGIDOS, por título de Commons) a
cache/sonido_k5/originales/<sonido>/, con su ficha (licencia, autor, enlace) en fichas.json. Los archivos son datos: no
se ejecuta nada de ellos (solo los lee ffmpeg). Salta los ya bajados.

  python3 pruebas/k5_bajar.py
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
CAND = AQUI / "pruebas" / "salidas" / "k5" / "candidatos.json"
DEST = AQUI / "cache" / "sonido_k5" / "originales"
UA = "parate-a-mirar-fondo/1.0 (fondo de escritorio personal; python-urllib)"
ELEGIDOS = {
    "lluvia_suave": ["Light Rain Distant Thunder July 5th 2016.wav", "Paisaje sonoro de lluvia en Aguascalientes.wav",
                     "Bourne woods rain 2020-05-10 0800.mp3"],
    "lluvia_fuerte": ["Falling Rain SFX 1 2016-11-19.oga", "Storm en regen - SoundCloud - Raaphorst.ogg",
                      "Storm in Quebec on August 10, 2023.flac"],
    "trueno": ["Good thunderstorm Sept 8 2022.ogg", "Spring thunderstorm in surburbs.ogg",
               "Summer thunderstorm in the woods.ogg"],
    "viento": ["Wind sounds 2020-05-10 1625.mp3", "Wind in Swedish pine forest at 25 mps.ogg",
               "20221229 - Abisko Turiststation at night - Wind and snow.wav"],
    "grillos": ["Crickets choir.ogg", "BioAcoustica 596 9 Gryllus campestris 001r1.flac"],
    "grillo_arboreo": ["BioAcoustica 429 13 Oecanthus pellucens 533b.flac", "Oecanthus pellucens - sound.oga"],
    "buho": ["Tawny owl calling at night in Tuntorp, Brastad, Sweden.ogg", "Strix aluco - Tawny Owl XC494801.mp3",
             "Tawny Owl (Strix aluco) (W1CDR0001519 BD8).ogg"],
    "autillo": ["Zwergohreulen-marina-di-ravenna-2026.ogg", "Syczek, nagranie nawołującego samca.wav",
                "Otus scops - Eurasian Scops Owl XC481631.mp3"],
    "hoguera": ["Campfire sound ambience.ogg", "Dry grass burning in open fireplace.ogg"],
    "campanada": ["St. Moritz (Augsburg) - Glocke 1.wav", "Cloche de l'angélus à Nadaillac de Rouge (46).flac",
                  "Church bell in Opatje selo.flac"],
}


def bajar(url, ruta):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = ruta.with_suffix(ruta.suffix + ".part")
    for intento in range(6):
        try:
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while b := r.read(1 << 20):
                    f.write(b)
            tmp.rename(ruta)
            return
        except urllib.error.HTTPError as e:
            if e.code != 429 or intento == 5:
                raise
            espera = float(e.headers.get("Retry-After") or 60 * (intento + 1))
            print(f"  (429: espero {espera:.0f} s)", flush=True)
            time.sleep(espera)


def main():
    cand = json.loads(CAND.read_text())
    fichas = {}
    total = 0
    for son, titulos in ELEGIDOS.items():
        por_titulo = {c["titulo"][5:]: c for v in cand.values() for c in v}
        for i, t in enumerate(titulos, 1):
            c = por_titulo.get(t)
            if c is None:
                print(f"  ¿{t}? (no está en candidatos.json)")
                continue
            ext = Path(t).suffix.lower()
            ruta = DEST / son / f"{son}_{i}{ext}"
            ruta.parent.mkdir(parents=True, exist_ok=True)
            fichas[f"{son}_{i}"] = {**c, "archivo": str(ruta.relative_to(AQUI))}
            if ruta.exists() and ruta.stat().st_size == c["bytes"]:
                continue
            bajar(c["url"], ruta)
            total += ruta.stat().st_size
            print(f"{son}_{i}: {t} ({ruta.stat().st_size / 1e6:.1f} MB, {c['licencia']})", flush=True)
            time.sleep(15)  # (upload.wikimedia.org limita: con calma)
    (DEST / "fichas.json").write_text(json.dumps(fichas, ensure_ascii=False, indent=1))
    print(f"bajados {total / 1e6:.0f} MB → {DEST}")


if __name__ == "__main__":
    main()
