#!/usr/bin/env python3
"""Import OPTIONNEL des landmarks HaGRID (données PUBLIQUES) au format brut GestBot.

Préparé mais non exécuté par défaut : voir docs/donnees_externes.md (licence, compatibilité).
Les lignes produites portent `source = PUBLIC` ; `make_split` les place uniquement en
entraînement (jamais en validation ni en test) et elles ne sont jamais présentées comme
des données de participants du projet.

Usage :
  python scripts/import_hagrid.py --ann-dir <annotations HaGRID> --max-per-class 400 \
      --img-size 1920 1080
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Correspondance HaGRID → GestBot. None = exclu (ambigu pour notre jeu de classes).
MAPPING = {
    "palm": "MAIN_OUVERTE", "stop": "MAIN_OUVERTE",
    "fist": "POING_FERME",
    "peace": "SIGNE_V",
    "like": "POUCE_LEVE",
    "one": "AUTRE", "ok": "AUTRE", "rock": "AUTRE", "call": "AUTRE", "three": "AUTRE", "three2": "AUTRE",
    "four": "AUTRE", "mute": "AUTRE", "dislike": "AUTRE", "two_up": "AUTRE", "no_gesture": "AUTRE",
    "stop_inverted": None, "peace_inverted": None, "two_up_inverted": None, "point": None,
}
# Pas d'équivalent pour GAUCHE / DROITE (index horizontal) : ces classes restent 100 % collecte réelle.


def main() -> None:
    import pandas as pd

    from gestbot.data.schema import RAW_COLUMNS
    ap = argparse.ArgumentParser()
    ap.add_argument("--ann-dir", required=True, type=Path)
    ap.add_argument("--max-per-class", type=int, default=400)
    ap.add_argument("--img-size", nargs=2, type=int, default=[1920, 1080])
    a = ap.parse_args()
    w, h = a.img_size
    counts: dict[str, int] = {}
    rows_by_user: dict[str, list] = {}
    for f in sorted(a.ann_dir.glob("*.json")):
        ann = json.loads(f.read_text(encoding="utf-8"))
        for key, item in ann.items():
            for lab, lms in zip(item.get("labels", []), item.get("landmarks", [])):
                target = MAPPING.get(lab)
                if target is None or not lms or len(lms) != 21:
                    continue
                if counts.get(target, 0) >= a.max_per_class:
                    continue
                uid = "H" + str(item.get("user_id", "anon"))[:10]
                k = counts.get(target, 0)
                counts[target] = k + 1
                row = {"sample_id": f"PUBLIC-hagrid-{key}-{lab}", "participant": uid, "session": "hagrid",
                       "label": target, "hand": item.get("leading_hand", "unknown"), "distance": "inconnue",
                       "eclairage": "inconnu", "fond": "inconnu", "gants": "non", "source": "PUBLIC",
                       "timestamp": 0.0, "img_w": w, "img_h": h, "mirrored": 0,
                       **{f"lx{i}": lms[i][0] * w for i in range(21)}, **{f"ly{i}": lms[i][1] * h for i in range(21)}}
                rows_by_user.setdefault(uid, []).append(row)
    out = ROOT / "data" / "raw" / "PUBLIC"
    for uid, rows in rows_by_user.items():
        d = out / uid
        d.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows)[RAW_COLUMNS].to_csv(d / "hagrid.csv", index=False)
    print(f"{sum(counts.values())} exemples PUBLIC importés : {counts}")


if __name__ == "__main__":
    main()
