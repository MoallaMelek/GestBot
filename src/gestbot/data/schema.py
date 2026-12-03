"""Schéma des données GestBot (CSV versionnés).

* data/raw/<source>/<participant>/<session>.csv : landmarks bruts en pixels
  (aucune image n'est stockée, pour la vie privée des participants) ;
* data/processed/<version>/features.csv : 42 caractéristiques normalisées.
"""
from __future__ import annotations

META_COLUMNS = [
    "sample_id", "participant", "session", "label", "hand",
    "distance", "eclairage", "fond", "gants", "source", "timestamp",
]
IMAGE_COLUMNS = ["img_w", "img_h", "mirrored"]
LANDMARK_COLUMNS = [f"{a}{i}" for i in range(21) for a in ("lx", "ly")]
FEATURE_COLUMNS = [f"f{i}" for i in range(42)]

RAW_COLUMNS = META_COLUMNS + IMAGE_COLUMNS + LANDMARK_COLUMNS
PROCESSED_COLUMNS = META_COLUMNS + FEATURE_COLUMNS

SOURCES = ("REAL", "SYNTHETIC", "PUBLIC")
HANDS = ("left", "right", "unknown")
CONDITION_COLUMNS = ["hand", "distance", "eclairage", "fond", "gants"]
CONDITION_VALUES = {
    "distance": ("proche", "moyenne", "loin", "inconnue"),
    "eclairage": ("bon", "faible", "inconnu"),
    "fond": ("uni", "charge", "inconnu"),
    "gants": ("non", "oui"),
}
