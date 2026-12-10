# IMPLEMENTATION_TRACKER — GestBot

Matrice de traçabilité : cahier des charges du module (CDC, non publié) — exigences résumées dans `docs/exigences.md` + master prompt (MP).
Statuts : **TODO** · **IN_PROGRESS** · **IMPLEMENTED** (codé, pas encore vérifié) · **VERIFIED**
(testé, preuve disponible) · **BLOCKED** (dépend d'un matériel, de données humaines ou d'un accès absent).

« Vérifié » porte sur ce que dit la colonne Preuve : une vérification en **simulation** ou sur
données **synthétiques** n'est pas une validation physique ni une performance réelle.

Dernier audit : 2026-12-03 — `pytest` : 90 tests passés — commit de référence : voir `git log`.

## Objectifs du cahier des charges

| ID | Objectif | Cible | État mesuré | Preuve | Statut |
|---|---|---|---|---|---|
| O1 | Exactitude personnes jamais vues | ≥ 90 % | 94,2 % [93,4 ; 95,0] sur 20 participants **synthétiques** nouveaux ; **83,2 % [81,7 ; 84,8] sur 929 personnes réelles HaGRID, 5 classes** (modèle déployé) ; 98,1 % pour le candidat synthétique + HaGRID (non déployé) | `reports/benchmark_v2/resultats_v2.md` | PARTIAL : non atteint en réel (5 cl.) ; GAUCHE/DROITE et participants du projet BLOCKED (collecte) |
| O2 | Geste → LED | ≤ 400 ms | simulé : p50 ≈ 96 ms hors caméra/réseau/MediaPipe ; budget estimé 170–250 ms (hypothèse) | `reports/scenario_10min.json` | BLOCKED (matériel) |
| O3 | Flash / RAM Uno | ≤ 80 % / 75 % | arduino-cli (CI) : 7 432 o (23 %) / 319 o de globales (15 %) ; pile mesurée simavr 110 o | job CI `arduino-compile`, `reports/firmware_budget.json` | VERIFIED (compilation réelle) |
| O4 | Six commandes, états LED | 6 / 6 | 6 / 6 sur les broches d'un ATmega328P **simulé** + cœur C | `tests/test_avr_firmware.py` | VERIFIED (simulation) — physique BLOCKED |
| O5 | Fausses actions flux continu | ≤ 2 / 10 min | graines de test 201–210 : 9,8 [7,3 ; 12,3] (seuil 168) ; 7,7 [6,0 ; 9,4] au seuil 210 choisi sur graines de réglage ; ≤ 2 seulement si < 85 % de commandes atteintes (rejeté) | `reports/benchmark_v2/o5_tradeoff.json`, rapport §12 | NOT MET (simulation) — mesure réelle BLOCKED (matériel) |

## Budgets TinyML (CDC §5)

| Grandeur | Cible | Valeur | Nature | Statut |
|---|---:|---:|---|---|
| Justesse test réel | ≥ 90 % | — | à mesurer | BLOCKED |
| Fausses actions | ≤ 2 / 10 min | ≈ 10 | simulation synthétique | IN_PROGRESS |
| Flash | ≤ 25 600 o | 6 456 o bare-metal ; ≈ 7 956 o Arduino | avr-size + estimation core Arduino (+1 500 o) | VERIFIED (estimation) |
| RAM (globales + pile) | ≤ 1 536 o | 205 o statique + 110 o pile mesurée ; ≈ 484 o avec Serial Arduino | avr-size + simavr | VERIFIED (simulation) |
| Inférence | ≤ 20 ms | 2,08 ms | simavr 16 MHz, micros() du firmware | VERIFIED (simulation) — carte : hypothèse |
| Latence geste → LED | ≤ 400 ms | — | à mesurer (aperçu PC) | BLOCKED |

## Matrice des exigences

