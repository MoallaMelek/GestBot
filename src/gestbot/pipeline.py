"""Orchestration TinyMLOps : chaque étape est appelable seule ; `run_all` enchaîne tout.

Collecte → Validation → Versionnement → Préparation → Entraînement → Évaluation → Sélection →
Quantification → Export C → Parité → Compilation → Simulation → (Déploiement explicite) → Monitoring
"""
from __future__ import annotations

import json
import time

import numpy as np

from .config import REPO_ROOT, load_config

REPORTS = REPO_ROOT / "reports"


def step(name):
    def deco(fn):
        def wrapper(*a, **k):
            t0 = time.time()
            print(f"▶ {name} …", flush=True)
            out = fn(*a, **k)
            print(f"✔ {name} ({time.time() - t0:.1f} s)", flush=True)
            return out
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


@step("données : génération synthétique (en attendant la collecte réelle)")
def data_synth():
    from .data.build_synthetic import build
    return build()


@step("données : validation + versionnement")
def data_version(sources=None):
    from .preprocessing.dataset import raw_files, version_dataset
    files = raw_files(sources)
    d, man = version_dataset(files)
    print(f"  version {man['version']} — {man['n_samples']} exemples — sources {man['sources']}")
    if man["contains_synthetic"]:
        print("  ⚠ contient des données SYNTHÉTIQUES")
    return man


@step("entraînement A/B/C + recherche d'hyperparamètres + validation croisée par participant")
def train(quick=False):
    from .training.train import run_training
    return run_training(quick=quick)


@step("évaluation, sélection, quantification int8, seuil, export C")
def select():
    from .training.select import benchmark_and_select
    rep = benchmark_and_select()
    print(f"  retenu : {rep['selected']} — seuil {rep['threshold_u8']}/255 — id {rep['model_id']}")
    for a, t in rep["test"].items():
        print(f"  {a:10s} test float32 {100 * t['float32']['accuracy']:.1f} % | int8 "
              f"{100 * t['int8']['accuracy']:.1f} % | écart {t['drop_pts']:+.2f} pts")
    return rep


@step("parité Python int8 ⇄ C int8")
def parity():
    from .simulation.native import c_infer, load_library
    from .training.select import SELECTED, load_selected
    cfg = load_config()
    qm, lib = load_selected(), load_library()
    X = np.load(SELECTED / "parity_inputs_int8.npy")
    cls, conf, probs, logits = qm.predict_q(X)
    dl = dp = mism = 0
    for i, x in enumerate(X):
        lg, pr, c = c_infer(lib, x)
        dl = max(dl, int(np.abs(np.array(lg) - logits[i].astype(int)).max()))
        dp = max(dp, int(np.abs(np.array(pr) - probs[i].astype(int)).max()))
        mism += int(c != cls[i])
    tol = cfg["quantization"]["parity_tolerance"]
    res = {"n": int(len(X)), "max_abs_logit_diff": dl, "max_abs_score_diff": dp, "class_mismatches": mism,
           "tolerance": tol, "ok": len(X) >= cfg["quantization"]["parity_min_samples"] and dl <= tol
           and dp <= tol and mism == 0}
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "parity.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"  {res}")
    if not res["ok"]:
        raise SystemExit("parité C/Python ÉCHOUÉE")
    return res


@step("firmware : synchronisation du sketch Arduino")
def firmware_sync():
    from .firmware_build import sync_sketch
    return sync_sketch()


@step("firmware : compilation AVR + simulation ATmega328P + budgets")
def firmware_budget():
    from .communication.protocol import FrameParser, Result, decode_device_frame, encode_features
    from .firmware_build import arduino_cli, arduino_compile, budget_report, build_avr, run_avr_sim
    from .training.select import SELECTED
    from .firmware_build import export_wokwi
    sizes = build_avr("default")
    export_wokwi(build_avr("wokwi"))
    X = np.load(SELECTED / "parity_inputs_int8.npy")[:200]
    sched = [(50 + 30 * i, encode_features(i & 0xFF, x)) for i, x in enumerate(X)]
    sim = run_avr_sim(sched, sizes=sizes, extra_ms=100)
    res = [m for m in (decode_device_frame(f) for f in FrameParser().feed(sim["tx"])) if isinstance(m, Result)]
    us = [r.inference_us for r in res]
    # la classe calculée par l'ATmega328P simulé doit être celle du modèle Python int8
    from .training.select import load_selected
    cls, _, _, _ = load_selected().predict_q(X)
    _, _, probs, _ = load_selected().predict_q(X)
    mism = sum(int(r.cls != cls[k]) for k, r in enumerate(res))
    score_diff = max(int(abs(int(a) - int(b))) for k, r in enumerate(res) for a, b in zip(r.scores, probs[k]))
    arduino = None
    if arduino_cli():
        try:
            arduino = arduino_compile()
        except Exception as e:  # noqa: BLE001
            arduino = {"error": str(e)}
    rep = budget_report(sizes, sim["stats"], us, arduino)
    rep["avr_sim_results"] = len(res)
    rep["avr_sim_class_mismatches_vs_python"] = mism
    rep["avr_sim_max_score_diff_vs_python"] = score_diff
    rep["static_stack_per_function"] = sizes["stack_usage_static"]["per_function"]
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "firmware_budget.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  Flash ≈ {rep['flash_bytes_arduino_estimate']} o | RAM ≈ {rep['ram_total_arduino_estimate']} o | "
          f"inférence max {max(us) / 1000:.2f} ms (simavr) | pile mesurée {rep['stack_bytes_simavr_measured']} o | "
          f"écarts de classe AVR/Python : {mism}/{len(res)}")
    if not (rep["flash_ok"] and rep["ram_ok"] and rep.get("inference_ok", True)) or mism:
        raise SystemExit("budget embarqué DÉPASSÉ ou divergence AVR/Python")
    return rep


@step("simulation : essai continu de 10 minutes (Software-in-the-Loop)")
def scenario(duration_s: float = 600.0):
    from .simulation.scenario import run_scenario
    from .training.select import SELECTED
    sel = json.loads((SELECTED / "selected.json").read_text(encoding="utf-8"))
    run = json.loads((REPO_ROOT / "experiments" / sel["run_id"] / "run.json").read_text(encoding="utf-8"))
    r = run_scenario(run["split"]["test"], duration_s=duration_s)
    (REPORTS / "scenario_10min.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  fausses actions {r['false_actions']} / {duration_s / 60:.0f} min — commandes atteintes "
          f"{r['reached_commands']}/{r['expected_commands']} — données {r['data']}")
    return r


@step("rapport : figures + resultats.md")
def report():
    from .evaluation.report import build_report
    return build_report()


def run_all(quick: bool = False, skip_data: bool = False) -> None:
    from .firmware_build import sketch_in_sync
    if not skip_data:
        # Données réelles présentes → on n'entraîne QUE sur elles (pas de mélange silencieux).
        if any((REPO_ROOT / "data" / "raw" / "REAL").glob("*/*.csv")):
            data_version(["REAL"])
        else:
            data_synth()
            data_version(["SYNTHETIC"])
    train(quick=quick)
    select()
    parity()
    firmware_sync()
    ok, diffs = sketch_in_sync()
    assert ok, diffs
    firmware_budget()
    scenario(120.0 if quick else 600.0)
    report()
    print("\n✅ pipeline terminé — étape suivante (matériel) : `gestbot firmware upload --port <PORT>`")
