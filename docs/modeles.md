# Modèles, entraînement et sélection

## Les trois modèles imposés

| Modèle | Architecture | Paramètres | MAC | Rôle |
|---|---|---:|---:|---|
| A_logreg | 42 → 7 | 301 | 294 | référence |
| B_mlp8 | 42 → 8 (ReLU) → 7 | 407 | 392 | candidat embarqué |
| C_mlp16_8 | 42 → 16 (ReLU) → 8 (ReLU) → 7 | 887 | 856 | candidat |

Ces nombres sont vérifiés par les tests (`tests/test_training.py`). Python + TensorFlow/Keras,
sorties en logits (softmax seulement dans la perte).

## Entraînement (`gestbot train`)

- Graine unique (`training.seed`), `keras.utils.set_random_seed` + opérations déterministes :
  deux entraînements identiques donnent les mêmes poids (testé).
- Adam, entropie croisée, lots de 256, jusqu'à 300 époques, **arrêt anticipé** sur la perte de
  validation (patience 30, meilleurs poids restaurés).
- Recherche d'hyperparamètres raisonnable : taux d'apprentissage {0,003 ; 0,01} × L2 {0 ; 1e-4},
  choisie sur le macro-F1 de **validation**.
- **Validation croisée par participant** (leave-one-participant-out) sur train+val avec les
  hyperparamètres retenus : moyenne et écart-type par modèle.
- Augmentation **après découpage, sur l'entraînement uniquement** : bruit (σ = 0,02), échelle ±5 %,
  rotation ±6° (faible pour ne pas confondre GAUCHE/DROITE), 2 copies.
- Tout est tracé : `experiments/<run>/run.json` (config, dataset, découpage, grille, CV, git),
  `history.json`, `model.keras`, `float_weights.npz` ; `models/registry.json` liste les runs.

## Sélection (`gestbot select`)

Ordre strict : validation → choix → seulement ensuite le test pour le rapport.

1. Chaque modèle est quantifié en int8 (calibration sur l'entraînement).
2. Éligibles : perte float32 → int8 ≤ 2 points sur la validation.
3. Score = moyenne(macro-F1 int8 de validation, macro-F1 moyen de la CV par participant).
4. On garde **le modèle le plus simple (moins de MAC) dont le score est à ≤ 1 point du meilleur**.
   Le plus gros modèle n'est donc pas choisi par défaut.
5. Le seuil de confiance est réglé sur la validation (voir `docs/quantification.md`).

Sorties : `reports/benchmark.json`, `reports/resultats.md`, `reports/figures/*`,
`models/selected/` (modèle int8, poids float, jeu de parité), `firmware/generated/*.h`.

## Évaluation produite automatiquement

Exactitude, exactitude équilibrée, précision/rappel/F1 par classe, macro-F1, matrice 7 × 7,
courbes d'apprentissage (pertes train/val), analyse de confiance, exemples d'erreurs, résultats par
participant et par condition (main, distance, éclairage, fond, gants), confusions critiques
(GAUCHE/DROITE, POUCE_LEVE/POING_FERME, SIGNE_V/MAIN_OUVERTE, AUTRE/gestes valides), nombre de
paramètres, MAC, taille int8 des paramètres, taille Flash/RAM du firmware.

## Si les objectifs ne sont pas atteints (données réelles)

Ne pas toucher au protocole d'évaluation. Regarder d'abord la matrice de confusion et les résultats
par condition, puis : recollecter la condition faible, enrichir la classe AUTRE avec les gestes qui
déclenchent de fausses commandes (journaux `logs/`), vérifier la calibration miroir si GAUCHE/DROITE
s'échangent, essayer le modèle C si B plafonne.

## Résultat actuel sur données synthétiques (à remplacer après collecte)

- Les trois modèles dépassent 90 % sur les participants de test synthétiques ; la règle retient
  **B_mlp8** (C n'apporte pas +1 point de score de validation). Écart float32 → int8 : 0 point.
- **O5 non atteint en simulation** : l'essai continu de 10 min donne ~10 fausses actions (cible ≤ 2).
  Cause identifiée : des gestes AUTRE tenus plusieurs secondes sont pris pour un geste valide
  (rappel AUTRE ≈ 76 %) ; la double confirmation ne protège pas d'une erreur stable.
- Le seuil seul ne suffit pas (balayage sur le flux de validation : 12 → 3 fausses actions, mais
  perte de commandes valides).
- Expérience « AUTRE × 3 / × 5 » (`scripts/experiment_autre.py`) : une première mesure sur les
  participants de test semblait diviser les fausses actions par 3, mais **elle ne se reproduit pas
  sur le flux de validation** (5 → 5 → 4). Elle a donc été écartée comme décision (on ne choisit
  rien sur le test).
- Pistes à évaluer sur données réelles, sur la validation croisée : plus d'exemples AUTRE
  « proches » des gestes valides (quatre doigts, OK, index levé, transitions), confirmation à 3
  images si la latence le permet (≈ +67 ms à 15 i/s, à discuter car le cahier des charges impose 2).
