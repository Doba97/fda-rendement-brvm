# Jeu de données BRVM 2021-2025 : collecte, nettoyage et fichier final

Projet : *Analyse de données fonctionnelles des trajectoires de rendements des actions de la BRVM (2021-2025).*

Ce document décrit, étape par étape, comment les données ont été collectées et nettoyées jusqu'à l'obtention du fichier propre **`brvm_jeu_final/brvm_hebdo_propre.csv`**.

- **Période** : 1er janvier 2021 au 31 décembre 2025
- **Fréquence** : hebdomadaire (les cotations quotidiennes sont conservées pour les contrôles)
- **Résultat** : 34 actions × 261 semaines
- **Date de collecte** : novembre 2026

---

## Le jeu de données final, ses variables et la variable d'intérêt

### Le jeu de données final

Le jeu de données final obtenu est **`brvm_jeu_final/brvm_hebdo_propre.csv`** : les cours hebdomadaires de **34 actions cotées à la BRVM**, sur **261 semaines**, de la semaine du 4 au 8 janvier 2021 (étiquetée 2021-01-08) à celle de fin décembre 2025 (étiquetée 2026-01-02). Une ligne correspond à une action observée une semaine donnée (format long), soit 8 868 lignes (34 × 261 − 6 semaines sans cotation). On dispose donc de **34 courbes observées en 261 points**.

### Les variables (13)

