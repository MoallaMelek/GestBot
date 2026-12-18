"""Calibration du sens horizontal (effet miroir).

Procédure (`gestbot calibrate`) : l'utilisateur pointe l'index vers SA droite
pendant quelques secondes. Si, dans l'image reçue, le bout de l'index est à
DROITE du poignet, l'image est en miroir (aperçu selfie) → mirrored = true.
Sinon (webcam brute) → mirrored = false. Le résultat est écrit dans la config.
"""
from __future__ import annotations

import numpy as np


def infer_mirrored(samples_px: list[np.ndarray], min_votes: int = 5) -> tuple[bool | None, dict]:
    """samples_px : landmarks (21,2) capturés pendant que l'utilisateur pointe vers SA droite."""
    if min_votes < 1:
        raise ValueError("min_votes doit être positif")
    votes = []
    for lm in samples_px:
        lm = np.asarray(lm, dtype=np.float64)
        if lm.shape != (21, 2) or not np.isfinite(lm).all():
            continue
        dx = float(lm[8, 0] - lm[0, 0])
        scale = float(np.linalg.norm(lm[9] - lm[0]))
        if not np.isfinite(scale) or scale <= 0:
            continue
        if abs(dx) / scale > 0.6:          # geste horizontal net
            votes.append(dx > 0)
    info = {"n_samples": len(samples_px), "n_votes": len(votes),
            "votes_image_right": int(sum(votes))}
    if len(votes) < min_votes:
        return None, info
    frac = sum(votes) / len(votes)
    info["agreement"] = max(frac, 1 - frac)
    if 0.2 < frac < 0.8:
        return None, info  # ambigu : recommencer
    return frac >= 0.8, info


def write_mirrored(value: bool, path=None) -> None:
    """Met à jour `camera.mirrored` dans configs/gestbot.yaml sans réécrire le reste du fichier."""
    import re

    from ..config import DEFAULT_CONFIG, _load
    p = path or DEFAULT_CONFIG
    txt = open(p, encoding="utf-8").read()
    txt = re.sub(r"(\n\s*mirrored:\s*)(true|false)", rf"\g<1>{'true' if value else 'false'}", txt, count=1)
    open(p, "w", encoding="utf-8").write(txt)
    _load.cache_clear()
