#!/usr/bin/env bash
# Compilation + téléversement du firmware avec arduino-cli (Arduino branché requis).
# Usage : bash scripts/flash_arduino.sh /dev/ttyACM0     (Windows : scripts\flash_arduino.bat COM3)
set -euo pipefail
PORT="${1:?port série requis, ex. /dev/ttyACM0}"
cd "$(dirname "$0")/.."
arduino-cli core update-index
arduino-cli core install arduino:avr
python3 -m gestbot.cli firmware sync
python3 -m gestbot.cli firmware compile
python3 -m gestbot.cli firmware upload --port "$PORT"
