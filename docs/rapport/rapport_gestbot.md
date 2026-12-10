<div class="cover">

# GestBot : commande d'un robot par gestes, avec inférence int8 sur Arduino Uno

**Projet d'Introduction à la robotique, 4ᵉ année Ingénierie IA (4IA), ESPRIT**

Membres du groupe : *à compléter par le groupe* · Encadrant : *à compléter*

Année universitaire 2026–2027 · Dépôt : `github.com/MoallaMelek/GestBot`

</div>

> **Règle de lecture.** Chaque valeur chiffrée provient d'un fichier généré du dépôt, cité à côté. Le rapport distingue trois natures :
>
> - **SYNTHÉTIQUE** : données simulées ;
> - **PUBLIC RÉEL** : HaGRIDv2, des personnes réelles qui ne sont pas nos participants ;
> - **SIMULATION** : cœur C ou ATmega328P simulé.
>
> Les mesures physiques sur la carte et sur nos propres participants ne sont **pas encore faites**. Leurs tableaux sont prêts et marqués « à effectuer ».

# 1. Introduction générale

Un robot de service ou un bras pédagogique doit pouvoir être commandé sans manette, à distance et sans contact. GestBot répond à ce besoin avec sept gestes de la main :
- **six commandes** : main ouverte, poing fermé, index à gauche, index à droite, signe V, pouce levé ;
- **une classe de rejet** AUTRE, qui regroupe tous les autres gestes.

L'état du robot est figuré par trois LED pilotées par un Arduino Uno.

L'originalité du projet tient au lieu de la décision. **La classification du geste est exécutée sur l'Arduino Uno**, un microcontrôleur 8 bits à 16 MHz doté de 2 Ko de RAM, par un réseau de neurones quantifié en entiers 8 bits. Le PC (ou un Raspberry Pi 4) se limite à la perception : il extrait 21 points de la main avec MediaPipe et envoie 42 octets par image. GestBot est donc un projet d'**Edge AI / TinyML** : l'intelligence qui décide est embarquée au plus près de l'actionneur.

Le rapport suit le cycle complet du projet :
- besoin et cahier des charges (§2–4) ;
- conception matérielle et logicielle (§5–7) ;
- données et modèles (§8–9) ;
- déploiement embarqué et communication (§10–11) ;
- vérification par simulation (§12) ;
- résultats, robustesse et limites (§13–15).

# 2. Contexte et problématique

**Contexte.** Les interfaces gestuelles reposent en général sur un PC ou un smartphone qui fait tout : la vision, la classification et la commande. Le robot ne reçoit qu'un ordre. Cette architecture est simple, mais le robot dépend entièrement d'un calculateur puissant et d'une liaison fiable.

**Problématique.** *Peut-on confier la décision à un microcontrôleur de 2 Ko de RAM, avec une exactitude et une fiabilité suffisantes pour commander un robot ?* La réponse doit garantir à la fois :
- l'**exactitude** sur des personnes jamais vues ;
- la **sûreté** : ne pas déclencher de commande sur un geste parasite ;
- le **respect des ressources** : Flash, RAM et temps de calcul ;
- la **preuve** que le calcul embarqué est identique à celui qui a été évalué.

**Verrous.** Ils sont au nombre de quatre :
- (i) pas de virgule flottante rapide ni de bibliothèque de ML sur l'AVR ;
- (ii) une mémoire trop petite pour une image : la perception doit rester en amont ;
- (iii) des gestes ambigus et des transitions en flux continu ;
- (iv) l'absence initiale de données de personnes réelles.

# 3. État de l'art

| Approche | Principe | Limite pour GestBot |
|---|---|---|
| Classification d'images (CNN, ex. MobileNet) sur PC ou smartphone | l'image entière entre dans le réseau | modèles de plusieurs Mo, impossibles sur un Uno |
| Squelette de la main (MediaPipe Hands [1]) + classifieur léger | 21 points 3D par main, puis petit classifieur | la perception doit tourner sur un processeur d'application |
| TinyML (TensorFlow Lite Micro [3], CMSIS-NN) | réseaux int8 sur microcontrôleurs 32 bits (Cortex-M) | cible ≥ 32 Ko de RAM ; pas d'AVR 8 bits |
| Quantification entière [4] | poids et activations int8, multiplicateurs entiers | à implémenter soi-même sur AVR |
| Jeux de données de gestes (HaGRID [2]) | ~1 M d'images, 33 gestes, landmarks fournis (v2) | pas de geste « index à gauche / à droite » |

GestBot combine l'approche « squelette + classifieur léger » et une quantification entière écrite en C pur pour l'AVR. Le réseau est tout petit (407 paramètres), ce qui permet un softmax entier par table et une décision temporelle embarquée.

