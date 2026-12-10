"""Entraînement reproductible, recherche d'hyperparamètres, sélection et registre des modèles.

Règles anti-fuite appliquées ici :
* découpage par participant AVANT toute augmentation ;
* augmentation uniquement sur l'ensemble d'entraînement ;
* hyperparamètres, modèle et seuil choisis sur la validation (et la validation
  croisée par participant sur train+val) ; le test n'est lu qu'à la fin pour le rapport.
"""
from __future__ import annotations

import itertools
import json
import os
import time
from pathlib import Path

import numpy as np

from ..config import REPO_ROOT, class_names, load_config
from ..preprocessing.dataset import git_commit, load_processed
from ..preprocessing.split import arrays, assert_no_leakage, leave_one_participant_out, make_split
from .models import ARCHITECTURES, EXPECTED, build_model, count_params_macs, dense_weights

EXPERIMENTS = REPO_ROOT / "experiments"
MODELS = REPO_ROOT / "models"


def set_seeds(seed: int) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    os.environ.setdefault("TF_DETERMINISTIC_OPS", "1")
    import keras
    keras.utils.set_random_seed(seed)
    try:
        import tensorflow as tf
        tf.config.experimental.enable_op_determinism()
    except Exception:
        pass


def augment(X: np.ndarray, y: np.ndarray, cfg: dict, clip: float, seed: int):
    """Augmentation géométrique légère (bruit, échelle, petite rotation) — entraînement seulement."""
    a = cfg["training"]["augment"]
    rng = np.random.default_rng(seed)
    out_X, out_y = [X], [y]
    for _ in range(int(a["copies"])):
        P = X.reshape(-1, 21, 2).copy()
        th = np.deg2rad(rng.uniform(-a["rotation_deg"], a["rotation_deg"], len(P)))
        c, s = np.cos(th)[:, None], np.sin(th)[:, None]
        x, yy = P[..., 0].copy(), P[..., 1].copy()
        P[..., 0], P[..., 1] = c * x - s * yy, s * x + c * yy
        P *= rng.uniform(1 - a["scale_jitter"], 1 + a["scale_jitter"], (len(P), 1, 1))
        P += rng.normal(0, a["noise_std"], P.shape)
        P[:, 0, :] = 0.0  # le poignet reste l'origine
        out_X.append(np.clip(P.reshape(len(X), -1), -clip, clip).astype(np.float32))
        out_y.append(y)
    return np.concatenate(out_X), np.concatenate(out_y)


def fit_one(arch, Xtr, ytr, Xva, yva, lr, l2, cfg, seed):
    import keras
    set_seeds(seed)
    m = build_model(arch, l2=l2, seed=seed)
    m.compile(optimizer=keras.optimizers.Adam(lr),
              loss=keras.losses.SparseCategoricalCrossentropy(from_logits=True),
              metrics=["accuracy"])
    t = cfg["training"]
    es = keras.callbacks.EarlyStopping(monitor="val_loss", patience=t["patience"], restore_best_weights=True)
    h = m.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=t["epochs"], batch_size=t["batch_size"],
              callbacks=[es], verbose=0, shuffle=True)
    hist = {k: [float(v) for v in vals] for k, vals in h.history.items()}
    return m, hist


def _macro_f1(y, p, n=7):
    f1s = []
    for c in range(n):
        tp = np.sum((p == c) & (y == c))
        fp = np.sum((p == c) & (y != c))
        fn = np.sum((p != c) & (y == c))
        f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return float(np.mean(f1s))


