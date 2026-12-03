"""Téléchargement du modèle MediaPipe Hand Landmarker (≈ 7,5 Mo) vers models/mediapipe/."""
from __future__ import annotations

import urllib.request
from pathlib import Path

from ..config import REPO_ROOT, load_config
from .hand_tracker import MODEL_URL


def download(force: bool = False) -> Path:
    dst = REPO_ROOT / load_config()["vision"]["model_path"]
    if dst.exists() and not force:
        return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part")
    urllib.request.urlretrieve(MODEL_URL, tmp)
    if tmp.stat().st_size < 1_000_000:
        tmp.unlink()
        raise RuntimeError("téléchargement incomplet")
    tmp.replace(dst)
    return dst