# 4. Cahier des charges

Le cahier des charges complet se trouve dans `docs/cahier_des_charges.md` : exigences fonctionnelles EF1 à EF18 avec priorités MoSCoW, exigences non fonctionnelles ENF1 à ENF12, contraintes et matrice de traçabilité. Les objectifs mesurables sont :

| ID | Objectif | Cible | Méthode de mesure |
|---|---|---|---|
| O1 | Exactitude sur des personnes jamais vues | ≥ 90 % (≥ 85 % par condition) | test par personne |
| O2 | Délai geste → LED | ≤ 400 ms | `gestbot measure session` ; scénario simulé |
| O3 | Mémoire de l'Uno | Flash ≤ 80 %, RAM ≤ 75 % | `arduino-cli` (CI), simavr |
| O4 | Commandes correctes | 6 / 6 | tests firmware, ATmega328P simulé, Wokwi |
| O5 | Fausses commandes en flux continu | ≤ 2 / 10 min | scénario 10 min (graines de test) ; réel : `gestbot measure session` |

**Contraintes structurantes** :
- inférence int8 **sur l'Uno** ;
- aucune allocation dynamique ;
- deux confirmations consécutives avant toute commande ;
- découpage des données par personne ;
- aucune image stockée (seulement 42 coordonnées).

# 5. Architecture globale

![Architecture, configuration A](../images/architecture_config_A.png)

**Configuration A (démonstration)** : un PC avec webcam et MediaPipe, relié en USB série à l'Uno, qui commande trois LED.

**Configuration B (cible)** : le PC envoie les images à un Raspberry Pi 4 sur le réseau local. Le Pi exécute MediaPipe et envoie les caractéristiques int8 à l'Uno.

Dans les deux cas, **le contrat est identique** : 42 octets int8 en entrée de l'Uno, une décision en sortie.

![Architecture, configuration B](../images/architecture_config_B.png)

| Bloc | Rôle | Implémentation |
|---|---|---|
| Perception | image → 21 landmarks | MediaPipe Hands (PC ou Pi) |
| Prétraitement | landmarks → 42 valeurs normalisées → int8 | `src/gestbot/features.py` (implémentation unique) |
| Liaison | trames binaires CRC-8, 115 200 bauds | `communication/protocol.py` ⇄ `gb_protocol.c` |
| Décision embarquée | inférence int8 + seuil + 2 confirmations | `firmware/inference/gb_model.c`, `gb_decision.c` |
| Actionneurs | 3 LED (D9, D10, D11) | `firmware/gestbot_uno/` |
| Outils | Studio web, CLI `gestbot`, pipeline en une commande | `src/gestbot/` |

# 6. Conception matérielle

![Schéma de câblage Uno + 3 LED](../images/cablage_uno_leds.png)

**Nomenclature (configuration A)** : Arduino Uno R3 (ATmega328P), câble USB A-B, 3 LED 5 mm (rouge, jaune, verte), 3 résistances de 220 Ω, plaque d'essai, fils, webcam USB ou intégrée.

**Calcul de la résistance** :
- R = (5 V − 2 V) / 220 Ω ≈ 13,6 mA par LED, sous la limite de 20 mA par broche ;
- total ≈ 41 mA pour trois LED allumées, sous les 200 mA admissibles par le boîtier.

**Configuration B** : on ajoute un Raspberry Pi 4 (alimentation 5 V / 3 A), et l'Uno est branché en USB sur le Pi.

Le guide pas à pas se trouve dans `docs/cablage_et_mise_en_service.md` : vérifications électriques, téléversement, détection du port COM (`gestbot ports`), premier démarrage et diagnostic.

**Mesures physiques (à effectuer par le groupe)** :

| Mesure | Outil | Cible | Résultat |
|---|---|---|---|
| Courant par LED | multimètre | ≈ 13 mA | à effectuer |
| Temps d'inférence sur carte | `gestbot measure inference --device serial` | ≤ 20 ms | à effectuer |
| Délai geste → LED | `gestbot measure session --device serial --source webcam` | ≤ 400 ms | à effectuer |
| Fausses commandes en 10 min | idem | ≤ 2 | à effectuer |

# 7. Conception logicielle

Le code est organisé en paquet Python (`src/gestbot/`) et en firmware C (`firmware/`). Le principe central est qu'**un seul code C de décision** sert partout :
- sur l'Uno réel ;
- compilé pour le PC (Software-in-the-Loop) ;
- compilé pour un ATmega328P simulé (simavr) ;
- dans Wokwi.

