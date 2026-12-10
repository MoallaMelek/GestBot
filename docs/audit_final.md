# Audit final GestBot selon la grille officielle S4, S5 et S6 (avant / après)

**Date** : 2026-12-10.

**Méthode** : chaque note s'appuie sur une preuve présente dans le dépôt (fichier, commit, exécution CI). Trois cas ne relèvent pas de cette méthode :
- ⚪ marque les critères qui dépendent de la prestation orale ou du groupe : ils ne peuvent pas être prouvés par le code ;
- la colonne « Avant » reprend l'audit initial, réalisé avant toute correction ;
- aucune mesure physique et aucune donnée de participant n'ont été produites ni inventées.

## 1. Synthèse

| Évaluation | Poids | Avant | Après | Plafond tant que le groupe n'a pas agi |
|---|---:|---|---|---|
| S4 (suivi 1) | 15 % | 13 – 16 | **16,5 – 19** | organisation visible, prise de parole |
| S5 (suivi 2) | 15 % | 11 – 14 | **17 – 19** | retours S4, matériel confirmé |
| S6 (soutenance) | 70 % | 9 – 14 | **16 – 19,5** | démo sur carte, maîtrise collective |
| **Note pondérée** | | **≈ 10 – 14,5** (milieu ≈ 12) | **≈ 16,3 – 19,3** (milieu ≈ 17,8) | **20 / 20 possible** avec la checklist du §5 |

## 2. Corrections réalisées (preuves)

| Domaine | Correction | Preuve |
|---|---|---|
| CI | CI rouge rendue verte ; job Windows ajouté ; encodage UTF-8 ; cœur C compilable sans gcc (zig) ; course de thread du Studio corrigée | commits `3d0988e`, `e0a74c9` ; runs 48509934032, 48515418428 (tous les jobs requis verts) |
| Données | biais de conditions synthétiques corrigé (plan 2×2 par exemple) ; morphologies et gauchers élargis | `85d06fb`, `src/gestbot/data/synthetic.py` |
| Données réelles | import HaGRIDv2 : 929 personnes de test, découpage par personne, 0 chevauchement ; résolution estimée par un test d'invariance (portrait réfuté) | `scripts/import_hagrid.py`, `docs/donnees_externes.md` |
| Évaluation | 13 modèles × 3 jeux ; IC par personnes ; protocole commun 5 classes ; ECE ; budgets AVR par candidat | `reports/benchmark_v2/` |
| Décision | comparaison sur les **validations** seules ; modèle déployé conservé pour des raisons documentées | `validation_selection.json`, rapport §13.5 |
| O5 | journal image par image + rejeu exact (testé) ; graines de réglage ≠ test ; courbe de compromis ; seuil 210 recommandé ; cible non atteinte, assumée | `o5_tradeoff.json/png`, `tests/test_scenario_replay.py` |
| Simulations | trace simavr du firmware ; chronologie SIL ; nouveaux cas limites (alternance rapide, transition ambiguë, redémarrage) ; procédure Wokwi manuelle | `reports/simulations/`, `tests/test_edge_cases.py`, `docs/wokwi_procedure_manuelle.md` |
| Matériel | schéma graphique, configurations A/B, nomenclature, vérifications électriques, détection du port, outils de mesure carte | `docs/cablage_et_mise_en_service.md`, `gestbot ports`, `gestbot measure` |
| Documents | cahier des charges complet (MoSCoW, traçabilité) ; rapport de 17 sections (PDF + DOCX) ; support PPTX + PDF ; script oral ; démo ; 35 Q/R ; fiche de révision ; CONTRIBUTING ; Dockerfile | `docs/`, `CONTRIBUTING.md`, `docker/` |

## 3. Grille S4 : cahier des charges et simulations (/20)

| N° | Critère | Max | Avant | Après | Preuve après | Reste à faire |
|---|---|---:|---:|---:|---|---|
| 1 | Contexte et problématique | 2 | 1 | **2** | `cahier_des_charges.md` §1–4 (besoin, utilisateurs, objectif en une phrase) | — |
| 2 | Besoins et exigences | 2 | 1,5 | **2** | EF1–EF18 en MoSCoW, ENF1–ENF12 chiffrées (sécurité, temps de réponse, précision) | — |
| 3 | Architecture | 3 | 3 | **3** | `architecture_config_A/B.png`, `pipeline_ia.png` | — |
| 4 | Choix de l'IA et des données | 3 | 2,5 | **3** | tâche, 3 sources dont réelle publique, modèles A/B/C, métriques | — |
| 6 | Outil de simulation justifié | 2 | 1,5 | **2** | tableau de choix des outils dans le cahier des charges | — |
| 7 | Premier scénario simulé | 2 | 1,5–2 | **2** | SIL et simavr exécutés (`reports/simulations/`) | lancer Wokwi (10 min) |
| 8 | Prototype IA et mesure | 2 | 1,5 | **2** | 83,2 % sur des personnes réelles (HaGRID), 94,2 % sur 20 participants synthétiques | — |
| 9 | Organisation du travail | 2 | 0–0,5 | **0,5–1** | `docs/organisation_groupe.md`, CONTRIBUTING | ⚪ rôles et commits **des membres** |
| 10 | Présentation et réponses | 2 | ⚪ | **⚪ 1–2** | script, fiche de révision | ⚪ répétition |
| | **Total** | 20 | 13–16 | **16,5–19** | | |

