#!/usr/bin/env python3
"""Banc d'essai v2 : régimes d'entraînement × modèles A/B/C, évaluations séparées par nature de
données, budgets AVR mesurés (simavr) et objectif O5 (fausses commandes / 10 min).

Protocole (aucune décision n'utilise un jeu de test) :
* données synthétiques v2 (plan de conditions équilibré) : 10 participants, découpage 7/1/2 par personne ;
* « stress » synthétique : 20 participants NOUVEAUX (graine distincte), jamais vus ;
* HaGRIDv2 réel (`scripts/import_hagrid.py`) : train / val / test disjoints par personne, 5 classes
  (GAUCHE / DROITE absentes) — évaluation sur personnes réelles, pas sur NOS participants ;
* hyperparamètres et seuil choisis sur la VALIDATION du régime ; règles de décision O5 choisies sur les
  graines de scénario de réglage (101–105), rapportées sur les graines de test (201–210).

Sortie : reports/benchmark_v2/{benchmark.json, o5.json, *.png} ; modèles dans build/bench/models/.
Nécessite TensorFlow, un compilateur C, avr-gcc + simavr (image Docker / CI Linux).
"""
from __future__ import annotations

import itertools
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from gestbot.config import class_names, classes, load_config  # noqa: E402
from gestbot.evaluation.metrics import command_outcomes, confusion, tune_threshold  # noqa: E402
from gestbot.features import FeatureSpec, quantize_features  # noqa: E402
from gestbot.quantization.int8 import QuantizedModel, float_forward, quantize_model  # noqa: E402

OUT = ROOT / "reports" / ("benchmark_v2_smoke" if "--smoke" in sys.argv else "benchmark_v2")
WORK = ROOT / "build" / "bench"
CFG = load_config()
NAMES = class_names(CFG)
OTHER = NAMES.index("AUTRE")
SPEC = FeatureSpec.from_config(CFG)
TUNE_SEEDS = [101, 102, 103, 104, 105]
TEST_SEEDS = [201, 202, 203, 204, 205, 206, 207, 208, 209, 210]
QUICK = "--quick" in sys.argv
SMOKE = "--smoke" in sys.argv          # référence seule, scénarios courts : test de la chaîne


# ------------------------------------------------------------------------------------ données
def processed_from_dir(d: Path):
    from gestbot.preprocessing.dataset import load_raw, process
    df, info = process(load_raw(sorted(Path(d).rglob("*.csv"))), SPEC)
    return df, info


def synthetic(name: str, n_participants: int = 10, seed: int = 7, other_factor: int = 1):
    from gestbot.data.build_synthetic import build
    d = WORK / "data" / name
    if not d.exists():
        build(out_dir=d, n_participants=n_participants, seed=seed, other_factor=other_factor)
    return processed_from_dir(d)[0]


def hagrid():
    import pandas as pd

    from gestbot.preprocessing.dataset import process
    base = ROOT / "data" / "external" / "hagrid"
    if not (base / "train.csv").exists():
        return None
    out = {}
    for s in ("train", "val", "test"):
        raw = pd.read_csv(base / f"{s}.csv")
        df, _ = process(raw, SPEC)
        df = df.merge(raw[["sample_id", "hagrid_gesture"]], on="sample_id", how="left")
        out[s] = df
    return out


def xy(df):
    from gestbot.data.schema import FEATURE_COLUMNS
    return (df[FEATURE_COLUMNS].to_numpy(np.float32), df["label"].map({n: i for i, n in enumerate(NAMES)})
            .to_numpy(np.int64), df["participant"].to_numpy())


# ------------------------------------------------------------------------------------ modèles
def train(arch: str, Xtr, ytr, Xva, yva, seed: int = 42) -> dict:
    from gestbot.training.models import dense_weights
    from gestbot.training.train import _macro_f1, augment, fit_one
    cfg = json.loads(json.dumps(CFG))
    if QUICK:
        cfg["training"]["epochs"] = 40
    clip = float(cfg["features"]["clip"])
    Xa, ya = augment(Xtr, ytr, cfg, clip, seed)
    best = None
    for lr, l2 in itertools.product(cfg["training"]["learning_rates"], cfg["training"]["l2"]):
        m, hist = fit_one(arch, Xa, ya, Xva, yva, lr, l2, cfg, seed)
        f1 = _macro_f1(yva, np.argmax(m.predict(Xva, verbose=0), axis=1))
        if best is None or f1 > best["f1"] + 1e-9:
            best = {"f1": f1, "lr": lr, "l2": l2, "weights": dense_weights(m), "epochs": len(hist["loss"])}
    qm = quantize_model(arch, best["weights"], Xtr, SPEC.input_scale, NAMES)
    cls, conf, *_ = qm.predict_q(quantize_features(Xva, SPEC))
    thr, _ = tune_threshold(yva, cls, conf, OTHER)
    qm.threshold_u8 = int(thr)
    return {"arch": arch, "weights": best["weights"], "qm": qm, "threshold": int(thr),
            "hparams": {"lr": best["lr"], "l2": best["l2"], "epochs": best["epochs"]}, "val_macro_f1": best["f1"]}


