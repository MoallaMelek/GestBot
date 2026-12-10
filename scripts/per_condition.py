#!/usr/bin/env python3
# ruff: noqa: E402, E501
"""Exactitude int8 par condition (éclairage × fond, main, gants, distance) sur le jeu de stress synthétique
(20 participants nouveaux, plan de conditions équilibré v2). Sortie : reports/benchmark_v2/per_condition.json."""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment_benchmark as eb
from gestbot.features import quantize_features

sys.stdout.reconfigure(encoding="utf-8")
stress = eb.synthetic("stress_20", n_participants=20, seed=1000)
X, y, _ = eb.xy(stress)
tr = pickle.loads((eb.WORK / "trained.pkl").read_bytes())
out = {"data": "SYNTHETIC stress 20 participants", "models": {}}
for name, m in [("REF_v1_B", eb.reference_v1()), ("SYN_A3+REAL_B", tr["SYN_A3+REAL_B"])]:
    cls = np.asarray(m["qm"].predict_q(quantize_features(X, eb.SPEC))[0])
    ok = cls == y
    res = {}
    for cols in (["eclairage", "fond"], ["hand"], ["gants"], ["distance"]):
        g = stress.groupby(cols).indices
        res[" × ".join(cols)] = {" / ".join(map(str, k if isinstance(k, tuple) else (k,))): {"acc": float(ok[v].mean()), "n": int(len(v))} for k, v in g.items()}
    out["models"][name] = res
    print(name, json.dumps(res, ensure_ascii=False))
(eb.OUT / "per_condition.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
