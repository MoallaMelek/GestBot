"""Chargement de la configuration centrale (configs/gestbot.yaml).

Un seul point d'entrée pour toutes les constantes partagées entre collecte,
entraînement, quantification, firmware et simulation.
"""
from __future__ import annotations

import copy
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "configs" / "gestbot.yaml"

NO_CHANGE = None  # pattern LED "inchangé" (classe AUTRE)


@dataclass(frozen=True)
class GestureClass:
    index: int
    name: str
    leds: tuple[int, int, int] | None  # (rouge, jaune, verte) ou None = inchangé

    @property
    def led_mask(self) -> int:
        """Bit0 = rouge, bit1 = jaune, bit2 = verte ; 0xFF = inchangé."""
        if self.leds is None:
            return 0xFF
        r, y, g = self.leds
        return (r << 0) | (y << 1) | (g << 2)


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@lru_cache(maxsize=8)
def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_config(path: str | os.PathLike | None = None, overrides: dict | None = None) -> dict[str, Any]:
    """Charge la config ; `GESTBOT_CONFIG` peut pointer vers un autre fichier."""
    p = Path(path or os.environ.get("GESTBOT_CONFIG", DEFAULT_CONFIG))
    cfg = copy.deepcopy(_load(str(p.resolve())))
    if overrides:
        cfg = _deep_merge(cfg, overrides)
    return cfg


def classes(cfg: dict | None = None) -> list[GestureClass]:
    cfg = cfg or load_config()
    out = []
    for i, c in enumerate(cfg["classes"]):
        leds = tuple(c["leds"]) if c["leds"] is not None else None
        out.append(GestureClass(i, c["name"], leds))
    return out


def class_names(cfg: dict | None = None) -> list[str]:
    return [c.name for c in classes(cfg)]


def other_class_index(cfg: dict | None = None) -> int:
    names = class_names(cfg)
    return names.index("AUTRE")


N_FEATURES = 42
N_CLASSES = 7