def reference_v1() -> dict:
    sel = ROOT / "models" / "selected"
    qm = QuantizedModel.load(sel / "model_int8")
    z = np.load(sel / "float_weights.npz")
    n = len([k for k in z.files if k.startswith("W")])
    ws = [(z[f"W{k}"], z[f"b{k}"], bool(z["relu"][k])) for k in range(n)]
    return {"arch": qm.arch, "weights": ws, "qm": qm, "threshold": int(qm.threshold_u8), "hparams": None,
            "val_macro_f1": None}


# ------------------------------------------------------------------------------------ métriques
def macro_f1(y, p, present):
    f = []
    for c in present:
        tp, fp, fn = np.sum((p == c) & (y == c)), np.sum((p == c) & (y != c)), np.sum((p != c) & (y == c))
        f.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return float(np.mean(f))


def per_class(y, p, present):
    out = {}
    for c in present:
        tp, fp, fn = np.sum((p == c) & (y == c)), np.sum((p == c) & (y != c)), np.sum((p != c) & (y == c))
        out[NAMES[c]] = {"precision": float(tp / (tp + fp)) if tp + fp else 0.0,
                         "recall": float(tp / (tp + fn)) if tp + fn else 0.0, "support": int(np.sum(y == c))}
    return out


def ece(conf_u8, correct, bins: int = 10) -> float:
    c = np.asarray(conf_u8, float) / 255.0
    e, edges = 0.0, np.linspace(0, 1, bins + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (c > lo) & (c <= hi) if lo > 0 else (c >= lo) & (c <= hi)
        if m.any():
            e += m.mean() * abs(c[m].mean() - correct[m].mean())
    return float(e)


def cluster_ci(correct, groups, n_boot: int = 1000, seed: int = 0):
    """IC 95 % de l'exactitude par bootstrap sur les PERSONNES (les exemples d'une personne sont corrélés)."""
    rng = np.random.default_rng(seed)
    ug = np.unique(groups)
    by = {g: correct[groups == g] for g in ug}
    stats = []
    for _ in range(n_boot):
        pick = rng.choice(ug, len(ug), replace=True)
        v = np.concatenate([by[g] for g in pick])
        stats.append(v.mean())
    return [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))]


def evaluate(model: dict, X, y, groups) -> dict:
    present = sorted(set(int(v) for v in np.unique(y)))
    pf = np.argmax(float_forward(model["weights"], X), axis=1)
    cls, conf, probs, _ = model["qm"].predict_q(quantize_features(X, SPEC))
    cls = np.asarray(cls)
    ok = (cls == y).astype(float)
    oc = command_outcomes(y, cls, conf, model["threshold"], OTHER)
    return {
        "n": int(len(y)), "persons": int(len(np.unique(groups))),
        "acc_float32": float(np.mean(pf == y)), "acc_int8": float(ok.mean()),
        "acc_int8_ci95_persons": cluster_ci(ok, groups),
        "macro_f1_float32": macro_f1(y, pf, present), "macro_f1_int8": macro_f1(y, cls, present),
        "quant_drop_pts": float(100 * (np.mean(pf == y) - ok.mean())),
        "per_class_int8": per_class(y, cls, present),
        "confusion_int8": confusion(y, cls, 7).tolist(),
        "autre_recall": float(np.mean(cls[y == OTHER] == OTHER)) if (y == OTHER).any() else None,
        "autre_accepted_as_command": oc["wrong_command_on_other"],
        "correct_command_rate_on_valid": oc["correct_command_rate_on_valid"],
        "ece_int8": ece(conf, ok), "mean_conf_int8": float(np.mean(conf) / 255),
        "present_classes": [NAMES[c] for c in present],
        "restricted5": restricted5(model, X, y, groups),
    }


