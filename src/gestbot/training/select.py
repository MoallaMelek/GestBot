"""Benchmark A/B/C, sélection, quantification INT8, réglage du seuil, export C.

Ordre strict :
 1. évaluer float32 + int8 sur la VALIDATION → choisir le modèle et le seuil ;
 2. seulement ensuite, évaluer sur le TEST (rapport, jamais utilisé pour choisir).

Règle de sélection (documentée dans docs/modeles.md) : parmi les modèles dont la
perte float→int8 ≤ 2 points sur la validation, garder le plus SIMPLE (moins de MAC)
dont le macro-F1 int8 de validation (moyenné avec la validation croisée par
participant si disponible) est à ≤ 1 point du meilleur.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..config import REPO_ROOT, class_names, load_config, other_class_index
from ..evaluation.metrics import CRITICAL_PAIRS, classification_report, command_outcomes, pair_confusions, \
    tune_threshold
from ..features import FeatureSpec, quantize_features
from ..preprocessing.dataset import load_processed
from ..preprocessing.split import Split, arrays, assert_no_leakage
from ..quantization.export import export_headers
from ..quantization.int8 import QuantizedModel, float_forward, quantize_model
from .models import ARCHITECTURES
from .train import latest_run, load_float_weights

SELECTED = REPO_ROOT / "models" / "selected"


def _eval_arch(weights, qm: QuantizedModel, X, y, names):
    pf = np.argmax(float_forward(weights, X), axis=1)
    cls, conf, probs, logits = qm.predict_q(quantize_features(X, FeatureSpec.from_config()))
    return {
        "float32": classification_report(y, pf, names),
        "int8": classification_report(y, cls, names),
    }, (pf, cls, conf, probs, logits)


def benchmark_and_select(run_dir: Path | None = None, export: bool = True) -> dict:
    cfg = load_config()
    names = class_names(cfg)
    other = other_class_index(cfg)
    run_dir = Path(run_dir or latest_run())
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    df, manifest = load_processed(run["dataset_version"])
    split = Split(**run["split"])
    assert_no_leakage(split, df)
    spec = FeatureSpec.from_config(cfg)
    Xtr, ytr, _ = arrays(df, split.train, cfg)
    Xva, yva, _ = arrays(df, split.val, cfg)
    Xte, yte, te_meta = arrays(df, split.test, cfg)
    rng = np.random.default_rng(cfg["training"]["seed"])
    n_cal = min(len(Xtr), cfg["quantization"]["calibration_samples"])
    X_cal = Xtr[rng.choice(len(Xtr), n_cal, replace=False)]   # calibration : entraînement uniquement

    bench = {}
    qms = {}
    for arch in [a for a in ARCHITECTURES if (run_dir / a).exists()]:
        w = load_float_weights(run_dir / arch)
        qm = quantize_model(arch, w, X_cal, spec.input_scale, names)
        qms[arch] = (w, qm)
        val, _ = _eval_arch(w, qm, Xva, yva, names)
        r = run["results"][arch]
        drop = 100 * (val["float32"]["accuracy"] - val["int8"]["accuracy"])
        cv = r.get("cv_macro_f1_mean")
        bench[arch] = {
            "params": qm.n_params, "macs": qm.n_macs, "flash_param_bytes": qm.flash_bytes()["total"],
            "val": val, "val_drop_pts": float(drop), "cv_macro_f1_mean": cv,
            "cv_macro_f1_std": r.get("cv_macro_f1_std"),
            "selection_score": float(np.mean([val["int8"]["macro_f1"]] + ([cv] if cv is not None else []))),
            "best_hparams": r["best_hparams"], "epochs": r["epochs"],
        }

    max_drop = cfg["quantization"]["max_accuracy_drop_pts"]
    eligible = {a: b for a, b in bench.items() if b["val_drop_pts"] <= max_drop} or bench
    best = max(b["selection_score"] for b in eligible.values())
    chosen = min((a for a, b in eligible.items() if b["selection_score"] >= best - 0.01),
                 key=lambda a: bench[a]["macs"])

    w, qm = qms[chosen]
    _, (_, cls_va, conf_va, _, _) = _eval_arch(w, qm, Xva, yva, names)
    thr, curve = tune_threshold(yva, cls_va, conf_va, other)
    qm.threshold_u8 = int(thr)

    # ------------------- TEST (rapport uniquement : aucun choix n'est fait ici) -------------------
    test = {}
    for arch, (wa, qa) in qms.items():
        t, (pf, cls, conf, probs, logits) = _eval_arch(wa, qa, Xte, yte, names)
        t["drop_pts"] = 100 * (t["float32"]["accuracy"] - t["int8"]["accuracy"])
        t["critical_pairs_int8"] = pair_confusions(np.array(t["int8"]["confusion"]), names, CRITICAL_PAIRS)
        if arch == chosen:
            t["command_outcomes_int8"] = command_outcomes(yte, cls, conf, thr, other)
            per_p, per_cond = {}, {}
            for p in sorted(te_meta["participant"].unique()):
                m = (te_meta["participant"] == p).to_numpy()
                per_p[p] = classification_report(yte[m], cls[m], names)["accuracy"]
            for col in ["hand", "distance", "eclairage", "fond", "gants"]:
                for v in sorted(te_meta[col].unique()):
                    m = (te_meta[col] == v).to_numpy()
                    per_cond[f"{col}={v}"] = {"n": int(m.sum()),
                                              "accuracy": float(np.mean(cls[m] == yte[m]))}
            t["per_participant_int8"] = per_p
            t["per_condition_int8"] = per_cond
            ok = cls == yte
            t["confidence_int8"] = {
                "correct_mean": float(conf[ok].mean()) if ok.any() else None,
                "wrong_mean": float(conf[~ok].mean()) if (~ok).any() else None,
                "hist_correct": np.histogram(conf[ok], bins=16, range=(0, 256))[0].tolist(),
                "hist_wrong": np.histogram(conf[~ok], bins=16, range=(0, 256))[0].tolist(),
            }
            errors = []
            for i in np.where(~ok)[0][:40]:
                errors.append({"participant": te_meta.loc[i, "participant"], "true": names[yte[i]],
                               "pred": names[cls[i]], "conf_u8": int(conf[i]),
                               **{c: te_meta.loc[i, c] for c in ["hand", "distance", "eclairage", "fond"]}})
            t["error_examples"] = errors
        test[arch] = t

    report = {
        "run_id": run["run_id"], "dataset_version": run["dataset_version"],
        "synthetic": manifest["contains_synthetic"], "real": manifest["contains_real"],
        "split": run["split"], "selection_rule": "plus simple à ≤1 pt du meilleur macro-F1 int8 (val+CV), "
                                                 "perte int8 ≤ 2 pts", "selected": chosen,
        "threshold_u8": int(thr), "threshold_curve_val": curve, "benchmark_val": bench, "test": test,
        "histories": {a: json.loads((run_dir / a / "history.json").read_text(encoding="utf-8")) for a in qms},
        "model_id": f"0x{qm.model_id():08X}",
    }
    out = REPO_ROOT / "reports" / "benchmark.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    SELECTED.mkdir(parents=True, exist_ok=True)
    qm.save(SELECTED / "model_int8")
    np.savez(SELECTED / "float_weights.npz", **{f"W{k}": W for k, (W, _, _) in enumerate(w)},
             **{f"b{k}": b for k, (_, b, _) in enumerate(w)}, relu=np.array([r for _, _, r in w]))
    # jeu de parité (≥ 200 exemples) : entrées int8 de validation + test, figé pour les tests C/Python
    Xp = np.concatenate([Xva, Xte])
    np.save(SELECTED / "parity_inputs_int8.npy", quantize_features(Xp, spec))
    info = {"run_id": run["run_id"], "dataset_version": run["dataset_version"],
            "synthetic": manifest["contains_synthetic"], "selected": chosen}
    sel_info = {**info, "threshold_u8": int(thr), "model_id": f"0x{qm.model_id():08X}"}
    (SELECTED / "selected.json").write_text(json.dumps(sel_info, indent=2), encoding="utf-8")
    if export:
        export_headers(qm, info, pick_test_vectors(qm, Xva, yva, spec))
    return report


def pick_test_vectors(qm: QuantizedModel, X, y, spec) -> list:
    """Un exemple de validation par classe, correctement classé par le modèle int8, confiance max."""
    xq = quantize_features(X, spec)
    cls, conf, _, _ = qm.predict_q(xq)
    out = []
    for c in range(7):
        idx = np.where((y == c) & (cls == c))[0]
        if len(idx) == 0:
            idx = np.where(y == c)[0]
        i = idx[np.argmax(conf[idx])]
        out.append((xq[i], int(cls[i]), int(conf[i])))
    return out


def load_selected() -> QuantizedModel:
    return QuantizedModel.load(SELECTED / "model_int8")
