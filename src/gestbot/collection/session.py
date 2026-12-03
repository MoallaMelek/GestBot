"""Logique de collecte (indépendante de l'interface, testée sans webcam).

* participants pseudonymisés (P01…P99) — aucun nom, aucune image enregistrée ;
* une session = un fichier data/raw/REAL/<participant>/<session>.csv, repris s'il existe ;
* anti-doublon : délai minimal ET distance minimale entre deux captures d'une même classe,
  pour obtenir des répétitions distinctes plutôt que 40 images consécutives identiques ;
* mode guidé : la classe la moins remplie est proposée, par blocs courts pour varier.
"""
from __future__ import annotations

import re
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import REPO_ROOT, class_names, load_config
from ..data.schema import CONDITION_VALUES, RAW_COLUMNS
from ..features import FeatureSpec, landmarks_to_features

PSEUDO_RE = re.compile(r"^P\d{2}$")
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


@dataclass
class CaptureOutcome:
    accepted: bool
    reason: str
    label: str
    count: int


class CollectionSession:
    def __init__(self, participant: str, session: str, root: Path | None = None, cfg: dict | None = None,
                 conditions: dict | None = None, mirrored: bool | None = None, clock=time.time) -> None:
        if not PSEUDO_RE.match(participant):
            raise ValueError("identifiant participant attendu au format P01…P99 (pseudonyme, pas de nom)")
        if not SESSION_RE.match(session):
            raise ValueError("nom de session invalide")
        self.cfg = cfg or load_config()
        self.participant, self.session = participant, session
        self.root = Path(root or REPO_ROOT / "data" / "raw" / "REAL")
        self.dir = self.root / participant
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / f"{session}.csv"
        self.names = class_names(self.cfg)
        self.spec = FeatureSpec.from_config(self.cfg)
        self.mirrored = bool(self.cfg["camera"]["mirrored"] if mirrored is None else mirrored)
        self.target = int(self.cfg["collection"]["samples_per_class"])
        self.min_interval = float(self.cfg["collection"]["min_interval_s"])
        self.min_dist = float(self.cfg["collection"]["min_feature_distance"])
        self.conditions = {"hand": "right", "distance": "moyenne", "eclairage": "bon", "fond": "uni",
                           "gants": "non", **(conditions or {})}
        self.clock = clock
        self.rows: list[dict] = pd.read_csv(self.path).to_dict("records") if self.path.exists() else []
        self._last: dict[str, tuple[float, np.ndarray]] = {}
        self._block_label: str | None = None
        self._block_left = 0

    # ------------------------------------------------------------------ progression
    def counts_session(self) -> dict[str, int]:
        c = {n: 0 for n in self.names}
        for r in self.rows:
            c[r["label"]] += 1
        return c

    def counts_participant(self) -> dict[str, int]:
        """Toutes les sessions du participant (objectif : 40 par classe sur l'ensemble des séances)."""
        c = {n: 0 for n in self.names}
        for f in self.dir.glob("*.csv"):
            if f == self.path:
                continue
            for lab in pd.read_csv(f, usecols=["label"])["label"]:
                c[lab] = c.get(lab, 0) + 1
        for r in self.rows:
            c[r["label"]] += 1
        return c

    def remaining(self) -> dict[str, int]:
        return {k: max(0, self.target - v) for k, v in self.counts_participant().items()}

    def done(self) -> bool:
        return all(v == 0 for v in self.remaining().values())

    def next_label(self, block: int = 5) -> str | None:
        """Mode guidé : blocs de `block` répétitions sur la classe la moins avancée."""
        rem = self.remaining()
        if self._block_label and self._block_left > 0 and rem[self._block_label] > 0:
            return self._block_label
        todo = [n for n in self.names if rem[n] > 0]
        if not todo:
            return None
        self._block_label = max(todo, key=lambda n: (rem[n], -self.names.index(n)))
        self._block_left = block
        return self._block_label

    # ------------------------------------------------------------------ capture
    def set_condition(self, key: str, value: str) -> None:
        allowed = CONDITION_VALUES.get(key, ("left", "right", "unknown") if key == "hand" else None)
        if allowed is None or value not in allowed:
            raise ValueError(f"{key}={value} invalide")
        self.conditions[key] = value

    def try_capture(self, landmarks_px, image_size, label: str, handedness: str | None = None) -> CaptureOutcome:
        if label not in self.names:
            raise ValueError(label)
        if landmarks_px is None:
            return CaptureOutcome(False, "aucune main détectée", label, self.counts_session()[label])
        fr = landmarks_to_features(landmarks_px, image_size, self.mirrored, self.spec)
        if not fr.valid:
            return CaptureOutcome(False, f"main invalide ({fr.reason})", label, self.counts_session()[label])
        now = self.clock()
        last = self._last.get(label)
        if last is not None:
            if now - last[0] < self.min_interval:
                return CaptureOutcome(False, "trop rapide : changer légèrement la pose", label,
                                      self.counts_session()[label])
            d = float(np.sqrt(np.mean((fr.features - last[1]) ** 2)))
            if d < self.min_dist:
                return CaptureOutcome(False, "pose identique à la précédente : varier", label,
                                      self.counts_session()[label])
        k = sum(1 for r in self.rows if r["label"] == label)
        lm = np.asarray(landmarks_px, float)
        cond = dict(self.conditions)
        if handedness in ("left", "right"):
            cond["hand"] = handedness
        row = {"sample_id": f"REAL-{self.participant}-{self.session}-{label}-{k:03d}-{int(now * 1000) % 100000}",
               "participant": self.participant, "session": self.session, "label": label, **cond,
               "source": "REAL", "timestamp": round(now, 3), "img_w": int(image_size[0]), "img_h": int(image_size[1]),
               "mirrored": int(self.mirrored),
               **{f"lx{i}": round(float(lm[i, 0]), 3) for i in range(21)},
               **{f"ly{i}": round(float(lm[i, 1]), 3) for i in range(21)}}
        self.rows.append(row)
        self._last[label] = (now, fr.features)
        if label == self._block_label:
            self._block_left -= 1
        self._save()
        return CaptureOutcome(True, "capturé", label, k + 1)

    def undo_last(self) -> dict | None:
        if not self.rows:
            return None
        r = self.rows.pop()
        self._last.pop(r["label"], None)
        self._save()
        return r

    def clear_label(self, label: str) -> int:
        n = sum(1 for r in self.rows if r["label"] == label)
        self.rows = [r for r in self.rows if r["label"] != label]
        self._last.pop(label, None)
        self._save()
        return n

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        pd.DataFrame(self.rows, columns=RAW_COLUMNS).to_csv(tmp, index=False)
        tmp.replace(self.path)  # écriture atomique : une coupure ne corrompt pas la session

    # ------------------------------------------------------------------ qualité / export
    def quality_report(self) -> dict:
        from ..preprocessing.dataset import validate_raw
        df = pd.concat([pd.read_csv(f) for f in sorted(self.dir.glob("*.csv"))], ignore_index=True)
        return validate_raw(df, self.cfg)

    def export_bundle(self, out: Path | None = None) -> Path:
        out = Path(out or REPO_ROOT / "build" / f"collecte_{self.participant}.zip")
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(self.dir.glob("*.csv")):
                z.write(f, f"{self.participant}/{f.name}")
        return out


def collection_status(root: Path | None = None, cfg: dict | None = None) -> pd.DataFrame:
    """Tableau participants × classes pour savoir précisément ce qui reste à collecter."""
    cfg = cfg or load_config()
    root = Path(root or REPO_ROOT / "data" / "raw" / "REAL")
    names = class_names(cfg)
    rows = {}
    for d in sorted(p for p in root.glob("P*") if p.is_dir()):
        files = list(d.glob("*.csv"))
        labels = pd.concat([pd.read_csv(f, usecols=["label"]) for f in files])["label"] if files else []
        c = pd.Series(labels).value_counts() if len(labels) else pd.Series(dtype=int)
        rows[d.name] = {n: int(c.get(n, 0)) for n in names} | {"sessions": len(files)}
    return pd.DataFrame.from_dict(rows, orient="index") if rows else pd.DataFrame(columns=names + ["sessions"])