| N° | Variable | Rôle | Description |
|---|---|---|---|
| 1 | `Semaine` | Temps | Vendredi de la semaine (AAAA-MM-JJ) |
| 2 | `Ticker` | Identifiant | Code BRVM du titre |
| 3 | `Nom_action` | Identifiant | Nom de la société |
| 4 | `Secteur` | Identifiant | Secteur d'activité (vide si non renseigné) |
| 5 | `Prix_cloture` | Niveau | Cours de clôture de la dernière séance de la semaine (FCFA) |
| 6 | `Rendement_prix_simple` | Rendement | Prix_t / Prix_(t−1) − 1 |
| 7 | **`Rendement_prix_log`** | **Rendement (variable d'intérêt)** | ln(Prix_t / Prix_(t−1)) |
| 8 | `Rendement_total` | Rendement (robustesse) | Rendement incluant les dividendes ; vide pour SAFC |
| 9 | `Dividende_xof` | Auxiliaire | Dividende détaché dans la semaine (FCFA) |
| 10 | `Quantite_totale` | Auxiliaire | Quantité échangée dans la semaine |
| 11 | `Nb_seances` | Auxiliaire | Nombre de séances de cotation de la semaine |
| 12 | `Flag_ex_dividende` | Indicateur | Une date ex-dividende tombe dans la semaine |
| 13 | `Flag_semaine_courte` | Indicateur | Moins de 3 séances dans la semaine |

### La variable d'intérêt

La variable qui nous intéresse est le **rendement logarithmique hebdomadaire**, `Rendement_prix_log` :

r(i, t) = ln( Prix(i, t) / Prix(i, t−1) )

Elle permet de comparer des actions dont le niveau de prix est très différent (de l'ordre de 200 à 30 000 FCFA) sans confondre profil de performance et niveau de cours, et les rendements log s'additionnent dans le temps. Les cours (`Prix_cloture`) servent à construire les objets fonctionnels ; les rendements totaux (`Rendement_total`) servent de contrôle de robustesse.

Les **objets fonctionnels** étudiés (une courbe par action) dérivent de cette variable :

| Objet | Définition | Interprétation |
|---|---|---|
| **Trajectoire cumulée** | X(i, t) = somme des r(i, s) pour s ≤ t, calculée depuis les prix : ln(Prix(i, t) / Prix(i, 0)) | Performance de l'action depuis le début de la période |
| **Rendement instantané lissé** | Dérivée de la trajectoire lissée | Rendement « continu » débruité |

La trajectoire est calculée depuis les prix, et non en cumulant les rendements, pour ne pas fausser les titres qui ont des semaines manquantes (BNBC, STAC, SAFC).

### La trajectoire cumulée expliquée simplement

La trajectoire cumulée est l'évolution du gain total depuis le début, semaine après semaine. On peut la comparer à un compte en banque : chaque rendement hebdomadaire est un mouvement du compte (+5 aujourd'hui, −5 la semaine suivante), et la trajectoire cumulée est le solde, obtenu en additionnant tous les mouvements depuis le début. Les mouvements zigzaguent, alors que le solde forme une courbe continue qui raconte l'histoire de l'action.

**Exemple** (chiffres inventés) : une action vaut 1 000 FCFA au départ.

| Semaine | Prix | Rendement de la semaine | Trajectoire cumulée |
|---|---|---|---|
| 0 | 1 000 | (début) | 0 |
| 1 | 1 050 | +0,049 | 0,049 |
| 2 | 1 000 | −0,049 | 0,000 |
| 3 | 1 100 | +0,095 | 0,095 |

La dernière colonne s'obtient en additionnant la colonne du milieu. À la semaine 2, le cumul vaut 0 : l'action est revenue à son prix de départ. À la semaine 3, il vaut 0,095 : l'action a gagné environ 10 % depuis le début.

**Avec les données de ce projet** : SNTS finit à 0,72 (prix multiplié par environ 2 : 1 270 → 2 612 FCFA), STBC à 3,63 (prix multiplié par environ 38) et ORGT à −0,49 (prix en baisse : 3 900 → 2 400 FCFA). Toutes les actions commencent à 0, quel que soit leur prix de départ, ce qui permet de les comparer sur un même graphique.

**Pourquoi cette courbe plutôt que les rendements** : le graphique des rendements ressemble à du bruit qui oscille autour de zéro, alors que celui du cumul monte, descend ou reste plat. C'est une forme lisse qu'on peut lisser, comparer d'une action à l'autre et analyser, comme les courbes de température des villes. La seule différence avec les villes est que la température est déjà une courbe, alors que pour les actions on la construit en cumulant les rendements.

---

## 1. Résumé du processus

```
Source (API Sikafinance + dividendes via pybrvm)
        │
        ▼  build_brvm_2021_2025.py
  brvm_prix_bruts.csv ───► brvm_prix_nettoyes.csv ───► brvm_prix_hebdomadaires.csv
  (40 titres, 47 568 lignes)   (45 302 lignes)              (hebdomadaire)
        │
        ▼  ajouter_dividendes.py
  brvm_dividendes.csv + fichiers *_div.csv
        │
        ▼  preparer_jeu_final.py        (critère 1 : couverture ≥ 95 %)
  brvm_data/final/   → 35 titres
        │
        ▼  jeu_final_propre.py          (critère 2 : ≤ 30 % de rendements nuls)
  brvm_jeu_final/brvm_hebdo_propre.csv  → 34 titres × 261 semaines
```

| Ordre | Script | Rôle | Sortie principale |
|---|---|---|---|
| 1 | `build_brvm_2021_2025.py` | Collecte des cours quotidiens et nettoyage | `brvm_data/brvm_prix_bruts.csv`, `brvm_prix_nettoyes.csv`, `brvm_prix_hebdomadaires.csv` |
| 2 | `ajouter_dividendes.py` | Ajout des dividendes et des rendements totaux | `brvm_data/*_div.csv`, `brvm_dividendes.csv` |
| 3 | `preparer_jeu_final.py` | Sélection des titres selon la couverture | `brvm_data/final/` |
| 4 | `jeu_final_propre.py` | Sélection selon la liquidité, noms de colonnes finaux | `brvm_jeu_final/` |

---

## 2. Installation

```bash
git clone https://github.com/kouameruben/pybrvm.git
cd pybrvm
pip install -e ".[dev]"
```

**Problème rencontré** : l'installation échoue avec `No module named 'setuptools.backends'`. Le `pyproject.toml` du dépôt déclare un `build-backend` qui n'existe pas. Correction appliquée dans la copie locale :

```toml
[build-system]
requires = ["setuptools>=64", "wheel"]
build-backend = "setuptools.build_meta"        # au lieu de setuptools.backends._legacy:_Backend

[project.optional-dependencies]
dev = ["pytest>=7.0"]
```

---

## 3. Collecte des données (étape 1)

### 3.1 Sources

| Donnée | Source | Moyen d'accès |
|---|---|---|
| Cours quotidiens (ouverture, haut, bas, clôture, volume) | Sikafinance | API `POST https://www.sikafinance.com/api/general/GetHistos` (paramètres `ticker`, `datedeb`, `datefin`, `xperiod`) |
| Liste des titres et noms | `pybrvm` | `SIKA_CODES`, `BRVM_NAMES` |
| Dividendes | stockanalysis.com | `pybrvm.get_dividends(ticker)` |
| Secteurs | `pybrvm` | `pybrvm.get_tickers()` |

### 3.2 Limites découvertes de `pybrvm`

- `pybrvm.get_stock()` **ne permet pas** de choisir une période : il lit une page statique et ne renvoie que les ~25 dernières séances. Il ne peut donc pas fournir 2021-2025.
- Le script interroge à la place directement l'API de Sikafinance, qui accepte des dates de début et de fin.
- L'API répond `{"lst": "", "error": "toolong"}` quand la période demandée est trop longue. Le script découpe donc la période en **fenêtres de 89 jours** (valeur par défaut du package R `BRVM`), et recoupe une fenêtre en deux si l'API répond encore « toolong ».

### 3.3 Résultat de la collecte

40 titres, 47 568 lignes quotidiennes brutes sur la période. Le fichier `brvm_prix_bruts.csv` contient la source telle que reçue (colonnes renommées et typées, aucun calcul).

---

## 4. Nettoyage (étape 1, suite)

Le fichier `brvm_prix_nettoyes.csv` applique les règles suivantes. **Rien n'est corrigé en silence** : chaque anomalie est écrite dans `brvm_journal_qualite.csv`, et les lignes retirées sont conservées dans `brvm_lignes_ecartees.csv`.

| Règle | Traitement |
|---|---|
| Date illisible ou hors période | Ligne supprimée |
| Doublon titre + date | On garde l'occurrence qui a un prix valide |
| Prix de clôture absent ou ≤ 0 | Mis à `NaN` (jamais remplacé par 0) |
| **Copie de la séance précédente** (voir ci-dessous) | Ligne écartée |
| Variation forte | Signalée par `Flag_variation_forte`, **non corrigée** |
| Trou de plus de 10 jours | Signalé par `Flag_ecart_long` |

### 4.1 Les copies de la veille

La source recopie la dernière ligne de cotation les jours fériés et lors de pannes : ce sont des séances fictives. Exemple : SNTS le 25/12/2023 est une copie exacte du 22/12/2023, volume compris.

Détection :
- **Jour de marché fermé** : une date où au moins 15 titres ont la même clôture et le même volume que la veille. Sur ces dates, toutes les lignes à clôture et volume inchangés sont écartées (l'ouverture peut différer, la source y mettant la clôture de la veille).
- **Autres dates** : une copie stricte (ouverture, haut, bas, clôture et volume identiques) est écartée si le volume est ≥ 100. En dessous, une coïncidence est possible sur un titre très peu échangé : la ligne est conservée avec `Flag_copie_possible`.

Résultat : **2 266 lignes écartées**, 45 302 lignes conservées. 372 lignes sont signalées « copie possible » et conservées ; elles se concentrent sur les titres les moins liquides (UNLC 84, SAFC 51, SLBC 51, SEMC 36).

### 4.2 Les variations fortes

Une variation est signalée si elle dépasse ce que permettraient k séances au plafond supposé de **±7,5 % par séance**, k étant le nombre de jours ouvrés entre deux observations (tolérance de 0,5 point). Ce plafond est une **hypothèse tirée des données**, non confirmée auprès de la BRVM.

Résultat : 24 variations signalées.
- **14 expliquées** par un détachement de dividende (la date coïncide avec la date ex-dividende) : SNTS, BOAB, BOABF ×2, BOAC, BOAM, TTLS ×2, PALC ×2, SMBC, STBC, FTSC et PRSC.
- **10 non expliquées** : 4 baisses de 2021 (BOAS, ONTBF, CIEC, PRSC) probablement dues à des dividendes 2021 absents de la source, et 6 hausses de 2022 (CFAC, NTLC, CIEC, STAC, PRSC, STBC).

### 4.3 Niveau hebdomadaire

`brvm_prix_hebdomadaires.csv` : une ligne par titre et par semaine (semaine du lundi au vendredi, étiquetée par le vendredi). Le prix est la clôture de la dernière séance de la semaine. Calculs : rendement simple, rendement log, nombre de séances, semaines manquantes avant, indicateurs de qualité.

---

## 5. Dividendes (étape 2)

`ajouter_dividendes.py` ne retélécharge pas les cours : il lit les fichiers existants et y ajoute les dividendes.

- 131 dividendes (ex-date entre 2021 et 2025) pour 36 titres.
- **SAFC, SEMC, UNLC** : la source n'a aucune page de dividendes (erreur 404). Cela ne signifie pas qu'ils n'ont rien versé : la colonne `Dividendes_source_disponible` vaut `False`, et leur rendement total est laissé vide.
- **ORGT** : la source répond, mais ne contient aucun dividende pour 2021-2025.
- **BOAS, ONTBF, CIEC, PRSC** : le premier dividende de la source date de 2022. Les dividendes 2021 sont probablement absents.
- Rendement total = (prix + dividende de la semaine) / prix précédent − 1. Les prix ne sont **pas ajustés** des dividendes.

---

## 6. Sélection des titres (étapes 3 et 4)

La règle est : **un titre qui ne remplit pas un critère est retiré**.

### Critère 1 : couverture ≥ 95 % des 261 semaines (`preparer_jeu_final.py`)

| Titre | Couverture | Motif |
|---|---|---|
| BICB | 14 % | Cotation observée à partir de mai 2025 |
| ORAC | 60 % | Cotation observée à partir du 30/12/2022 |
| SEMC | 60 % | Trou de 73 semaines |
| UNLC | 71 % | Trou de 20 semaines |
| SLBC | 90 % | Trou de 13 semaines |

→ 35 titres retenus. Les causes exactes (introduction tardive, suspension, panne de la source) ne sont pas toutes établies.

### Critère 2 : au plus 30 % de rendements hebdomadaires nuls (`jeu_final_propre.py`)

Un prix qui reste figé semaine après semaine produit des rendements nuls et sous-estime la variabilité. ETIT en compte **69,6 %** (tous les autres titres sont sous 20 %) : il est retiré. La cause (pas de cotation très faible, vraie illiquidité ou défaut de la source) n'a pas été diagnostiquée.

→ **34 titres retenus.**

---

## 7. Le fichier final

`brvm_jeu_final/brvm_hebdo_propre.csv` : 34 titres × 261 semaines, une ligne par titre et par semaine.

| Colonne | Unité | Description |
|---|---|---|
| `Semaine` | Date | Vendredi de la semaine (AAAA-MM-JJ) |
| `Ticker` | Texte | Code BRVM |
| `Nom_action` | Texte | Nom de la société |
| `Secteur` | Texte | Secteur d'activité (vide si non renseigné) |
| `Prix_cloture` | FCFA | Clôture de la dernière séance de la semaine |
| `Rendement_prix_simple` | Fraction | Prix_t / Prix_(t−1) − 1 |
| `Rendement_prix_log` | Fraction | ln(Prix_t / Prix_(t−1)) : variable principale de l'analyse |
| `Rendement_total` | Fraction | Rendement avec dividendes ; vide si la source n'a pas de dividendes (SAFC) |
| `Dividende_xof` | FCFA | Dividende dont la date ex tombe dans la semaine |
| `Quantite_totale` | Titres | Quantité échangée dans la semaine |
| `Nb_seances` | Entier | Nombre de séances de la semaine |
| `Flag_ex_dividende` | Booléen | Une date ex-dividende tombe dans la semaine |
| `Flag_semaine_courte` | Booléen | Moins de 3 séances dans la semaine |

Fichiers associés dans `brvm_jeu_final/` : `brvm_hebdo_propre.xlsx` (données + matrices semaines × titres + dictionnaire), `dictionnaire_colonnes.csv`, `titres_retenus.csv`, `titres_exclus.csv`.

**Règles de construction** : aucune valeur manquante n'est remplie ni interpolée. Un rendement n'est calculé que sur une semaine consécutive : s'il manque une semaine juste avant, il reste vide.

---

## 8. Contrôles de qualité effectués

| Contrôle | Résultat |
|---|---|
| Structure de la matrice des rendements | 261 semaines × 34 titres ; 45 valeurs manquantes sur 8 874 (0,5 %), toutes expliquées : première semaine de chaque titre (34) et semaines suivant une semaine manquante (11) |
| Prix manquants | 6 au total : BNBC (1), STAC (1), SAFC (4) |
| Cohérence rendements / prix | La somme des rendements log égale ln(prix final / prix initial) pour 32 titres sur 34. Écarts de BNBC (0,05) et SAFC (0,15) dus à leurs semaines manquantes |
| Plafond des rendements | Les rendements hebdomadaires extrêmes (+0,36 et −0,39) correspondent à 5 séances consécutives à la limite de ±7,5 %. Seule exception : FTSC (−0,744, détachement de dividende exceptionnel) |
| Jours fériés | Plus aucune ligne le 05/04/2021, 25/12/2023 ni 25/12/2024 |

---

## 9. Limites et points ouverts

1. **Prix rétro-ajustés par la source.** L'historique est ajusté des fractionnements et attributions gratuites (par exemple le fractionnement 10 pour 1 de SNTS du 26 octobre 2026 : prix et dividendes divisés par 10 sur tout l'historique ; prix non entiers pour SAFC et BOAS). Le fichier « brut » n'est donc pas brut au sens strict. Les prix ne sont pas ajustés des dividendes.
2. **STBC et NTLC** : prix de début 2021 très bas (525 et 375 FCFA), soit des rendements cumulés d'un facteur 38 et 28. Les rendements sont cohérents avec les prix, mais ces niveaux de départ n'ont pas été confirmés par le bulletin officiel de la BRVM du 8 janvier 2021.
3. **Six hausses de 2022 sans explication** (CFAC, NTLC, CIEC, STAC, PRSC, STBC) : à vérifier dans les bulletins officiels.
4. **PALC** : ses dividendes passent de 114 (2021) à 1 374 (2022), ce qui évoque une opération sur titre. À vérifier avant d'interpréter ce titre.
5. **Dividendes incomplets** : 2021 pour BOAS, ONTBF, CIEC et PRSC ; aucune donnée pour SAFC, SEMC et UNLC.
6. **Plafond de ±7,5 % par séance** : hypothèse issue des données, non confirmée auprès de la BRVM ; les signalements de variations fortes en dépendent.
7. **372 copies possibles conservées** (volume < 100) : coïncidences possibles sur les titres peu échangés, non prouvées.
8. **Semaines étiquetées par le vendredi** : la première semaine (2021-01-08) contient les séances du 4 au 8 janvier ; la dernière (2026-01-02) contient celles du 29 au 31 décembre 2025.
9. **Seulement 34 titres** : suffisant pour une ACP fonctionnelle, juste pour une classification en profils.
10. **Les 6 exclusions** (BICB, ORAC, SEMC, UNLC, SLBC, ETIT) reposent sur des seuils (95 % et 30 %) qui sont des choix à justifier.

---

## 10. Reproduire le jeu de données

Depuis le dossier `pybrvm` (après installation) :

```bash
python build_brvm_2021_2025.py       # 10 à 15 minutes (≈ 20 requêtes par titre)
python ajouter_dividendes.py         # ≈ 1 minute
python preparer_jeu_final.py         # seuil de couverture 0.95
python jeu_final_propre.py           # seuil de rendements nuls 0.30
```

Les scripts dépendent de la disponibilité de Sikafinance et de stockanalysis.com, dont les formats peuvent changer. Les résultats dépendent aussi de la date de collecte (les prix de la source sont rétro-ajustés).

Pour tester sur deux titres seulement : `python build_brvm_2021_2025.py SNTS BOAB`.

---

## 11. Méthodologie du projet

Le travail suit les quatre étapes demandées. L'étape 1 est terminée avec ce document ; les étapes 2 à 4 restent à réaliser.

### Étape 1 : un jeu de données fonctionnelles original (terminée)

Le jeu de données a été construit par l'équipe à partir de sources publiques (cours de la BRVM via Sikafinance, dividendes via stockanalysis.com) : les actions de la bourse régionale des valeurs mobilières de l'UEMOA, un sujet financier et africain. Il est original par rapport au jeu de données traité en cours, la température des villes du Canada : le domaine est différent (finance, et non climatologie) et la nature des courbes aussi.

| | Température des villes du Canada (cours) | Actions de la BRVM (ce projet) |
|---|---|---|
| Individus | Villes | Actions cotées |
| Variable | Température | Rendement logarithmique, représenté par sa trajectoire cumulée |
| Forme des courbes | Lisses, avec un cycle annuel régulier | Bruitées, sans périodicité, non stationnaires |
| Observations manquantes | Aucune | Quelques semaines (6 prix) |
| Conséquence pour le lissage | Une base périodique (Fourier) est naturelle | Pas de périodicité : on utilise des B-splines |

Pour les villes, la température est directement une courbe lisse. Pour les actions, le cours n'est pas comparable d'une action à l'autre (de 200 à 30 000 FCFA) et les rendements hebdomadaires oscillent autour de zéro sans forme exploitable. La variable étudiée est donc **une seule : le rendement logarithmique**. On la représente par sa **trajectoire cumulée** X(t), somme des rendements depuis le début, qui est une courbe lisse comme la température. Le rendement est la dérivée de cette trajectoire : les deux contiennent la même information, sous deux formes (intégrée ou dérivée).

Les sections 3 à 7 documentent la construction du jeu de données.

### Étape 2 : description du jeu de données et représentations informatives

| Représentation | Ce qu'elle montre |
|---|---|
| Nombre de titres par secteur, liste des 34 titres retenus et des 6 exclus | Composition de l'échantillon |
| Statistiques descriptives des rendements, par titre (moyenne, écart-type, asymétrie, aplatissement, part de rendements nuls) | Niveaux de rendement, dispersion, liquidité |
| Prix en base 100 (échelle logarithmique) | Comparaison des performances malgré des niveaux de prix très différents |
| Rendements hebdomadaires bruts de quelques titres | Le bruit des données brutes, qui justifie le lissage |
| Trajectoires cumulées des 34 titres et courbe moyenne | Les objets fonctionnels, avant lissage |
| Matrice de corrélation des rendements entre titres | Mouvements communs du marché |
| Valeurs manquantes (6 prix) | Qualité des données |

### Étape 3 : lissage des données

Les rendements hebdomadaires bruts (261 points par titre) sont très bruités. On lisse donc les trajectoires cumulées par **B-splines** (base cubique avec pénalité sur la dérivée seconde, c'est-à-dire P-splines). Le nombre de fonctions de base et le paramètre de pénalité sont choisis par **validation croisée généralisée (GCV)**. Les semaines manquantes sont ignorées lors de l'ajustement, sans interpolation.

On travaille ensuite sur deux versions, comme le permet la consigne :
- **les données elles-mêmes** : les trajectoires lissées ;
- **leurs dérivées** : le rendement instantané lissé. La dérivée est plus bruitée que la trajectoire ; on vérifie visuellement qu'elle reste interprétable avant de la retenir.

### Étape 4 : statistique exploratoire fonctionnelle

| Méthode | Objet |
|---|---|
| Moyenne fonctionnelle | Trajectoire moyenne du marché |
| Variance fonctionnelle | Dispersion des titres autour de la moyenne, à chaque date |
| Covariance et corrélation | Surfaces cov(s, t) et corr(s, t) : comment un écart à la date s se prolonge à la date t |
| ACP fonctionnelle | Composantes principales, variance expliquée, scores des titres, interprétation des modes de variation |
| Classification non supervisée (si adéquate) | Regroupement des titres en profils à partir des scores ; avec 34 titres, les groupes seront petits et la classification instable, ce qui sera discuté |
| Titres atypiques | Profondeur fonctionnelle pour repérer les titres dont la trajectoire s'écarte le plus des autres |

### Analyses de robustesse

- Refaire l'analyse **sans STBC et NTLC** (niveaux de prix de 2021 non confirmés).
- Refaire l'analyse avec **`Rendement_total`** au lieu du rendement de prix.
- Mettre à part les titres peu liquides (SAFC, STAC, BNBC et FTSC sont signalés dans les limites).

### Précautions pour l'interprétation

Les limites de la section 9 s'appliquent à toute conclusion : prix rétro-ajustés par la source, titres à niveaux de départ non confirmés, hausses de 2022 non expliquées, dividendes incomplets, taille réduite de l'échantillon (34 courbes). Elles doivent être rappelées dans le rapport.
