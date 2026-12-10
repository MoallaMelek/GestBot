"""Validation, transformation et versionnement des données.

raw (landmarks px) ──validate──► rapport qualité
                   ──process───► 42 caractéristiques (via gestbot.features, implémentation unique)
                   ──version───► data/processed/<version>/features.csv + manifeste JSON
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import REPO_ROOT, class_names, load_config
from ..data.schema import (
    CONDITION_COLUMNS, FEATURE_COLUMNS, LANDMARK_COLUMNS, META_COLUMNS, PROCESSED_COLUMNS, RAW_COLUMNS,
    SOURCES,
)
from ..features import FeatureSpec, landmarks_to_features

PROCESSED_DIR = REPO_ROOT / "data" / "processed"
MANIFEST_DIR = REPO_ROOT / "data" / "manifests"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return "unknown"


def raw_files(sources: list[str] | None = None) -> list[Path]:
    base = REPO_ROOT / "data" / "raw"
    sources = sources or list(SOURCES)
    files: list[Path] = []
    for s in sources:
        files += sorted((base / s).glob("*/*.csv"))
    return files


def load_raw(files: list[Path]) -> pd.DataFrame:
    if not files:
        raise FileNotFoundError("aucun fichier brut trouvé dans data/raw/")
    frames = [pd.read_csv(f) for f in files]
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------- validation
def validate_raw(df: pd.DataFrame, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    names = set(class_names(cfg))
    rep: dict = {"n_rows": int(len(df)), "errors": [], "warnings": []}

    missing = [c for c in RAW_COLUMNS if c not in df.columns]
    if missing:
        rep["errors"].append(f"colonnes manquantes : {missing}")
        return rep

    bad_labels = sorted(set(df["label"]) - names)
    if bad_labels:
        rep["errors"].append(f"labels inconnus : {bad_labels}")
    bad_src = sorted(set(df["source"]) - set(SOURCES))
    if bad_src:
        rep["errors"].append(f"sources inconnues : {bad_src}")

    lm = df[LANDMARK_COLUMNS].to_numpy(dtype=float)
    nonfinite = int((~np.isfinite(lm)).any(axis=1).sum())
    rep["non_finite_rows"] = nonfinite
    if nonfinite:
        rep["warnings"].append(f"{nonfinite} lignes avec coordonnées non finies (seront rejetées)")

    dup_ids = int(df["sample_id"].duplicated().sum())
    rep["duplicate_ids"] = dup_ids
    if dup_ids:
        rep["errors"].append(f"{dup_ids} sample_id dupliqués")
    exact_dup = int(df.duplicated(subset=LANDMARK_COLUMNS).sum())
    rep["exact_duplicate_landmarks"] = exact_dup
    if exact_dup:
        rep["warnings"].append(f"{exact_dup} exemples aux landmarks strictement identiques")

    # quasi-doublons : exemples consécutifs presque identiques dans une même séance/classe
    near = 0
    for _, g in df.groupby(["participant", "session", "label"]):
        a = g[LANDMARK_COLUMNS].to_numpy(float)
        if len(a) > 1:
            d = np.linalg.norm(np.diff(a, axis=0), axis=1) / np.sqrt(a.shape[1])
            near += int((d < 0.5).sum())  # < 0,5 px RMS → capture quasi identique
    rep["near_duplicates"] = near
    if near:
        rep["warnings"].append(f"{near} quasi-doublons (captures consécutives quasi identiques)")

    counts = df.groupby(["participant", "label"]).size().unstack(fill_value=0)
    rep["counts_participant_class"] = counts.to_dict(orient="index")
    target = cfg["collection"]["samples_per_class"]
    under = [(p, c, int(n)) for p, row in counts.iterrows() for c, n in row.items() if n < target]
    rep["below_target"] = under
    per_class = df["label"].value_counts()
    rep["class_counts"] = per_class.to_dict()
    rep["imbalance_ratio"] = float(per_class.max() / max(per_class.min(), 1))
    rep["participants"] = sorted(df["participant"].unique().tolist())
    rep["sessions_per_participant"] = df.groupby("participant")["session"].nunique().to_dict()
    rep["conditions"] = {c: df[c].value_counts().to_dict() for c in CONDITION_COLUMNS}
    rep["sources"] = df["source"].value_counts().to_dict()
    rep["ok"] = not rep["errors"]
    return rep


# --------------------------------------------------------------------- transformation
def process(df: pd.DataFrame, spec: FeatureSpec | None = None) -> tuple[pd.DataFrame, dict]:
    spec = spec or FeatureSpec.from_config()
    feats, keep, reasons = [], [], {}
    lm_all = df[LANDMARK_COLUMNS].to_numpy(float).reshape(-1, 21, 2)
    for i, row in enumerate(df.itertuples(index=False)):
        r = landmarks_to_features(lm_all[i], (row.img_w, row.img_h), bool(row.mirrored), spec)
        if r.valid:
            feats.append(r.features)
            keep.append(i)
        else:
            reasons[r.reason] = reasons.get(r.reason, 0) + 1
    out = df.iloc[keep][META_COLUMNS].reset_index(drop=True)
    out[FEATURE_COLUMNS] = np.asarray(feats, np.float32) if feats else np.zeros((0, 42), np.float32)
    return out[PROCESSED_COLUMNS], {"rejected": reasons, "kept": len(keep), "input": len(df)}


def version_dataset(files: list[Path], name_hint: str = "") -> tuple[Path, dict]:
    """Valide, transforme et écrit une version immuable du dataset + manifeste."""
    cfg = load_config()
    df = load_raw(files)
    rep = validate_raw(df, cfg)
    if not rep["ok"]:
        raise ValueError("validation échouée : " + "; ".join(rep["errors"]))
    proc, tr = process(df.drop_duplicates(subset="sample_id"), FeatureSpec.from_config(cfg))
    proc = proc.sort_values("sample_id").reset_index(drop=True)
    content = proc.to_csv(index=False, float_format="%.6f").encode()
    digest = hashlib.sha256(content).hexdigest()[:10]
    srcs = sorted(proc["source"].unique())
    version = f"{'-'.join(s.lower() for s in srcs)}-{digest}"
    if name_hint:
        version = f"{name_hint}-{version}"
    out_dir = PROCESSED_DIR / version
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "features.csv").write_bytes(content)
    manifest = {
        "version": version,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "git_commit": git_commit(),
        "sources": srcs,
        "contains_synthetic": "SYNTHETIC" in srcs,
        "contains_real": "REAL" in srcs,
        "n_samples": int(len(proc)),
        "features_sha256": hashlib.sha256(content).hexdigest(),
        "raw_files": [{"path": str(f.relative_to(REPO_ROOT)), "sha256": sha256_file(f)} for f in files],
        "transformations": [
            "gestbot.features.landmarks_to_features (centrage poignet, repère utilisateur, "
            "échelle poignet→MCP majeur, écrêtage ±clip)",
            "rejet : main partielle, échelle dégénérée, coordonnées non finies",
            "dédoublonnage par sample_id",
        ],
        "feature_config": cfg["features"],
        "camera_mirrored_default": cfg["camera"]["mirrored"],
        "transform_report": tr,
        "validation": {k: v for k, v in rep.items() if k != "counts_participant_class"},
        "counts_participant_class": rep["counts_participant_class"],
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    (MANIFEST_DIR / f"{version}.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (PROCESSED_DIR / "LATEST").write_text(version + "\n", encoding="utf-8")
    return out_dir, manifest


def latest_version() -> str:
    p = PROCESSED_DIR / "LATEST"
    if not p.exists():
        raise FileNotFoundError("aucun dataset versionné : lancer `gestbot data version`")
    return p.read_text(encoding="utf-8").strip()


def load_processed(version: str | None = None) -> tuple[pd.DataFrame, dict]:
    version = version or latest_version()
    d = PROCESSED_DIR / version
    df = pd.read_csv(d / "features.csv")
    manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    return df, manifest