Un miroir Python bit-exact (`simulation/py_core.py`) sert de référence et de solution de repli.

| Module | Rôle |
|---|---|
| `features.py` | prétraitement unique (collecte, entraînement, Pi, Studio) |
| `training/` | modèles A/B/C (TensorFlow), augmentation, sélection |
| `quantization/` | quantification int8, softmax entier, export des en-têtes C |
| `communication/` | protocole, `ArduinoLink` (reconnexion), détection du port |
| `simulation/` | Arduino virtuel (ctypes), scénario continu, rejeu des décisions |
| `measure.py` | mesures physiques sur carte (inférence, session de 10 min) |
| `studio/` | interface web : direct, apprentissage personnel, modèles, diagnostic |

![Studio, vue « En direct »](../images/studio_live.png)

**Qualité logicielle** :
- une centaine de tests automatiques (`pytest`) ;
- intégration continue GitHub : tests Linux et Windows, pipeline complet en mode rapide, compilation `arduino-cli` pour l'Uno ;
- reproductibilité : `gestbot pipeline` régénère données, modèles, en-têtes, budgets et rapports, avec graines fixées.

# 8. Acquisition et traitement des données

![Pipeline IA](../images/pipeline_ia.png)

**Sources**. Chaque ligne porte une colonne `source` :

| Source | Contenu | Usage autorisé |
|---|---|---|
| SYNTHETIC | squelettes 3D de main projetés (générateur v2) | développement, tests, comparaisons de chaîne |
| PUBLIC (HaGRIDv2) | landmarks MediaPipe de personnes réelles, `user_id` | entraînement et **évaluation externe** sur 5 classes |
| REAL | collecte du groupe (outil `gestbot collect`, protocole `docs/collecte.md`) | référence pour O1 et O5 — **collecte à réaliser** |

**Corrections apportées au générateur synthétique (v2)** :
1. Les conditions étaient tirées *par séance*. Avec deux séances par participant, « éclairage faible » et « fond uni » étaient confondus, ce qui rendait l'analyse par condition invalide. Elles sont désormais tirées **par exemple**, selon un plan factoriel 2 × 2 équilibré (éclairage × fond), avec 15 % de gants.
2. Morphologies élargies : taille ×0,82 à ×1,18, longueur des doigts, paume, flexion et pouce. Proportion de mains gauches variant de 30 à 50 % selon le participant.
3. Un jeu de **stress** de 20 participants nouveaux (graine distincte) mesure la généralisation, au lieu de seulement 2 personnes de test.

**Import HaGRIDv2** (`scripts/import_hagrid.py`) :
- Le découpage officiel par personne est conservé : train 4 002 personnes, val 400, test 929, avec 0 personne commune (`data/external/hagrid/summary.json`).
- Au plus 3 exemples par personne et par classe ; les mains trop petites (< 20 px du poignet au majeur) sont écartées.
- Mapping : palm/stop → MAIN_OUVERTE, fist → POING_FERME, peace → SIGNE_V, like → POUCE_LEVE ; 18 autres gestes → AUTRE, à parts égales.
- `point` est exclu et n'est **pas** assimilé à GAUCHE ou DROITE : ces deux classes n'ont aucun équivalent.
- Licence de type CC BY-SA : les données dérivées ne sont pas versionnées, seuls le script et les résultats agrégés le sont.

**Résolution des images HaGRID.** Elle n'est pas fournie, or il faut le rapport hauteur/largeur pour reconvertir les coordonnées normalisées en géométrie correcte. Notre hypothèse initiale (« portrait 1080 × 1920 ») a été **testée et réfutée**.
- Principe : si le rapport est faux, la longueur apparente d'un segment rigide de la main dépend de son orientation dans l'image.
- Critère : on retient le rapport qui annule la corrélation entre longueur normalisée et |cos angle| sur 25 331 mains de la **validation**, sans aucune étiquette de classe.

| Hypothèse h/w | Corrélation longueur/orientation |
|---|---:|
| portrait 1,78 | 0,51 |
| paysage 0,56 | 0,39 |
| carré 1,00 | 0,13 |
| **estimé 0,90** | **0,10** |

**Prétraitement** (`features.py`, identique partout) :
- repère centré sur le poignet, axe x = droite *de l'utilisateur* (calibration miroir) ;
- échelle = distance poignet → base du majeur ;
- saturation à ±2,5 puis quantification int8 (pas 2,5/127).

Une main partielle (> 4 points hors image), trop petite ou dégénérée produit une trame « pas de main » et jamais une commande.

# 9. Modèles d'intelligence artificielle

