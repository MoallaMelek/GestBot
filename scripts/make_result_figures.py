#!/usr/bin/env python3
# ruff: noqa: E501
"""Figures du rapport issues d'exécutions RÉELLES de simulation (aucune valeur saisie à la main).

  simavr : exécute le firmware AVR complet dans l'ATmega328P simulé (scénario Wokwi rejoué) et trace
           l'état des broches D9/D10/D11 → reports/simulations/simavr_trace.{json,png}   (Docker/Linux)
  sil    : scénario continu 120 s dans le cœur C (Software-in-the-Loop) → reports/simulations/sil_timeline.{json,png}
  budget : Flash/RAM utilisées vs budgets et capacité de l'Uno → docs/images/flash_ram.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "reports" / "simulations"
ORDER = ["MAIN_OUVERTE", "POING_FERME", "GAUCHE", "DROITE", "SIGNE_V", "POUCE_LEVE", "AUTRE"]
LED = [("D9 rouge (GAUCHE)", "#c8402f"), ("D10 jaune (CENTRE)", "#d9a400"), ("D11 verte (DROITE)", "#2f8f46")]


def _leds_plot(ax, times_ms, masks, t_end):
    for b, (lab, col) in enumerate(LED):
        y0 = 2 - b
        t_prev, on_prev = 0.0, 0
        for t, m in list(zip(times_ms, masks)) + [(t_end, None)]:
            if on_prev:
                ax.add_patch(plt.Rectangle((t_prev, y0 + 0.1), t - t_prev, 0.8, color=col))
            if m is not None:
                t_prev, on_prev = t, (m >> b) & 1
        ax.text(-0.01 * t_end, y0 + 0.5, lab, ha="right", va="center", fontsize=8)
    ax.set_ylim(0, 3)
    ax.set_yticks([])
    ax.set_xlim(0, t_end)


def simavr() -> None:
    from gestbot.communication.protocol import MsgType, encode, encode_features
    from gestbot.firmware_build import build_avr, run_avr_sim
    import re
    txt = (ROOT / "firmware" / "generated" / "test_vectors.h").read_text(encoding="utf-8")
    rows = re.findall(r"\{([-0-9, ]+)\}", txt.split("GB_TV_X")[1].split("};")[0])
    tv = [np.array([int(v) for v in r.split(",")], np.int8) for r in rows]
    seq = ["GAUCHE", "GAUCHE", "AUTRE", "AUTRE", None, "DROITE", "DROITE", "MAIN_OUVERTE", "MAIN_OUVERTE",
           "GAUCHE", "DROITE", "GAUCHE", "DROITE", "SIGNE_V", "SIGNE_V", "POUCE_LEVE", "POUCE_LEVE",
           "POING_FERME", "POING_FERME"]
    sched, labels = [], []
    for k, g in enumerate(seq):
        t = 200 + 150 * k
        sched.append((t, encode(MsgType.NO_HAND, k + 1) if g is None else encode_features(k + 1, tv[ORDER.index(g)])))
        labels.append((t, g or "pas de main"))
    sizes = build_avr("default")
    sim = run_avr_sim(sched, sizes=sizes, extra_ms=300)
    leds = sim["leds"]
    t_end = 200 + 150 * len(seq) + 200
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "simavr_trace.json").write_text(json.dumps({
        "nature": "SIMULATION simavr (ATmega328P 16 MHz, firmware avr-gcc complet) — pas une mesure sur carte",
        "inputs": [{"t_ms": t, "frame": g} for t, g in labels], "led_changes": leds, "stats": sim["stats"]},
        indent=2, ensure_ascii=False), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(11, 3.2))
    _leds_plot(ax, [t for t, _ in leds], [m for _, m in leds], t_end)
    for t, g in labels:
        ax.axvline(t, color="#9aa5b1", lw=0.5)
        ax.text(t, 3.02, g.replace("_", " ").lower(), rotation=60, fontsize=6.5, ha="left", va="bottom")
    ax.set_xlabel("temps simulé (ms)")
    fig.suptitle("Firmware réel dans l'ATmega328P simulé (simavr) : 2 confirmations, AUTRE et absence de main sans effet, alternance rapide ignorée", fontsize=9, y=0.03)
    fig.tight_layout(rect=(0.08, 0.1, 1, 0.8))
    fig.savefig(OUT / "simavr_trace.png", dpi=150)
    print("simavr :", leds)


def sil() -> None:
    from gestbot.config import classes, load_config
    from gestbot.simulation.scenario import run_scenario
    r = run_scenario(duration_s=120.0, seed=201, record_frames=True)
    cl = {c.name: c for c in classes(load_config())}
    OUT.mkdir(parents=True, exist_ok=True)
    keep = {k: r[k] for k in ("false_actions", "reached_commands", "expected_commands", "commands_applied",
                              "latency_ms_from_segment_start", "threshold_u8")}
    (OUT / "sil_timeline.json").write_text(json.dumps({"nature": "SIMULATION SIL (cœur C du firmware), données SYNTHETIC",
                                                       "seed": 201, "duration_s": 120, **keep}, indent=2,
                                                      ensure_ascii=False, default=str), encoding="utf-8")
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 4), sharex=True, gridspec_kw={"height_ratios": [1, 1.4]})
    cols = {"valid": "#7a8ca8", "other": "#c0703a", "transition": "#d9a400", "none": "#d0d5db"}
    for seg in r["timeline"]:
        a1.add_patch(plt.Rectangle((seg.start, 0), seg.end - seg.start, 1, color=cols.get(seg.kind, "#ccc"), ec="white", lw=0.3))
        if seg.kind == "valid" and seg.end - seg.start > 3:
            a1.text((seg.start + seg.end) / 2, 0.5, seg.label.split("_")[0][:6].lower(), ha="center", va="center", fontsize=6)
    a1.set_ylim(0, 1)
    a1.set_yticks([])
    a1.set_title("Geste tenu (bleu : commande, orange : AUTRE, jaune : transition, gris : pas de main)", fontsize=8)
    ev = r["frame_log"]
    masks_t = [(0.0, 0)]
    from gestbot.simulation.scenario import replay_decisions
    for _, t, m, _ in replay_decisions(ev, r["threshold_u8"], [c.led_mask for c in cl.values()], cl["AUTRE"].index):
        masks_t.append((t, m))
    _leds_plot(a2, [t for t, _ in masks_t], [m for _, m in masks_t], 120.0)
    a2.set_xlabel("temps simulé (s)")
    fig.tight_layout()
    fig.savefig(OUT / "sil_timeline.png", dpi=150)
    print("sil :", keep)


def budget() -> None:
    f = json.loads((ROOT / "reports" / "firmware_budget.json").read_text(encoding="utf-8"))
    ci = {"flash": 7432, "ram": 319}      # arduino-cli compile, job CI `arduino-compile` (core Arduino inclus)
    fig, ax = plt.subplots(figsize=(8, 3.2))
    rows = [("Flash (o)", [f["flash_bytes_baremetal"], f["flash_bytes_arduino_estimate"], ci["flash"]], f["budget_flash"], 32256),
            ("RAM (o)", [f["ram_total_baremetal"], f["ram_total_arduino_estimate"], ci["ram"] + f["stack_bytes_simavr_measured"]], f["budget_ram"], 2048)]
    labs = ["avr-gcc nu (simavr)", "estimation + cœur Arduino", "arduino-cli (CI) + pile mesurée"]
    colors = ["#9aa5b1", "#7a8ca8", "#c0703a"]
    for i, (name, vals, bud, cap) in enumerate(rows):
        for j, v in enumerate(vals):
            ax.barh(i + (j - 1) * 0.25, 100 * v / cap, 0.25, color=colors[j], label=labs[j] if i == 0 else None)
            ax.text(100 * v / cap + 0.8, i + (j - 1) * 0.25, f"{v} o", va="center", fontsize=7)
        ax.plot([100 * bud / cap] * 2, [i - 0.45, i + 0.45], color="k", ls="--", lw=1)
    ax.set_yticks([0, 1], [r[0] for r in rows])
    ax.set_xlabel("% de la capacité de l'ATmega328P (Flash 32 256 o, RAM 2 048 o) — tirets : budgets du CdC", fontsize=8)
    ax.set_xlim(0, 100)
    ax.legend(fontsize=7, loc="lower right")
    fig.tight_layout()
    fig.savefig(ROOT / "docs" / "images" / "flash_ram.png", dpi=150)
    print("budget ok")


if __name__ == "__main__":
    for a in sys.argv[1:] or ["sil", "budget"]:
        {"simavr": simavr, "sil": sil, "budget": budget}[a]()
