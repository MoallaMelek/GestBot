#!/usr/bin/env bash
# Lancement manuel du service Pi. Option : --virtual pour simuler l'Arduino.
cd "$(dirname "$0")/.." && source ~/gestbot-venv/bin/activate
exec python -m gestbot.cli pi --port "${GESTBOT_SERIAL:-/dev/ttyACM0}" "$@"
