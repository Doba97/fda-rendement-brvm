# Analyse de données fonctionnelles : trajectoires de rendements des actions de la BRVM (2021-2025)

Projet du Master 2 Data Science (Rennes) en analyse de données fonctionnelles.

**Auteurs :** SORO Doba Issiaka et ZOUMIRATH FAMI
**Dépôt :** https://github.com/Doba97/fda-rendement-brvm

Ce dossier contient l'analyse statistique. La collecte et le nettoyage des données sont décrits dans le README à la racine du dépôt.

## Objectif

Traiter l'évolution du prix de chaque action de la BRVM comme une **fonction du temps** plutôt que comme une suite de points, afin de décrire, lisser et comparer les trajectoires.

Pour chaque action *i*, on étudie la trajectoire cumulée :

X_i(t) = ln( P_i(t) / P_i(0) ) = somme des rendements log hebdomadaires r_i(s), s ≤ t,

où r_i(t) = ln( P_i(t) / P_i(t−1) ) et P_i(t) est le prix de clôture hebdomadaire.

## Contenu du dossier

| Fichier | Rôle |
|---|---|
| `analyse_fonctionnelle_brvm.Rmd` | Rapport complet avec le code R |
| `analyse_fonctionnelle_brvm.html` | Rapport compilé (résultats et graphiques) |
| `brvm_hebdo_propre.csv` | Jeu de données nettoyé (à placer dans ce dossier, voir ci-dessous) |
| `titres_exclus.csv` | Titres écartés, avec le motif (facultatif) |

## Données

- 34 actions observées sur 261 semaines, de janvier 2021 à décembre 2025 (8 868 observations sur 8 874 possibles).
- Source : API Sikafinance. Les copies de la veille ont été retirées (2 266 lignes).
- Sélection : couverture d'au moins 95 % des semaines et au plus 30 % de rendements nuls.
- 3 actions (BNBC, STAC, SAFC) sont écartées pour semaines manquantes : **31 courbes complètes** servent à l'analyse fonctionnelle.
- Les semaines sont repérées par leur vendredi. La dernière semaine porte la date du 2 janvier 2026, mais les échanges s'arrêtent le 31 décembre 2025.

## Reproduire l'analyse

1. Placer `brvm_hebdo_propre.csv` dans le même dossier que le fichier `.Rmd`. Sinon, modifier la variable `chemin_donnees` au début du rapport, par exemple `"../brvm_jeu_final/brvm_hebdo_propre.csv"`.
2. Installer les packages R :

```r
install.packages(c("fda", "viridis", "RColorBrewer", "cluster",
                   "dplyr", "tidyr", "readr", "ggplot2", "knitr", "scales"))
```

3. Compiler le rapport (bouton *Knit* dans RStudio, ou en ligne de commande) :

```r
rmarkdown::render("analyse_fonctionnelle_brvm.Rmd")
```

Remarque : le package `fda` doit être chargé avant `dplyr`. Le rapport force ensuite `select`, `filter` et `slice` vers `dplyr` pour éviter les conflits de noms.

## Plan du rapport

1. **Description des données** : structure, valeurs manquantes, rendements, trajectoires cumulées.
2. **Lissage sans pénalisation** : base de B-splines cubiques, choix du nombre de nœuds par GCV.
3. **Lissage pénalisé** : pénalité sur la dérivée seconde, λ choisi par GCV sur la grille λ = exp(i − 10), i = 1, …, 20.
4. **Analyse exploratoire fonctionnelle** : moyenne, écart-type, covariance, corrélation, ACP fonctionnelle (FPCA), classification.
5. **Conclusion** : résultats, implications, choix méthodologiques, limites.

## Principaux résultats

| Élément | Résultat |
|---|---|
| Lissage sans pénalisation | 80 nœuds retenus (GCV = 0,00164), soit 82 fonctions de base |
| Lissage pénalisé | λ = e⁻², 149,8 degrés de liberté sur 261 |
| Comparaison | GCV 0,00133 contre 0,00164 ; EQM 2,4×10⁻⁴ contre 7,7×10⁻⁴ ; écart-type résiduel 1,56 % contre 2,78 % |
| **Modèle retenu** | **Lissage pénalisé** |
| Moyenne fonctionnelle | ≈ 1,1 fin 2025 (prix multiplié par ≈ 3) ; ≈ 0,93 sans STBC et NTLC (≈ ×2,5) |
| Écart-type fonctionnel | ≈ 0,5 au printemps 2021, ≈ 0,7 sur 2022-2024, ≈ 0,9 en 2025 |
| FPCA | 88,9 % de variance sur la 1re composante (performance globale), 6,8 % sur la 2e (gain précoce ou tardif) ; sans STBC et NTLC : 74,3 % et 15,7 % |
| Classification (Ward sur les scores FPCA) | Sur tous les titres : 2 groupes qui isolent STBC et NTLC. Sans ces deux titres : 2 groupes (23 et 6 titres) |

## Limites

- Biais de survie : seuls les titres présents sur toute la période sont conservés.
- Les dividendes de 2021 ne sont pas disponibles.
- Seulement 31 courbes : les résultats de classification sont à lire avec prudence.
- L'origine de la hausse de STBC et NTLC au printemps 2021 n'est pas établie.

## Prolongements possibles

- Intégrer les dividendes et vérifier les événements de marché dans les bulletins officiels de la BRVM.
- Étudier les dérivées des courbes (vitesse et accélération de la performance).
- Comparer d'autres bases (Fourier, ondelettes) et d'autres pénalités.
