# Fiche de révision GestBot (à connaître par chaque membre)

## L'idée en une phrase

Une webcam voit la main. MediaPipe (sur le PC ou le Pi) en tire 21 points, transformés en 42 octets. **L'Arduino Uno classe le geste lui-même** avec un petit réseau int8, et allume trois LED selon le geste après deux confirmations.

## Les chiffres à retenir

| Quoi | Valeur | Nature |
|---|---|---|
| Gestes | 6 commandes + AUTRE | — |
| Entrée du modèle | 42 int8 (x, y de 21 points), pas 2,5/127 | — |
| Modèle déployé | B : MLP 42→8→7, **407 paramètres** | — |
| Seuil / confirmations | 168/255, **2 images** consécutives | réglé sur la validation |
| Flash / RAM (compilation réelle) | 7 432 o (23 %) / 319 o de globales | CI `arduino-cli` |
| Pile mesurée | 110 o | simavr |
| Inférence | **2,08 ms** sur l'ATmega328P simulé à 16 MHz | SIMULATION |
| Parité Python ⇄ C ⇄ AVR | 0 écart (805 + 200 exemples) | simulation |
| Liaison série | 115 200 bauds, trame de 48 o, CRC-8 | — |
| Données réelles publiques | HaGRIDv2 : 929 personnes de test, 5 classes | PUBLIC RÉEL |

Les résultats du banc d'essai v2 (exactitudes, O5) sont dans `reports/benchmark_v2/resultats_v2.md`. Citer ces chiffres **avec leur nature**.

## Les 5 objectifs

| ID | Objectif |
|---|---|
| O1 | ≥ 90 % sur personnes jamais vues |
| O2 | ≤ 400 ms entre le geste et la LED |
| O3 | Flash ≤ 80 %, RAM ≤ 75 % |
| O4 | 6/6 commandes |
| O5 | ≤ 2 fausses commandes en 10 min |

## Pourquoi c'est de l'Edge AI

- La décision est prise par le dispositif embarqué, au plus près de l'actionneur, pas sur un serveur.
- Les contraintes sont extrêmes : pas de flottant, 2 Ko de RAM, 32 Ko de Flash, aucune bibliothèque de ML.
- Il a fallu écrire la quantification, le softmax entier et le protocole nous-mêmes, puis **prouver** l'égalité bit à bit avec Python.

## La chaîne en 6 étapes

1. Capture (webcam) puis MediaPipe → 21 landmarks.
2. `features.py` : centrage sur le poignet, repère « droite de l'utilisateur », échelle poignet → majeur, saturation à ±2,5, conversion int8.
3. Trame binaire (CRC-8) envoyée sur l'USB série.
4. Uno : vérification CRC → inférence int8 (couches denses, ReLU, softmax par table) → scores de 0 à 255.
5. Décision : score ≥ seuil, puis même classe deux fois de suite, et classe différente d'AUTRE → LED.
6. Réponse `RESULT` (classe, confiance, temps d'inférence) affichée par le Studio.

## Les pièges méthodologiques évités (à savoir expliquer)

- **Fuite de données** : découpage par personne, jamais par image.
- **Confondement** : les conditions synthétiques étaient tirées par séance, puis corrigées par un plan 2×2 par exemple.
- **Tricher sur le seuil** : le seuil et les règles O5 sont choisis sur la validation ou les graines de réglage, puis rapportés sur le test.
- **Comparaison 5 vs 7 classes** : protocole commun (argmax restreint à 5 classes) pour comparer avec HaGRID.
- **Hypothèse non vérifiée** : la résolution d'HaGRID est estimée par un test d'invariance ; le portrait a été réfuté.

## Les limites à reconnaître spontanément

Il n'existe aucune donnée de nos propres participants. GAUCHE et DROITE ne sont pas validées sur des personnes réelles. Wokwi et les mesures sur carte restent à faire. O5 est mesuré en simulation.

## Qui présente quoi (à compléter par le groupe)

| Partie | Membre |
|---|---|
| Besoin, objectifs, architecture | à attribuer |
| Données et modèles | à attribuer |
| Quantification, firmware, protocole | à attribuer |
| Résultats, O5, limites | à attribuer |
| Démonstration | à attribuer |