## 4. Grille S5 : finalisation et documentation (/20)

| N° | Critère | Max | Avant | Après | Preuve après | Reste à faire |
|---|---|---:|---:|---:|---|---|
| 1 | Cahier des charges final | 2 | 1 | **1,5–2** | `cahier_des_charges.md` complet | ⚪ confirmer le matériel disponible |
| 2 | Retours S4 intégrés | 2 | ⚪ 0–1 | **⚪ 0–2** | modèle prêt : `docs/suivi_actions_S4.md` | ⚪ recopier la fiche S4 et ses actions |
| 3 | Critères mesurables | 2 | 2 | **2** | O1–O5, ENF chiffrées | — |
| 4 | Scénario complet et cas limites | 3 | 2–2,5 | **3** | scénario continu + 14 cas limites testés, sûreté (seuil, 2 confirmations, perte de liaison) | — |
| 5 | Modèle intégré et mesuré | 2 | 1,5–2 | **2** | exactitude, temps (2,08 ms), taille (407 param., 23 % Flash) | — |
| 6 | Analyse des résultats | 2 | 1,5 | **2** | objectifs contre résultats (rapport §13.4), écarts expliqués, O5 non atteint assumé | — |
| 7 | Rapport | 3 | 0,5–1 | **3** | `docs/rapport/rapport_gestbot.pdf` (17 sections, 25 pages) | ⚪ noms des membres |
| 8 | Code documenté | 2 | 1,5 | **2** | README (résultats, installation, livrables), CI verte, CONTRIBUTING | — |
| 9 | Schémas et reproductibilité | 2 | 1–1,5 | **2** | schéma de câblage graphique, figures légendées, Docker, scripts en une commande | — |
| | **Total** | 20 | 11–14 | **17–19** (≈ 20 avec la fiche S4) | | |

## 5. Grille S6 : soutenance (/20)

| N° | Critère | Max | Avant | Après | Preuve après | Reste à faire |
|---|---|---:|---:|---:|---|---|
| 1 | Support | 2 | 0 | **2** | `docs/soutenance/slides.pptx` (12 diapositives, figures réelles) | ⚪ noms, retouches visuelles éventuelles |
| 2 | Expression et temps | 2 | ⚪ | **⚪ 1–2** | `script_oral.md` minuté (10 + 7 + 8) | ⚪ 2 répétitions chronométrées |
| 3 | Problème et cahier des charges | 2 | 1–1,5 | **2** | écarts assumés et expliqués (O1 réel, O5) | — |
| 4 | Conception et choix d'IA | 2 | 1,5–2 | **2** | justification des données (3 natures), du modèle (règle fixée à l'avance), de la cible (Uno) | — |
| 5 | Résultats et esprit critique | 2 | 1–1,5 | **2** | IC, protocole 5 classes, validation seule pour décider, graines séparées, biais corrigé, hypothèse réfutée | — |
| 6 | Démonstration | 3 | 2–3 | **2–3** | Studio et simulation prêts, plan B | ⚪ démo sur la **carte réelle** répétée |
| 7 | Explication et robustesse | 2 | ⚪ 1–2 | **1,5–2** | 5 cas limites scénarisés (`demo.md`) | ⚪ répétition |
| 8 | Rapport final et code | 2 | 0,5–1 | **2** | rapport PDF/DOCX, dépôt documenté | — |
| 9 | Maîtrise collective | 3 | ⚪ | **⚪ 1,5–3** | 35 Q/R, fiche de révision | ⚪ chaque membre maîtrise toute la chaîne |
| | **Total G** | 20 | 9–14 | **16–19,5** | | |

## 6. Ce qui empêche encore 20/20

Ces points ne peuvent pas être réglés par le code :
- **Données des participants du projet** : sans elles, O1 et O5 « réels » restent non mesurés. C'est la question la plus probable du jury.
- **Démonstration sur la carte** : câblage, téléversement, mesure du temps d'inférence et de la latence.
- **Traces de travail de chaque membre** (S4-9) et **fiche S4** (S5-2).
- **Prise de parole répartie** et maîtrise collective (S6-2, S6-9).
- **Licence HaGRID** : avis de l'encadrant avant de déployer le modèle candidat.
- **O5 n'est pas atteint en simulation**. Un jury peut l'accepter puisque l'écart est expliqué (S6-3 exige que l'écart soit « assumé et expliqué »), mais l'objectif reste non atteint.
