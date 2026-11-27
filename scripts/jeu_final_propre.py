"""
jeu_final_propre.py -- Jeu de donnees BRVM 2021-2025 PROPRE (hebdomadaire), avec dictionnaire des colonnes.

Regle : un titre est retire s'il ne remplit pas les deux criteres
    1. couverture >= 95 % des semaines  (deja appliquee par preparer_jeu_final.py)
    2. part de rendements hebdomadaires nuls <= 30 %     (liquidite)

Lit    : brvm_data/final/brvm_hebdo_final_long.csv, brvm_data/final/titres_exclus.csv
Ecrit  : brvm_jeu_final/
    brvm_hebdo_propre.csv        donnees au format long (une ligne = un titre x une semaine)
    brvm_hebdo_propre.xlsx       classeur : donnees + matrices semaines x titres + titres + dictionnaire
    dictionnaire_colonnes.csv    description de chaque colonne
    titres_retenus.csv / titres_exclus.csv

Usage  : python jeu_final_propre.py            (seuil de rendements nuls : 0.30)
         python jeu_final_propre.py 0.25
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path("brvm_data/final")
OUT = Path("brvm_jeu_final")
kw = dict(encoding="utf-8-sig")

COLONNES = {
    "Semaine": ("Date", "Vendredi de la semaine (AAAA-MM-JJ). La derniere seance de la semaine peut preceder le vendredi."),
    "Ticker": ("Texte", "Code BRVM du titre."),
    "Nom_action": ("Texte", "Nom de la societe."),
    "Secteur": ("Texte", "Secteur d'activite (pybrvm.get_tickers) ; vide si non renseigne."),
    "Prix_cloture": ("FCFA", "Cours de cloture de la derniere seance de la semaine. Prix ajustes par la source des fractionnements (ex. SNTS) mais PAS des dividendes."),
    "Rendement_prix_simple": ("Fraction", "Prix_t / Prix_(t-1) - 1. Vide si la semaine precedente est absente."),
    "Rendement_prix_log": ("Fraction", "ln(Prix_t / Prix_(t-1)). Vide si la semaine precedente est absente. Variable principale de l'analyse."),
    "Rendement_total": ("Fraction", "(Prix_t + Dividende_xof) / Prix_(t-1) - 1. Vide si la source n'a aucune donnee de dividendes pour le titre (SAFC) ou si la semaine precedente est absente."),
    "Dividende_xof": ("FCFA", "Dividende dont la date ex tombe dans la semaine (0 = aucun connu)."),
    "Quantite_totale": ("Titres", "Somme des quantites echangees sur les seances de la semaine."),
    "Nb_seances": ("Entier", "Nombre de seances de cotation de la semaine (apres retrait des copies de la veille)."),
    "Flag_ex_dividende": ("Booleen", "Vrai si une date ex-dividende tombe dans la semaine : une baisse de prix peut etre mecanique."),
    "Flag_semaine_courte": ("Booleen", "Vrai si la semaine compte moins de 3 seances (jours feries ou titre peu echange)."),
}


def construire(f, tickers_df=None, seuil_nuls=0.30):
    f = f.copy().sort_values(["Ticker", "Semaine"])
    un_pas = f["Semaines_manquantes_avant"].fillna(0) == 0
    f["Rendement_hebdo"] = f["Rendement_hebdo"].where(un_pas)
    f["Rendement_log"] = pd.to_numeric(f["Rendement_log"], errors="coerce").where(un_pas)

    stats = f.groupby("Ticker").agg(
        Nom_action=("Nom_action", "first"),
        Semaines=("Semaine", "nunique"),
        Part_rendements_nuls=("Rendement_log", lambda s: (s == 0).sum() / max(s.notna().sum(), 1)),
        Volatilite_hebdo=("Rendement_log", "std"),
        Dividendes_source_disponible=("Dividendes_source_disponible", "first")).reset_index()
    stats["Part_rendements_nuls"] = stats["Part_rendements_nuls"].round(3)
    stats["Volatilite_hebdo"] = stats["Volatilite_hebdo"].round(4)
    stats["Motif_exclusion"] = np.where(stats["Part_rendements_nuls"] > seuil_nuls,
        "plus de " + f"{seuil_nuls:.0%}" + " de rendements hebdomadaires nuls (titre peu liquide)", "")
    retenus = stats.loc[stats["Motif_exclusion"] == "", "Ticker"].tolist()
    exclus = stats[stats["Motif_exclusion"] != ""]

    g = f[f["Ticker"].isin(retenus)].copy()
    secteur = {}
    if tickers_df is not None:
        secteur = dict(zip(tickers_df["ticker"], tickers_df["sector"]))
    g["Secteur"] = g["Ticker"].map(secteur)
    g = g.rename(columns={
        "Prix_clôture": "Prix_cloture", "Rendement_hebdo": "Rendement_prix_simple",
        "Rendement_log": "Rendement_prix_log", "Rendement_total_hebdo": "Rendement_total",
        "Dividende_semaine": "Dividende_xof", "Nb_seances_cotees": "Nb_seances",
        "Quantité_totale": "Quantite_totale"})
    g["Rendement_total"] = g["Rendement_total"].where(g["Dividendes_source_disponible"])
    g["Semaine"] = pd.to_datetime(g["Semaine"]).dt.strftime("%Y-%m-%d")
    g["Nb_seances"] = g["Nb_seances"].astype(int)
    for c in ["Flag_ex_dividende", "Flag_semaine_courte"]:
        g[c] = g[c].astype(bool)
    g = g[list(COLONNES)].sort_values(["Ticker", "Semaine"]).reset_index(drop=True)
    retenus_df = stats[stats["Ticker"].isin(retenus)].drop(columns="Motif_exclusion")
    return g, retenus_df, exclus


if __name__ == "__main__":
    seuil = float(sys.argv[1]) if len(sys.argv) > 1 else 0.30
    f = pd.read_csv(SRC / "brvm_hebdo_final_long.csv", parse_dates=["Semaine"])
    try:
        import pybrvm
        tk = pybrvm.get_tickers()
    except Exception:  # noqa: BLE001
        tk = None
    g, retenus, exclus_nuls = construire(f, tk, seuil)

    exclus_cov = pd.read_csv(SRC / "titres_exclus.csv")[["Ticker", "Nom_action", "Motif_exclusion"]]
    exclus = pd.concat([exclus_cov, exclus_nuls[["Ticker", "Nom_action", "Motif_exclusion"]]], ignore_index=True)

    OUT.mkdir(exist_ok=True)
    g.to_csv(OUT / "brvm_hebdo_propre.csv", index=False, **kw)
    dico = pd.DataFrame([(k, *v) for k, v in COLONNES.items()], columns=["Colonne", "Unite", "Description"])
    dico.to_csv(OUT / "dictionnaire_colonnes.csv", index=False, **kw)
    retenus.to_csv(OUT / "titres_retenus.csv", index=False, **kw)
    exclus.to_csv(OUT / "titres_exclus.csv", index=False, **kw)

    wide = lambda c: g.pivot(index="Semaine", columns="Ticker", values=c)
    try:
        with pd.ExcelWriter(OUT / "brvm_hebdo_propre.xlsx") as xw:
            g.to_excel(xw, "Donnees_long", index=False)
            wide("Prix_cloture").to_excel(xw, "Prix_cloture")
            wide("Rendement_prix_log").to_excel(xw, "Rendement_log")
            wide("Rendement_total").to_excel(xw, "Rendement_total")
            retenus.to_excel(xw, "Titres_retenus", index=False)
            exclus.to_excel(xw, "Titres_exclus", index=False)
            dico.to_excel(xw, "Dictionnaire", index=False)
        print("Classeur Excel : brvm_jeu_final/brvm_hebdo_propre.xlsx")
    except ImportError:
        print("(pip install openpyxl pour obtenir aussi le classeur Excel)")

    p = wide("Prix_cloture")
    print(f"\nTitres retenus : {len(retenus)} | exclus : {len(exclus)}")
    print(f"{len(g)} lignes | {p.shape[0]} semaines x {p.shape[1]} titres | du {g.Semaine.min()} au {g.Semaine.max()}")
    print("Exclus :"); print(exclus.to_string(index=False))
    print("Fichiers dans", OUT.resolve())