def run_training(version: str | None = None, archs: list[str] | None = None, cv: bool = True,
                 quick: bool = False) -> Path:
    cfg = load_config()
    seed = cfg["training"]["seed"]
    if quick:
        cfg["training"]["epochs"] = 60
        cfg["training"]["learning_rates"] = cfg["training"]["learning_rates"][:1]
        cfg["training"]["l2"] = cfg["training"]["l2"][:1]
        cv = False
    df, manifest = load_processed(version)
    split = make_split(df, cfg)
    assert_no_leakage(split, df)
    Xtr, ytr, _ = arrays(df, split.train, cfg)
    Xva, yva, _ = arrays(df, split.val, cfg)
    clip = float(cfg["features"]["clip"])
    Xtr_aug, ytr_aug = augment(Xtr, ytr, cfg, clip, seed)

    run_id = time.strftime("%Y%m%d-%H%M%S") + f"-{manifest['version'][:24]}"
    run_dir = EXPERIMENTS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    archs = archs or list(ARCHITECTURES)
    results = {}
    for arch in archs:
        params, macs = count_params_macs(arch)
        assert (params, macs) == EXPECTED[arch], f"{arch}: {params}/{macs} ≠ cahier des charges"
        grid = []
        for lr, l2 in itertools.product(cfg["training"]["learning_rates"], cfg["training"]["l2"]):
            m, hist = fit_one(arch, Xtr_aug, ytr_aug, Xva, yva, lr, l2, cfg, seed)
            pv = np.argmax(m.predict(Xva, verbose=0), axis=1)
            grid.append({"lr": lr, "l2": l2, "val_acc": float(np.mean(pv == yva)),
                         "val_macro_f1": _macro_f1(yva, pv), "epochs": len(hist["loss"]),
                         "model": m, "history": hist})
        best = max(grid, key=lambda g: (g["val_macro_f1"], -g["l2"]))
        arch_dir = run_dir / arch
        arch_dir.mkdir(exist_ok=True)
        best["model"].save(arch_dir / "model.keras")
        ws = dense_weights(best["model"])
        np.savez(arch_dir / "float_weights.npz",
                 **{f"W{k}": W for k, (W, _, _) in enumerate(ws)},
                 **{f"b{k}": b for k, (_, b, _) in enumerate(ws)},
                 relu=np.array([r for _, _, r in ws]))
        (arch_dir / "history.json").write_text(json.dumps(best["history"]), encoding="utf-8")
        cv_scores = None
        if cv:  # validation croisée par participant sur train+val, hyperparamètres fixés
            dev = split.train + split.val
            cv_scores = []
            for tr_ids, va_ids in leave_one_participant_out(dev):
                Xa, ya, _ = arrays(df, tr_ids, cfg)
                Xb, yb, _ = arrays(df, va_ids, cfg)
                Xa, ya = augment(Xa, ya, cfg, clip, seed)
                m, _ = fit_one(arch, Xa, ya, Xb, yb, best["lr"], best["l2"], cfg, seed)
                pb = np.argmax(m.predict(Xb, verbose=0), axis=1)
                cv_scores.append({"participant": va_ids[0], "acc": float(np.mean(pb == yb)),
                                  "macro_f1": _macro_f1(yb, pb)})
        results[arch] = {
            "params": params, "macs": macs, "best_hparams": {"lr": best["lr"], "l2": best["l2"]},
            "epochs": best["epochs"], "val_acc": best["val_acc"], "val_macro_f1": best["val_macro_f1"],
            "grid": [{k: v for k, v in g.items() if k not in ("model", "history")} for g in grid],
            "cv": cv_scores,
            "cv_macro_f1_mean": float(np.mean([c["macro_f1"] for c in cv_scores])) if cv_scores else None,
            "cv_macro_f1_std": float(np.std([c["macro_f1"] for c in cv_scores])) if cv_scores else None,
        }

    run = {
        "run_id": run_id, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "git_commit": git_commit(),
        "dataset_version": manifest["version"], "contains_synthetic": manifest["contains_synthetic"],
        "contains_real": manifest["contains_real"], "split": split.as_dict(), "seed": seed,
        "config": cfg, "n_train": int(len(Xtr)), "n_train_augmented": int(len(Xtr_aug)),
        "n_val": int(len(Xva)), "class_names": class_names(cfg), "results": results,
    }
    (run_dir / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
    MODELS.mkdir(exist_ok=True)
    reg = MODELS / "registry.json"
    registry = json.loads(reg.read_text(encoding="utf-8")) if reg.exists() else {"runs": []}
    registry["runs"].append({"run_id": run_id, "dataset_version": manifest["version"],
                             "synthetic": manifest["contains_synthetic"],
                             "val_macro_f1": {a: r["val_macro_f1"] for a, r in results.items()}})
    reg.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    (EXPERIMENTS / "LATEST").write_text(run_id + "\n", encoding="utf-8")
    return run_dir


def latest_run() -> Path:
    return EXPERIMENTS / (EXPERIMENTS / "LATEST").read_text(encoding="utf-8").strip()


def load_float_weights(arch_dir: Path) -> list[tuple]:
    z = np.load(Path(arch_dir) / "float_weights.npz")
    relu = z["relu"]
    return [(z[f"W{k}"], z[f"b{k}"], bool(relu[k])) for k in range(len(relu))]
