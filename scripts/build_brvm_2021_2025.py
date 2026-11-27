"""
build_brvm_2021_2025.py -- Jeu de donnees BRVM 2021-2025 en 3 niveaux.

    brvm_prix_bruts.csv         donnees recues de la source, sans transformation
    brvm_prix_nettoyes.csv      doublons / dates / valeurs invalides examines + drapeaux
    brvm_prix_hebdomadaires.csv cloture hebdomadaire, rendements, indicateurs de qualite
    brvm_journal_qualite.csv    journal des anomalies detectees
    brvm_periodes_cotation.csv  premiere / derniere date de cotation par titre
    brvm_lignes_ecartees.csv    seances copiees de la veille (jours feries), ecartees du fichier nettoye

Source : API Sikafinance (meme que le package R BRVM), endpoint
    POST https://www.sikafinance.com/api/general/GetHistos
    corps JSON : {"ticker", "datedeb", "datefin", "xperiod"}

Usage :
    pip install pandas requests          (pybrvm installe : sert pour la liste des tickers)
    python build_brvm_2021_2025.py
    python build_brvm_2021_2025.py SNTS BOAB     # quelques tickers seulement (test)

NOTE : l'API repond {"lst": "", "error": "toolong"} si la periode est trop longue ;
le script travaille donc par fenetres de 89 jours (coupees en deux si besoin).
Le JSON brut de la premiere requete est sauvegarde dans brvm_data/debug_reponse_<TICKER>.json.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from pybrvm.stocks import SIKA_CODES, BRVM_NAMES

START, END = "2021-01-01", "2025-12-31"
OUT = Path("brvm_data")
OUT.mkdir(exist_ok=True)
URL = "https://www.sikafinance.com/api/general/GetHistos"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0",
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.sikafinance.com/",
}
PAUSE = 0.4

# Noms de colonnes possibles dans la reponse -> nom interne
ALIASES = {
    "date": "Date", "dt": "Date",
    "close": "Prix_clôture", "clot": "Prix_clôture", "last": "Prix_clôture", "cloture": "Prix_clôture",
    "open": "Ouverture", "ouv": "Ouverture", "ouverture": "Ouverture",
    "high": "Plus_haut", "haut": "Plus_haut", "plushaut": "Plus_haut",
    "low": "Plus_bas", "bas": "Plus_bas", "plusbas": "Plus_bas",
    "volume": "Quantité_échangée", "vol": "Quantité_échangée", "volumes": "Quantité_échangée",
}


# ---------------------------------------------------------------- collecte
def _find_records(payload):
    """Retourne la liste de dicts de cotations, quelle que soit l'enveloppe JSON."""
    if isinstance(payload, list) and (not payload or isinstance(payload[0], dict)):
        return payload
    if isinstance(payload, dict):
        for v in payload.values():
            r = _find_records(v)
            if r:
                return r
    return []


def _to_num(x):
    if x is None or x == "":
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace("\xa0", "").replace(" ", "").replace(",", ".").replace("%", "")
    try:
        return float(s)
    except ValueError:
        return None


