# Résultats GestBot (générés automatiquement)

> ⚠️ **Toutes les valeurs ci-dessous sont obtenues sur des données SYNTHÉTIQUES.** Elles valident la chaîne logicielle (entraînement, quantification, parité, firmware) mais ne mesurent PAS la performance sur de vraies personnes. Les cibles O1/O5 restent « à mesurer » jusqu'à la collecte réelle.

- Run : `20261203-142007-synthetic-87d6e6c92c` — dataset `synthetic-87d6e6c92c`
- Découpage par participant : train ['S02', 'S03', 'S04', 'S05', 'S08', 'S09', 'S10'], val ['S01'], test ['S06', 'S07']
- Modèle retenu : **B_mlp8** (règle : plus simple à ≤1 pt du meilleur macro-F1 int8 (val+CV), perte int8 ≤ 2 pts) — id `0x5895DB6C`
- Seuil de confiance (réglé sur la validation) : **168/255** (≈ 0.66)

## Comparaison des modèles

| Modèle | Param. | MAC | Flash param. (o) | Val F1 int8 | CV F1 (moy ± é-t) | Test float32 | Test int8 | Écart (pts) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_logreg | 301 | 294 | 869 | 90.9 | 92.6 ± 2.2 | 95.7 % | 95.7 % | +0.00 |
| B_mlp8 ★ | 407 | 392 | 1039 | 95.2 | 94.0 ± 2.2 | 95.3 % | 95.3 % | +0.00 |
| C_mlp16_8 | 887 | 856 | 1647 | 93.9 | 94.4 ± 1.9 | 95.8 % | 95.8 % | +0.00 |

![comparaison](figures/model_comparison.png)

## Modèle retenu sur le test (B_mlp8, int8)

- Exactitude : **95.3 %** — exactitude équilibrée 95.3 % — macro-F1 95.0 %
- Avec le seuil : commandes correctes sur gestes valides 97.4 %, commandes erronées 0.8 %

| Classe | Précision | Rappel | F1 | Support |
|---|---:|---:|---:|---:|
| MAIN_OUVERTE | 90.9 % | 98.4 % | 94.5 % | 61 |
| POING_FERME | 95.1 % | 97.5 % | 96.3 % | 80 |
| GAUCHE | 97.5 % | 98.8 % | 98.1 % | 80 |
| DROITE | 96.3 % | 97.5 % | 96.9 % | 80 |
| SIGNE_V | 97.3 % | 98.6 % | 98.0 % | 74 |
| POUCE_LEVE | 98.8 % | 100.0 % | 99.4 % | 80 |
| AUTRE | 89.1 % | 76.0 % | 82.0 % | 75 |

![confusion](figures/confusion_B_mlp8_int8.png)

### Confusions critiques (test, int8)

- GAUCHE→DROITE : 0
- DROITE→GAUCHE : 0
- POUCE_LEVE→POING_FERME : 0
- POING_FERME→POUCE_LEVE : 0
- SIGNE_V→MAIN_OUVERTE : 0
- MAIN_OUVERTE→SIGNE_V : 0
- AUTRE→valide : 18
- valide→AUTRE : 7

### Par participant jamais vu

- S06 : 96.0 %
- S07 : 94.5 %

### Par condition (cible ≥ 85 %)

| Condition | n | Exactitude |
|---|---:|---:|
| hand=left | 46 | 91.3 % |
| hand=right | 484 | 95.7 % |
| distance=loin | 66 | 97.0 % |
| distance=moyenne | 333 | 94.6 % |
| distance=proche | 131 | 96.2 % |
| eclairage=bon | 410 | 94.4 % |
| eclairage=faible | 120 | 98.3 % |
| fond=charge | 410 | 94.4 % |
| fond=uni | 120 | 98.3 % |
| gants=non | 530 | 95.3 % |

![courbes](figures/learning_curves.png)
![seuil](figures/threshold_val.png)
![confiance](figures/confidence_test.png)

## Budgets embarqués

_avr-gcc (bare-metal) + simulation simavr — PAS une mesure sur carte_

| Grandeur | Cible | Valeur | Statut |
|---|---:|---:|---|
| Flash (estimation Arduino) | ≤ 25600 o | 7956 o (24.7 %) | OK |
| RAM totale (estimation Arduino) | ≤ 1536 o | 484 o (23.6 %) | OK |
| Inférence (simavr, 16 MHz) | ≤ 20 ms | 2.08 ms | OK |

Valeurs physiques sur carte : **hypothèse** jusqu'à la mesure `micros()` sur l'Uno réel.

## Essai continu de 10 minutes (Software-in-the-Loop)

- Données : SYNTHETIC — 9000 images à 15.0 i/s, 259 segments
- Fausses actions : **10** (10.0 / 10 min, cible ≤ 2)
- Commandes attendues atteintes : 88/92
- Délai début du geste → LED (simulé) : p50 93 ms, p95 131 ms — temps simulé : 2 images de confirmation à fps donné + aller-retour série simulé ; hors capture caméra, réseau et MediaPipe

## Expérience : enrichissement de la classe AUTRE (décision sur la validation)

| AUTRE × | Seuil | Rappel AUTRE (test) | AUTRE→valide (test) | Fausses actions flux val. 10 min | Commandes atteintes |
|---:|---:|---:|---:|---:|---:|
| 1 | 207 | 74.7 % | 19 | 5 | 84/87 |
| 3 | 216 | 93.4 % | 15 | 5 | 86/88 |
| 5 | 204 | 93.5 % | 25 | 4 | 80/87 |

Conclusion : sur le flux du participant de validation, l'effet n'est pas significatif ; le protocole de collecte n'est donc pas modifié sur cette base. À refaire sur données réelles, sur plusieurs participants (validation croisée), avant toute décision.

