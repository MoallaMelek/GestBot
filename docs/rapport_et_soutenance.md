# Éléments pour le rapport et la soutenance

> **Mise à jour.** Le rapport rédigé est `docs/rapport/rapport_gestbot.md` (PDF et DOCX générés). La soutenance officielle dure **25 min (10 présentation + 7 démonstration + 8 questions)** : support `docs/soutenance/slides.pptx`, `script_oral.md`, `demo.md`, `questions_reponses.md`, `fiche_revision.md`. Le plan ci-dessous (ancien format de 15 min) est conservé pour l'historique.

Règle : toutes les valeurs viennent de `reports/` (générés). Tant que les données sont synthétiques
ou qu'une mesure n'a pas été faite sur la carte, écrire « hypothèse » / « à mesurer ».

## Plan de rapport proposé

| § | Contenu | Sources dans le dépôt | Pages |
|---|---|---|---:|
| 1 | Contexte, besoin, objectifs O1–O5 | cahier des charges | 1 |
| 2 | Architecture PC → Pi → Arduino, rôle de chacun | `docs/architecture.md` (diagrammes) | 1,5 |
| 3 | Données : protocole, collecte, diversité, AUTRE, versionnement, découpage par personne | `docs/collecte.md`, manifeste `data/manifests/` | 2 |
| 4 | Prétraitement : 42 caractéristiques, repère utilisateur, calibration miroir | `features.py`, tests | 1 |
| 5 | Modèles A/B/C, entraînement, CV par participant, règle de sélection | `docs/modeles.md`, `reports/resultats.md` | 2 |
| 6 | Quantification int8, softmax entier, seuil, parité C/Python | `docs/quantification.md`, `reports/parity.json` | 1,5 |
| 7 | Firmware et protocole série, budgets Flash/RAM/temps | `docs/protocole_serie.md`, `reports/firmware_budget.json` | 1,5 |
| 8 | Vérification : simulation (SIL, simavr, Wokwi), tests automatiques, CI | `docs/simulation.md`, `pytest` | 1 |
| 9 | Résultats : matrice de confusion, par condition, essai 10 min, latence | `reports/figures/` | 2 |
| 10 | Limites, pistes, bilan TinyMLOps | tracker | 1 |

## Soutenance (ancien plan, 15 min)

1. Le besoin et la démo en 30 s (vidéo ou live) — 1 min
2. Architecture et pourquoi le TinyML (int8 sur l'Uno) — 2 min
3. Données et protocole sans fuite (par personne) — 2 min
4. Modèles et choix du compromis (figure `model_comparison.png`) — 2 min
5. Quantification et parité bit à bit — 2 min
6. Firmware, budgets, protocole — 2 min
7. Résultats réels (confusion, conditions, 10 min) — 2 min
8. Pipeline une commande + limites — 2 min

Figures prêtes : `reports/figures/model_comparison.png`, `confusion_<modèle>_int8.png`,
`learning_curves.png`, `threshold_val.png`, `confidence_test.png` (+ captures du Studio).

## Phrases à éviter tant que ce n'est pas mesuré

- « 97 % d'exactitude » (synthétique ≠ réel) → « la chaîne atteint X % sur des données synthétiques ;
  la mesure sur 2 participants réels est … ».
- « inférence en 4 ms sur l'Arduino » (simavr) → « 4 ms en simulation cycle par cycle de
  l'ATmega328P ; mesuré sur carte : … ».