| Modèle | Architecture | Paramètres | MAC |
|---|---|---:|---:|
| A | régression logistique 42 → 7 | 301 | 294 |
| B | MLP 42 → 8 → 7 (ReLU) | 407 | 392 |
| C | MLP 42 → 16 → 8 → 7 | 887 | 856 |

**Entraînement** :
- Adam, perte d'entropie croisée, jusqu'à 300 époques avec arrêt anticipé (patience 30) ;
- augmentation : bruit, échelle ±5 %, rotation ±6° ;
- grille de taux d'apprentissage et de L2 choisie sur la **validation** (macro-F1).

**Règle de sélection fixée à l'avance** : le modèle le plus simple à 1 point ou moins du meilleur macro-F1 int8 (validation et validation croisée), avec une perte de quantification ≤ 2 points. Le modèle déployé est **B** (identifiant `0x5895DB6C`, seuil 168/255 réglé sur la validation).

![Comparaison des modèles (v1, synthétique)](../../reports/figures/model_comparison.png)

**Régimes d'entraînement comparés (banc d'essai v2)** :
- SYN : synthétique ;
- SYN_A3 : synthétique avec 3 fois plus d'exemples AUTRE ;
- REAL : HaGRID seul, 5 classes ;
- SYN_A3+REAL : combinaison des deux.

Les résultats sont présentés au §13.

# 10. Quantification et déploiement embarqué

**Quantification post-entraînement** :
- poids int8 symétriques par tenseur, biais int32 ;
- activations int8 calibrées sur l'entraînement ;
- remise à l'échelle par multiplicateur entier (mantisse 32 bits + décalage) ;
- softmax entier par table de correspondance (scores de 0 à 255).

Il n'y a **aucun flottant** dans le firmware. Les poids sont stockés en Flash (`PROGMEM`).

**Parité, la preuve que l'Uno calcule la même chose que Python** :

| Niveau | Exemples | Écarts | Fichier |
|---|---:|---|---|
| Python int8 ⇄ cœur C (PC) | 805 | 0 logit, 0 score, 0 classe | `reports/parity.json` |
| Python int8 ⇄ firmware AVR complet (simavr) | 200 | 0 classe, 0 score | `reports/firmware_budget.json` |

**Budgets** (ENF4, ENF5) :

![Consommation Flash et RAM](../images/flash_ram.png)

| Indicateur | Valeur | Budget | Source |
|---|---:|---:|---|
| Flash, compilation `arduino-cli` (cœur Arduino inclus) | 7 432 o (23 %) | ≤ 25 600 o | job CI `arduino-compile` |
| Variables globales, `arduino-cli` | 319 o (15 %) | — | job CI `arduino-compile` |
| Pile maximale mesurée (simavr) | 110 o | — | `firmware_budget.json` |
| RAM totale estimée | 484 o (23,6 %) | ≤ 1 536 o | `firmware_budget.json` |
| Inférence, ATmega328P simulé à 16 MHz | 2,08 ms | ≤ 20 ms | `firmware_budget.json` (SIMULATION) |
| Inférence sur carte | à effectuer | ≤ 20 ms | `gestbot measure inference` |

# 11. Communication série

Les trames binaires circulent à 115 200 bauds. Une trame de caractéristiques fait 48 octets, soit 4,2 ms de transmission :
- octet de début ;
- version ;
- type ;
- numéro de séquence ;
- longueur ;
- charge utile ;
- CRC-8.

L'Uno répond par `RESULT` (classe, confiance, 7 scores, temps d'inférence, drapeaux), `STATUS` ou `EVENT`. La spécification complète est dans `docs/protocole_serie.md`.

| Situation | Comportement de l'Uno | Test |
|---|---|---|
| CRC faux ou octets parasites | trame rejetée, resynchronisation, confirmation remise à zéro | `test_resync_after_garbage_and_corruption`, `test_corrupted_frame_resets_confirmation` |
| Trame interrompue (> 50 ms entre octets) | rejet et événement `FRAME_TIMEOUT` | `test_other_no_hand_corruption_and_timeout_on_avr` (simavr) |
| Perte de liaison | LED **conservées**, confirmation à zéro, événement `LINK_TIMEOUT` | `test_link_timeout_keeps_leds_resets_confirmation` |
| Câble débranché puis rebranché (PC) | reconnexion automatique | `test_disconnect_and_reconnect` |

Pourquoi un format binaire ? En texte, 42 valeurs occuperaient environ 170 octets et demanderaient un analyseur de nombres. En binaire, il suffit d'un tampon fixe de 52 octets, sans conversion ni allocation.

# 12. Simulations

