#!/usr/bin/env python3
"""Expérience contrôlée : effet d'une classe AUTRE plus riche sur les fausses commandes (O5).

Même générateur, mêmes participants, même découpage, même modèle (B), mêmes hyperparamètres,
même règle de seuil (validation) — seul change le nombre d'exemples AUTRE par participant.
Mesures : rappel AUTRE et AUTRE→valide sur le test, essai continu de 10 min (participants de test)
exécuté par le cœur C. Données SYNTHÉTIQUES : l'expérience oriente le protocole de collecte, elle
ne prouve rien sur des personnes réelles.

Usage : python scripts/experiment_autre.py [--factors 1 3]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> None:
    import numpy as np

    from gestbot.config import class_names, load_config, other_class_index
    from gestbot.data.build_synthetic import build
    from gestbot.evaluation.metrics import classification_report, pair_confusions, tune_threshold
    from gestbot.features import FeatureSpec, quantize_features
    from gestbot.preprocessing.dataset import load_raw, process
    from gestbot.preprocessing.split import arrays, make_split
    from gestbot.quantization.export import export_headers
    from gestbot.quantization.int8 import quantize_model
    from gestbot.simulation.native import build_shared, load_library
    from gestbot.simulation.scenario import run_scenario
    from gestbot.training.models import dense_weights
    from gestbot.training.select import pick_test_vectors
    from gestbot.training.train import augment, fit_one

    ap = argparse.ArgumentParser()
    ap.add_argument("--factors", nargs="+", type=int, default=[1, 3])
    ap.add_argument("--arch", default="B_mlp8")
    ap.add_argument("--eval-on", default="val", choices=["val", "test"],
                    help="participants du flux 10 min : val (décision) ou test (rapport final uniquement)")
    a = ap.parse_args()
    cfg = load_config()
    names, other = class_names(cfg), other_class_index(cfg)
    spec = FeatureSpec.from_config(cfg)
    main_run = json.loads((ROOT / "models/selected/selected.json").read_text(encoding="utf-8"))["run_id"]
    run = json.loads((ROOT / "experiments" / main_run / "run.json").read_text(encoding="utf-8"))
    hp = run["results"][a.arch]["best_hparams"]
    out = {"data": "SYNTHETIC", "arch": a.arch, "hparams": hp, "stream_participants": a.eval_on, "results": {}}
    for f in a.factors:
        with tempfile.TemporaryDirectory() as td:
            raw = build(Path(td) / "raw", other_factor=f)
            df, _ = process(load_raw(sorted(raw.glob("*/*.csv"))), spec)
            split = make_split(df, cfg)
            Xtr, ytr, _ = arrays(df, split.train, cfg)
            Xva, yva, _ = arrays(df, split.val, cfg)
            Xte, yte, _ = arrays(df, split.test, cfg)
            Xa, ya = augment(Xtr, ytr, cfg, spec.clip, cfg["training"]["seed"])
            m, _ = fit_one(a.arch, Xa, ya, Xva, yva, hp["lr"], hp["l2"], cfg, cfg["training"]["seed"])
            qm = quantize_model(a.arch, dense_weights(m), Xtr[:2000], spec.input_scale, names)
            cls_va, conf_va, _, _ = qm.predict_q(quantize_features(Xva, spec))
            thr, _ = tune_threshold(yva, cls_va, conf_va, other)
            qm.threshold_u8 = thr
            cls_te, _, _, _ = qm.predict_q(quantize_features(Xte, spec))
            rep = classification_report(yte, cls_te, names)
            gen = Path(td) / "gen"
            export_headers(qm, {"run_id": f"exp-autre-x{f}", "synthetic": True}, pick_test_vectors(qm, Xva, yva, spec),
                           out_dir=gen)
            lib = load_library(build_shared(gen_dir=gen))
            sc = run_scenario(split.val if a.eval_on == "val" else split.test, 600.0, lib=lib, seed=101)
            out["results"][f"autre_x{f}"] = {
                "n_train": int(len(Xtr)), "threshold_u8": int(thr), "test_accuracy_int8": rep["accuracy"],
                "test_macro_f1_int8": rep["macro_f1"], "recall_AUTRE": rep["per_class"]["AUTRE"]["recall"],
                "pairs": pair_confusions(np.array(rep["confusion"]), names, [("AUTRE", "VALIDES")]),
                f"{a.eval_on}_stream_false_actions_10min": sc["false_actions"],
                f"{a.eval_on}_stream_reached": f"{sc['reached_commands']}/{sc['expected_commands']}",
            }
            print(f, out["results"][f"autre_x{f}"], flush=True)
    p = ROOT / "reports" / f"experiment_autre_{a.eval_on}.json"
    p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(p)


if __name__ == "__main__":
    main()