FIVE = [NAMES.index(n) for n in ("MAIN_OUVERTE", "POING_FERME", "SIGNE_V", "POUCE_LEVE", "AUTRE")]


def restricted5(model: dict, X, y, groups) -> dict:
    """Protocole commun 5 classes (celles de HaGRID) : exemples GAUCHE/DROITE retirés et décision = argmax
    restreint aux 5 classes. Seule base de comparaison équitable entre un modèle entraîné sur 5 classes
    (régime REAL) et les modèles 7 classes."""
    keep = np.isin(y, FIVE)
    X, y, groups = X[keep], y[keep], groups[keep]
    lf = float_forward(model["weights"], X)[:, FIVE]
    pf = np.asarray(FIVE)[np.argmax(lf, axis=1)]
    _, _, probs, _ = model["qm"].predict_q(quantize_features(X, SPEC))
    pq = np.asarray(FIVE)[np.argmax(np.asarray(probs)[:, FIVE], axis=1)]
    ok = (pq == y).astype(float)
    return {"n": int(len(y)), "acc_float32": float(np.mean(pf == y)), "acc_int8": float(ok.mean()),
            "acc_int8_ci95_persons": cluster_ci(ok, groups), "macro_f1_int8": macro_f1(y, pq, FIVE),
            "per_class_int8": per_class(y, pq, FIVE), "confusion_int8_5x5": [
                [int(np.sum((y == a) & (pq == b))) for b in FIVE] for a in FIVE]}


# ------------------------------------------------------------------------------------ AVR
def export_gen(name: str, model: dict) -> Path:
    from gestbot.quantization.export import export_headers
    gen = WORK / "gen" / name
    X = np.load(ROOT / "models" / "selected" / "parity_inputs_int8.npy")[:7]
    cls, conf, *_ = model["qm"].predict_q(X)
    export_headers(model["qm"], {"run_id": f"bench-{name}", "dataset_version": name, "synthetic": True},
                   [(x, int(c), int(p)) for x, c, p in zip(X, cls, conf)], gen)
    return gen


def avr_measure(gen: Path, qm) -> dict:
    import gestbot.firmware_build as fb
    from gestbot.communication.protocol import FrameParser, Result, decode_device_frame, encode_features
    old = fb.GEN
    fb.GEN = gen
    try:
        sizes = fb.build_avr("default")
        X = np.load(ROOT / "models" / "selected" / "parity_inputs_int8.npy")[:200]
        sched = [(50 + 30 * i, encode_features(i & 0xFF, x)) for i, x in enumerate(X)]
        sim = fb.run_avr_sim(sched, sizes=sizes, extra_ms=100)
        res = [m for m in (decode_device_frame(f) for f in FrameParser().feed(sim["tx"])) if isinstance(m, Result)]
        us = [r.inference_us for r in res]
        rep = fb.budget_report(sizes, sim["stats"], us, None)
        cls = np.asarray(qm.predict_q(X)[0])
        return {"flash_bytes_arduino_estimate": rep["flash_bytes_arduino_estimate"],
                "ram_total_arduino_estimate": rep["ram_total_arduino_estimate"],
                "stack_bytes_simavr_measured": rep["stack_bytes_simavr_measured"],
                "inference_ms_max_simavr": max(us) / 1000, "inference_ms_p50_simavr": float(np.median(us)) / 1000,
                "avr_vs_python_class_mismatch": int(sum(int(r.cls != cls[k]) for k, r in enumerate(res))),
                "n": len(res)}
    finally:
        fb.GEN = old


# ------------------------------------------------------------------------------------ O5
def o5_logs(name: str, model: dict, gen: Path, seeds) -> dict:
    from gestbot.simulation.native import build_shared, load_library
    from gestbot.simulation.scenario import run_scenario
    from gestbot.simulation.virtual_arduino import VirtualArduino
    lib = load_library(build_shared(gen_dir=gen))
    dur = 60.0 if SMOKE else 120.0 if QUICK else 600.0
    out = {}
    for s in seeds:
        r = run_scenario(seed=s, duration_s=dur, threshold=model["threshold"], record_frames=True,
                         device_factory=lambda clock: VirtualArduino(clock=clock, lib=lib))
        out[s] = r
    return out