| Niveau | Ce qui est exécuté | Statut | Preuve |
|---|---|---|---|
| Python bit-exact (`PyArduino`) | miroir Python du cœur | exécuté (tests) | `tests/test_parity*.py` |
| SIL (cœur C sur PC) | le vrai code C du firmware | exécuté | `reports/simulations/sil_timeline.png`, scénario 10 min |
| simavr (ATmega328P) | binaire `avr-gcc` complet, cycle par cycle | exécuté (Docker et CI) | `reports/simulations/simavr_trace.png`, `firmware_budget.json` |
| Wokwi | binaire AVR + circuit + moniteur série | **non exécuté par nous** : jeton requis ; procédure manuelle prête | `docs/wokwi_procedure_manuelle.md` ; scénario rejoué dans simavr |

**Trace simavr** : le firmware réel tourne dans l'ATmega328P simulé ; on suit l'état des broches D9, D10 et D11.
- Chaque commande n'est appliquée qu'à la 2ᵉ image identique.
- AUTRE et l'absence de main ne changent rien.
- Une alternance rapide gauche/droite est ignorée.

![Trace simavr](../../reports/simulations/simavr_trace.png)

**Scénario continu (SIL)** : gestes valides, AUTRE, transitions et absences de main sur une durée prolongée, avec un vrai cœur C.

![Chronologie SIL 120 s](../../reports/simulations/sil_timeline.png)

**Cas limites vérifiés automatiquement** :
- six commandes ;
- AUTRE ;
- absence de main ;
- seuil ;
- deux confirmations ;
- alternance image par image ;
- transition via AUTRE ;
- redémarrage de l'Arduino en plein flux ;
- trames corrompues ;
- délai inter-octets ;
- perte et reprise de liaison ;
- main gauche ;
- main partielle ;
- main trop petite.

Fichiers : `tests/test_edge_cases.py`, `test_decision_firmware_core.py`, `test_avr_firmware.py`, `test_features.py`.

## Objectif O5 : fausses commandes en flux continu

**Protocole.** Un scénario continu alterne gestes valides tenus, gestes AUTRE, transitions et absences de main, avec des participants synthétiques. Il tourne à 15 images/s à travers le **vrai cœur C** du firmware. Chaque image est journalisée, puis rejouée hors ligne avec d'autres règles de décision. Le rejeu est **exact** : un test vérifie qu'il reproduit à l'identique les commandes du firmware (`test_scenario_replay.py`).

**Règles méthodologiques** :
- règles et seuils choisis sur les graines de **réglage** 101–105 ;
- résultats rapportés sur 10 graines de **test** 201–210, jamais utilisées pour un choix ;
- une règle n'est admissible que si le taux de commandes atteintes reste à 2 points ou moins de la référence, si la latence p95 reste ≤ 400 ms et si les 2 confirmations sont conservées.

**Diagnostic.** Les fausses commandes viennent surtout de segments AUTRE tenus : 65 sur 77 pour la référence au seuil optimisé, le reste venant des transitions. Les variantes en cause (quatre doigts, combinaisons aléatoires, index bas, L, OK) sont classées à tort **avec une confiance élevée**. Ce sont des erreurs stables, qu'un seuil seul corrige mal.

**Stratégies comparées** (graines de test, cœur C) :

| Stratégie | Fausses / 10 min [IC95] | Commandes atteintes | Latence p95 |
|---|---|---:|---:|
| Référence, seuil de validation 168 | 9,8 [7,3 ; 12,3] | 97,6 % | 305 ms |
| **Référence, seuil 210 (choisi sur réglage)** | **7,7 [6,0 ; 9,4]** | 96,5 % | 361 ms |
| Rejet si score AUTRE > s, marge top1 − top2 (grille) | aucun gain sur le test | — | — |
| Enrichissement AUTRE ×3 (SYN_A3), seuil de validation | 2,2 [1,7 ; 2,7] | 91,7 % | 625 ms ✗ |
| Candidat SYN_A3+REAL, seuil choisi sur réglage | 5,1 [3,0 ; 7,2] | 95,0 % | 495 ms ✗ |
| 3 confirmations (hors cahier des charges) | 7,7 (référence) | 94,1 % | 402 ms |
| Seuil 250 (robot « presque sourd ») | 2,2 | 80,7 % | 439 ms ✗ |

![Compromis seuil : fausses commandes, latence, réussite](../../reports/benchmark_v2/o5_tradeoff.png)

**Conclusion O5.** Aucune stratégie admissible n'atteint ≤ 2 fausses commandes / 10 min en simulation. Les seules configurations proches de la cible :
- font chuter le taux de commandes atteintes sous 92 %, au point que le robot devient presque sourd ;
- ou font dépasser 400 ms à la latence p95.

