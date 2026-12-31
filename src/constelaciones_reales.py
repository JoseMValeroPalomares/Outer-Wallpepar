"""K6.3c: las líneas de las constelaciones de verdad (las figuras de siempre, simplificadas), por la designación de
Bayer de sus estrellas en el catálogo (recursos/estrellas/bsc5.npz). Las pinta estrellas_reales.py con las estrellas,
igual de tenues que las inventadas de antes (CONTRASTE["constelaciones"]): un detalle para quien se fija.

Cada figura: cadenas de estrellas («Alp Ori», «Bet1 Cyg»: letra griega abreviada como en el catálogo, número si lo
lleva, constelación); cada cadena se une en orden."""
FIGURAS = {
    "Orión": [["Lam Ori", "Alp Ori", "Zet Ori", "Eps Ori", "Del Ori", "Gam Ori", "Lam Ori"], ["Zet Ori", "Kap Ori"],
              ["Del Ori", "Bet Ori"]],
    "Osa Mayor": [["Eta UMa", "Zet UMa", "Eps UMa", "Del UMa", "Alp UMa", "Bet UMa", "Gam UMa", "Del UMa"]],
    "Osa Menor": [["Alp UMi", "Del UMi", "Eps UMi", "Zet UMi", "Bet UMi", "Gam UMi", "Eta UMi", "Zet UMi"]],
    "Casiopea": [["Eps Cas", "Del Cas", "Gam Cas", "Alp Cas", "Bet Cas"]],
    "Cefeo": [["Alp Cep", "Bet Cep", "Gam Cep", "Iot Cep", "Zet Cep", "Alp Cep"]],
    "Cisne": [["Alp Cyg", "Gam Cyg", "Eta Cyg", "Bet1 Cyg"], ["Del Cyg", "Gam Cyg", "Eps Cyg", "Zet Cyg"]],
    "Lira": [["Alp Lyr", "Zet1 Lyr", "Bet Lyr", "Gam Lyr", "Del2 Lyr", "Zet1 Lyr"]],
    "Águila": [["Gam Aql", "Alp Aql", "Bet Aql"], ["Alp Aql", "Del Aql", "Lam Aql"], ["Del Aql", "Zet Aql"]],
    "Tauro": [["Bet Tau", "Eps Tau", "Del1 Tau", "Gam Tau", "Alp Tau", "Zet Tau"]],
    "Géminis": [["Alp Gem", "Bet Gem"], ["Alp Gem", "Tau Gem", "Eps Gem", "Mu Gem", "Eta Gem"],
                ["Bet Gem", "Del Gem", "Zet Gem", "Gam Gem"]],
    "Can Mayor": [["Bet CMa", "Alp CMa", "Del CMa", "Eps CMa"], ["Del CMa", "Eta CMa"]],
    "Can Menor": [["Alp CMi", "Bet CMi"]],
    "Auriga": [["Alp Aur", "Bet Aur", "The Aur", "Bet Tau", "Iot Aur", "Alp Aur"]],
    "Leo": [["Eps Leo", "Mu Leo", "Zet Leo", "Gam1 Leo", "Eta Leo", "Alp Leo", "The Leo", "Bet Leo", "Del Leo", "Gam1 Leo"]],
    "Boyero": [["Alp Boo", "Eps Boo", "Del Boo", "Bet Boo", "Gam Boo", "Rho Boo", "Alp Boo", "Eta Boo"]],
    "Corona Boreal": [["The CrB", "Bet CrB", "Alp CrB", "Gam CrB", "Del CrB", "Eps CrB"]],
    "Hércules": [["Eps Her", "Zet Her", "Eta Her", "Pi Her", "Eps Her"], ["Zet Her", "Bet Her"]],
    "Escorpio": [["Bet1 Sco", "Del Sco", "Pi Sco"], ["Del Sco", "Sig Sco", "Alp Sco", "Tau Sco", "Eps Sco", "Mu1 Sco",
                                                       "Zet2 Sco", "Eta Sco", "The Sco", "Iot1 Sco", "Kap Sco", "Lam Sco"]],
    "Sagitario": [["Gam2 Sgr", "Del Sgr", "Eps Sgr", "Gam2 Sgr"], ["Del Sgr", "Lam Sgr", "Phi Sgr", "Del Sgr"],
                  ["Phi Sgr", "Sig Sgr", "Tau Sgr", "Zet Sgr", "Phi Sgr"], ["Zet Sgr", "Eps Sgr"]],
    "Pegaso": [["Alp Peg", "Bet Peg", "Alp And", "Gam Peg", "Alp Peg"], ["Alp Peg", "Zet Peg", "The Peg", "Eps Peg"],
               ["Bet Peg", "Eta Peg"]],
    "Andrómeda": [["Alp And", "Del And", "Bet And", "Gam1 And"], ["Bet And", "Mu And", "Nu And"]],
    "Perseo": [["Eta Per", "Gam Per", "Alp Per", "Del Per", "Eps Per", "Zet Per"], ["Alp Per", "Bet Per", "Rho Per"]],
    "Aries": [["Alp Ari", "Bet Ari", "Gam2 Ari"]],
    "Triángulo": [["Alp Tri", "Bet Tri", "Gam Tri", "Alp Tri"]],
    "Cuervo": [["Gam Crv", "Del Crv", "Bet Crv", "Eps Crv", "Gam Crv"], ["Eps Crv", "Alp Crv"]],
    "Virgo": [["Alp Vir", "Gam Vir", "Eta Vir", "Bet Vir"], ["Gam Vir", "Del Vir", "Eps Vir"], ["Alp Vir", "Zet Vir", "Del Vir"]],
    "Libra": [["Alp2 Lib", "Bet Lib", "Gam Lib", "Alp2 Lib"]],
    "Ofiuco": [["Alp Oph", "Kap Oph", "Del Oph", "Eps Oph", "Zet Oph", "Eta Oph", "Bet Oph", "Alp Oph"]],
    "Dragón": [["Bet Dra", "Gam Dra", "Xi Dra", "Nu2 Dra", "Bet Dra"], ["Xi Dra", "Del Dra", "Zet Dra", "Eta Dra",
                                                                         "The Dra", "Iot Dra", "Alp Dra", "Kap Dra", "Lam Dra"]],
    "Flecha": [["Alp Sge", "Del Sge", "Gam Sge"], ["Bet Sge", "Del Sge"]],
    "Delfín": [["Eps Del", "Bet Del", "Alp Del", "Gam2 Del", "Del Del", "Bet Del"]],
    "Liebre": [["Alp Lep", "Bet Lep", "Eps Lep", "Mu Lep", "Alp Lep"]],
}


def segmentos(bayer):
    """Las líneas como pares de índices del catálogo (bayer: el array de designaciones), y las que no se encontraron."""
    indice = {}
    for i, b in enumerate(bayer):
        if b and b not in indice:
            indice[b] = i
    pares, faltan = [], []
    for nombre, cadenas in FIGURAS.items():
        for cad in cadenas:
            for a, b in zip(cad, cad[1:]):
                if a in indice and b in indice:
                    pares.append((indice[a], indice[b]))
                else:
                    faltan += [x for x in (a, b) if x not in indice]
    return pares, sorted(set(faltan))
