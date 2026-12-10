# Cahier des charges — GestBot

**Projet** : GestBot — commande sans contact de trois LED par gestes de la main, avec classification
int8 embarquée sur Arduino Uno · **Module** : Introduction à la robotique (4IA, ESPRIT) ·
**Version** : finale (S5) — les valeurs mesurées sont dans `reports/` et dans la matrice de traçabilité (§13).

> Ce document remplace le résumé `docs/exigences.md` (conservé pour l'historique). Les objectifs O1–O5
> fixés au départ sont **inchangés** ; ceux qui ne sont pas encore mesurés sont marqués « à valider ».

---

## 1. Contexte

Les interfaces sans contact (gestes, voix) sont utiles là où toucher un interrupteur est gênant :
mains sales ou gantées (atelier, cuisine, laboratoire), hygiène (milieu hospitalier), accessibilité
(personne à mobilité réduite ne pouvant atteindre une commande). La vision par ordinateur permet
aujourd'hui de reconnaître des gestes avec une simple webcam, mais ces systèmes tournent en général
sur un ordinateur puissant ou dans le cloud.

Le module demande de relier un modèle d'intelligence artificielle à une chaîne robotique réelle ou
simulée. GestBot est un démonstrateur **Edge AI / TinyML** : la décision est prise par un
microcontrôleur 8 bits (ATmega328P, 2 Ko de RAM) qui pilote directement ses actionneurs.

## 2. Problématique

> Peut-on exécuter la **classification de gestes** — et donc la décision de commande — **sur un
> microcontrôleur de 2 Ko de RAM**, de façon assez fiable et rapide pour piloter des actionneurs
> sans fausses commandes, à partir d'une simple webcam ?

Difficultés : (1) un réseau de neurones doit tenir dans 32 Ko de Flash et 2 Ko de RAM ; (2) le calcul
doit être fait en entiers (int8) sans perte de précision notable ; (3) un geste « inconnu » ne doit pas
déclencher de commande ; (4) le modèle doit marcher sur des **personnes jamais vues**.

## 3. Utilisateurs cibles et motivation

| Utilisateur | Besoin | Ce que GestBot démontre |
|---|---|---|
| Opérateur d'atelier / de laboratoire (mains occupées ou gantées) | commander un équipement sans le toucher | six commandes distinctes, AUTRE ignoré |
| Personne à mobilité réduite | commande à distance simple | gestes courants, aucun port d'équipement |
| Concepteur de systèmes embarqués (public technique, jury) | savoir si l'IA peut descendre sur un microcontrôleur à 2 € | inférence int8 mesurée, budgets Flash/RAM/temps |

Pourquoi **sans contact** : hygiène, accessibilité, commande à distance (≈ 0,5–1,5 m de la webcam).
Pourquoi des **LED** : actionneur minimal, observable sans ambiguïté, sans danger — il remplace
un relais, une lampe ou un moteur dans un système réel (même logique de commande).

## 4. Objectif général (une phrase)

**Reconnaître six gestes de la main filmés par une webcam et commander trois LED en temps réel, la
classification int8 étant exécutée sur l'Arduino Uno, avec au moins 90 % d'exactitude sur des personnes
jamais vues et au plus 2 fausses commandes par 10 minutes.**

## 5. Objectifs spécifiques (mesurables)

| ID | Objectif | Cible | Méthode de mesure |
|---|---|---|---|
| O1 | Exactitude sur des personnes jamais vues | ≥ 90 % (≥ 85 % par condition) | test par participant (2 personnes jamais vues), `reports/resultats.md` |
| O2 | Délai geste → LED | ≤ 400 ms | `gestbot measure session` (réel) ; scénario simulé (simulation) |
| O3 | Mémoire de l'Uno | Flash ≤ 80 %, RAM ≤ 75 % | `arduino-cli compile` (CI) + pile mesurée (simavr) |
| O4 | Commandes correctes | 6 / 6 | tests firmware (cœur C, ATmega328P simulé, Wokwi), démo |
| O5 | Fausses commandes en flux continu | ≤ 2 / 10 min | essai de 10 min (SIL, graines de test) ; réel : `gestbot measure session` |

## 6. Exigences fonctionnelles (MoSCoW)

M = Must (indispensable) · S = Should · C = Could · W = Won't (hors périmètre de cette version).

| ID | Exigence | Prio. | Vérification |
|---|---|:-:|---|
| EF1 | Capturer la webcam du PC en temps réel | M | démo, i/s mesurés |
| EF2 | Détecter une main et ses 21 points (MediaPipe) | M | démo, `vision/hand_tracker.py` |
| EF3 | Calculer 42 caractéristiques normalisées (centrage poignet, échelle, sens horizontal conservé) | M | `tests/test_features.py` |
| EF4 | Classer 7 classes (6 gestes + AUTRE) **sur l'Arduino Uno en int8** | M | tests firmware, parité C/Python/AVR |
| EF5 | Appliquer la table de commande des LED (MAIN_OUVERTE 111, POING 000, GAUCHE 100, DROITE 001, V 010, POUCE 101) | M | `test_six_commands…`, AVR, Wokwi |
| EF6 | N'appliquer une commande qu'après 2 prédictions identiques consécutives au-dessus d'un seuil réglé sur la validation | M | `test_transition…`, `test_threshold…` |
| EF7 | AUTRE et absence de main : LED inchangées, aucune commande | M | `test_other_keeps_leds`, `test_no_hand…` |
| EF8 | LED éteintes au démarrage de la carte | M | `test_boot…`, AVR |
| EF9 | Rejeter les trames corrompues / tronquées / de mauvaise taille (CRC-8, délai inter-octets) | M | `test_corrupted_frame…`, `test_truncated…` |
| EF10 | Détecter la perte de liaison (timeout) et réinitialiser la confirmation | M | `test_link_timeout…` |
| EF11 | Vérifier la compatibilité modèle ↔ firmware (identifiant de modèle) | S | `test_incompatible_model_detected` |
| EF12 | Architecture répartie PC → Raspberry Pi 4 → Uno (réseau + USB) | S | `test_network_pc_to_pi…` (simulé) ; réel à valider |
| EF13 | Interface Studio : flux, squelette, scores, LED, latence, diagnostic, bascule virtuel/réel | S | `test_studio_api…`, captures |
| EF14 | Application de collecte guidée (participant, séance, contrôle qualité, reprise) | S | `test_collection_*` |
| EF15 | Calibration miroir de la webcam (GAUCHE/DROITE du point de vue de l'utilisateur) | S | `test_mirror_calibration…` |
| EF16 | Journalisation (classes, scores, latences, erreurs) et résumé | C | `test_telemetry_summary` |
| EF17 | Personnalisation « Apprendre ma main » (modèle int8 personnel) | C | `test_studio_personal.py` |
| EF18 | Commande d'un actionneur de puissance (relais, moteur) | W | hors périmètre (même sortie GPIO) |

## 7. Exigences non fonctionnelles

| ID | Exigence | Cible | Prio. | Vérification |
|---|---|---|:-:|---|
| ENF1 | Exactitude sur personnes jamais vues | ≥ 90 % (O1) | M | test par participant |
| ENF2 | Latence geste → LED | ≤ 400 ms (O2) | M | mesure physique / simulation |
| ENF3 | Fausses commandes | ≤ 2 / 10 min (O5) | M | essai 10 min |
| ENF4 | Flash / RAM de l'Uno | ≤ 80 % / ≤ 75 % (O3) ; Flash ≤ 25 600 o ; RAM ≤ 1 536 o | M | arduino-cli, avr-size, simavr |
| ENF5 | Temps d'inférence sur l'Uno | ≤ 20 ms | M | simavr (cycles) ; carte : `gestbot measure inference` |
| ENF6 | Perte de précision float32 → int8 | ≤ 2 points | M | benchmark |
| ENF7 | Parité Python int8 ⇄ C int8 ⇄ AVR | ≥ 200 exemples, classes identiques, scores ± 1 | M | `gestbot parity`, AVR |
| ENF8 | Aucune allocation dynamique dans le firmware | 0 malloc | M | revue + budgets |
| ENF9 | Reproductibilité : pipeline en une commande, graines fixées, données versionnées | `gestbot pipeline` | M | CI `pipeline-quick` |
| ENF10 | Portabilité : Windows et Linux | tests verts sur les deux | S | CI `tests`, `tests-windows` |
| ENF11 | Robustesse : main gauche/droite, distance, éclairage, fond | ≥ 85 % par condition | S | résultats par condition |
| ENF12 | Confidentialité : aucune image stockée, seulement 42 coordonnées | — | S | `collection/`, `.gitignore` |

## 8. Contraintes

**Matérielles** : Arduino Uno R3 (ATmega328P, 16 MHz, 32 Ko Flash dont 0,5 Ko de bootloader, 2 Ko SRAM,
pas de FPU) ; Raspberry Pi 4 ; webcam de PC ; 3 LED + 3 × 220 Ω ; liaison USB série 115 200 Bd.
**Logicielles** : Python + TensorFlow/Keras pour l'entraînement ; trois modèles imposés (42→7, 42→8→7,
42→16→8→7) ; quantification post-entraînement int8 ; C99 sans allocation dynamique ; MediaPipe Hands.
**Sécurité** :
- électrique : courant par broche ≤ 20 mA (≈ 13 mA calculés), jamais de LED sans résistance, D0/D1 libres ;
- fonctionnelle : état sûr au démarrage (LED éteintes) ; un geste inconnu, une main absente, une trame
  invalide ou une perte de liaison **ne déclenchent jamais de commande** ; l'état courant des LED est
  conservé (choix assumé pour un actionneur d'éclairage ; pour un moteur, on passerait à l'arrêt —
  une ligne dans `gb_core_tick`) ;
- données : participants pseudonymisés (P01…), consentement oral, aucune image conservée.

## 9. Architecture

![Configuration B](images/architecture_config_B.png)

| Bloc | Matériel | Rôle | Logiciel |
|---|---|---|---|
| Capteur | webcam du PC | images 640 × 480 | `pc_client.py` |
| Vision | Raspberry Pi 4 (ou PC en configuration A) | 21 points → 42 valeurs → int8 | `vision/`, `features.py`, `pi_server.py` |
| **IA embarquée** | **Arduino Uno** | inférence int8, décision (seuil + 2 confirmations) | `firmware/inference/*.c` |
| Actionneurs | 3 LED (D9, D10, D11) | commande | `gestbot.ino` |
| Supervision | PC | Studio, journaux | `studio/`, `monitoring/` |

Configuration A (première démonstration physique) : le PC remplace le Pi (même code de vision) —
`docs/cablage_et_mise_en_service.md`. Détails : `docs/architecture.md`.

## 10. Justification des choix

**Edge AI (inférence sur l'Uno)** : la décision reste locale à l'actionneur (pas de dépendance au
réseau ni au cloud pour commander), la carte coûte quelques euros et consomme ≈ 0,25 W, et le
projet démontre le cœur du TinyML : faire tenir un réseau dans 2 Ko de RAM en int8. La partie
lourde (détection de la main, MediaPipe) reste sur le Pi/PC : elle ne tiendrait pas sur l'Uno.

**Modèle** : un MLP sur 42 coordonnées plutôt qu'un CNN sur l'image — un CNN ne tient pas dans 2 Ko de
RAM, alors que les points de la main résument le geste. Parmi les trois modèles imposés, la règle de
sélection retient **le plus simple à ≤ 1 point du meilleur** (macro-F1 de validation + validation croisée
par participant) : B_mlp8 (407 paramètres, 392 MAC). TensorFlow Lite Micro a été évalué et écarté :
son runtime dépasse à lui seul la Flash disponible pour un gain nul sur un MLP de cette taille
(`docs/quantification.md`).

**Données** : la source principale prévue est une collecte réelle (10 participants × 7 classes × 40
exemples, `docs/collecte.md`). En attendant, (1) un générateur **synthétique** documenté valide la
chaîne ; (2) les annotations **publiques HaGRIDv2** (landmarks MediaPipe de personnes réelles, licence
de type CC BY-SA 4.0) servent à une **évaluation réelle partielle** sur les classes compatibles
(`docs/donnees_externes.md`, `reports/benchmark_v2/`). GAUCHE / DROITE n'existent dans aucun jeu public
compatible : elles exigent la collecte du groupe.

**Outils de simulation** :

| Outil | Ce qu'il valide | Pourquoi ce choix | Limite |
|---|---|---|---|
| Arduino virtuel (cœur C compilé pour PC, ou copie Python bit-exacte) | toute la chaîne webcam → LED avec le **même code C** que la carte | rapide, démontrable partout, Windows compris | horloge et UART idéalisés |
| simavr (ATmega328P simulé, binaire avr-gcc) | broches, UART, **cycles réels**, pile maximale, parité AVR | mesure du temps d'inférence et de la RAM sans carte | pas le cœur Arduino exact |
| Wokwi | circuit Uno + 3 LED + résistances, scénario automatisé | outil du module, visuel, partageable | jeton requis pour l'automatisation CI |
| Tinkercad / Proteus | — | écartés : pas d'exécution d'un binaire avr-gcc arbitraire (Tinkercad), licence (Proteus) | — |

## 11. Critères de réussite (pour juger la démonstration)

Les cibles O1–O5 et ENF1–ENF7 ci-dessus. La démonstration est réussie si, devant le jury : les six
commandes s'appliquent (O4), un geste AUTRE et une main retirée ne changent rien (EF7), une coupure de
liaison est détectée (EF10), et les chiffres présentés sont ceux de `reports/` avec leur nature
(synthétique / public réel / physique).

## 12. Limites assumées

- O1 et O5 sur **personnes réelles du projet** : à valider après la collecte (outillée, non réalisée).
- O2 réel (caméra + réseau + MediaPipe + carte) : à mesurer sur le matériel (`gestbot measure session`).
- HaGRID ne couvre pas GAUCHE / DROITE ; ses photos sont prises de plus loin que notre webcam.
- Les résultats synthétiques sont optimistes par construction (le modèle apprend le générateur).
- **Écart mesuré** : 94,2 % en synthétique contre 83,2 % sur des personnes réelles (HaGRID, 5 classes), et 34,5 % de gestes AUTRE réels acceptés comme commandes. Cet écart justifie la collecte du groupe.
- **O5 non atteint en simulation** : 7,7 fausses commandes / 10 min au meilleur point de fonctionnement admissible (seuil 210). La cible de 2 n'est atteinte qu'en rendant le robot presque sourd (< 85 % de commandes atteintes), ce que le cahier des charges refuse.

## 13. Matrice de traçabilité

Exigence → implémentation → test → résultat → statut. Statuts : **Vérifié** (preuve exécutée),
**Vérifié (simulation)**, **À valider** (dépend du matériel ou des participants), **Non atteint**.
Résultats détaillés et mis à jour : `IMPLEMENTATION_TRACKER.md`, `reports/resultats.md` (v1) et `reports/benchmark_v2/resultats_v2.md` (v2).

| Exigence | Implémentation | Test / preuve | Résultat | Statut |
|---|---|---|---|---|
| EF3 | `features.py` (unique) | `tests/test_features.py` (11) | identique partout | Vérifié |
| EF4, ENF7 | `firmware/inference/gb_model.c`, `quantization/int8.py` | `gestbot parity`, `test_avr_firmware.py` (CI Linux) | 805 ex. C = Python ; 200 ex. AVR = Python | Vérifié |
| EF5, O4 | `gb_decision.c`, `labels.h` | tests cœur C, AVR, Arduino virtuel | 6 / 6 | Vérifié (simulation) |
| EF6 | `gb_decision.c` | `test_transition…`, `test_threshold…` | conforme | Vérifié |
| EF7, EF8 | `gb_decision.c`, `gb_core.c` | `test_other_keeps_leds`, `test_boot…` | conforme | Vérifié |
| EF9, EF10 | `gb_protocol.c`, `gb_core_tick` | `test_corrupted…`, `test_truncated…`, `test_link_timeout…` | conforme | Vérifié |
| EF11 | `model_id` CRC32 | `test_incompatible_model_detected` | détecté | Vérifié |
| EF12 | `pc_client.py`, `pi_server.py` | `test_network_pc_to_pi…` (Arduino virtuel) | conforme | Vérifié (simulation) — Pi : à valider |
| EF13 | `studio/` | `test_studio_api…` | conforme | Vérifié |
| O3, ENF4 | sketch Arduino | CI `arduino-compile` | Flash 7 432 o (23 %), globales 319 o (15 %) | Vérifié (compilation réelle) |
| ENF5 | `gb_model.c` | simavr 16 MHz | 2,08 ms | Vérifié (simulation) — carte : à mesurer |
| ENF6 | `quantization/int8.py` | banc d'essai v2 (13 modèles) | perte int8 ≤ 0,7 pt (synthétique et HaGRID réel) | Vérifié |
| O1, ENF1 | pipeline complet | test par personne ; `reports/benchmark_v2/` | 94,2 % [93,4 ; 95,0] sur 20 participants synthétiques nouveaux ; **83,2 % [81,7 ; 84,8] sur 929 personnes réelles HaGRID (5 classes)** ; projet réel : — | Non atteint en réel (5 cl.) ; GAUCHE/DROITE et participants du projet : à valider |
| O2, ENF2 | runtime + firmware | scénario SIL ; `gestbot measure session` | p50 ≈ 99 ms, p95 ≈ 305 ms (simulé, hors caméra/MediaPipe) | Vérifié (simulation) — réel : à mesurer |
| O5, ENF3 | décision firmware + modèle | scénario continu, graines de test 201–210 ; `o5_tradeoff.json` | 9,8 / 10 min (seuil 168) ; 7,7 (seuil 210, choisi sur réglage) | **Non atteint (simulation)** ; réel : à mesurer |
| ENF9 | `gestbot pipeline` | CI `pipeline-quick` | vert | Vérifié |
| ENF10 | encodage UTF-8, `zig cc` | CI `tests` + `tests-windows` | verts (Linux et Windows) | Vérifié |
| ENF11 | générateur v2 (plan 2×2 par exemple) | `per_condition.json` | 92,5–95,6 % par condition (synthétique) | Vérifié (synthétique) — réel : à valider |