| ID | Exigence | Implémentation | Tests / preuve | Statut | Blocage |
|---|---|---|---|---|---|
| **Architecture (MP §3, CDC §3)** |||||
| A1 | PC → réseau → Pi → USB série → Arduino int8 → 3 LED | `pc_client.py`, `pi_server.py`, `communication/`, `firmware/` | `test_end_to_end.py::test_network_pc_to_pi_to_virtual_arduino` | VERIFIED (Arduino virtuel) | matériel |
| A2 | Mode local remplaçant Pi et Arduino, même contrat/transformations/décision | `runtime.py`, `simulation/virtual_arduino.py` (cœur C réel) | `test_end_to_end.py`, `test_decision_firmware_core.py` | VERIFIED | — |
| A3 | Inférence finale exécutée sur l'Arduino (pas de déplacement discret) | LED pilotées uniquement par RESULT du firmware ; float32 = affichage seul | revue `runtime.py` ; Studio indique la source | VERIFIED | — |
| **Vision (MP §4, CDC §4)** |||||
| V1 | Capture webcam temps réel | `pc_client.py`, `studio/server.py`, `simulation/live.py` | non testable ici (pas de webcam) | IMPLEMENTED | webcam |
| V2 | Détection main + 21 landmarks (MediaPipe) | `vision/hand_tracker.py` (API Tasks) | conversion testée (`test_mediapipe_handedness_conversion`) ; détection réelle non exécutée | IMPLEMENTED | modèle `.task` non téléchargeable ici |
| V3 | 42 coordonnées, centrage poignet, échelle, signe horizontal conservé | `features.py` (implémentation unique) | `test_features.py` (11 tests) | VERIFIED | — |
| V4 | Main gauche/droite, gauche/droite du point de vue utilisateur | repère utilisateur + latéralité MediaPipe corrigée | `test_left_right_direction…`, `test_horizontal_sign_is_kept…` | VERIFIED (synthétique) | — |
| V5 | Calibration miroir | `vision/calibration.py`, `gestbot calibrate` | `test_mirror_calibration_inference`, `test_write_mirrored` | VERIFIED (logique) ; procédure webcam IMPLEMENTED | webcam |
| V6 | Images invalides, absence de main, main partielle | `features.py` (raisons), `pi_server.py` (JPEG invalide) → NO_HAND | `test_invalid_inputs`, `test_partially_visible…`, `test_no_hand_and_partial…` | VERIFIED | — |
| V7 | Temps de traitement et FPS | vision_ms, rtt, fps dans runtime/Studio/Pi/télémétrie | Studio (capture d'écran), `test_telemetry_summary` | VERIFIED | — |
| V8 | Prétraitement identique partout, non dupliqué | `features.py` seul | `test_single_preprocessing_implementation` | VERIFIED | — |
| **Données (MP §5, CDC §6)** |||||
| D1 | 7 classes + table LED | `configs/gestbot.yaml`, `labels.h` généré | `test_expected_led_patterns` | VERIFIED | — |
| D2 | Absence de main gérée hors des 42 valeurs, aucune commande | message NO_HAND | `test_no_hand_keeps_leds…` | VERIFIED | — |
| D3 | Application de collecte (participant/session, guidage, landmarks, progression, annulation, reprise, export, contrôle qualité) | `collection/session.py`, `collection/app.py`, Studio « Data Collection » | `test_collection_*` (logique) | VERIFIED (logique) ; interface IMPLEMENTED | webcam |
| D4 | Répétitions distinctes (anti-doublons) | délai 0,35 s + distance 0,08 | `test_collection_capture_rules` | VERIFIED | — |
| D5 | 10 participants × 7 × 40 = 2 800 réels, plusieurs séances/conditions | outils + `docs/collecte.md` ; état : `gestbot data status` | — | BLOCKED | **0 / 2 800 collectés** (intervention humaine) |
| D6 | Validation schéma, doublons, coordonnées, labels, stats, déséquilibre | `preprocessing/dataset.py::validate_raw` | `test_validation_*` | VERIFIED | — |
| D7 | Traçabilité, versionnement, manifeste | `version_dataset` → `data/processed/<v>/`, `data/manifests/` (sha256, git, transformations) | `test_versioned_dataset_has_no_leakage` | VERIFIED | — |
| D8 | Données publiques : recherche, licence, compatibilité, jamais présentées comme réelles du projet | `docs/donnees_externes.md`, `scripts/import_hagrid.py` (v2, aspect estimé) | import exécuté : 7 494 / 1 488 / 2 994 ex., 0 personne commune ; banc d'essai v2 | VERIFIED | décision de déploiement : licence share-alike à valider par l'encadrant |
| D9 | Données de test synthétiques clairement identifiées | colonne `source`, manifeste, bandeaux rapports/Studio | `test_reports_have_synthetic_warning` | VERIFIED | — |
| **Découpage (MP §6)** |||||
| S1 | Par participant 7/1/2 | `preprocessing/split.py` | `test_split_7_1_2_disjoint`, déterministe | VERIFIED | — |
| S2 | Tests anti-fuite automatiques | `assert_no_leakage` (ids + vecteurs identiques) | `test_leakage_detected`, `test_versioned_dataset_has_no_leakage` | VERIFIED | — |
| S3 | Augmentation après découpage, entraînement seulement | `training/train.py::augment` | `test_augmentation_only…` | VERIFIED | — |
| S4 | Test jamais utilisé pour choix modèle/HP/seuil | `training/select.py` (ordre val → test) ; expérience AUTRE re-décidée sur validation | revue + `docs/modeles.md` | VERIFIED | — |
| S5 | Validation croisée par participant | LOPO sur train+val | `experiments/<run>/run.json` (cv) | VERIFIED | — |
| **Modèles (MP §7, CDC §4)** |||||
| M1 | A 42→7 (301/294), B 42→8→7 (407/392), C 42→16→8→7 (887/856) en Keras | `training/models.py` | `test_param_and_mac_counts…`, `test_keras_model_matches_spec` | VERIFIED | — |
| M2 | Reproductible, config centralisée, seeds, early stopping, recherche HP | `train.py`, `configs/gestbot.yaml` | `test_training_is_reproducible…` | VERIFIED | — |
| M3 | Historique, sauvegarde/chargement, comparaison, export, versions | `experiments/`, `models/registry.json`, `models/selected/`, `model_id` | `reports/benchmark.json` | VERIFIED | — |
| M4 | Sélection par compromis (pas le plus complexe par défaut) | règle « plus simple à ≤ 1 pt » → B retenu | `reports/resultats.md` | VERIFIED | — |
| **Évaluation (MP §8, CDC §4)** |||||
| E1 | Accuracy, balanced acc., P/R/F1, macro-F1, confusion 7×7, courbes, pertes, erreurs, confiance, par participant, par condition, param., MAC, taille | `evaluation/`, `select.py`, `report.py` | `reports/resultats.md`, `reports/figures/` | VERIFIED (synthétique) | — |
| E2 | Confusions critiques (G/D, pouce/poing, V/ouverte, AUTRE/valides) | `pair_confusions` | `reports/resultats.md` | VERIFIED (synthétique) | — |
| E3 | ≥ 90 % inconnus, ≥ 85 % par condition | — | — | BLOCKED | données réelles |
| **Quantification (MP §9, CDC §4)** |||||
| Q1 | PTQ int8 : poids, activations, int32, biais, scale/zp, requant, saturation, arrondi, sorties quantifiées | `quantization/int8.py`, `gb_model.c` | `test_requant_python_equals_c`, `test_int8_inference_constraints` | VERIFIED | — |
| Q2 | Comparer float32 / int8 Python / C int8 | `gestbot parity`, `firmware budget` (AVR) | 805 ex. Python⇄C : écart 0 ; 200 ex. AVR simulé ⇄ Python : 0 classe, 0 score | VERIFIED | — |
| Q3 | Perte float → int8 ≤ 2 pts | 0,00 pt (A, B, C) | `test_float_to_int8_drop_within_budget` | VERIFIED (synthétique) | — |
| Q4 | Génération model_data.h, model_config.h, quantization_config.h, labels.h | `quantization/export.py` (+ test_vectors.h, manifeste) | `test_generated_headers_consistent` | VERIFIED | — |
| Q5 | Paramètres en Flash (PROGMEM) | `gb_platform.h`, en-têtes générés | `.data` = 6 o (`test_flash_and_static_ram_budget`) | VERIFIED | — |
| Q6 | Évaluer TFLM, pas de bibliothèque lourde injustifiée | `docs/quantification.md` | — | VERIFIED (analyse) | — |
| **Firmware (MP §10, CDC §4)** |||||
| F1 | Réception 42 int8, validation trames, inférence locale | `gb_core.c`, `gb_protocol.c` | `test_decision_firmware_core.py`, `test_avr_firmware.py` | VERIFIED (simulation) | — |
| F2 | Seuil + 2 confirmations ; confiance définie dans le domaine quantifié | `gb_decision.c`, softmax LUT | `test_six_commands…`, `test_threshold…`, `test_transition…` | VERIFIED | — |
| F3 | LED éteintes au démarrage, conservées sur AUTRE / sans main | `gb_core_init`, `gb_decision.c` | `test_boot…`, `test_other_keeps_leds`, AVR | VERIFIED | — |
| F4 | Reset confirmation : trame invalide, perte de liaison | `invalid_input`, `gb_core_tick` | `test_corrupted_frame…`, `test_link_timeout…`, `test_truncated_frame…` | VERIFIED | — |
| F5 | Journalisation classes/scores/états, erreurs, reconnexion | RESULT/STATUS/EVENT, `monitoring/telemetry.py`, `ArduinoLink` | `test_disconnect_and_reconnect`, `test_telemetry_summary` | VERIFIED | — |
| F6 | Pas d'allocation dynamique, budgets Flash/RAM/pile/temps | aucun malloc ; `firmware_build.py` | `firmware_budget.json`, tests AVR | VERIFIED (simulation) | — |
| F7 | Compilation arduino-cli | `gestbot firmware compile`, job CI `arduino-compile` | job CI `arduino-compile` vert (runs 48509934032, 48510561705) : Flash 7 432 o (23 %), variables globales 319 o (15 %) pour `arduino:avr:uno` | VERIFIED (compilation réelle, CI) | téléversement sur carte : à faire par le groupe |
| **Communication (MP §11)** |||||
| C1 | PC : capture, flux, horodatage, réseau, erreurs | `pc_client.py`, `video_stream.py` | protocole testé ; webcam non | IMPLEMENTED | webcam |
| C2 | Pi : réception, landmarks, normalisation, int8, envoi, télémétrie, surveillance, scripts | `pi_server.py`, `raspberry_pi/` | `test_network_pc_to_pi…` (tracker factice) | VERIFIED (logique) ; sur Pi BLOCKED | Raspberry Pi |
| C3 | Protocole : version, délimitation, séquence, type, payload, CRC, timeout, invalides, retours | `docs/protocole_serie.md` | `test_protocol.py` (9), parité CRC C/Python | VERIFIED | — |
| C4 | Justification débit/format | `docs/protocole_serie.md` | `test_frame_size_and_bandwidth_budget` | VERIFIED | — |
| C5 | Compatibilité modèle/firmware | `model_id` CRC32, STATUS | `test_incompatible_model_detected`, `test_model_id_matches_firmware` | VERIFIED | — |
| **Simulation (MP §12, CDC §3)** |||||
| SI1 | SIL : vraie webcam, vrai CV, vraies caractéristiques, vrai modèle int8, vrai cœur C, 3 LED virtuelles | `gestbot sim live`, `gestbot studio --source webcam` | chaîne testée sans webcam | IMPLEMENTED (webcam) / VERIFIED (sans) | webcam |
| SI2 | Wokwi : circuit 3 LED + entrées série de test | `simulation/wokwi/` (+ projet wokwi.com, scénario) | rejoué dans simavr (`test_wokwi_scenario_replayed_in_simavr`) | VERIFIED (simavr) ; Wokwi lui-même IMPLEMENTED | jeton Wokwi |
| SI3 | 6 commandes, inconnus, sans main, transitions, erreurs série, coupures | tests cœur C + AVR + scénario 10 min | voir ci-dessus | VERIFIED (simulation) | — |
| **Studio (MP §13)** |||||
| ST1 | Flux, squelette, geste, 7 scores, confiance, LED, FLOAT32/INT8, temps, latence, événements, état, historique | `studio/` | `test_studio_api_with_virtual_device` + captures | VERIFIED (source synthétique) | webcam |
| ST2 | Vues Data Collection, Model Benchmark, Diagnostics ; bascule simulé/réel | `studio/` | idem | VERIFIED (simulé) ; réel BLOCKED | matériel |
| ST3 | Système principal indépendant de l'interface | `gestbot pi` sans interface | — | VERIFIED | — |
| **TinyMLOps (MP §14, CDC §6)** |||||
| P1 | Étapes séparées + orchestration | `gestbot …`, `gestbot pipeline` | pipeline exécuté de bout en bout | VERIFIED | — |
| P2 | Téléversement explicite, appareil requis | `gestbot firmware upload --port` | — | IMPLEMENTED | Arduino |
| P3 | CI : tests, budgets, parité, régression, compile Arduino, Wokwi | `.github/workflows/ci.yml` | jobs `tests` (Linux), `tests-windows`, `pipeline-quick`, `arduino-compile` verts ; `wokwi` ignoré sans jeton | VERIFIED | Wokwi : jeton `WOKWI_CLI_TOKEN` |
| **Tests (MP §15)** |||||
| T1 | Liste complète des tests | `tests/` (90) | `pytest -q` : 90 passés | VERIFIED | — |
| T2 | Parité ≥ 200 ex., ±1 | 805 ex. (PC), 200 ex. (AVR) | écart 0 | VERIFIED | — |
| T3 | Scénario continu 10 min | `simulation/scenario.py` | `reports/scenario_10min.json` | VERIFIED (exécution) ; cible O5 non atteinte | — |
| T4 | Tests synthétiques distingués des réels | marqueur `@pytest.mark.synthetic` | — | VERIFIED | — |
| **Documentation (MP §17)** |||||
| DOC1 | Architecture, diagrammes, installation, collecte, entraînement, protocole expérimental, modèles, quantification, protocole série, simulation, câblage, matériel, pins, résistances, Pi, téléversement, démarrage, diagnostic, checklist | `docs/` (14 guides, dont `exigences.md`), `README.md` | — | VERIFIED (relu) | — |
| DOC2 | Éléments rapport 10–15 p. et soutenance 15 min, sans résultats inventés | `docs/rapport_et_soutenance.md`, `reports/` | — | VERIFIED | — |

## Écarts assumés / décisions

- **Firmware avr-gcc en plus du sketch** : même cœur C ; sert aux mesures et à Wokwi car arduino-cli
  n'a pas pu être téléchargé ici. Le sketch reste la référence de téléversement.
- **Commandes texte `!…` dans le firmware** : nécessaires pour piloter Wokwi au moniteur série.
- **Débit 115 200 bauds, protocole binaire** : justifiés dans `docs/protocole_serie.md`.
- **Tracker** : créé en fin d'implémentation (et non au début comme demandé) ; il a été rempli à
  partir des tests et rapports réellement exécutés.

## Reste à faire à la réception du matériel / des participants

1. Collecter 2 800 exemples réels (`docs/collecte.md`) → `gestbot pipeline` (bascule auto sur REAL).
2. `gestbot firmware compile` puis `upload` → reporter Flash/RAM arduino-cli et `us=` mesuré.
3. Installer le Pi (`raspberry_pi/install.sh`), mesurer FPS MediaPipe et latence geste → LED.
4. Essai réel de 10 min (O5) ; si > 2 fausses actions : enrichir AUTRE (cf. `docs/modeles.md`).
5. Remplir `docs/checklist_validation_physique.md` et la colonne « Mesuré » du CDC.
