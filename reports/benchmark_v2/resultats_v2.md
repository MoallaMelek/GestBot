# Banc d'essai v2 — résultats (générés par `scripts/report_benchmark.py`)

> Données : SYNTHETIC (générateur v2, conditions équilibrées) et PUBLIC réelles (HaGRIDv2, personnes disjointes). **Aucune donnée des participants du projet** : O1 sur personnes du projet reste à mesurer.

## Jeux d'évaluation

| Jeu | Exemples | Personnes | Nature |
|---|---:|---:|---|
| synth_test | 545 | 2 | synthétique, 2 participants du découpage 7/1/2 (IC peu informatif) |
| synth_stress_20 | 5374 | 20 | synthétique, 20 participants NOUVEAUX |
| hagrid_test_reel | 2994 | 929 | réel public, 5 classes (GAUCHE/DROITE absentes) |

## Exactitude int8 (et float32), macro-F1, perte de quantification

Protocole 7 classes sur les jeux synthétiques ; **protocole commun 5 classes** (argmax restreint, exemples GAUCHE/DROITE retirés) pour toute comparaison impliquant HaGRID ou le régime REAL (qui n'a jamais vu GAUCHE/DROITE).

| Modèle | Param. | Stress 20 p. — acc int8 [IC95 personnes] | F1 | Δquant (pts) | ECE | Stress 5 cl. | HaGRID 5 cl. acc int8 [IC95] | HaGRID F1 5 cl. | AUTRE→commande HaGRID |
|---|---:|---|---:|---:|---:|---:|---|---:|---:|
| REF_v1_B | 407 | 94.2 [93.4 ; 95.0] | 0.941 | 0.06 | 0.007 | 94.1 | 83.2 [81.7 ; 84.8] | 0.830 | 34.5 |
| SYN_A | 301 | 92.8 [92.1 ; 93.4] | 0.923 | 0.02 | 0.025 | 91.5 | 87.3 [86.0 ; 88.4] | 0.856 | 22.4 |
| SYN_B | 407 | 92.4 [91.7 ; 93.0] | 0.919 | -0.04 | 0.009 | 91.5 | 88.5 [87.2 ; 89.5] | 0.872 | 35.9 |
| SYN_C | 887 | 94.6 [94.1 ; 95.0] | 0.943 | -0.07 | 0.018 | 94.3 | 83.6 [82.0 ; 84.9] | 0.833 | 27.8 |
| SYN_A3_A | 301 | 93.0 [92.1 ; 93.8] | 0.929 | -0.37 | 0.035 | 92.3 | 82.7 [81.1 ; 84.2] | 0.826 | 17.2 |
| SYN_A3_B | 407 | 95.0 [94.4 ; 95.6] | 0.950 | -0.09 | 0.008 | 95.4 | 74.0 [72.3 ; 75.8] | 0.749 | 17.2 |
| SYN_A3_C | 887 | 95.0 [94.3 ; 95.6] | 0.950 | -0.09 | 0.011 | 95.5 | 80.1 [78.4 ; 81.8] | 0.804 | 17.3 |
| REAL_A | 301 | n/a (5 classes) | — | -0.39 | 0.290 | 78.9 | 93.5 [92.6 ; 94.4] | 0.931 | 22.6 |
| REAL_B | 407 | n/a (5 classes) | — | -0.17 | 0.289 | 85.7 | 98.3 [97.8 ; 98.7] | 0.983 | 2.5 |
| REAL_C | 887 | n/a (5 classes) | — | -0.63 | 0.335 | 82.3 | 98.7 [98.3 ; 99.1] | 0.987 | 2.0 |
| SYN_A3+REAL_A | 301 | 91.3 [90.0 ; 92.5] | 0.913 | -0.19 | 0.015 | 89.6 | 93.2 [92.2 ; 94.0] | 0.927 | 21.7 |
| SYN_A3+REAL_B | 407 | 93.6 [92.9 ; 94.3] | 0.936 | -0.17 | 0.022 | 93.7 | 98.1 [97.6 ; 98.6] | 0.981 | 2.5 |
| SYN_A3+REAL_C | 887 | 93.6 [92.8 ; 94.3] | 0.937 | -0.15 | 0.017 | 94.0 | 98.5 [98.0 ; 98.9] | 0.985 | 3.0 |

## Budgets mesurés sur l'ATmega328P simulé (simavr, firmware complet)

| Modèle | Flash (o) | RAM (o) | Pile mesurée (o) | Inférence max (ms) | Écarts AVR/Python |
|---|---:|---:|---:|---:|---:|
| REF_v1_B | 8054 | 483 | 108 | 2.08 | 0/200 |
| SYN_A | 7814 | 460 | 101 | 1.42 | 0/200 |
| SYN_B | 8054 | 483 | 108 | 2.09 | 0/200 |
| SYN_C | 8706 | 501 | 110 | 4.06 | 0/200 |
| SYN_A3_A | 7814 | 460 | 101 | 1.42 | 0/200 |
| SYN_A3_B | 8054 | 483 | 108 | 2.08 | 0/200 |
| SYN_A3_C | 8706 | 501 | 110 | 4.06 | 0/200 |
| REAL_A | 7814 | 460 | 101 | 1.41 | 0/200 |
| REAL_B | 8054 | 483 | 108 | 2.07 | 0/200 |
| REAL_C | 8706 | 501 | 110 | 4.02 | 0/200 |
| SYN_A3+REAL_A | 7814 | 460 | 101 | 1.42 | 0/200 |
| SYN_A3+REAL_B | 8054 | 483 | 108 | 2.05 | 0/200 |
| SYN_A3+REAL_C | 8706 | 501 | 110 | 4.04 | 0/200 |

## O5 — fausses commandes / 10 min (scénario continu SIL, cœur C du firmware)

Règles choisies sur les graines de réglage [101, 102, 103, 104, 105] ; résultats sur les graines de test [201, 202, 203, 204, 205, 206, 207, 208, 209, 210] (jamais utilisées pour un choix). Contrainte de choix : taux de commandes atteintes ≥ référence − 2 pts, latence p95 ≤ 400 ms, 2 confirmations conservées.

| Modèle | Règle | Fausses/10 min (moy. [IC95]) | max | Succès | Latence p50 / p95 (ms) |
|---|---|---|---:|---:|---|
| REF_v1_B | seuil de validation : threshold=168 | 9.8 [7.3 ; 12.3] | 16 | 97.6 | 99 / 305 |
| REF_v1_B | seuil seul réglé : threshold=210 | 7.7 [6.0 ; 9.4] | 12 | 96.5 | 98 / 361 |
| REF_v1_B | règle retenue : threshold=210 | 7.7 [6.0 ; 9.4] | 12 | 96.5 | 98 / 361 |
| REF_v1_B | 3 confirmations (réf., hors CdC) : threshold=168, confirmations=3 | 7.7 [6.0 ; 9.4] | 11 | 94.1 | 159 / 402 |
| SYN_B | seuil de validation : threshold=195 | 12.2 [9.8 ; 14.6] | 18 | 96.0 | 99 / 344 |
| SYN_B | seuil seul réglé : threshold=210 | 9.6 [7.4 ; 11.8] | 16 | 94.5 | 99 / 399 |
| SYN_B | règle retenue : threshold=210 | 9.6 [7.4 ; 11.8] | 16 | 94.5 | 99 / 399 |
| SYN_B | 3 confirmations (réf., hors CdC) : threshold=195, confirmations=3 | 9.2 [6.7 ; 11.7] | 17 | 93.1 | 160 / 487 |
| SYN_A3_B | seuil de validation : threshold=237 | 2.2 [1.7 ; 2.7] | 3 | 91.7 | 101 / 625 |
| SYN_A3_B | seuil seul réglé : threshold=237 | 2.2 [1.7 ; 2.7] | 3 | 91.7 | 101 / 625 |
| SYN_A3_B | règle retenue : threshold=195, other_max=24 | 2.7 [1.9 ; 3.5] | 5 | 93.1 | 99 / 501 |
| SYN_A3_B | 3 confirmations (réf., hors CdC) : threshold=237, confirmations=3 | 1.7 [1.0 ; 2.4] | 3 | 86.9 | 162 / 565 |
| REAL_B | seuil de validation : threshold=192 | 14.8 [12.3 ; 17.3] | 20 | 50.3 | 102 / 601 |
| REAL_B | seuil seul réglé : threshold=150 | 20.7 [17.3 ; 24.1] | 28 | 51.6 | 100 / 536 |
| REAL_B | règle retenue : threshold=150, margin=96 | 18.1 [15.5 ; 20.7] | 23 | 51.3 | 101 / 673 |
| REAL_B | 3 confirmations (réf., hors CdC) : threshold=192, confirmations=3 | 11.1 [8.9 ; 13.3] | 15 | 48.3 | 164 / 675 |
| SYN_A3+REAL_B | seuil de validation : threshold=222 | 5.1 [3.0 ; 7.2] | 12 | 95.0 | 100 / 495 |
| SYN_A3+REAL_B | seuil seul réglé : threshold=222 | 5.1 [3.0 ; 7.2] | 12 | 95.0 | 100 / 495 |
| SYN_A3+REAL_B | règle retenue : threshold=150, other_max=24, margin=96 | 5.6 [3.4 ; 7.8] | 13 | 95.0 | 100 / 496 |
| SYN_A3+REAL_B | 3 confirmations (réf., hors CdC) : threshold=222, confirmations=3 | 3.0 [1.5 ; 4.5] | 7 | 91.2 | 161 / 524 |

Fausses commandes restantes par type de segment (règle retenue, graines de test) :

- REF_v1_B : {'other': 65, 'transition': 11, 'valid': 1}
- SYN_B : {'other': 93, 'transition': 3}
- SYN_A3_B : {'other': 24, 'valid': 2, 'transition': 1}
- REAL_B : {'other': 83, 'transition': 30, 'valid': 68}
- SYN_A3+REAL_B : {'other': 44, 'transition': 6, 'valid': 6}
