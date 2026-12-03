"""Détection de la main et extraction des 21 landmarks (MediaPipe Hand Landmarker, API Tasks).

Le modèle `hand_landmarker.task` se télécharge avec `python scripts/download_mediapipe_model.py`.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..config import REPO_ROOT, load_config

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/"
             "float16/latest/hand_landmarker.task")


@dataclass
class Detection:
    landmarks_px: np.ndarray     # (21, 2) pixels image
    handedness: str              # "left" / "right" du point de vue de l'UTILISATEUR
    score: float
    image_size: tuple[int, int]  # (largeur, hauteur)
    latency_ms: float


def mediapipe_to_detection(landmarks, handed_label: str, score: float, w: int, h: int, mirrored: bool,
                           latency_ms: float = 0.0) -> Detection:
    """Conversion d'un résultat MediaPipe (coordonnées normalisées 0..1) en pixels.

    MediaPipe étiquette la latéralité en supposant une image en miroir (selfie).
    Pour une webcam brute (non miroir), l'étiquette doit être inversée.
    """
    lm = np.array([[p.x * w, p.y * h] for p in landmarks], np.float64)
    label = handed_label.lower()
    if not mirrored:
        label = {"left": "right", "right": "left"}.get(label, label)
    return Detection(lm, label, float(score), (w, h), latency_ms)


class HandTracker:
    """Enveloppe MediaPipe : une seule main, mode vidéo (suivi inter-images)."""

    def __init__(self, cfg: dict | None = None, model_path: str | Path | None = None) -> None:
        cfg = cfg or load_config()
        v = cfg["vision"]
        self.mirrored = bool(cfg["camera"]["mirrored"])
        path = Path(model_path or REPO_ROOT / v["model_path"])
        if not path.exists():
            raise FileNotFoundError(
                f"modèle MediaPipe absent : {path}\n→ python scripts/download_mediapipe_model.py")
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        opts = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=int(v["max_num_hands"]),
            min_hand_detection_confidence=float(v["min_detection_confidence"]),
            min_hand_presence_confidence=float(v["min_detection_confidence"]),
            min_tracking_confidence=float(v["min_tracking_confidence"]),
        )
        self._lm = vision.HandLandmarker.create_from_options(opts)
        self._last_ts = -1

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int | None = None) -> Detection | None:
        import cv2
        t0 = time.perf_counter()
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        ts = int(timestamp_ms if timestamp_ms is not None else time.monotonic() * 1000)
        ts = max(ts, self._last_ts + 1)   # MediaPipe exige des horodatages strictement croissants
        self._last_ts = ts
        res = self._lm.detect_for_video(image, ts)
        dt = (time.perf_counter() - t0) * 1000
        if not res.hand_landmarks:
            return None
        cat = res.handedness[0][0]
        return mediapipe_to_detection(res.hand_landmarks[0], cat.category_name, cat.score, w, h,
                                      self.mirrored, dt)

    def close(self) -> None:
        self._lm.close()


HAND_CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
                    (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20),
                    (0, 17)]


def draw_hand(frame, lm_px: np.ndarray, color=(80, 220, 120)) -> None:
    import cv2
    pts = [(int(x), int(y)) for x, y in lm_px]
    for a, b in HAND_CONNECTIONS:
        cv2.line(frame, pts[a], pts[b], color, 2, cv2.LINE_AA)
    for i, p in enumerate(pts):
        cv2.circle(frame, p, 4 if i in (4, 8, 12, 16, 20) else 3, (255, 255, 255), -1, cv2.LINE_AA)
