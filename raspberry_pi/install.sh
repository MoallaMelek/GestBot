#!/usr/bin/env bash
# Installation GestBot sur Raspberry Pi 4 (Raspberry Pi OS 64 bits, Bookworm).
# Usage : bash raspberry_pi/install.sh   (depuis la racine du dépôt cloné sur le Pi)
set -euo pipefail
cd "$(dirname "$0")/.."
sudo apt-get update
sudo apt-get install -y python3-venv python3-dev libgl1 libglib2.0-0
sudo usermod -aG dialout "$USER"     # accès au port série /dev/ttyACM0 (reconnexion requise)
python3 -m venv ~/gestbot-venv
source ~/gestbot-venv/bin/activate
pip install --upgrade pip
pip install -e ".[vision]" opencv-python-headless
python -m gestbot.cli download-model
# vérification rapide (sans caméra ni Arduino) : cœur C compilé + Arduino virtuel
python - <<'PY'
from gestbot.communication.link import ArduinoLink, make_transport_factory
l = ArduinoLink(make_transport_factory("virtual"))
print("Arduino virtuel :", "OK" if l.connect() else l.last_error)
PY
echo "Installation terminée. Service : sudo cp raspberry_pi/gestbot-pi.service /etc/systemd/system/ && sudo systemctl enable --now gestbot-pi"
