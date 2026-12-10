# Câblage et mise en service — guide pas à pas

Deux configurations, du plus simple au plus complet. **Toutes les mesures physiques restent « à
effectuer »** tant que les commandes de la section 8 n'ont pas été exécutées sur le matériel : les
fichiers qu'elles écrivent (`reports/physique/*.json`) indiquent eux-mêmes leur nature.

| | Configuration A — première démo physique | Configuration B — architecture finale |
|---|---|---|
| Chaîne | webcam PC → PC (MediaPipe) → USB → **Uno** → LED | webcam PC → réseau → **Pi 4** (MediaPipe) → USB → **Uno** → LED |
| Durée de mise en place | ≈ 30 min | ≈ 1 h 30 (installation du Pi comprise) |
| Commande | `gestbot studio --source webcam --device serial --port COMx` | Pi : `gestbot pi --port /dev/ttyACM0` · PC : `gestbot pc --host <ip>` |
| Valide | O3, O4, temps d'inférence réel, O2 hors réseau, O5 | tout le cahier des charges |

![Configuration A](images/architecture_config_A.png)

## 1. Nomenclature

| Réf. | Composant | Qté | Config. | Remarque |
|---|---|---:|:-:|---|
| U1 | Arduino Uno R3 (ATmega328P) — officiel ou clone CH340 | 1 | A, B | |
| — | Câble USB A ↔ B | 1 | A, B | données, pas « charge seule » |
| D1 | LED 5 mm rouge | 1 | A, B | gauche |
| D2 | LED 5 mm jaune | 1 | A, B | centre |
| D3 | LED 5 mm verte | 1 | A, B | droite |
| R1–R3 | Résistance 220 Ω ¼ W (rouge-rouge-marron-or) | 3 | A, B | 330 Ω accepté |
| — | Plaque d'essai (breadboard) + 4 fils mâle-mâle | 1 | A, B | |
| — | PC avec webcam (Windows / Linux / macOS) | 1 | A, B | |
| — | Raspberry Pi 4 (≥ 2 Go) + alimentation officielle 5 V / 3 A USB-C | 1 | B | |
| — | microSD ≥ 16 Go, Raspberry Pi OS 64 bits (Bookworm) | 1 | B | |
| — | Réseau local commun PC / Pi (Wi-Fi ou Ethernet) | — | B | |
| C1 | Condensateur 10 µF (facultatif) | 1 | B | anti auto-reset, voir §7 |

## 2. Schéma et table des connexions

![Schéma de câblage](images/cablage_uno_leds.png)

| # | De | Vers | Fil conseillé |
|---|---|---|---|
| 1 | Uno **D9** | R1 (220 Ω) | rouge |
| 2 | R1 | **anode** (patte longue) de la LED rouge | — |
| 3 | Uno **D10** | R2 (220 Ω) | jaune |
| 4 | R2 | anode de la LED jaune | — |
| 5 | Uno **D11** | R3 (220 Ω) | vert |
| 6 | R3 | anode de la LED verte | — |
| 7 | cathodes (pattes courtes, côté méplat) des 3 LED | rail **−** de la plaque | noir |
| 8 | rail **−** de la plaque | Uno **GND** | noir |

Ces broches sont identiques dans le sketch (`firmware/arduino/gestbot/gestbot.ino`), le firmware
avr-gcc (`firmware/avr/main.c`, PB1–PB3), simavr et Wokwi (`simulation/wokwi/diagram.json`).

## 3. Vérifications électriques (faites avant de brancher)

