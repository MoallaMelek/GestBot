#!/usr/bin/env python3
"""Figures de documentation (schéma de câblage, architectures A/B, pipeline IA) → docs/images/.

Dessinées avec matplotlib à partir des valeurs du projet (broches, résistances, protocole) :
`python scripts/make_doc_figures.py`. Aucune donnée mesurée n'est représentée ici.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "images"
INK, MUTED, PAPER = "#1d2330", "#5b6475", "#ffffff"
LED = {"rouge": "#d7263d", "jaune": "#f2b705", "verte": "#1b9e4b"}


def box(ax, x, y, w, h, text, fc="#eef2f7", ec=INK, fs=9, bold=False, r=0.02):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.005,rounding_size={r}", fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x0, y0, x1, y1, text="", color=INK, fs=8, dy=0.02, style="-|>"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=12, lw=1.3, color=color))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2 + dy, text, ha="center", va="bottom", fontsize=fs, color=MUTED)


def wiring() -> Path:
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 6.2)
    ax.axis("off")
    # carte Uno
    ax.add_patch(FancyBboxPatch((0.4, 0.7), 3.0, 4.8, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc="#0f7c90", ec=INK, lw=1.5))
    ax.text(1.9, 5.15, "Arduino Uno R3", ha="center", color="white", fontsize=12, fontweight="bold")
    ax.text(1.9, 4.8, "ATmega328P · 16 MHz · 5 V", ha="center", color="#d8f3f7", fontsize=8.5)
    ax.add_patch(Rectangle((0.0, 2.6), 0.55, 0.8, fc="#b8bcc6", ec=INK))
    ax.text(0.27, 2.25, "USB-B\n(vers PC ou Pi)", ha="center", fontsize=7.5, color=INK)
    pins = {"D9": 4.1, "D10": 3.3, "D11": 2.5, "GND": 1.3}
    for name, y in pins.items():
        ax.add_patch(Rectangle((3.25, y - 0.09), 0.3, 0.18, fc="#222", ec="#222"))
        ax.text(3.1, y, name, ha="right", va="center", color="white", fontsize=10, fontweight="bold")
    ax.text(1.9, 0.95, "D0/D1 = série USB : ne rien brancher", ha="center", color="#ffe9a8", fontsize=8)
    # rail GND
    ax.plot([3.55, 9.6], [1.3, 1.3], color="#222", lw=2.2)
    ax.text(9.65, 1.3, "GND commun", va="center", fontsize=9, color=INK)
    for (name, y), (col, hexc), pos in zip(list(pins.items())[:3], LED.items(), ["gauche", "centre", "droite"]):
        ax.plot([3.55, 4.6], [y, y], color=INK, lw=1.6)
        # résistance (zigzag)
        xs = [4.6 + i * 0.12 for i in range(11)]
        ys = [y + (0.12 if i % 2 else -0.12) if 0 < i < 10 else y for i in range(11)]
        ax.plot(xs, ys, color=INK, lw=1.6)
        ax.text(5.2, y + 0.25, "220 Ω", ha="center", fontsize=9, color=INK)
        ax.plot([5.8, 6.7], [y, y], color=INK, lw=1.6)
        # LED : triangle (anode à gauche) + barre (cathode)
        ax.add_patch(Polygon([[6.7, y - 0.22], [6.7, y + 0.22], [7.1, y]], closed=True, fc=hexc, ec=INK, lw=1.3))
        ax.plot([7.1, 7.1], [y - 0.22, y + 0.22], color=INK, lw=2)
        ax.text(6.62, y + 0.3, "A (+)", ha="right", fontsize=7.5, color=MUTED)
        ax.text(7.18, y + 0.3, "K (−)", ha="left", fontsize=7.5, color=MUTED)
        for k in (0, 1):
            ax.annotate("", xy=(7.0 + 0.15 * k, y + 0.55), xytext=(6.85 + 0.15 * k, y + 0.32),
                        arrowprops=dict(arrowstyle="->", color=hexc, lw=1.1))
        ax.plot([7.1, 8.0, 8.0], [y, y, 1.3], color=INK, lw=1.6)
        ax.add_patch(Circle((8.0, 1.3), 0.05, color=INK))
        ax.text(8.25, y, f"LED {col} ({pos})", va="center", fontsize=10, color=hexc, fontweight="bold")
    ax.text(5.5, 5.75, "Schéma de câblage GestBot : 3 LED sur D9 / D10 / D11", ha="center", fontsize=13,
            fontweight="bold", color=INK)
    ax.text(5.5, 0.35, "I = (5 V − Vf) / 220 Ω ≈ 13,6 mA (rouge, Vf 2,0 V) · 13,2 mA (jaune) · 12,7 mA (verte) — "
            "limite recommandée 20 mA par broche ; total ≈ 40 mA", ha="center", fontsize=8.5, color=MUTED)
    ax.text(5.5, 0.08, "Patte longue = anode (côté résistance) · patte courte / méplat = cathode (côté GND)",
            ha="center", fontsize=8.5, color=MUTED)
    return _save(fig, "cablage_uno_leds.png")


def architecture(config: str) -> Path:
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 3.6)
    ax.axis("off")
    if config == "A":
        title = "Configuration A — PC + Arduino Uno + 3 LED (première démonstration physique)"
        box(ax, 0.2, 1.2, 2.4, 1.3, "PC portable\nwebcam\nMediaPipe (21 points)\n42 valeurs → int8", fc="#e8f0fe")
        box(ax, 4.3, 1.2, 2.6, 1.3, "Arduino Uno\ninférence int8 (MLP 42→8→7)\nseuil + 2 confirmations",
            fc="#e3f6ef", bold=True)
        box(ax, 8.4, 1.2, 2.3, 1.3, "3 LED\nD9 rouge · D10 jaune\nD11 verte", fc="#fff6dc")
        arrow(ax, 2.6, 2.0, 4.3, 2.0, "USB série 115 200 Bd\ntrame 42 int8 + CRC-8")
        arrow(ax, 4.3, 1.55, 2.6, 1.55, "RESULT / STATUS", color=MUTED, dy=-0.32)
        arrow(ax, 6.9, 1.85, 8.4, 1.85, "GPIO 5 V")
        cmd = "gestbot studio --source webcam --device serial --port COMx"
    else:
        title = "Configuration B — architecture complète du cahier des charges (PC → Raspberry Pi 4 → Uno)"
        box(ax, 0.1, 1.2, 2.0, 1.3, "PC\nwebcam\nJPEG + horodatage", fc="#e8f0fe")
        box(ax, 3.1, 1.2, 2.5, 1.3, "Raspberry Pi 4\nMediaPipe (21 points)\n42 valeurs → int8", fc="#efe8fb")
        box(ax, 6.6, 1.2, 2.3, 1.3, "Arduino Uno\ninférence int8\n+ décision", fc="#e3f6ef", bold=True)
        box(ax, 9.6, 1.2, 1.3, 1.3, "3 LED", fc="#fff6dc")
        arrow(ax, 2.1, 2.0, 3.1, 2.0, "TCP :5600")
        arrow(ax, 5.6, 2.0, 6.6, 2.0, "USB série")
        arrow(ax, 8.9, 1.85, 9.6, 1.85, "GPIO")
        arrow(ax, 6.6, 1.55, 5.6, 1.55, "RESULT", color=MUTED, dy=-0.32)
        arrow(ax, 3.1, 1.55, 2.1, 1.55, "latence", color=MUTED, dy=-0.32)
        cmd = "Pi : gestbot pi --port /dev/ttyACM0   ·   PC : gestbot pc --host <ip_du_pi>"
    ax.text(5.5, 3.2, title, ha="center", fontsize=12, fontweight="bold", color=INK)
    ax.text(5.5, 0.55, "La décision qui commande les LED est toujours calculée par le firmware de l'Uno.",
            ha="center", fontsize=9, color=INK)
    ax.text(5.5, 0.2, cmd, ha="center", fontsize=9, family="monospace", color=MUTED)
    return _save(fig, f"architecture_config_{config}.png")


def pipeline() -> Path:
    steps = ["Collecte\n(participants)", "Validation\n+ version", "Découpage\npar personne", "Entraînement\nA / B / C",
             "Sélection\nsur validation", "Quantification\nint8", "Export C\n(.h)", "Parité\nC = Python",
             "Budgets AVR\n(simavr)", "Simulation\n10 min", "Téléversement\nUno"]
    fig, ax = plt.subplots(figsize=(12, 2.9))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 2.9)
    ax.axis("off")
    w, gap = 0.95, 0.12
    for i, s in enumerate(steps):
        x = 0.05 + i * (w + gap)
        fc = "#e3f6ef" if i >= 5 else "#e8f0fe"
        box(ax, x, 1.0, w, 1.0, s, fc=fc, fs=7.6)
        if i < len(steps) - 1:
            arrow(ax, x + w, 1.5, x + w + gap, 1.5)
    ax.text(6, 2.5, "Pipeline TinyMLOps GestBot — `gestbot pipeline` enchaîne tout jusqu'à la simulation",
            ha="center", fontsize=11.5, fontweight="bold", color=INK)
    ax.text(6, 0.55, "bleu : apprentissage (Python, Keras) · vert : chaîne embarquée (int8, C, ATmega328P)",
            ha="center", fontsize=8.5, color=MUTED)
    ax.text(6, 0.2, "le jeu de test (2 personnes jamais vues) n'intervient qu'après la sélection",
            ha="center", fontsize=8.5, color=MUTED)
    return _save(fig, "pipeline_ia.png")


def _save(fig, name: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    fig.patch.set_facecolor(PAPER)
    fig.savefig(p, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return p


if __name__ == "__main__":
    for p in (wiring(), architecture("A"), architecture("B"), pipeline()):
        print(p)
