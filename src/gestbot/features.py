"""Transformation UNIQUE landmarks → 42 caractéristiques → int8.

Cette fonction est la seule implémentation du prétraitement. Elle est utilisée
par la collecte, l'entraînement, l'évaluation, le simulateur, le Studio et le
Raspberry Pi. Ne pas la dupliquer.

Repère de sortie (« repère utilisateur ») :
  * origine = poignet (landmark 0) ;
  * x > 0  = droite DE L'UTILISATEUR (cahier des charges §4) ;
  * y > 0  = haut ;
  * unité  = distance poignet → base du majeur (landmark 9) mesurée dans l'image.

Le signe horizontal est conservé (pas de symétrisation main gauche/droite),
sinon GAUCHE et DROITE deviendraient indiscernables.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import N_FEATURES, load_config

INVALID_NONE = "ok"
INVALID_NAN = "non_finite"
INVALID_SHAPE = "bad_shape"
INVALID_SCALE = "degenerate_scale"
INVALID_PARTIAL = "partial_hand"


@dataclass
class FeatureResult:
    valid: bool
    reason: str
    features: np.ndarray = field(default_factory=lambda: np.zeros(N_FEATURES, np.float32))
    scale_px: float = 0.0
    out_of_frame: int = 0


@dataclass(frozen=True)
class FeatureSpec:
    clip: float = 3.0
    min_scale_px: float = 12.0
    max_out_of_frame: int = 4
    scale_ref: tuple[int, int] = (0, 9)

    @classmethod
    def from_config(cls, cfg: dict | None = None) -> FeatureSpec:
        f = (cfg or load_config())["features"]
        return cls(
            clip=float(f["clip"]),
            min_scale_px=float(f["min_scale_px"]),
            max_out_of_frame=int(f["max_out_of_frame"]),
            scale_ref=tuple(f["scale_ref"]),
        )

    @property
    def input_scale(self) -> float:
        """Pas de quantification des entrées : s_in = clip / 127, zero-point 0."""
        return self.clip / 127.0


def landmarks_to_features(
    landmarks_px: np.ndarray,
    image_size: tuple[int, int] | None,
    mirrored: bool,
    spec: FeatureSpec | None = None,
) -> FeatureResult:
    """landmarks_px : (21, 2) en pixels image (x vers la droite de l'image, y vers le bas).

    image_size : (largeur, hauteur) pour détecter une main partiellement hors champ,
    ou None pour désactiver ce contrôle (données déjà nettoyées).
    mirrored : True si l'image est déjà en miroir (aperçu « selfie »).
    """
    spec = spec or FeatureSpec()
    lm = np.asarray(landmarks_px, dtype=np.float64)
    if lm.shape != (21, 2):
        return FeatureResult(False, INVALID_SHAPE)
    if not np.all(np.isfinite(lm)):
        return FeatureResult(False, INVALID_NAN)

    out = 0
    if image_size is not None:
        w, h = image_size
        out = int(np.sum((lm[:, 0] < 0) | (lm[:, 0] > w) | (lm[:, 1] < 0) | (lm[:, 1] > h)))
        if out > spec.max_out_of_frame:
            return FeatureResult(False, INVALID_PARTIAL, out_of_frame=out)

    a, b = spec.scale_ref
    scale = float(np.linalg.norm(lm[b] - lm[a]))
    if not np.isfinite(scale) or scale < spec.min_scale_px:
        return FeatureResult(False, INVALID_SCALE, scale_px=scale, out_of_frame=out)

    rel = lm - lm[0]
    sx = 1.0 if mirrored else -1.0     # webcam brute : la droite de l'utilisateur est à gauche de l'image
    user = np.empty_like(rel)
    user[:, 0] = sx * rel[:, 0]
    user[:, 1] = -rel[:, 1]            # y image vers le bas → y utilisateur vers le haut
    feats = np.clip(user / scale, -spec.clip, spec.clip).astype(np.float32).reshape(-1)
    return FeatureResult(True, INVALID_NONE, feats, scale, out)


def quantize_features(features: np.ndarray, spec: FeatureSpec | None = None) -> np.ndarray:
    """float32 → int8 (zp = 0, s = clip/127). Fonctionne sur (42,) ou (N, 42)."""
    spec = spec or FeatureSpec()
    q = np.rint(np.asarray(features, np.float64) / spec.input_scale)
    return np.clip(q, -127, 127).astype(np.int8)


def dequantize_features(q: np.ndarray, spec: FeatureSpec | None = None) -> np.ndarray:
    spec = spec or FeatureSpec()
    return np.asarray(q, np.float32) * np.float32(spec.input_scale)
