"""
ajouter_dividendes.py -- Ajoute les dividendes aux fichiers deja produits (sans retelecharger les prix).

Lit    : brvm_data/brvm_prix_nettoyes.csv, brvm_data/brvm_prix_hebdomadaires.csv
Ecrit  : brvm_data/brvm_dividendes.csv                 (tous les dividendes 2021-2025)
         brvm_data/brvm_prix_nettoyes_div.csv          (+ Dividende_xof, Flag_ex_dividende)
         brvm_data/brvm_prix_hebdomadaires_div.csv     (+ Dividende_semaine, Rendement_total_hebdo)
Usage  : python ajouter_dividendes.py

Rendement_total_hebdo = (Prix_t + Dividende_semaine) / Prix_(t-1) - 1
ATTENTION : les prix ne sont PAS ajustes des dividendes ; Rendement_hebdo reste un rendement de prix.
Les montants viennent de pybrvm.get_dividends ; ils suivent les ajustements de la source
(ex. SNTS : dividendes divises par 10 apres le fractionnement d'octobre 2026).
"""

import time
from pathlib import Path

import pandas as pd

import pybrvm

D = Path("brvm_data")
START, END = pd.Timestamp("2021-01-01"), pd.Timestamp("2025-12-31")
kw = dict(index=False, encoding="utf-8-sig")


def charger_dividendes(tickers, getter=None):
    getter = getter or pybrvm.get_dividends
    out = []
    charger_dividendes.source_ok = set()   # titres pour lesquels la source a une page de dividendes
    for i, t in enumerate(tickers, 1):
        try:
            d = getter(t)
        except Exception as e:  # noqa: BLE001
            print(f"[{i}/{len(tickers)}] {t}: erreur ({e})")
            continue
        if d is None or len(d) == 0:
            print(f"[{i}/{len(tickers)}] {t}: aucun dividende")
            charger_dividendes.source_ok.add(t)   # la source repond, mais liste vide
            continue
        d = d.copy()
        d["Ticker"] = t
        charger_dividendes.source_ok.add(t)
        out.append(d)
        time.sleep(0.3)
    if not out:
        raise SystemExit("Aucun dividende recupere.")
    div = pd.concat(out, ignore_index=True)
    for c in ["ex_date", "record_date", "pay_date"]:
        div[c] = pd.to_datetime(div[c], format="%b %d, %Y", errors="coerce")
    div = div.rename(columns={"ex_date": "Date_ex", "record_date": "Date_record",
                              "pay_date": "Date_paiement", "amount_xof": "Dividende_xof"})
    div = div[["Ticker", "Date_ex", "Date_record", "Date_paiement", "Dividende_xof"]]
    return div[(div.Date_ex >= START) & (div.Date_ex <= END)].sort_values(["Ticker", "Date_ex"]).reset_index(drop=True)


def annoter_quotidien(clean, div):
    clean = clean.sort_values(["Ticker", "Date"]).reset_index(drop=True)
    clean["Dividende_xof"] = 0.0
    clean["Flag_ex_dividende"] = False
    for _, r in div.iterrows():
        m = clean[(clean.Ticker == r.Ticker) & (clean.Date >= r.Date_ex)]
        if m.empty:
            continue
        i = m.index[0]  # premiere observation a partir de la date ex
        if (clean.at[i, "Date"] - r.Date_ex).days <= 5:
            clean.at[i, "Dividende_xof"] += r.Dividende_xof
            clean.at[i, "Flag_ex_dividende"] = True
    return clean


def annoter_hebdo(wk, div):
    wk = wk.copy()
    div = div.copy()
    div["Semaine"] = div["Date_ex"].dt.to_period("W-FRI").dt.end_time.dt.normalize()
    s = div.groupby(["Ticker", "Semaine"])["Dividende_xof"].sum().rename("Dividende_semaine").reset_index()
    wk = wk.merge(s, on=["Ticker", "Semaine"], how="left")
    wk["Dividende_semaine"] = wk["Dividende_semaine"].fillna(0.0)
    prec = wk.groupby("Ticker")["Prix_clôture"].shift()
    wk["Rendement_total_hebdo"] = (wk["Prix_clôture"] + wk["Dividende_semaine"]) / prec - 1
    wk["Flag_ex_dividende"] = wk["Dividende_semaine"] > 0
    return wk


if __name__ == "__main__":
    clean = pd.read_csv(D / "brvm_prix_nettoyes.csv", parse_dates=["Date"])
    wk = pd.read_csv(D / "brvm_prix_hebdomadaires.csv", parse_dates=["Semaine", "Date_derniere_seance"])
    div = charger_dividendes(sorted(clean.Ticker.unique()))
    div.to_csv(D / "brvm_dividendes.csv", **kw)
    ok = charger_dividendes.source_ok
    q = annoter_quotidien(clean, div)
    h = annoter_hebdo(wk, div)
    for df_ in (q, h):
        # False = la source n'a AUCUNE donnee de dividende pour ce titre : 0 signifie "inconnu", pas "aucun"
        df_["Dividendes_source_disponible"] = df_["Ticker"].isin(ok)
    q.to_csv(D / "brvm_prix_nettoyes_div.csv", **kw)
    h.to_csv(D / "brvm_prix_hebdomadaires_div.csv", **kw)
    inconnus = sorted(set(clean.Ticker) - ok)
    print("Titres SANS donnees de dividendes dans la source :", inconnus)
    print("Titres avec donnees mais aucun dividende 2021-2025 :", sorted(ok - set(div.Ticker)))
    print(f"{len(div)} dividendes, {div.Ticker.nunique()} titres -> brvm_data/brvm_dividendes.csv")
    print("Fichiers *_div.csv ecrits dans", D.resolve())
