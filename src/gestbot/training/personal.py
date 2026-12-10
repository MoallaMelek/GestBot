"""« Apprendre ma main » : modèle personnel entraîné en quelques secondes, sans TensorFlow.

Les gestes enregistrés dans le Studio (une seule personne, une seule séance) sont
mélangés au jeu de données de référence, puis on entraîne l'architecture B
(42 → 8 → 7, la même que le modèle embarqué) avec un petit optimiseur numpy,
et on la quantifie en int8 avec exactement la même fonction que la chaîne officielle.

Ce modèle sert à la démonstration : il n'est PAS validé (pas de participants de test
séparés) et ne remplace jamais le modèle officiel de models/selected/.
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import numpy as np

from ..config import REPO_ROOT, class_names, load_config

OUT = REPO_ROOT / "models" / "personal"


def _reference_data() -> tuple[np.ndarray, np.ndarray]:
    names = class_names()
    root = REPO_ROOT / "data" / "processed"
    latest = (root / "LATEST").read_text(encoding="utf-8").strip() if (root / "LATEST").exists() else None
    if not latest or not (root / latest / "features.csv").exists():
        return np.zeros((0, 42), np.float32), np.zeros(0, np.int64)
    X, y = [], []
    with open(root / latest / "features.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            X.append([float(row[f"f{i}"]) for i in range(42)])
            y.append(names.index(row["label"]))
    return np.asarray(X, np.float32), np.asarray(y, np.int64)


def _adam_train(X, y, w, hidden=8, epochs=400, lr=0.01, seed=0, progress=None):
    rng = np.random.default_rng(seed)
    dims = [42, hidden, 7]
    P = []
    for i, o in zip(dims[:-1], dims[1:]):
        lim = np.sqrt(6 / (i + o))
        P += [rng.uniform(-lim, lim, (i, o)).astype(np.float32), np.zeros(o, np.float32)]
    m = [np.zeros_like(p) for p in P]
    v = [np.zeros_like(p) for p in P]
    Y = np.eye(7, dtype=np.float32)[y]
    w = (w / w.sum()).astype(np.float32)[:, None]
    hist = []
    for ep in range(1, epochs + 1):
        h_pre = X @ P[0] + P[1]
        h = np.maximum(h_pre, 0)
        lg = h @ P[2] + P[3]
        e = np.exp(lg - lg.max(1, keepdims=True))
        pr = e / e.sum(1, keepdims=True)
        loss = float(-(w[:, 0] * np.log(pr[np.arange(len(y)), y] + 1e-9)).sum())
        d = (pr - Y) * w
        g3, g4 = h.T @ d, d.sum(0)
        dh = (d @ P[2].T) * (h_pre > 0)
        g1, g2 = X.T @ dh, dh.sum(0)
        for k, g in enumerate([g1, g2, g3, g4]):
            m[k] = 0.9 * m[k] + 0.1 * g
            v[k] = 0.999 * v[k] + 0.001 * g * g
            P[k] -= lr * (m[k] / (1 - 0.9 ** ep)) / (np.sqrt(v[k] / (1 - 0.999 ** ep)) + 1e-8)
        if ep % 20 == 0:
            hist.append(loss)
            if progress:
                progress(ep / epochs, loss)
    return [(P[0], P[1], True), (P[2], P[3], False)], hist


def train_personal(samples: dict[str, list[np.ndarray]], progress=None, seed: int = 0) -> dict:
    """samples : {nom_de_classe: [vecteurs 42 float]} enregistrés en direct."""
    from ..quantization.int8 import float_forward, quantize_model
    from .train import augment
    cfg = load_config()
    names = class_names(cfg)
    clip = float(cfg["features"]["clip"])
    Xp = np.concatenate([np.asarray(v, np.float32) for v in samples.values() if len(v)])
    yp = np.concatenate([np.full(len(v), names.index(k)) for k, v in samples.items() if len(v)])
    # 20 % des images de chaque geste mises de côté pour un contrôle (optimiste : même séance)
    rng = np.random.default_rng(seed)
    hold = np.zeros(len(yp), bool)
    for c in np.unique(yp):
        idx = np.flatnonzero(yp == c)
        hold[idx[-max(1, len(idx) // 5):]] = True
    Xa, ya = augment(Xp[~hold], yp[~hold], cfg, clip, seed)
    Xr, yr = _reference_data()
    X = np.concatenate([Xa, Xr])
    y = np.concatenate([ya, yr])
    # la main de l'utilisateur pèse autant que tout le jeu de référence
    w = np.concatenate([np.full(len(ya), 1.0 / max(len(ya), 1)), np.full(len(yr), 0.35 / max(len(yr), 1))])
    order = rng.permutation(len(y))
    weights, hist = _adam_train(X[order], y[order], w[order], seed=seed, progress=progress)
    qm = quantize_model("B_mlp8", weights, X, clip / 127.0, names)
    qm.threshold_u8 = int(cfg["decision"]["default_threshold_u8"])
    xq = np.clip(np.rint(Xp[hold] / qm.input_scale), -127, 127).astype(np.int8)
    cls, conf, *_ = qm.predict_q(xq)
    acc = float((cls == yp[hold]).mean()) if hold.any() else None
    acc_f = float((float_forward(weights, Xp[hold]).argmax(1) == yp[hold]).mean()) if hold.any() else None
    OUT.mkdir(parents=True, exist_ok=True)
    qm.save(OUT / "model_int8")
    info = {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "arch": "B_mlp8", "model_id": f"0x{qm.model_id():08X}",
            "samples_per_class": {k: len(v) for k, v in samples.items()}, "holdout_acc_int8": acc,
            "holdout_acc_float": acc_f, "loss": hist, "threshold_u8": qm.threshold_u8,
            "note": "1 personne, 1 séance : contrôle optimiste, non validé scientifiquement"}
    (OUT / "personal.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return {"model": qm, **info}


def load_personal():
    from ..quantization.int8 import QuantizedModel
    p = OUT / "model_int8.json"
    if not p.exists():
        return None, None
    return QuantizedModel.load(OUT / "model_int8"), json.loads((OUT / "personal.json").read_text(encoding="utf-8"))


def export_personal_headers(qm) -> Path:
    """En-têtes C du modèle personnel (pour l'Arduino virtuel C ou un téléversement manuel)."""
    from ..quantization.export import export_headers
    gen = REPO_ROOT / "build" / "personal_generated"
    gen.mkdir(parents=True, exist_ok=True)
    X = np.load(REPO_ROOT / "models" / "selected" / "parity_inputs_int8.npy")[:7]
    cls, conf, *_ = qm.predict_q(X)
    tv = [(x, int(c), int(p)) for x, c, p in zip(X, cls, conf)]
    export_headers(qm, {"run_id": "personal", "dataset_version": "personal", "synthetic": False}, tv, gen)
    return gen