def replay_stats(logs: dict, rule: dict) -> dict:
    from gestbot.simulation.scenario import analyse, replay_decisions
    cl = {c.name: c for c in classes(CFG)}
    masks = [c.led_mask for c in cl.values()]
    fa, succ, p95, p50, variants = [], [], [], [], {}
    for r in logs.values():
        ev = replay_decisions(r["frame_log"], other_idx=OTHER, led_masks=masks, **rule)
        a = analyse(r["timeline"], ev, r["duration_s"], cl)
        fa.append(a["false_actions_per_10min"])
        succ.append(a["command_success_rate"])
        p50.append(a["latency_ms_from_segment_start"]["p50"] or 0)
        p95.append(a["latency_ms_from_segment_start"]["p95"] or 0)
        for k, v in a["false_actions_by_variant"].items():
            variants[k] = variants.get(k, 0) + v
    fa = np.array(fa)
    half = 2.262 * fa.std(ddof=1) / np.sqrt(len(fa)) if len(fa) > 1 else 0.0   # t(0,975 ; 9 ddl)
    return {"false_per_10min_mean": float(fa.mean()), "false_per_10min_ci95": [float(fa.mean() - half),
                                                                               float(fa.mean() + half)],
            "false_per_10min_max": float(fa.max()), "false_per_10min_by_seed": fa.tolist(),
            "success_mean": float(np.mean(succ)), "latency_p50_ms": float(np.mean(p50)),
            "latency_p95_ms": float(np.mean(p95)), "false_by_variant": variants}


def rule_grid(thr0: int):
    thrs = sorted({thr0, *range(150, 251, 15)})
    for t in thrs:
        for om in (None, 24, 48, 80, 128):
            for mg in (None, 48, 96):
                yield {"threshold": t, "other_max": om, "margin": mg}
    for t in thrs:
        yield {"threshold": t, "confirmations": 3}       # référence : hors cahier des charges (2 imposées)


def choose_rule(tune_logs: dict, thr0: int) -> tuple[dict, dict, list]:
    base = replay_stats(tune_logs, {"threshold": thr0})
    table = []
    for rule in rule_grid(thr0):
        st = replay_stats(tune_logs, rule)
        table.append({"rule": rule, **{k: st[k] for k in ("false_per_10min_mean", "success_mean",
                                                            "latency_p95_ms")}})
    feasible = [r for r in table if r["rule"].get("confirmations", 2) == 2
                and r["success_mean"] >= base["success_mean"] - 0.02 and r["latency_p95_ms"] <= 400]
    best = min(feasible, key=lambda r: (r["false_per_10min_mean"], -r["success_mean"], r["latency_p95_ms"]))
    return best["rule"], base, table


