# Simulation (sans Raspberry Pi ni Arduino)

Trois niveaux, du plus rapide au plus proche du matériel. **Aucun ne remplace une mesure sur la
carte** : ils valident la logique, le code et les budgets estimés.

## 1. Software-in-the-Loop sur le PC

Le cœur C du firmware (`firmware/inference/*.c`, le même que sur l'Uno) est compilé en bibliothèque
partagée et chargé par Python (`src/gestbot/simulation/native.py`). L'« Arduino virtuel » reçoit les
mêmes octets que le vrai port série et pilote trois LED virtuelles.

```bash
gestbot studio --source webcam      # interface complète : webcam réelle, MediaPipe, cœur C, LED virtuelles
gestbot sim live                    # même chose dans une simple fenêtre OpenCV
gestbot studio                      # sans caméra : landmarks synthétiques (démo)
gestbot sim scenario                # essai continu de 10 minutes (gestes, transitions, AUTRE, sans main)
```

Ce qui est réel : webcam, MediaPipe, normalisation, modèle int8, protocole, décision, LED (logique).
Ce qui est simulé : le transport série (mémoire) et l'horloge du microcontrôleur.

## 2. Firmware compilé dans un ATmega328P simulé (simavr)

`firmware/avr/main.c` + cœur C sont compilés avec `avr-gcc` pour l'ATmega328P. Le binaire tourne dans
simavr (`firmware/host/avr_sim.c`) qui injecte des octets sur l'UART et observe les broches PB1–PB3.
On mesure : Flash et RAM statique (avr-size), **pile maximale réellement utilisée** (motif peint au
démarrage), **temps d'inférence en cycles** (micros() du firmware, résolution 4 µs).

```bash
gestbot firmware budget             # compile, simule 120 inférences, écrit reports/firmware_budget.json
pytest tests/test_avr_firmware.py   # six commandes sur les broches, AUTRE, sans main, CRC, timeout
```

## 3. Wokwi

`simulation/wokwi/` : circuit Uno + 3 LED + 3 × 220 Ω sur D9/D10/D11 (`diagram.json`), firmware
pré-compilé en mode texte (`gestbot_uno_wokwi.hex/.elf`), scénario automatisé (`gestbot.test.yaml`).

- **VS Code** : extension Wokwi → ouvrir `simulation/wokwi/` → « Start simulator ». Dans le moniteur
  série : `!d` (démo des six commandes), `!t0`…`!t6` (vecteurs de test int8 réels), `!n` (pas de main).
- **wokwi.com** : nouveau projet Uno, copier tous les fichiers de `simulation/wokwi/web/`
  (sketch.ino + cœur C + diagram.json).
- **wokwi-cli** (CI, jeton `WOKWI_CLI_TOKEN`) :
  `wokwi-cli simulation/wokwi --scenario gestbot.test.yaml --timeout 20000`.

Le même scénario est rejoué sans Wokwi par `tests/test_avr_firmware.py::test_wokwi_scenario_replayed_in_simavr`.
