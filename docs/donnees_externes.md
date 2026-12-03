# Données externes et synthétiques

## Principe

| Source | Rôle autorisé | Rôle interdit |
|---|---|---|
| `REAL` (participants du projet, pseudonymes P01…P10) | entraînement, validation, **test**, résultats du rapport | — |
| `SYNTHETIC` (générateur `src/gestbot/data/synthetic.py`) | développement, tests automatiques, démonstration de la chaîne | être présentées comme des mesures sur des personnes |
| `PUBLIC` (ex. HaGRID) | enrichissement **de l'entraînement** uniquement | validation, test, sélection du modèle ou du seuil |

Chaque ligne de données porte sa colonne `source`. Le manifeste de chaque version de dataset
indique `contains_synthetic` / `contains_real`, et les rapports affichent un bandeau d'avertissement
dès que des données synthétiques sont présentes. Lorsque des données `REAL` existent, `gestbot pipeline`
n'utilise **que** celles-ci.

## Données synthétiques

Squelette 3D simplifié des 21 points MediaPipe, angles de flexion par articulation, rotations, mains
gauche/droite, projection perspective vers une webcam non miroir, bruit pixel variable selon les
conditions (distance, éclairage, fond, gants), « glitches » ponctuels du tracker. Dix participants
simulés (S01…S10) aux proportions de main différentes. La classe AUTRE couvre : index levé, trois/quatre
doigts, auriculaire, rock, téléphone, OK, L, griffe, pouce baissé, index vers le bas, combinaisons
aléatoires et transitions entre gestes.

Limites connues : pas de vraie image (MediaPipe n'est pas dans la boucle), bruit gaussien idéalisé,
morphologies et façons de faire les gestes moins variées que chez de vrais participants. **Les
performances mesurées dessus sont optimistes et ne valident pas O1/O5.**

## HaGRID (évalué, non utilisé par défaut)

- **Contenu** : ~550 k images (v1, 18 gestes + `no_gesture`), étendu à ~1,08 M images et 33 gestes en v2.
  Les annotations contiennent, en plus des boîtes, **21 landmarks** en coordonnées relatives, la main
  porteuse du geste et un `user_id` qui permet un découpage par personne.
- **Licence** : variante de **CC BY-SA 4.0** pour HaGRID ; HaGRIDv2 annoncé sous une licence
  CC-BY 4.0 « modifiée ». Avant tout usage : lire le fichier de licence du dépôt, citer l'article, et
  vérifier avec l'encadrant l'effet du « share-alike » sur un modèle dérivé.
- **Compatibilité avec nos classes** :

| HaGRID | GestBot |
|---|---|
| `palm`, `stop` | MAIN_OUVERTE |
| `fist` | POING_FERME |
| `peace` | SIGNE_V |
| `like` | POUCE_LEVE |
| `one`, `ok`, `rock`, `call`, `three`, `three2`, `four`, `mute`, `dislike`, `two_up`, `no_gesture` | AUTRE |
| `*_inverted`, `point` | exclus (ambigus) |
| — | **GAUCHE / DROITE : aucun équivalent** (index horizontal) |

- **Points d'attention** : prises de vue à 0,5–4 m (souvent plus loin que notre webcam), sens miroir des
  photos inconnu (sans effet sur les classes symétriques mais pas sur GAUCHE/DROITE), landmarks v2
  produits automatiquement par MediaPipe, rapport largeur/hauteur à fournir pour reconvertir en pixels.
- **Outil prêt** : `scripts/import_hagrid.py` convertit les annotations au format brut GestBot avec
  `source = PUBLIC` ; `make_split` les place uniquement dans l'entraînement.

Décision : la collecte réelle (10 participants) reste la source principale. HaGRID n'est à tester
qu'en expérience séparée (avec et sans), en comparant la validation croisée par participant.

Sources : [HaGRID (GitHub)](https://github.com/hukenovs/hagrid), [article HaGRID](https://arxiv.org/abs/2206.08219),
[article HaGRIDv2](https://arxiv.org/abs/2412.01508).