# ------------------------------------------------------------------------------------ principal
def main() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    from gestbot.preprocessing.split import make_split
    syn1 = synthetic("syn_v2")
    syn3 = synthetic("syn_v2_autre3", other_factor=3)
    stress = synthetic("stress_20", n_participants=20, seed=1000)
    hag = hagrid()
    sp1, sp3 = make_split(syn1, CFG), make_split(syn3, CFG)
    assert sp1.test == sp3.test and sp1.val == sp3.val
    sets = {"synth_test": xy(syn1[syn1.participant.isin(sp1.test)]), "synth_stress_20": xy(stress)}
    if hag:
        sets["hagrid_test_reel"] = xy(hag["test"])
    regimes = {
        "SYN": (xy(syn1[syn1.participant.isin(sp1.train)]), xy(syn1[syn1.participant.isin(sp1.val)])),
        "SYN_A3": (xy(syn3[syn3.participant.isin(sp3.train)]), xy(syn3[syn3.participant.isin(sp3.val)])),
    }
    if hag:
        regimes["REAL"] = (xy(hag["train"]), xy(hag["val"]))
        tr = [np.concatenate([a, b]) for a, b in zip(regimes["SYN_A3"][0], regimes["REAL"][0])]
        va = [np.concatenate([a, b]) for a, b in zip(regimes["SYN_A3"][1], regimes["REAL"][1])]
        regimes["SYN_A3+REAL"] = (tuple(tr), tuple(va))
    import pickle
    models = {"REF_v1_B": reference_v1()}
    archs = ["A_logreg", "B_mlp8", "C_mlp16_8"]
    cache = WORK / ("trained_quick.pkl" if QUICK else "trained.pkl")
    trained = pickle.loads(cache.read_bytes()) if cache.exists() else {}
    for rg, ((Xtr, ytr, _), (Xva, yva, _)) in ({} if SMOKE else regimes).items():
        for arch in archs:
            key = f"{rg}_{arch[0]}"
            if key not in trained:
                print(f"[{time.time() - t0:6.0f}s] entraînement {rg} / {arch} ({len(ytr)} ex.)", flush=True)
                trained[key] = train(arch, Xtr, ytr, Xva, yva)
                cache.write_bytes(pickle.dumps(trained))
            models[key] = trained[key]
    bench = {"protocol": __doc__, "data": {k: {"n": int(len(v[1])), "persons": int(len(np.unique(v[2])))}
                                          for k, v in sets.items()},
             "split_synth": sp1.as_dict(), "models": {}}
    for name, m in models.items():
        qm = m["qm"]
        row = {"arch": m["arch"], "params": int(qm.n_params), "macs": int(qm.n_macs),
               "flash_param_bytes": qm.flash_bytes(), "threshold_u8": m["threshold"], "hparams": m["hparams"],
               "val_macro_f1": m["val_macro_f1"], "eval": {}}
        for sname, (X, y, g) in sets.items():
            row["eval"][sname] = evaluate(m, X, y, g)
        gen = export_gen(name, m)
        try:
            row["avr"] = avr_measure(gen, qm)
        except Exception as e:  # noqa: BLE001
            row["avr"] = {"error": str(e)[:300]}
        bench["models"][name] = row
        d = WORK / "models" / name
        d.mkdir(parents=True, exist_ok=True)
        qm.save(d / "model_int8")
        np.savez(d / "float_weights.npz", **{f"W{k}": W for k, (W, _, _) in enumerate(m["weights"])},
                 **{f"b{k}": b for k, (_, b, _) in enumerate(m["weights"])},
                 relu=np.array([r for _, _, r in m["weights"]]))
        print(f"[{time.time() - t0:6.0f}s] {name}: " + " | ".join(
            f"{s} {row['eval'][s]['acc_int8'] * 100:.1f}%" for s in sets), flush=True)
    (OUT / "benchmark.json").write_text(json.dumps(bench, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- O5 : modèles B (embarquables tels quels) de chaque régime + référence
    o5 = {"tune_seeds": TUNE_SEEDS, "test_seeds": TEST_SEEDS, "candidates": {}}
    tune_seeds, test_seeds = (TUNE_SEEDS[:2], TEST_SEEDS[:2]) if SMOKE else (TUNE_SEEDS, TEST_SEEDS)
    for name in [n for n in models if n.endswith("_B")]:
        m = models[name]
        gen = WORK / "gen" / name
        print(f"[{time.time() - t0:6.0f}s] O5 {name}", flush=True)
        tune = o5_logs(name, m, gen, tune_seeds)
        rule, base_tune, table = choose_rule(tune, m["threshold"])
        test = o5_logs(name, m, gen, test_seeds)
        thr_only = min((r for r in table if r["rule"].get("other_max") is None and r["rule"].get("margin") is None
                        and r["rule"].get("confirmations", 2) == 2
                        and r["success_mean"] >= base_tune["success_mean"] - 0.02 and r["latency_p95_ms"] <= 400),
                       key=lambda r: (r["false_per_10min_mean"], -r["success_mean"]))["rule"]
        o5["candidates"][name] = {
            "threshold_val": m["threshold"],
            "baseline_test": replay_stats(test, {"threshold": m["threshold"]}),
            "threshold_only_rule": thr_only, "threshold_only_test": replay_stats(test, thr_only),
            "chosen_rule": rule, "chosen_test": replay_stats(test, rule),
            "three_confirmations_test": replay_stats(test, {"threshold": m["threshold"], "confirmations": 3}),
            "tuning_table_top": sorted(table, key=lambda r: r["false_per_10min_mean"])[:15],
        }
        c = o5["candidates"][name]
        print(f"   base {c['baseline_test']['false_per_10min_mean']:.1f}/10min "
              f"→ règle {rule} {c['chosen_test']['false_per_10min_mean']:.1f}/10min "
              f"(succès {c['chosen_test']['success_mean'] * 100:.1f} %)", flush=True)
        (OUT / "o5.json").write_text(json.dumps(o5, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"terminé en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
