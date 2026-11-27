"""
preparer_jeu_final.py -- Jeu de donnees hebdomadaire final BRVM 2021-2025 pour l'analyse fonctionnelle.

Lit    : brvm_data/brvm_prix_hebdomadaires_div.csv  (produit par ajouter_dividendes.py)
Ecrit  : brvm_data/final/brvm_hebdo_final_long.csv       titres retenus, format long
         brvm_data/final/prix_hebdo_large.csv             semaines x titres : prix de cloture
         brvm_data/final/rendement_log_large.csv          semaines x titres : rendement log de prix
         brvm_data/final/rendement_total_large.csv        semaines x titres : (prix + dividende) / prix_prec - 1
         brvm_data/final/titres_exclus.csv                titres ecartes et motif
         brvm_data/final/couverture_titres.csv            couverture de tous les titres

Usage  : python preparer_jeu_final.py            (seuil de couverture 0,95)
         python preparer_jeu_final.py 0.90       (autre seuil)

Regles :
 - Un titre est retenu si la part des semaines de la grille qu'il couvre est >= seuil.
 - Aucune valeur manquante n'est remplie : une semaine absente reste NaN.
 - Un rendement n'est calcule que sur une semaine consecutive : s'il manque des semaines juste
   avant, le rendement est mis a NaN (ce serait un rendement sur plusieurs semaines).
 - Rendement total : NaN si la source n'a aucune donnee de dividende pour le titre.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("brvm_data")
OUT = D / "final"
kw = dict(encoding="utf-8-sig")


def preparer(h, seuil=0.95):
    h = h.copy()
    grille = sorted(h["Semaine"].unique())
    cov = h.groupby("Ticker").agg(
        Nom_action=("Nom_action", "first"),
        Semaines=("Semaine", "nunique"),
        Premiere_semaine=("Semaine", "min"), Derniere_semaine=("Semaine", "max"),
        Part_semaines_courtes=("Flag_semaine_courte", "mean"),
        Trou_max_semaines=("Semaines_manquantes_avant", "max"),
        Dividendes_source_disponible=("Dividendes_source_disponible", "first"))
    cov["Couverture"] = (cov["Semaines"] / len(grille)).round(3)

    def motif(r):
        m = []
        if r.Couverture < seuil:
            m.append(f"couverture {r.Couverture:.0%} < {seuil:.0%}")
            if r.Premiere_semaine > pd.Timestamp(grille[0]) + pd.Timedelta(days=60):
                m.append(f"cotation observee a partir du {r.Premiere_semaine.date()}")
            if r.Derniere_semaine < pd.Timestamp(grille[-1]) - pd.Timedelta(days=60):
                m.append(f"derniere cotation observee le {r.Derniere_semaine.date()}")
            if r.Trou_max_semaines >= 8:
                m.append(f"trou de {int(r.Trou_max_semaines)} semaines")
        return "; ".join(m)

    cov["Motif_exclusion"] = cov.apply(motif, axis=1)
    retenus = cov.index[cov["Couverture"] >= seuil].tolist()

    f = h[h["Ticker"].isin(retenus)].copy().sort_values(["Ticker", "Semaine"])
    un_pas = f["Semaines_manquantes_avant"].fillna(0) == 0
    f["Rendement_log"] = pd.to_numeric(f["Rendement_log"], errors="coerce").where(un_pas)
    f["Rendement_total_hebdo"] = f["Rendement_total_hebdo"].where(un_pas & f["Dividendes_source_disponible"])

    def large(col):
        return f.pivot(index="Semaine", columns="Ticker", values=col).reindex(grille)

    return {
        "long": f,
        "prix": large("Prix_clôture"),
        "rend_log": large("Rendement_log"),
        "rend_total": large("Rendement_total_hebdo"),
        "exclus": cov[cov["Couverture"] < seuil].reset_index(),
        "couverture": cov.reset_index(),
        "retenus": retenus,
    }


if __name__ == "__main__":
    seuil = float(sys.argv[1]) if len(sys.argv) > 1 else 0.95
    h = pd.read_csv(D / "brvm_prix_hebdomadaires_div.csv", parse_dates=["Semaine", "Date_derniere_seance"])
    r = preparer(h, seuil)
    OUT.mkdir(parents=True, exist_ok=True)
    r["long"].to_csv(OUT / "brvm_hebdo_final_long.csv", index=False, **kw)
    r["prix"].to_csv(OUT / "prix_hebdo_large.csv", **kw)
    r["rend_log"].to_csv(OUT / "rendement_log_large.csv", **kw)
    r["rend_total"].to_csv(OUT / "rendement_total_large.csv", **kw)
    r["exclus"].to_csv(OUT / "titres_exclus.csv", index=False, **kw)
    r["couverture"].to_csv(OUT / "couverture_titres.csv", index=False, **kw)
    p = r["prix"]
    print(f"Seuil de couverture : {seuil:.0%}")
    print(f"Titres retenus : {len(r['retenus'])} | exclus : {len(r['exclus'])}")
    print(f"Grille : {p.shape[0]} semaines x {p.shape[1]} titres | valeurs manquantes (prix) : {int(p.isna().sum().sum())}")
    print("Exclus :"); print(r["exclus"][["Ticker", "Couverture", "Motif_exclusion"]].to_string(index=False))
    print("Fichiers dans", OUT.resolve())
