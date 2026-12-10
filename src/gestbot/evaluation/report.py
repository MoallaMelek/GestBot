"""Rapports et figures pour le rapport académique et la soutenance (générés, jamais saisis à la main)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..config import REPO_ROOT

REPORTS = REPO_ROOT / "reports"
FIG = REPORTS / "figures"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False})
    return plt


def _banner(fig, synthetic: bool) -> None:
    if synthetic:
        fig.text(0.5, 0.005, "DONNÉES SYNTHÉTIQUES — validation de la chaîne, pas une performance réelle",
                 ha="center", va="bottom", fontsize=7, color="#b03030")


def plot_confusion(cm, names, title, path, synthetic):
    plt = _plt()
    cm = np.asarray(cm, float)
    norm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
    fig, ax = plt.subplots(figsize=(5.4, 4.6))
    ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(names)):
        for j in range(len(names)):
            if cm[i, j]:
                ax.text(j, i, int(cm[i, j]), ha="center", va="center",
                        color="white" if norm[i, j] > 0.6 else "#222", fontsize=8)
    short = [n.replace("_", "\n") for n in names]
    ax.set_xticks(range(len(names)), short, fontsize=7)
    ax.set_yticks(range(len(names)), short, fontsize=7)
    ax.set_xlabel("prédit")
    ax.set_ylabel("vrai")
    ax.set_title(title)
    _banner(fig, synthetic)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_histories(histories: dict, path, synthetic):
    plt = _plt()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for arch, h in histories.items():
        axes[0].plot(h["loss"], label=f"{arch} train")
        axes[0].plot(h["val_loss"], "--", label=f"{arch} val")
        axes[1].plot(h["val_accuracy"], label=arch)
    axes[0].set_title("Perte (entraînement / validation)")
    axes[0].set_xlabel("époque")
    axes[0].set_yscale("log")
    axes[0].legend(fontsize=6)
    axes[1].set_title("Exactitude de validation")
    axes[1].set_xlabel("époque")
    axes[1].legend(fontsize=7)
    _banner(fig, synthetic)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_model_comparison(rep, path, synthetic):
    plt = _plt()
    archs = list(rep["test"])
    f32 = [rep["test"][a]["float32"]["accuracy"] * 100 for a in archs]
    i8 = [rep["test"][a]["int8"]["accuracy"] * 100 for a in archs]
    macs = [rep["benchmark_val"][a]["macs"] for a in archs]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    x = np.arange(len(archs))
    ax.bar(x - 0.18, f32, 0.36, label="float32", color="#9bb7d4")
    ax.bar(x + 0.18, i8, 0.36, label="int8", color="#2f5d8a")
    for k in range(len(archs)):
        ax.text(x[k], max(f32[k], i8[k]) + 0.4, f"{macs[k]} MAC", ha="center", fontsize=7)
    ax.axhline(90, color="#b03030", ls=":", lw=1, label="cible 90 %")
    ax.set_xticks(x, [a + (" ★" if a == rep["selected"] else "") for a in archs])
    ax.set_ylim(min(f32 + i8) - 8, 101)
    ax.set_ylabel("exactitude test (%)")
    ax.legend(fontsize=7, loc="lower right")
    ax.set_title("Comparaison des modèles (participants jamais vus)")
    _banner(fig, synthetic)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_threshold(curve, thr, path, synthetic):
    plt = _plt()
    t = [c["threshold_u8"] for c in curve]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(t, [c["correct_command_rate_on_valid"] * 100 for c in curve], label="commandes correctes (gestes valides)")
    ax.plot(t, [c["wrong_command_rate"] * 100 for c in curve], label="commandes erronées (tous exemples)")
    ax.axvline(thr, color="#b03030", ls=":", label=f"seuil retenu = {thr}/255")
    ax.set_xlabel("seuil de confiance (probabilité quantifiée 0..255)")
    ax.set_ylabel("%")
    ax.set_title("Réglage du seuil sur la VALIDATION")
    ax.legend(fontsize=7)
    _banner(fig, synthetic)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_confidence(conf, path, synthetic):
    plt = _plt()
    bins = np.arange(0, 257, 16)
    fig, ax = plt.subplots(figsize=(6, 3.0))
    ax.bar(bins[:-1], conf["hist_correct"], 15, align="edge", label="correct", color="#2f8a5d", alpha=0.8)
    ax.bar(bins[:-1], conf["hist_wrong"], 15, align="edge", label="erreur", color="#b03030", alpha=0.8)
    ax.set_yscale("symlog")
    ax.set_xlabel("confiance int8 (0..255)")
    ax.set_title("Distribution de la confiance (test)")
    ax.legend(fontsize=7)
    _banner(fig, synthetic)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _pct(x):
    return "—" if x is None else f"{100 * x:.1f} %"


def build_report() -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    rep = json.loads((REPORTS / "benchmark.json").read_text(encoding="utf-8"))
    syn = rep["synthetic"]
    names = list(next(iter(rep["test"].values()))["int8"]["per_class"].keys())
    sel = rep["selected"]
    for a, t in rep["test"].items():
        plot_confusion(t["int8"]["confusion"], names, f"{a} int8 — test", FIG / f"confusion_{a}_int8.png", syn)
    plot_histories(rep["histories"], FIG / "learning_curves.png", syn)
    plot_model_comparison(rep, FIG / "model_comparison.png", syn)
    plot_threshold(rep["threshold_curve_val"], rep["threshold_u8"], FIG / "threshold_val.png", syn)
    plot_confidence(rep["test"][sel]["confidence_int8"], FIG / "confidence_test.png", syn)

    budget = json.loads((REPORTS / "firmware_budget.json").read_text(encoding="utf-8")) if (REPORTS / "firmware_budget.json").exists() else None
    scen = json.loads((REPORTS / "scenario_10min.json").read_text(encoding="utf-8")) if (REPORTS / "scenario_10min.json").exists() else None
    t = rep["test"][sel]
    L = []
    L.append("# Résultats GestBot (générés automatiquement)\n")
    if syn:
        L.append("> ⚠️ **Toutes les valeurs ci-dessous sont obtenues sur des données SYNTHÉTIQUES.** Elles "
                 "valident la chaîne logicielle (entraînement, quantification, parité, firmware) mais ne "
                 "mesurent PAS la performance sur de vraies personnes. Les cibles O1/O5 restent "
                 "« à mesurer » jusqu'à la collecte réelle.\n")
    L.append(f"- Run : `{rep['run_id']}` — dataset `{rep['dataset_version']}`")
    L.append(f"- Découpage par participant : train {rep['split']['train']}, val {rep['split']['val']}, "
             f"test {rep['split']['test']}")
    L.append(f"- Modèle retenu : **{sel}** (règle : {rep['selection_rule']}) — id `{rep['model_id']}`")
    L.append(f"- Seuil de confiance (réglé sur la validation) : **{rep['threshold_u8']}/255** "
             f"(≈ {rep['threshold_u8'] / 255:.2f})\n")
    L.append("## Comparaison des modèles\n")
    L.append("| Modèle | Param. | MAC | Flash param. (o) | Val F1 int8 | CV F1 (moy ± é-t) | Test float32 | Test int8 | Écart (pts) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for a, b in rep["benchmark_val"].items():
        cv = (f"{100 * b['cv_macro_f1_mean']:.1f} ± {100 * b['cv_macro_f1_std']:.1f}"
              if b.get("cv_macro_f1_mean") is not None else "—")
        tt = rep["test"][a]
        L.append(f"| {a}{' ★' if a == sel else ''} | {b['params']} | {b['macs']} | {b['flash_param_bytes']} | "
                 f"{100 * b['val']['int8']['macro_f1']:.1f} | {cv} | {_pct(tt['float32']['accuracy'])} | "
                 f"{_pct(tt['int8']['accuracy'])} | {tt['drop_pts']:+.2f} |")
    L.append("\n![comparaison](figures/model_comparison.png)\n")
    L.append(f"## Modèle retenu sur le test ({sel}, int8)\n")
    L.append(f"- Exactitude : **{_pct(t['int8']['accuracy'])}** — exactitude équilibrée "
             f"{_pct(t['int8']['balanced_accuracy'])} — macro-F1 {_pct(t['int8']['macro_f1'])}")
    co = t.get("command_outcomes_int8", {})
    L.append(f"- Avec le seuil : commandes correctes sur gestes valides {_pct(co.get('correct_command_rate_on_valid'))}, "
             f"commandes erronées {_pct(co.get('wrong_command_rate'))}\n")
    L.append("| Classe | Précision | Rappel | F1 | Support |\n|---|---:|---:|---:|---:|")
    for n, v in t["int8"]["per_class"].items():
        L.append(f"| {n} | {_pct(v['precision'])} | {_pct(v['recall'])} | {_pct(v['f1'])} | {v['support']} |")
    L.append(f"\n![confusion](figures/confusion_{sel}_int8.png)\n")
    L.append("### Confusions critiques (test, int8)\n")
    for k, v in t["critical_pairs_int8"].items():
        L.append(f"- {k} : {v}")
    L.append("\n### Par participant jamais vu\n")
    for p, acc in t["per_participant_int8"].items():
        L.append(f"- {p} : {_pct(acc)}")
    L.append("\n### Par condition (cible ≥ 85 %)\n\n| Condition | n | Exactitude |\n|---|---:|---:|")
    for c, v in t["per_condition_int8"].items():
        flag = "" if v["accuracy"] >= 0.85 else " ⚠️"
        L.append(f"| {c} | {v['n']} | {_pct(v['accuracy'])}{flag} |")
    L.append("\n![courbes](figures/learning_curves.png)\n![seuil](figures/threshold_val.png)\n"
             "![confiance](figures/confidence_test.png)\n")
    if budget:
        L.append("## Budgets embarqués\n")
        L.append(f"_{budget['measurement_kind']}_\n")
        L.append("| Grandeur | Cible | Valeur | Statut |\n|---|---:|---:|---|")
        L.append(f"| Flash (estimation Arduino) | ≤ {budget['budget_flash']} o | {budget['flash_bytes_arduino_estimate']} o "
                 f"({budget['flash_pct_uno']} %) | {'OK' if budget['flash_ok'] else 'DÉPASSÉ'} |")
        L.append(f"| RAM totale (estimation Arduino) | ≤ {budget['budget_ram']} o | {budget['ram_total_arduino_estimate']} o "
                 f"({budget['ram_pct_uno']} %) | {'OK' if budget['ram_ok'] else 'DÉPASSÉ'} |")
        if "inference_us_simavr" in budget:
            iu = budget["inference_us_simavr"]
            L.append(f"| Inférence (simavr, 16 MHz) | ≤ {budget['budget_inference_ms']} ms | {iu['max'] / 1000:.2f} ms "
                     f"| {'OK' if budget['inference_ok'] else 'DÉPASSÉ'} |")
        if "arduino_cli" in budget:
            L.append(f"| Flash (arduino-cli) | | {budget['arduino_cli'].get('flash_bytes')} o | mesuré compilateur |")
        L.append("\nValeurs physiques sur carte : **hypothèse** jusqu'à la mesure `micros()` sur l'Uno réel.\n")
    if scen:
        L.append("## Essai continu de 10 minutes (Software-in-the-Loop)\n")
        L.append(f"- Données : {scen['data']} — {scen['frames']} images à {scen['fps']} i/s, {scen['segments']} segments")
        L.append(f"- Fausses actions : **{scen['false_actions']}** "
                 f"({scen['false_actions_per_10min']:.1f} / 10 min, cible ≤ 2)")
        L.append(f"- Commandes attendues atteintes : {scen['reached_commands']}/{scen['expected_commands']}")
        lat = scen["latency_ms_from_segment_start"]
        if lat["p50"] is not None:
            L.append(f"- Délai début du geste → LED (simulé) : p50 {lat['p50']:.0f} ms, p95 {lat['p95']:.0f} ms — {lat['note']}")
    exp_p = REPORTS / "experiment_autre_val.json"
    if exp_p.exists():
        ex = json.loads(exp_p.read_text(encoding="utf-8"))
        L.append("\n## Expérience : enrichissement de la classe AUTRE (décision sur la validation)\n")
        L.append("| AUTRE × | Seuil | Rappel AUTRE (test) | AUTRE→valide (test) | Fausses actions flux val. 10 min | Commandes atteintes |")
        L.append("|---:|---:|---:|---:|---:|---:|")
        for k, v in ex["results"].items():
            L.append(f"| {k.split('x')[-1]} | {v['threshold_u8']} | {_pct(v['recall_AUTRE'])} | {v['pairs']['AUTRE→valide']} | "
                     f"{v['val_stream_false_actions_10min']} | {v['val_stream_reached']} |")
        L.append("\nConclusion : sur le flux du participant de validation, l'effet n'est pas significatif ; le protocole "
                 "de collecte n'est donc pas modifié sur cette base. À refaire sur données réelles, sur plusieurs "
                 "participants (validation croisée), avant toute décision.\n")
    out = REPORTS / "resultats.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out
