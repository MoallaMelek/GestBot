#!/usr/bin/env python3
"""Télécharge models/mediapipe/hand_landmarker.task (équivaut à `gestbot download-model`)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gestbot.vision.download import download  # noqa: E402

print(download())
