# Architecture

## Vue d'ensemble (mode embarqué réel)

```mermaid
flowchart LR
  subgraph PC["PC (pc_client)"]
    W[Webcam] --> J[JPEG + horodatage]
  end
  subgraph PI["Raspberry Pi 4 (pi_server)"]
    R[Réception TCP<br/>image la plus récente] --> M[MediaPipe<br/>21 landmarks]
    M --> F["features.py<br/>42 valeurs normalisées"]
    F --> Q["int8 (s = 2,5/127)"]
    Q --> L[ArduinoLink<br/>protocole v1]
  end
  subgraph UNO["Arduino Uno (firmware)"]
    P[Analyseur de trames<br/>CRC-8] --> I[Inférence int8<br/>poids en Flash]
    I --> D[Décision<br/>seuil + 2 confirmations]
    D --> LED[3 LED<br/>D9 D10 D11]
  end
  J -- "LAN TCP :5600" --> R
  L -- "USB série 115200" --> P
  D -- "RESULT / STATUS / EVENT" --> L
  L -- "retour JSON : latence" --> J
```

La classification qui commande les LED est **toujours exécutée par le firmware** (sur l'Uno réel, ou
— en simulation — par le même code C compilé pour PC ou pour un ATmega328P simulé). Le PC et le Pi ne
calculent jamais la décision finale.

## Modes d'exécution (même contrat, mêmes transformations)

| Mode | Vision | Transport | « Arduino » | Commande |
|---|---|---|---|---|
| Réel | MediaPipe sur le Pi | TCP + USB série | Uno physique | `gestbot pc` + `gestbot pi --port …` |
| Pi + Arduino simulé | MediaPipe sur le Pi | TCP + mémoire | cœur C sur PC | `gestbot pi --virtual` |
| Tout sur le PC (SIL) | MediaPipe sur le PC | mémoire | cœur C sur PC | `gestbot sim live` ou `gestbot studio --source webcam` |
| Sans caméra | landmarks synthétiques | mémoire | cœur C sur PC | `gestbot studio` |
| AVR simulé | — | octets UART | **binaire AVR** dans simavr | `pytest tests/test_avr_firmware.py` |
| Wokwi | — | moniteur série | binaire AVR dans Wokwi | `simulation/wokwi/` |

Chaque composant est remplaçable sans toucher au cœur :
- la **source** (webcam, synthétique, flux réseau) fournit des landmarks ;
- `features.py` est l'**unique** implémentation du prétraitement (collecte, entraînement, évaluation, Pi, Studio) ;
- le **transport** (`SerialTransport` ou `VirtualArduino`) expose `write()/read()` comme un port série ;
- le **cœur C** (`firmware/inference/*.c`) est commun à l'Uno, au simulateur PC, à simavr et à Wokwi.

## Pipeline TinyMLOps

```mermaid
flowchart LR
  A[Collecte<br/>gestbot collect] --> B[Validation<br/>data validate]
  B --> C[Versionnement<br/>data version]
  C --> D[Entraînement A/B/C<br/>+ CV par participant]
  D --> E[Évaluation<br/>val puis test]
  E --> F[Sélection + seuil<br/>sur validation]
  F --> G[Quantification int8]
  G --> H[Export .h]
  H --> I[Parité C = Python]
  I --> J[Compilation AVR<br/>budgets]
  J --> K[Simulation<br/>SIL 10 min, simavr, Wokwi]
  K --> L[Téléversement<br/>explicite, carte requise]
  L --> M[Monitoring<br/>journaux JSONL]
  M -. erreurs → recollecte ciblée .-> A
```

`gestbot pipeline` enchaîne tout jusqu'à K ; le téléversement (L) reste une commande séparée qui
exige un appareil branché.

## Arborescence

```text
configs/gestbot.yaml        configuration unique (classes, normalisation, budgets, réseau…)
src/gestbot/
  features.py               prétraitement unique landmarks → 42 → int8
  vision/                   MediaPipe, calibration miroir, téléchargement du modèle
  collection/               session de collecte (logique) + application OpenCV
  data/                     schéma CSV, générateur synthétique
  preprocessing/            validation, versionnement, découpage par participant
  training/                 modèles A/B/C, entraînement, sélection
  evaluation/               métriques, rapports et figures
  quantization/             int8 de référence + export des en-têtes C
  communication/            protocole série, liaison Arduino, flux vidéo
  simulation/               cœur C via ctypes, Arduino virtuel, scénario 10 min, démo live
  studio/                   interface web GestBot Studio
  monitoring/               télémétrie JSONL
  pi_server.py, pc_client.py, runtime.py, pipeline.py, firmware_build.py, cli.py
firmware/
  inference/                cœur C portable (modèle, décision, protocole, cœur)
  generated/                en-têtes générés (modèle, quantification, labels, vecteurs de test)
  arduino/gestbot/          sketch Arduino (+ copie synchronisée du cœur dans src/)
  avr/main.c                firmware avr-gcc équivalent (mesures, simavr, Wokwi)
  host/avr_sim.c            banc simavr
simulation/wokwi/           circuit, firmware compilé, scénario d'automatisation, projet wokwi.com
raspberry_pi/, pc_client/   scripts d'installation et de lancement
data/                       raw (CSV landmarks), processed (versions), manifests
experiments/, models/       runs d'entraînement, registre, modèle sélectionné
reports/                    benchmark, budgets, parité, scénario, figures, resultats.md
tests/                      suite pytest
```
