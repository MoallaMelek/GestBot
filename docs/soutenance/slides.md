# GestBot : l'IA qui décide sur un Arduino Uno

## Commande d'un robot par gestes, inférence int8 embarquée
- Projet d'Introduction à la robotique, 4IA, ESPRIT
- Membres : à compléter
- Encadrant : à compléter

Notes: M1. Une phrase d'accroche : la décision est prise par une carte à 2 €, pas par le PC.

---

# Le besoin et la question

- Commander un robot **sans contact**, avec du matériel bon marché
- 6 gestes = 6 commandes, plus une classe **AUTRE** qui ne déclenche rien
- **Question** : un microcontrôleur de **2 Ko de RAM** peut-il décider seul, de façon fiable ?
- Verrous : pas de flottant, pas de bibliothèque ML, gestes parasites, pas de données réelles au départ

Notes: M1. Insister sur la problématique Edge AI.

---

# Objectifs mesurables

| ID | Objectif | Cible |
|---|---|---|
| O1 | exactitude, personnes jamais vues | ≥ 90 % |
| O2 | geste → LED | ≤ 400 ms |
| O3 | Flash / RAM de l'Uno | ≤ 80 % / ≤ 75 % |
| O4 | commandes correctes | 6 / 6 |
| O5 | fausses commandes | ≤ 2 / 10 min |

- Sûreté : seuil de confiance et **2 confirmations** consécutives

Notes: M1. Ces cibles servent à juger la démo.

---

# Architecture : perception en amont, décision sur l'Uno

![](../images/architecture_config_A.png)

- PC (ou Pi 4) : webcam + MediaPipe donnent 21 points, puis **42 octets int8**
- USB série, 115 200 bauds, CRC-8
- **Uno : inférence + décision + LED**

Notes: M2. Configuration B : même contrat, avec MediaPipe sur le Raspberry Pi.

---

# Données : trois natures, jamais mélangées

- **SYNTHÉTIQUE** : générateur 3D v2 (biais de conditions corrigé, plan 2×2)
- **PUBLIC RÉEL** : HaGRIDv2, **929 personnes de test**, 5 classes
- **RÉEL du projet** : collecte outillée, à réaliser
- Découpage **par personne**, 0 chevauchement
- Résolution HaGRID **vérifiée** par un test d'invariance (portrait réfuté)

![](../images/pipeline_ia.png)

Notes: M2. Expliquer pourquoi on ne mélange pas le test.

---

# Modèles : le plus petit qui suffit

![](../../reports/figures/model_comparison.png)

- A : 301 paramètres · **B : 407** · C : 887
- Règle fixée à l'avance : le plus simple à 1 point ou moins du meilleur
- **B retenu** : 42 → 8 → 7

Notes: M3.

---

# Quantification int8 et parité bit à bit

- Poids int8, accumulateurs int32, multiplicateurs entiers
- Softmax **entier** par table : aucun flottant sur l'Uno
- Parité Python ⇄ C : **0 écart sur 805 exemples**
- Parité Python ⇄ firmware AVR (simavr) : **0 écart sur 200 exemples**
- Perte de quantification ≤ 0,7 point

Notes: M3. C'est ce qui permet d'affirmer que l'Uno calcule ce qu'on a évalué.

---

# Budgets embarqués

![](../images/flash_ram.png)

- Flash **7 432 o (23 %)**, compilation arduino-cli réelle
- Pile mesurée : **110 o**
- Inférence : **2,08 ms** (ATmega328P simulé, 16 MHz), pour un budget de 20 ms

Notes: M3. Préciser « simulé » pour le temps.

---

# Résultats : synthétique contre réel

![](../../reports/benchmark_v2/comparaison_synth_reel.png)

- Modèle déployé : **94,2 %** (20 participants synthétiques) et **83,2 %** (929 personnes réelles, 5 classes)
- Candidat synthétique + HaGRID : **98,1 %** en réel, AUTRE mal rejeté **34,5 % → 2,5 %**
- Non déployé pour l'instant : licence, latence, GAUCHE/DROITE non validées en réel

Notes: M4. Toujours dire la nature des données.

---

# O5 : fausses commandes en flux continu

![](../../reports/benchmark_v2/o5_tradeoff.png)

- 9,8 → **7,7 / 10 min** (seuil 210 choisi sur les graines de réglage, rapporté sur le test)
- ≤ 2 seulement si le robot devient presque sourd : **refusé**
- Cause : gestes AUTRE réalistes classés avec assurance, donc il faut **des données réelles**

Notes: M4. Montrer l'honnêteté méthodologique : graines de réglage différentes des graines de test.

---

# Vérification à 4 niveaux

![](../../reports/simulations/simavr_trace.png)

- Python bit-exact · **SIL** (vrai code C) · **simavr** (binaire AVR) · Wokwi (procédure prête)
- Cas limites : AUTRE, pas de main, alternance rapide, redémarrage, CRC faux, câble débranché
- CI verte : Linux, Windows, pipeline complet, compilation Uno

Notes: M4.

---

# Limites et suite

- Pas encore de données de **nos** participants : O1 et O5 réels à mesurer
- GAUCHE/DROITE sans validation réelle ; O5 non atteint en simulation
- Prochaines étapes : collecte de 10 personnes, puis `gestbot pipeline`, puis mesures sur la carte, puis moteurs
- **Ce que GestBot démontre** : une décision d'IA fiable et prouvée sur 2 Ko de RAM

Notes: M1 conclut, puis transition vers la démo.
