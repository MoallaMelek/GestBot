#!/usr/bin/env python3
# ruff: noqa: E501
"""Compromis O5 / taux de réussite / latence en fonction du seuil, pour la référence et le candidat.

Le seuil est CHOISI sur les graines de réglage (101–105) : minimum de fausses commandes sous les contraintes
succès ≥ succès(référence, seuil de validation) − 2 pts et latence p95 ≤ 400 ms (O2) ; il est ENSUITE
rapporté sur les graines de test (201–210). Sortie : reports/benchmark_v2/o5_tradeoff.{json,png}.
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment_benchmark as eb  # noqa: E402

THRS = list(range(150, 251, 10)) + [168, 222]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    trained = pickle.loads((eb.WORK / "trained.pkl").read_bytes())
    models = {"REF_v1_B": eb.reference_v1(), "SYN_A3+REAL_B": trained["SYN_A3+REAL_B"]}
    out = {"tune_seeds": eb.TUNE_SEEDS, "test_seeds": eb.TEST_SEEDS, "models": {}}
    for name, m in models.items():
        gen = eb.WORK / "gen" / name
        tune = eb.o5_logs(name, m, gen, eb.TUNE_SEEDS)
        test = eb.o5_logs(name, m, gen, eb.TEST_SEEDS)
        rows = []
        for t in sorted(set(THRS)):
            a, b = eb.replay_stats(tune, {"threshold": t}), eb.replay_stats(test, {"threshold": t})
            rows.append({"threshold": t, "tune": {k: a[k] for k in ("false_per_10min_mean", "success_mean", "latency_p95_ms")},
                         "test": {k: b[k] for k in ("false_per_10min_mean", "false_per_10min_ci95", "success_mean", "latency_p50_ms", "latency_p95_ms")}})
            print(name, t, rows[-1]["tune"], {k: rows[-1]["test"][k] for k in ("false_per_10min_mean", "success_mean", "latency_p95_ms")}, flush=True)
        out["models"][name] = {"val_threshold": m["threshold"], "curve": rows}
    ref_succ = next(r for r in out["models"]["REF_v1_B"]["curve"] if r["threshold"] == 168)["tune"]["success_mean"]
    for name, d in out["models"].items():
        ok = [r for r in d["curve"] if r["tune"]["success_mean"] >= ref_succ - 0.02 and r["tune"]["latency_p95_ms"] <= 400]
        best = min(ok, key=lambda r: (r["tune"]["false_per_10min_mean"], r["tune"]["latency_p95_ms"])) if ok else None
        d["chosen_on_tuning"] = best
        print("choix", name, best and best["threshold"], best and best["test"])
    (eb.OUT / "o5_tradeoff.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    for name, col in [("REF_v1_B", "#7a8ca8"), ("SYN_A3+REAL_B", "#c0703a")]:
        c = [r for r in out["models"][name]["curve"] if r["threshold"] % 10 == 0]
        axs[0].plot([r["test"]["latency_p95_ms"] for r in c], [r["test"]["false_per_10min_mean"] for r in c], "o-", color=col, label=name)
        axs[1].plot([100 * r["test"]["success_mean"] for r in c], [r["test"]["false_per_10min_mean"] for r in c], "o-", color=col, label=name)
        for r in c[::2]:
            axs[0].annotate(str(r["threshold"]), (r["test"]["latency_p95_ms"], r["test"]["false_per_10min_mean"]), fontsize=7)
    for ax in axs:
        ax.axhline(2, ls="--", color="k", lw=1)
        ax.set_ylabel("fausses commandes / 10 min (graines de test)")
        ax.legend(fontsize=8)
    axs[0].axvline(400, ls=":", color="k", lw=1)
    axs[0].set_xlabel("latence p95 simulée (ms) — pointillé : O2 = 400 ms")
    axs[1].set_xlabel("commandes atteintes (%)")
    fig.suptitle("Compromis seuil de confiance : fausses commandes / latence / réussite (SIL, synthétique)", fontsize=10)
    fig.tight_layout()
    fig.savefig(eb.OUT / "o5_tradeoff.png", dpi=150)


if __name__ == "__main__":
    main()
