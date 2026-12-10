#!/usr/bin/env python3
# ruff: noqa: E501, E741
"""Tableaux (markdown) et figures à partir de reports/benchmark_v2/{benchmark,o5}.json.

Sortie : reports/benchmark_v2/resultats_v2.md et reports/benchmark_v2/*.png. Aucune valeur n'est saisie à la main.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "reports" / "benchmark_v2"
B = json.loads((D / "benchmark.json").read_text(encoding="utf-8"))
O = json.loads((D / "o5.json").read_text(encoding="utf-8")) if (D / "o5.json").exists() else None


def pct(v):
    return "—" if v is None else f"{100 * v:.1f}"


def ci(c):
    return f"[{100 * c[0]:.1f} ; {100 * c[1]:.1f}]"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    L = ["# Banc d'essai v2 — résultats (générés par `scripts/report_benchmark.py`)", "",
         "> Données : SYNTHETIC (générateur v2, conditions équilibrées) et PUBLIC réelles (HaGRIDv2, "
         "personnes disjointes). **Aucune donnée des participants du projet** : O1 sur personnes du projet "
         "reste à mesurer.", ""]
    L += ["## Jeux d'évaluation", "", "| Jeu | Exemples | Personnes | Nature |", "|---|---:|---:|---|"]
    nat = {"synth_test": "synthétique, 2 participants du découpage 7/1/2 (IC peu informatif)",
           "synth_stress_20": "synthétique, 20 participants NOUVEAUX",
           "hagrid_test_reel": "réel public, 5 classes (GAUCHE/DROITE absentes)"}
    for k, v in B["data"].items():
        L.append(f"| {k} | {v['n']} | {v['persons']} | {nat.get(k, '')} |")
    L += ["", "## Exactitude int8 (et float32), macro-F1, perte de quantification", "",
          "Protocole 7 classes sur les jeux synthétiques ; **protocole commun 5 classes** (argmax restreint, "
          "exemples GAUCHE/DROITE retirés) pour toute comparaison impliquant HaGRID ou le régime REAL "
          "(qui n'a jamais vu GAUCHE/DROITE).", "",
          "| Modèle | Param. | Stress 20 p. — acc int8 [IC95 personnes] | F1 | Δquant (pts) | ECE "
          "| Stress 5 cl. | HaGRID 5 cl. acc int8 [IC95] | HaGRID F1 5 cl. | AUTRE→commande HaGRID |",
          "|---|---:|---|---:|---:|---:|---:|---|---:|---:|"]
    for name, m in B["models"].items():
        s, h = m["eval"]["synth_stress_20"], m["eval"].get("hagrid_test_reel")
        seven = "n/a (5 classes)" if name.startswith("REAL_") else f"{pct(s['acc_int8'])} {ci(s['acc_int8_ci95_persons'])}"
        f1 = "—" if name.startswith("REAL_") else f"{s['macro_f1_int8']:.3f}"
        row = (f"| {name} | {m['params']} | {seven} | {f1} | {s['quant_drop_pts']:.2f} | {s['ece_int8']:.3f} "
               f"| {pct(s['restricted5']['acc_int8'])} ")
        if h:
            row += (f"| {pct(h['restricted5']['acc_int8'])} {ci(h['restricted5']['acc_int8_ci95_persons'])} "
                    f"| {h['restricted5']['macro_f1_int8']:.3f} | {pct(h['autre_accepted_as_command'])} |")
        else:
            row += "| — | — | — |"
        L.append(row)
    L += ["", "## Budgets mesurés sur l'ATmega328P simulé (simavr, firmware complet)", "",
          "| Modèle | Flash (o) | RAM (o) | Pile mesurée (o) | Inférence max (ms) | Écarts AVR/Python |",
          "|---|---:|---:|---:|---:|---:|"]
    for name, m in B["models"].items():
        a = m.get("avr", {})
        if "error" in a:
            L.append(f"| {name} | erreur : {a['error'][:60]} | | | | |")
        else:
            L.append(f"| {name} | {a['flash_bytes_arduino_estimate']} | {a['ram_total_arduino_estimate']} | "
                     f"{a['stack_bytes_simavr_measured']} | {a['inference_ms_max_simavr']:.2f} | "
                     f"{a['avr_vs_python_class_mismatch']}/{a['n']} |")
    if O:
        L += ["", "## O5 — fausses commandes / 10 min (scénario continu SIL, cœur C du firmware)", "",
              f"Règles choisies sur les graines de réglage {O['tune_seeds']} ; résultats sur les graines de "
              f"test {O['test_seeds']} (jamais utilisées pour un choix). Contrainte de choix : taux de commandes "
              "atteintes ≥ référence − 2 pts, latence p95 ≤ 400 ms, 2 confirmations conservées.", "",
              "| Modèle | Règle | Fausses/10 min (moy. [IC95]) | max | Succès | Latence p50 / p95 (ms) |",
              "|---|---|---|---:|---:|---|"]
        for name, c in O["candidates"].items():
            for lab, key, rule in [("seuil de validation", "baseline_test", {"threshold": c["threshold_val"]}),
                                   ("seuil seul réglé", "threshold_only_test", c["threshold_only_rule"]),
                                   ("règle retenue", "chosen_test", c["chosen_rule"]),
                                   ("3 confirmations (réf., hors CdC)", "three_confirmations_test",
                                    {"threshold": c["threshold_val"], "confirmations": 3})]:
                t = c[key]
                r = ", ".join(f"{k}={v}" for k, v in rule.items() if v is not None)
                L.append(f"| {name} | {lab} : {r} | {t['false_per_10min_mean']:.1f} "
                         f"[{t['false_per_10min_ci95'][0]:.1f} ; {t['false_per_10min_ci95'][1]:.1f}] | "
                         f"{t['false_per_10min_max']:.0f} | {pct(t['success_mean'])} | "
                         f"{t['latency_p50_ms']:.0f} / {t['latency_p95_ms']:.0f} |")
        L += ["", "Fausses commandes restantes par type de segment (règle retenue, graines de test) :", ""]
        for name, c in O["candidates"].items():
            L.append(f"- {name} : {c['chosen_test']['false_by_variant']}")
    (D / "resultats_v2.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    figures()
    print("\n".join(L))


def figures() -> None:
    names = list(B["models"])
    h = [B["models"][n]["eval"].get("hagrid_test_reel", {}).get("restricted5", {}).get("acc_int8", 0) for n in names]
    s = [B["models"][n]["eval"]["synth_stress_20"]["restricted5"]["acc_int8"] for n in names]
    fig, ax = plt.subplots(figsize=(10, 4))
    x = range(len(names))
    ax.bar([i - 0.2 for i in x], [100 * v for v in s], 0.4, label="synthétique, 20 nouveaux participants", color="#7a8ca8")
    ax.bar([i + 0.2 for i in x], [100 * v for v in h], 0.4, label="HaGRID réel (929 personnes)", color="#c0703a")
    ax.set_xticks(list(x), names, rotation=35, ha="right", fontsize=8)
    ax.set_ylabel("exactitude int8, protocole 5 classes (%)")
    ax.set_ylim(50, 100)
    ax.legend(fontsize=8, loc="lower right")
    ax.set_title("Synthétique vs réel public — même protocole 5 classes")
    fig.tight_layout()
    fig.savefig(D / "comparaison_synth_reel.png", dpi=150)
    plt.close(fig)
    if O:
        cn = list(O["candidates"])
        fig, ax = plt.subplots(figsize=(8, 4))
        for i, key, col, lab in [(0, "baseline_test", "#9aa5b1", "seuil de validation"),
                                 (1, "threshold_only_test", "#7a8ca8", "seuil réglé"),
                                 (2, "chosen_test", "#c0703a", "règle retenue")]:
            v = [O["candidates"][n][key]["false_per_10min_mean"] for n in cn]
            e = [O["candidates"][n][key]["false_per_10min_mean"] - O["candidates"][n][key]["false_per_10min_ci95"][0]
                 for n in cn]
            ax.bar([j + (i - 1) * 0.27 for j in range(len(cn))], v, 0.27, yerr=e, color=col, label=lab, capsize=3)
        ax.axhline(2, color="k", ls="--", lw=1, label="cible O5 : 2 / 10 min")
        ax.set_xticks(range(len(cn)), cn, fontsize=8)
        ax.set_ylabel("fausses commandes / 10 min (graines de test)")
        ax.legend(fontsize=8)
        ax.set_title("O5 — scénario continu simulé (SIL, cœur C du firmware)")
        fig.tight_layout()
        fig.savefig(D / "o5_comparaison.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    main()