Le point de fonctionnement recommandé est le **seuil 210** : −21 % de fausses commandes pour −1,1 point de réussite, et un p95 de 361 ms. Il se règle sans reprogrammer la carte, par le message `SET_THRESHOLD` ou le Studio. Le seuil compilé par défaut (168) est conservé.

La piste la plus efficace est l'enrichissement de la classe AUTRE par des données **réelles** : le candidat SYN_A3+REAL divise par deux les fausses commandes au seuil de validation. Elle sera confirmée par la mesure réelle (`gestbot measure session --device serial --source webcam`).

# 13. Résultats expérimentaux

Toutes les valeurs de cette section sont générées par `scripts/experiment_benchmark.py`, `scripts/o5_tradeoff.py` et `scripts/validation_selection.py`, puis mises en tableau par `scripts/report_benchmark.py`. Détail complet : `reports/benchmark_v2/resultats_v2.md`.

## 13.1 Jeux d'évaluation

| Jeu | Exemples | Personnes | Nature |
|---|---:|---:|---|
| Stress synthétique | 5 374 | 20 participants **nouveaux** | SYNTHÉTIQUE, 7 classes |
| Test synthétique (découpage 7/1/2) | 545 | 2 | SYNTHÉTIQUE (IC peu informatif) |
| HaGRIDv2 test | 2 994 | 929 personnes réelles | PUBLIC RÉEL, **5 classes** |

Les intervalles de confiance à 95 % sont obtenus par bootstrap **sur les personnes**, car les exemples d'une même personne sont corrélés.

Pour comparer des modèles à 7 classes avec HaGRID, ou avec le régime REAL qui n'a jamais vu GAUCHE ni DROITE, on applique un **protocole commun à 5 classes** :
- les exemples GAUCHE et DROITE sont retirés ;
- la décision est l'argmax restreint aux 5 classes communes.

## 13.2 Comparaison des modèles et des régimes d'entraînement

| Modèle (régime) | Param. | Stress 20 p., 7 cl. (int8) [IC95] | HaGRID 5 cl. (int8) [IC95] | AUTRE réel pris pour une commande | Δ quant. |
|---|---:|---|---|---:|---:|
| **Référence déployée (B, v1)** | 407 | **94,2 %** [93,4 ; 95,0] | **83,2 %** [81,7 ; 84,8] | 34,5 % | 0,06 pt |
| B, SYN (v2) | 407 | 92,4 % [91,7 ; 93,0] | 88,5 % [87,2 ; 89,5] | 35,9 % | −0,04 |
| B, SYN_A3 | 407 | 95,0 % [94,4 ; 95,6] | 74,0 % [72,3 ; 75,8] | 17,2 % | −0,09 |
| B, REAL (HaGRID seul) | 407 | non comparable (5 cl.) ; 85,7 % en 5 cl. | 98,3 % [97,8 ; 98,7] | 2,5 % | −0,17 |
| **B, SYN_A3+REAL** | 407 | 93,6 % [92,9 ; 94,3] | **98,1 %** [97,6 ; 98,6] | **2,5 %** | −0,17 |
| C, SYN_A3+REAL | 887 | 93,6 % [92,8 ; 94,3] | 98,5 % [98,0 ; 98,9] | 3,0 % | −0,15 |
| A, SYN_A3+REAL | 301 | 91,3 % [90,0 ; 92,5] | 93,2 % [92,2 ; 94,0] | 21,7 % | −0,19 |

![Synthétique vs réel](../../reports/benchmark_v2/comparaison_synth_reel.png)

**Lecture** :
1. Le modèle de référence, entraîné uniquement sur des données synthétiques, **généralise à 929 personnes réelles avec 83,2 %** sur 5 classes. Un écart d'environ 11 points sépare donc le synthétique du réel.
2. Le plus grave est que **34,5 % des gestes AUTRE réels** sont pris pour une commande, contre 13,8 % en synthétique. Le générateur ne couvre pas la variété des gestes parasites réels.
3. Ajouter HaGRID à l'entraînement (SYN_A3+REAL) porte le réel à 98,1 % et réduit le rejet raté d'AUTRE à 2,5 %, sans dégrader le synthétique au-delà de l'incertitude (93,6 contre 94,2 %, IC chevauchants).
4. Le régime REAL seul est excellent sur HaGRID, mais ne sait rien de GAUCHE et DROITE : il atteint 51 % de commandes en scénario continu. Il **n'est pas utilisable seul**.
5. Une « meilleure » exactitude synthétique peut cacher une dégradation réelle. Exemple : SYN_A3_B obtient 95,0 % en synthétique mais 74,0 % sur HaGRID. D'où l'importance d'une évaluation externe.
6. La perte de quantification reste inférieure à 0,7 point pour tous les modèles (ENF6 ≤ 2 pts).

