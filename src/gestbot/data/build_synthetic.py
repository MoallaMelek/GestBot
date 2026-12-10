"""Construit le jeu de données SYNTHÉTIQUE au même format que la collecte réelle.

Même protocole que le cahier des charges (10 participants × 7 classes × 40
exemples, plusieurs séances), mais participants simulés « S01 … S10 ».
Sortie : data/raw/SYNTHETIC/<participant>/<session>.csv
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import REPO_ROOT, class_names, load_config
from .schema import RAW_COLUMNS
from .synthetic import SOURCE_TAG, balanced_conditions, make_participants, render_landmarks


def build(out_dir: Path | None = None, n_participants: int | None = None,
          per_class: int | None = None, n_sessions: int = 2, seed: int = 7,
          other_factor: int = 1) -> Path:
    cfg = load_config()
    n_participants = n_participants or cfg["collection"]["target_participants"]
    per_class = per_class or cfg["collection"]["samples_per_class"]
    out_dir = Path(out_dir or REPO_ROOT / "data" / "raw" / SOURCE_TAG)
    rng = np.random.default_rng(seed)
    names = class_names(cfg)
    for p in make_participants(n_participants, seed):
        for s in range(n_sessions):
            session = f"sess{s + 1}"
            rows = []
            for label in names:
                pc = per_class * (other_factor if label == "AUTRE" else 1)
                n = pc // n_sessions + (1 if s < pc % n_sessions else 0)
                # v2 : conditions par exemple, plan 2 × 2 équilibré (la v1 les tirait par séance, ce qui
                # confondait éclairage et fond sur les 2 participants de test)
                conds = balanced_conditions(n, rng)
                for k in range(n):
                    c = conds[k]
                    left = bool(rng.random() < p.left_ratio)
                    lm = render_landmarks(label, rng, p, c, left)
                    rows.append({
                        "sample_id": f"{SOURCE_TAG}-{p.pid}-{session}-{label}-{k:03d}",
                        "participant": p.pid, "session": session, "label": label,
                        "hand": "left" if left else "right", **c, "source": SOURCE_TAG,
                        "timestamp": round(time.time(), 3),
                        "img_w": 640, "img_h": 480, "mirrored": 0,
                        **{f"lx{i}": float(lm[i, 0]) for i in range(21)},
                        **{f"ly{i}": float(lm[i, 1]) for i in range(21)},
                    })
            d = out_dir / p.pid
            d.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(rows)[RAW_COLUMNS].to_csv(d / f"{session}.csv", index=False, float_format="%.3f")
    return out_dir
