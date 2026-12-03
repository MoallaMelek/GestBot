# Installation

## PC de développement (Windows, Linux, macOS)

Prérequis : Python 3.10 à 3.12 conseillé (3.13 fonctionne), un compilateur C pour le simulateur
(Windows : « Build Tools for Visual Studio » n'est **pas** requis — installer plutôt
[MSYS2](https://www.msys2.org/) puis `pacman -S mingw-w64-ucrt-x86_64-gcc` et ajouter `gcc` au PATH ;
Linux : `sudo apt install build-essential` ; macOS : `xcode-select --install`).

```bash
git clone <dépôt> GestBot && cd GestBot
python -m venv .venv
# Windows : .venv\Scripts\activate      Linux/macOS : source .venv/bin/activate
pip install -e ".[vision,train,studio,dev]"
gestbot download-model          # modèle MediaPipe → models/mediapipe/hand_landmarker.task
pytest -q                       # suite de tests
gestbot studio                  # http://127.0.0.1:8050 (source synthétique, Arduino virtuel)
gestbot studio --source webcam  # avec ta webcam
```

Outils facultatifs (mesures embarquées locales) : `sudo apt install gcc-avr avr-libc binutils-avr
libsimavr-dev libelf-dev pkg-config` (Linux/WSL). Sans eux, les tests AVR sont simplement ignorés.

## Arduino (arduino-cli)

1. Installer arduino-cli : <https://arduino.github.io/arduino-cli/latest/installation/>
2. `arduino-cli core update-index && arduino-cli core install arduino:avr`
3. Brancher l'Uno, repérer le port : `arduino-cli board list` (ex. `COM3`, `/dev/ttyACM0`)
4. `gestbot firmware compile` puis `gestbot firmware upload --port COM3`
   (ou `scripts\flash_arduino.bat COM3` / `bash scripts/flash_arduino.sh /dev/ttyACM0`)

Alternative IDE : ouvrir `firmware/arduino/gestbot/gestbot.ino` dans l'IDE Arduino 2, carte
« Arduino Uno », Téléverser. Le dossier `src/gestbot_core/` est déjà présent dans le sketch.

## Raspberry Pi 4

Voir `docs/deploiement.md` (installation, réseau, service systemd).