**Analyse par condition (O1, ≥ 85 % par condition)**, sur le jeu de stress synthétique (plan équilibré v2, modèle déployé ; `reports/benchmark_v2/per_condition.json`) :

| Condition | Exactitude int8 | n |
|---|---:|---:|
| Bon éclairage, fond chargé / uni | 95,2 % / 94,5 % | 1 341 / 1 334 |
| Éclairage faible, fond chargé / uni | 92,5 % / 94,7 % | 1 352 / 1 347 |
| Main gauche / main droite | 92,8 % / 95,2 % | 2 145 / 3 229 |
| Gants oui / non | 93,0 % / 94,4 % | 790 / 4 584 |
| Distance proche / moyenne / loin | 95,6 % / 94,1 % / 93,1 % | 1 428 / 2 544 / 1 402 |

Toutes les conditions dépassent 85 % **en synthétique**. La plus difficile combine éclairage faible et fond chargé (−2,7 points), et la main gauche perd 2,4 points.

Les conditions ne sont pas annotées dans HaGRID : l'analyse par condition **sur personnes réelles** reste à faire sur la collecte du groupe.

## 13.3 Budgets embarqués de tous les candidats (ATmega328P simulé)

| Architecture | Flash (o) | RAM (o) | Pile (o) | Inférence max (ms) | Écarts AVR/Python |
|---|---:|---:|---:|---:|---:|
| A (301 param.) | 7 814 | 460 | 101 | 1,42 | 0/200 |
| B (407 param.) | 8 054 | 483 | 108 | 2,05–2,09 | 0/200 |
| C (887 param.) | 8 706 | 501 | 110 | 4,02–4,06 | 0/200 |

Les 13 modèles respectent tous les budgets : Flash ≤ 25 600 o, RAM ≤ 1 536 o, inférence ≤ 20 ms. Ils reproduisent exactement Python sur le firmware AVR complet.

## 13.4 Objectifs contre résultats

| Objectif | Cible | Résultat | Nature | Statut |
|---|---|---|---|---|
| O1 exactitude, personnes jamais vues | ≥ 90 % | 94,2 % (20 participants synthétiques) ; 83,2 % sur 929 personnes réelles, 5 classes (modèle déployé) ; 98,1 % (candidat) | SYNTH. / PUBLIC RÉEL | **Partiel** : non atteint en réel avec le modèle déployé ; GAUCHE/DROITE non validées en réel ; nos participants à mesurer |
| O2 délai geste → LED | ≤ 400 ms | p50 ≈ 99 ms, p95 ≈ 305 ms | SIMULATION (hors caméra et MediaPipe) | Vérifié en simulation ; mesure réelle à effectuer |
| O3 mémoire | Flash ≤ 80 %, RAM ≤ 75 % | 23 % / 15 % de globales (arduino-cli), pile 110 o | COMPILATION RÉELLE + SIMULATION | **Atteint** |
| O4 commandes | 6/6 | 6/6 (cœur C, ATmega328P simulé) | SIMULATION | **Atteint** en simulation ; sur carte à montrer |
| O5 fausses commandes | ≤ 2 / 10 min | 9,8 [7,3 ; 12,3] au seuil de validation ; 7,7 [6,0 ; 9,4] au seuil optimisé | SIMULATION, synthétique | **Non atteint** (voir §12) |
| ENF5 inférence | ≤ 20 ms | 2,08 ms | SIMULATION cycle par cycle | Atteint en simulation |
| ENF6 perte int8 | ≤ 2 pts | ≤ 0,7 pt | SYNTH. et PUBLIC | **Atteint** |
| ENF7 parité | 0 écart de classe | 0/805 (C), 0/200 (AVR) | SIMULATION | **Atteint** |

## 13.5 Décision sur le modèle déployé

**Le modèle déployé n'est pas remplacé à ce stade.** Le candidat SYN_A3+REAL (B) est meilleur sur les deux **validations**, qui seules servent à décider :

| | Validation synthétique, 7 cl. | Validation HaGRID, 5 cl. (400 personnes) |
|---|---:|---:|
| Référence | 85,9 % | 83,2 % |
| Candidat | 88,5 % | 97,6 % |

