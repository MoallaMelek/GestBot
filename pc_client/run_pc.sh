#!/usr/bin/env bash
# Client PC GestBot (Linux/macOS) : webcam -> Raspberry Pi. Usage : ./run_pc.sh gestbot.local
cd "$(dirname "$0")/.." && exec python3 -m gestbot.cli pc --host "${1:?adresse du Pi}"
