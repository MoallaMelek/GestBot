# Exigences du projet (résumé du cahier des charges du module)

Le cahier des charges complet du module n'est pas publié dans ce dépôt ; ce résumé reprend les
exigences techniques utilisées par `IMPLEMENTATION_TRACKER.md`.

## Besoin

Commander trois LED (rouge à gauche, jaune au centre, verte à droite) par des gestes de la main
filmés par la webcam d'un PC, sans contact. Le classement du geste doit être exécuté **en int8 sur un
Arduino Uno** ; un Raspberry Pi 4 extrait les points de la main.

## Architecture imposée

PC / webcam → réseau local → Raspberry Pi 4 (détection de la main, 21 points, 42 coordonnées
normalisées) → USB série → Arduino Uno (classification int8, validation temporelle) → 3 LED.

## Classes et commandes

| Classe | Rouge | Jaune | Verte |
|---|:-:|:-:|:-:|
| MAIN_OUVERTE | 1 | 1 | 1 |
| POING_FERME | 0 | 0 | 0 |
| GAUCHE (index vers la gauche de l'utilisateur) | 1 | 0 | 0 |
| DROITE | 0 | 0 | 1 |
| SIGNE_V | 0 | 1 | 0 |
| POUCE_LEVE | 1 | 0 | 1 |
| AUTRE | inchangé | inchangé | inchangé |

- LED éteintes au démarrage ; absence de main → aucune commande.
- Commande appliquée après **deux prédictions consécutives identiques** au-dessus d'un seuil réglé
  sur la validation.

## Objectifs mesurables

| ID | Objectif | Cible |
|---|---|---|
| O1 | Exactitude sur des personnes jamais vues | ≥ 90 % (≥ 85 % par condition testée) |
| O2 | Délai geste → LED | ≤ 400 ms |
| O3 | Mémoire Arduino | Flash ≤ 80 %, RAM ≤ 75 % |
| O4 | Commandes correctes | 6 / 6 |
| O5 | Fausses actions en flux continu | ≤ 2 par 10 minutes |

## Budgets embarqués

Flash ≤ 25 Ko · RAM totale (globales + pile) ≤ 1 536 octets · inférence ≤ 20 ms · écart float32 → int8
≤ 2 points · parité Python int8 / C sur ≥ 200 exemples (classes et scores à ±1).

## Données et évaluation

- 10 participants × 7 classes × 40 exemples = 2 800 exemples réels, plusieurs séances et conditions
  (distance, orientation, lumière, fond, main gauche/droite, gants si possible).
- Découpage **par personne** : 7 entraînement, 1 validation, 2 test jamais vus.
- Trois modèles imposés : régression logistique 42 → 7 (301 paramètres), MLP 42 → 8 → 7 (407),
  MLP 42 → 16 → 8 → 7 (887) ; Python + TensorFlow/Keras.
- Quantification post-entraînement int8, export C automatique, simulation Wokwi du circuit des trois
  LED, essai continu de 10 minutes, pipeline TinyMLOps exécutable en une commande.