Source : `validation_selection.json`. Toutes les contraintes ne sont pourtant pas vérifiées :
1. **Licence** : les poids seraient dérivés de HaGRID, sous licence de type CC BY-SA. Leur diffusion dans le firmware et sur le dépôt public suppose l'accord de l'encadrant sur l'obligation de partage à l'identique.
2. **Latence** : au seuil choisi sur les graines de réglage (220), la latence p95 simulée atteint 495 ms, au-delà d'O2.
3. **Règle de sélection** : appliquée telle que fixée à l'avance (le plus simple à 1 point ou moins du meilleur macro-F1), elle désignerait l'architecture C (+1,5 pt en validation), qui n'a pas été évaluée en O5.
4. **Données** : GAUCHE et DROITE n'ont aucune donnée réelle. Le gain réel ne porte que sur 5 classes.

Le candidat est conservé dans `build/bench/` et se reproduit avec `scripts/experiment_benchmark.py`. Son adoption se fera en une commande après la collecte du groupe et la validation de la licence. C'est notre première recommandation.

# 14. Sécurité et robustesse

- **Sûreté de commande** : il faut un seuil de confiance et **deux confirmations consécutives**. La classe AUTRE et l'absence de main ne modifient jamais l'état. Après une perte de liaison, l'état est conservé mais la confirmation repart de zéro.
- **Intégrité** : le CRC-8 protège chaque trame, avec un numéro de séquence recopié et des délais de garde. L'identifiant de modèle (`model_id`) est vérifié entre le PC et l'Uno.
- **Mémoire** : aucune allocation dynamique, tampons de taille fixe, pile mesurée (110 o) loin de la limite.
- **Vie privée** : aucune image n'est stockée, seulement 42 coordonnées par exemple. Les participants sont pseudonymisés (P01…P10) et les données brutes ne sont pas versionnées.
- **Chaîne logicielle** : CI sur deux systèmes et aucune donnée sous licence redistribuée.

# 15. Limites et perspectives

**Limites** :
1. **Aucune donnée de nos propres participants** : O1 et O5 « réels » ne sont pas mesurés. Les résultats sont synthétiques, simulés ou issus de HaGRID.
2. **HaGRID ne couvre que 5 classes** sur 7 : GAUCHE et DROITE n'ont aucune validation réelle.
3. La résolution des images HaGRID est **estimée**. La corrélation résiduelle (0,10) suggère un mélange d'orientations, ce qui ajoute du bruit à l'évaluation réelle.
4. Le scénario O5 est simulé : les transitions et gestes parasites sont générés, pas filmés.
5. Wokwi et les mesures sur carte (temps, latence, courant) restent à exécuter par le groupe (procédures prêtes).

**Perspectives** : collecte de 10 participants avec le protocole prêt, ré-entraînement en une commande (`gestbot pipeline`), mesure physique d'O2 et d'O5, remplacement des LED par des moteurs (même protocole), puis apprentissage personnel embarqué (déjà prototypé dans le Studio).

# 16. Conclusion

GestBot démontre qu'un microcontrôleur 8 bits à 2 Ko de RAM peut prendre seul la décision d'un système de commande gestuelle. Ce résultat repose sur trois éléments :
- un réseau de 407 paramètres quantifié en int8 : 2,08 ms par inférence simulée et 23 % de la Flash en compilation réelle ;
- une décision temporelle sûre : seuil et deux confirmations ;
- une vérification à plusieurs niveaux qui prouve l'égalité bit à bit entre Python, le C et l'AVR.

Le travail de mise en conformité a corrigé un biais de conception dans les données synthétiques. Il a introduit une **évaluation sur 929 personnes réelles** (HaGRID) avec un protocole comparable, et réduit les fausses commandes simulées par une règle choisie sans toucher aux graines de test. Il reste une étape que seul le groupe peut accomplir : la collecte et les mesures sur de vraies personnes et sur la vraie carte.

# 17. Références bibliographiques

1. F. Zhang *et al.*, « MediaPipe Hands: On-device Real-time Hand Tracking », *CVPR Workshop on Computer Vision for AR/VR*, 2020. arXiv:2006.10214.
2. A. Kapitanov *et al.*, « HaGRID — HAnd Gesture Recognition Image Dataset », *WACV*, 2024. arXiv:2206.08219 ; A. Nuzhdin *et al.*, « HaGRIDv2: 1M Images for Static and Dynamic Hand Gesture Recognition », arXiv:2412.01508, 2024.
3. R. David *et al.*, « TensorFlow Lite Micro: Embedded Machine Learning for TinyML Systems », *MLSys*, 2021.
4. B. Jacob *et al.*, « Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference », *CVPR*, 2018.
5. P. Warden, D. Situnayake, *TinyML*, O'Reilly, 2019.
6. Microchip, *ATmega328P Datasheet*, DS40002061.
7. Documentation simavr (github.com/buserror/simavr) et Wokwi (docs.wokwi.com).