def _post(sika_code, d0, d1):
    body = {"ticker": sika_code, "datedeb": d0, "datefin": d1, "xperiod": "0"}
    r = requests.post(URL, json=body, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def _parse(payload):
    rows = []
    for rec in _find_records(payload):
        row = {}
        for k, v in rec.items():
            name = ALIASES.get(str(k).lower().replace("_", "").replace(" ", ""))
            if name and name not in row:
                row[name] = v
        if "Date" in row and "Prix_clôture" in row:
            rows.append(row)
    return rows


def fetch_window(sika_code, d0, d1, debug_name=None, _poster=None):
    """Telecharge [d0, d1]. Si l'API repond 'toolong', coupe la periode en deux."""
    payload = (_poster or _post)(sika_code, d0, d1)
    if debug_name:
        (OUT / f"debug_reponse_{debug_name}.json").write_text(
            json.dumps(payload, ensure_ascii=False)[:20000], encoding="utf-8")
    err = payload.get("error") if isinstance(payload, dict) else None
    if err == "toolong":
        a, b = pd.Timestamp(d0), pd.Timestamp(d1)
        if (b - a).days < 1:
            raise RuntimeError(f"API : 'toolong' meme pour 1 jour ({d0})")
        mid = a + (b - a) / 2
        left = fetch_window(sika_code, d0, mid.strftime("%Y-%m-%d"), None, _poster)
        right = fetch_window(sika_code, (mid + pd.Timedelta(days=1)).strftime("%Y-%m-%d"), d1, None, _poster)
        return left + right
    if err:
        raise RuntimeError(f"API : {err}")
    return _parse(payload)


def collect(tickers, fetcher=fetch_window):
    frames = []
    # Fenetres de 89 jours (valeur par defaut du package R ; l'API refuse les periodes trop longues)
    starts = pd.date_range(START, END, freq="89D")
    years = [(a.strftime("%Y-%m-%d"), min(a + pd.Timedelta(days=88), pd.Timestamp(END)).strftime("%Y-%m-%d"))
             for a in starts]
    for i, t in enumerate(tickers, 1):
        rows = []
        for j, (a, b) in enumerate(years):
            try:
                rows += fetcher(SIKA_CODES[t], a, b, t if (i == 1 and j == 0) else None)
            except Exception as e:  # noqa: BLE001
                print(f"   [!] {t} {a}->{b}: {e}")
            time.sleep(PAUSE)
        if rows:
            df = pd.DataFrame(rows)
            df["Ticker"] = t
            df["Nom_action"] = BRVM_NAMES.get(t, t)
            frames.append(df)
        print(f"[{i}/{len(tickers)}] {t}: {len(rows)} lignes")
    if not frames:
        raise SystemExit("Aucune donnee recuperee. Voir brvm_data/debug_reponse_*.json")
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------- niveau 1 : bruts
def make_raw(df):
    """Format long, valeurs telles que recues (seulement renommage + typage de base)."""
    raw = df.copy()
    raw["Date_source"] = raw["Date"].astype(str)
    raw["Date"] = pd.to_datetime(raw["Date"], dayfirst=True, errors="coerce")
    for c in ["Prix_clôture", "Ouverture", "Plus_haut", "Plus_bas", "Quantité_échangée"]:
        raw[c] = raw[c].map(_to_num) if c in raw else None
    cols = ["Date", "Ticker", "Nom_action", "Prix_clôture", "Ouverture",
            "Plus_haut", "Plus_bas", "Quantité_échangée", "Date_source"]
    return raw[cols].sort_values(["Ticker", "Date"]).reset_index(drop=True)


# ---------------------------------------------------------------- niveau 2 : nettoyes
def make_clean(raw):
    log = []
    df = raw.copy()

    def note(mask, probleme):
        for _, r in df[mask].iterrows():
            log.append({"Ticker": r.Ticker, "Date": r.Date_source, "Probleme": probleme})

    note(df["Date"].isna(), "date illisible (ligne supprimee)")
    df = df[df["Date"].notna()]

    hors = (df["Date"] < START) | (df["Date"] > END)
    note(hors, "hors periode (ligne supprimee)")
    df = df[~hors]

    # En cas de doublon, on garde l'occurrence qui a un prix valide (> 0), sinon la derniere
    df = df.assign(_ok=df["Prix_clôture"].fillna(0) > 0).sort_values(
        ["Ticker", "Date", "_ok"], kind="stable")
    dup = df.duplicated(["Ticker", "Date"], keep="last")
    note(dup, "doublon Ticker+Date (occurrence valide conservee)")
    df = df[~dup].drop(columns="_ok").copy()

    df["Flag_week_end"] = df["Date"].dt.dayofweek >= 5
    note(df["Flag_week_end"], "date de week-end (conservee, a verifier)")

    # Prix <= 0 ou absent : mis en NaN (jamais remplace par 0), signale
    bad = df["Prix_clôture"].isna() | (df["Prix_clôture"] <= 0)
    df["Flag_prix_invalide"] = bad
    note(bad, "prix de cloture absent ou <= 0 (mis a NaN)")
    df.loc[bad, "Prix_clôture"] = float("nan")

    # --- Copies de la veille (jours feries / pannes : la source recopie la derniere ligne) ---
    # 1) Jour de marche ferme : une date ou au moins `seuil` titres ont meme cloture ET meme volume
    #    que la veille. On y ecarte toutes les lignes dont cloture et volume sont inchanges
    #    (l'ouverture peut differer : la source met la cloture de la veille).
    # 2) Autres dates : copie stricte (OHLC + volume identiques) ecartee seulement si volume >= 100 ;
    #    en dessous, une coincidence est possible (titres tres peu echanges) : signalee, conservee.
    df = df.sort_values(["Ticker", "Date"])
    cols = ["Prix_clôture", "Ouverture", "Plus_haut", "Plus_bas", "Quantité_échangée"]
    prev = df.groupby("Ticker")[cols].shift()
    cv_ident = (df["Prix_clôture"] == prev["Prix_clôture"]) & (df["Quantité_échangée"] == prev["Quantité_échangée"])
    tout_ident = (df[cols] == prev).all(axis=1)
    n_tit = df["Ticker"].nunique()
    seuil = max(2, min(15, int(0.4 * n_tit)))
    nb_copies_jour = (cv_ident & (df["Quantité_échangée"] > 0)).groupby(df["Date"]).transform("sum")
    jour_ferme = nb_copies_jour >= seuil
    copie = (jour_ferme & cv_ident) | (tout_ident & (df["Quantité_échangée"] >= 100))
    df["Flag_copie_possible"] = tout_ident & (df["Quantité_échangée"] > 0) & (df["Quantité_échangée"] < 100) & ~copie
    note(copie, "copie de la seance precedente (jour ferie / panne source) : ecartee du fichier nettoye")
    note(df["Flag_copie_possible"], "copie possible, petit volume (< 100) : conservee")
    ecartees = df[copie].drop(columns=["Date_source"]).copy()
    df = df[~copie].copy()

    # --- Variations fortes, mesurees en JOURS OUVRES entre deux observations d'un meme titre ---
    # Sur k jours ouvres, k seances ont pu avoir lieu : une variation n'est suspecte que si elle depasse
    # ce que k seances au plafond permettraient (plafond suppose +-7,5 %/seance, tolerance 0,5 point ;
    # hypothese a verifier aupres de la BRVM). Signale, jamais corrige.
    g = df.groupby("Ticker")
    ret = g["Prix_clôture"].pct_change(fill_method=None)
    prev_date = g["Date"].shift()
    ok = prev_date.notna()
    k = pd.Series(np.nan, index=df.index)
    k[ok] = np.busday_count(prev_date[ok].values.astype("datetime64[D]"),
                            df.loc[ok, "Date"].values.astype("datetime64[D]"))
    k = k.clip(lower=1)
    haut = 1.075 ** k - 1 + 0.005
    bas = 0.925 ** k - 1 - 0.005
    df["Ecart_jours_ouvres"] = k
    df["Flag_variation_forte"] = (ret > haut) | (ret < bas)
    df["Flag_saut_extreme"] = ret.abs() > 0.5
    note(df["Flag_variation_forte"], "variation superieure au plafond cumule sur k jours ouvres (a verifier, non corrigee)")
    df["Flag_ecart_long"] = (df["Date"] - prev_date).dt.days > 10  # trou > 10 jours

    df["Flag_volume_nul"] = df["Quantité_échangée"].fillna(0) == 0
    clean = df.drop(columns=["Date_source"]).reset_index(drop=True)

    periodes = (clean.dropna(subset=["Prix_clôture"]).groupby(["Ticker", "Nom_action"])["Date"]
                .agg(Premiere_cotation="min", Derniere_cotation="max", Nb_seances="count")
                .reset_index())
    return clean, pd.DataFrame(log, columns=["Ticker", "Date", "Probleme"]), periodes, ecartees


# ---------------------------------------------------------------- niveau 3 : hebdo
def make_weekly(clean):
    d = clean.dropna(subset=["Prix_clôture"]).copy()
    d["Semaine"] = d["Date"].dt.to_period("W-FRI").dt.end_time.dt.normalize()  # vendredi
    g = d.sort_values("Date").groupby(["Ticker", "Nom_action", "Semaine"])
    wk = g.agg(Date_derniere_seance=("Date", "last"),
               Prix_clôture=("Prix_clôture", "last"),
               Quantité_totale=("Quantité_échangée", "sum"),
               Nb_seances_cotees=("Date", "count")).reset_index()
    wk = wk.sort_values(["Ticker", "Semaine"])
    wk["Rendement_hebdo"] = wk.groupby("Ticker")["Prix_clôture"].pct_change()
    wk["Rendement_log"] = (wk["Prix_clôture"] / wk.groupby("Ticker")["Prix_clôture"].shift()).apply(
        lambda x: pd.NA if pd.isna(x) else __import__("math").log(x))
    # Qualite : ecart entre semaines consecutives cotees (>1 semaine = trou)
    ecart = wk.groupby("Ticker")["Semaine"].diff().dt.days
    wk["Semaines_manquantes_avant"] = (ecart // 7 - 1).clip(lower=0)
    wk["Flag_semaine_courte"] = wk["Nb_seances_cotees"] < 3
    wk["Flag_illiquide"] = wk["Quantité_totale"].fillna(0) == 0
    return wk.reset_index(drop=True)


# ---------------------------------------------------------------- main
def run(tickers, fetcher=fetch_window):
    df = collect(tickers, fetcher)
    raw = make_raw(df)
    clean, log, periodes, ecartees = make_clean(raw)
    weekly = make_weekly(clean)
    kw = dict(index=False, encoding="utf-8-sig")  # utf-8-sig : accents OK dans Excel
    raw.to_csv(OUT / "brvm_prix_bruts.csv", **kw)
    clean.to_csv(OUT / "brvm_prix_nettoyes.csv", **kw)
    weekly.to_csv(OUT / "brvm_prix_hebdomadaires.csv", **kw)
    log.to_csv(OUT / "brvm_journal_qualite.csv", **kw)
    periodes.to_csv(OUT / "brvm_periodes_cotation.csv", **kw)
    ecartees.to_csv(OUT / "brvm_lignes_ecartees.csv", **kw)
    print(f"\nbruts={len(raw)}  nettoyes={len(clean)}  hebdo={len(weekly)}  anomalies={len(log)}")
    print(f"Fichiers dans : {OUT.resolve()}")
    print(f"copies de la veille ecartees={len(ecartees)}")
    return raw, clean, weekly, log, periodes


if __name__ == "__main__":
    chosen = [t.upper() for t in sys.argv[1:]] or sorted(SIKA_CODES)
    run(chosen)