| Point | Calcul / règle | Résultat |
|---|---|---|
| Courant LED rouge | (5 − 2,0) / 220 | 13,6 mA ≤ 20 mA ✔ |
| Courant LED jaune | (5 − 2,1) / 220 | 13,2 mA ✔ |
| Courant LED verte (classique / InGaN) | (5 − 2,2) / 220 · (5 − 3,0) / 220 | 12,7 mA · 9,1 mA ✔ |
| Total sur le port B | 3 LED allumées | ≈ 40 mA ≪ 200 mA (boîtier) ✔ |
| Puissance dans R | R·I² = 220 × 0,0136² | 41 mW ≪ 250 mW (¼ W) ✔ |
| Polarité | anode = patte longue → résistance ; cathode = méplat → GND | une LED inversée reste simplement éteinte (pas de dégât à 5 V) |
| D9 / D10 / D11 | sorties numériques (PWM non utilisée) ; aucune fonction partagée avec l'USB (D0/D1) ni avec SPI tant qu'aucun module SPI n'est branché | ✔ |
| Alimentation | Uno alimenté par l'USB (PC ou Pi) : ≈ 50 mA + 40 mA de LED, bien sous les 500 mA d'un port USB | ✔ |
| Uno ↔ Raspberry Pi | liaison **USB uniquement** (convertisseur USB-série de l'Uno). Ne **jamais** relier directement les broches TX/RX 5 V de l'Uno aux GPIO 3,3 V du Pi | ✔ par conception |

## 4. Montage pas à pas (débutant)

1. **Débrancher** l'Uno de tout câble USB.
2. Planter les trois LED sur la plaque, espacées, **patte longue à gauche** (vers l'Uno), patte courte à droite.
3. Planter une résistance de 220 Ω entre chaque patte longue et une rangée libre côté Uno.
4. Relier chaque patte courte au rail **−** (bleu) de la plaque.
5. Fil D9 → résistance de la LED rouge ; D10 → jaune ; D11 → verte.
6. Fil GND de l'Uno → rail −.
7. Relire la table du §2 ligne par ligne (cocher). Vérifier qu'aucun fil n'est sur D0/D1.
8. Brancher l'USB : la LED « ON » de l'Uno s'allume, les trois LED du montage restent **éteintes**.

Test de câblage sans IA (après téléversement, §5) : ouvrir le moniteur série de l'IDE Arduino à
115 200 Bd, envoyer `!d` : la démo fait défiler les six commandes (texte + LED).

## 5. Téléversement du firmware

Le sketch compile (CI `arduino-compile`, arduino-cli, carte `arduino:avr:uno`) : **7 432 octets de Flash
(23 %), 319 octets de variables globales (15 %)**.

**IDE Arduino (le plus simple)** : ouvrir `firmware/arduino/gestbot/gestbot.ino` → Outils → Type de
carte « Arduino Uno » → Port (§6) → Téléverser.

**Ligne de commande** :
```bash
gestbot firmware compile                  # arduino-cli compile --fqbn arduino:avr:uno
gestbot firmware upload --port COM3       # Linux / Pi : --port /dev/ttyACM0
```
(`scripts/flash_arduino.bat` / `.sh` font la même chose.) Le dossier `src/gestbot_core/` du sketch
est une copie générée du cœur C : ne pas l'éditer (`gestbot firmware check` vérifie la synchronisation).

## 6. Trouver le port série

- **Automatique** : `gestbot ports` liste les ports et marque l'Arduino probable (identifiants USB
  Uno R3 2341:0043, clones CH340 1A86:7523, CP210x, FTDI). Si un seul Arduino est branché, les commandes
  `--device serial` sans `--port` l'utilisent directement.
- **Windows** : Gestionnaire de périphériques → « Ports (COM et LPT) » → « Arduino Uno (COMx) » ou
  « USB-SERIAL CH340 (COMx) ». Clone CH340 non reconnu : installer le pilote CH340 du fabricant.
- **Linux / Pi** : `ls /dev/ttyACM* /dev/ttyUSB*` (Uno officiel : `ttyACM0` ; CH340 : `ttyUSB0`) ; droits :
  `sudo usermod -aG dialout $USER` puis se reconnecter.

## 7. Premier démarrage

**Configuration A**
1. `pip install -e ".[vision,studio,dev]"` puis `gestbot download-model` (modèle MediaPipe).
2. Téléverser le firmware (§5), fermer le moniteur série de l'IDE (un seul programme à la fois sur le port).
3. `gestbot studio --source webcam --device serial --port COM3` → navigateur sur l'adresse affichée.
4. Onglet Diagnostic : « Arduino connecté », identifiant de modèle identique au modèle attendu.
5. Faire GAUCHE : la LED rouge s'allume après deux images confirmées ; MAIN_OUVERTE : les trois.
6. Retirer la main : rien ne change. Débrancher l'USB : événement « liaison perdue » dans le Studio.

**Configuration B** (Pi) : `raspberry_pi/install.sh` (dépendances, modèle MediaPipe, service
`gestbot-pi.service`), puis sur le Pi `gestbot pi --port /dev/ttyACM0`, sur le PC
`gestbot pc --host <ip_du_pi>`. L'ouverture du port redémarre l'Uno (DTR) : le service attend le
message STATUS (≤ 3 s). Pour que les LED gardent leur état si le Pi redémarre : condensateur 10 µF
entre RESET et GND **après** le téléversement (à retirer pour téléverser).

## 8. Mesures physiques à effectuer (scripts prêts)

| Mesure | Commande | Objectif | Résultat |
|---|---|---|---|
| Temps d'inférence réel + parité carte/Python (200 vecteurs) | `gestbot measure inference --port COM3` | ≤ 20 ms, 0 écart | **à effectuer** |
| i/s, latence capture → carte, latence geste → LED, réussite, fausses commandes | `gestbot measure session --port COM3` (≈ 2 min 30, consignes à l'écran) | O2 ≤ 400 ms, O4, O5 | **à effectuer** |
| Essai long O5 (10 min) | `gestbot measure session --port COM3 --rounds 12` | ≤ 2 / 10 min | **à effectuer** |
| Configuration B | sur le Pi : `gestbot pi --port /dev/ttyACM0` (journal automatique dans `logs/`) puis `gestbot monitor logs/<fichier>-pi.jsonl` | FPS MediaPipe du Pi, latence | **à effectuer** |
| Latence geste → LED « externe » (facultatif) | filmer main + LED au ralenti (240 i/s), compter les images | contrôle croisé de O2 | **à effectuer** |

Les fichiers sont écrits dans `reports/physique/` ; reporter les valeurs dans
`docs/checklist_validation_physique.md` et dans le tableau « physique » du rapport.

## 9. Diagnostic des erreurs courantes

| Symptôme | Cause probable | Remède |
|---|---|---|
| Aucune LED ne s'allume, même avec `!d` | LED inversée, rail − non relié au GND, mauvaise broche | §2 ligne par ligne ; tester la LED avec D13 → 220 Ω → LED → GND |
| Une seule LED ne marche pas | LED inversée ou fil sur la mauvaise broche | retourner la LED ; vérifier D9/D10/D11 |
| `carte injoignable` / port occupé | moniteur série de l'IDE ouvert, mauvais port | fermer l'IDE ; `gestbot ports` |
| « modèle incompatible » dans le Studio | firmware d'une autre version que `firmware/generated/` | re-téléverser après `gestbot firmware sync` |
| Les LED s'éteignent quand on lance `gestbot pi` | auto-reset de l'Uno à l'ouverture du port | normal (≈ 1,5 s) ; condensateur 10 µF si gênant |
| GAUCHE allume la verte | webcam en miroir non calibrée | `gestbot calibrate` |
| Reconnaissance instable | main trop loin / contre-jour | 0,5–1,5 m, lumière de face, fond peu chargé |
| Upload : `avrdude: stk500_recv(): programmer is not responding` | mauvais port / type de carte, clone CH340 sans pilote | Outils → carte Uno ; pilote CH340 |
| Linux : `Permission denied: /dev/ttyACM0` | groupe dialout | `sudo usermod -aG dialout $USER` |

Voir aussi `docs/diagnostic.md` et `docs/checklist_validation_physique.md`.
