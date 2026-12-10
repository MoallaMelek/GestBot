# Données externes et synthétiques

## Principe

| Source | Rôle autorisé | Rôle interdit |
|---|---|---|
| `REAL` (participants du projet, pseudonymes P01…P10) | entraînement, validation, **test**, résultats du rapport | — |
| `SYNTHETIC` (générateur `src/gestbot/data/synthetic.py`) | développement, tests automatiques, démonstration de la chaîne | être présentées comme des mesures sur des personnes |
| `PUBLIC` (ex. HaGRID) | entraînement ; **évaluation externe** sur ses propres personnes de validation/test (découpage HaGRID par `user_id`) | être mélangées aux participants du projet dans la validation ou le test du pipeline principal ; décider sur le test HaGRID |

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

## HaGRID (importé et évalué ; non utilisé par le modèle déployé)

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

- **Import réalisé** (`scripts/import_hagrid.py`, annotations « with landmarks » de HaGRIDv2, 719 Mo — pas les images) :
  train 7 494 exemples / 4 002 personnes, val 1 488 / 400, test 2 994 / 929 ; **0 personne commune** entre
  découpages ; ≤ 3 exemples par personne et par classe ; mains < 20 px (poignet → majeur) écartées ;
  AUTRE = 18 gestes à parts égales. Fichiers produits dans `data/external/hagrid/` (**non versionnés**,
  licence share-alike) ; `summary.json` donne effectifs et estimation d'aspect.
- **Résolution / orientation** : non fournie. Le rapport h/w est estimé **sans étiquette sur la validation** :
  celui qui rend la longueur des segments rigides de la main indépendante de leur orientation (un mauvais
  rapport étire les os selon leur angle). |corr| moyenne : portrait 1,78 → 0,51 ; paysage 0,56 → 0,39 ;
  1,0 → 0,13 ; **0,90 → 0,10 (retenu)**. L'hypothèse « portrait 1080×1920 » initiale est donc **réfutée** ; la
  corrélation résiduelle suggère un mélange d'orientations (bruit supplémentaire sur l'évaluation réelle).
- **Sens miroir** : inconnu ; sans effet sur les 5 classes symétriques utilisées.
- **Ce que HaGRID valide** : généralisation à des personnes réelles pour MAIN_OUVERTE, POING_FERME, SIGNE_V,
  POUCE_LEVE, AUTRE. **Ce qu'il ne valide pas** : GAUCHE, DROITE (aucune donnée), ni nos conditions de prise de vue.

## Résultats (banc d'essai v2, `reports/benchmark_v2/resultats_v2.md`)

| Modèle | HaGRID test, 5 classes, int8 [IC95 par personnes] | AUTRE réel pris pour une commande |
|---|---|---:|
| Déployé (B, entraîné sur synthétique seul) | 83,2 % [81,7 ; 84,8] | 34,5 % |
| B entraîné synthétique + HaGRID | 98,1 % [97,6 ; 98,6] | 2,5 % |

Protocole commun 5 classes (argmax restreint) ; décision fondée sur les **validations** (`validation_selection.json`),
le test n'est rapporté qu'une fois.

**Décision** : le modèle déployé n'est pas remplacé tant que (1) l'encadrant n'a pas validé l'effet du
« share-alike » sur des poids dérivés diffusés publiquement, (2) la collecte du groupe n'a pas confirmé le gain
(dont GAUCHE/DROITE), (3) la latence p95 du candidat n'est pas ramenée sous 400 ms (voir rapport §12).

Sources : [HaGRID (GitHub)](https://github.com/hukenovs/hagrid), [article HaGRID](https://arxiv.org/abs/2206.08219),
[article HaGRIDv2](https://arxiv.org/abs/2412.01508).
