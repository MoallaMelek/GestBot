#!/usr/bin/env python3
"""Import des landmarks HaGRIDv2 (données PUBLIQUES de personnes réelles) au format brut GestBot.

Source : annotations « annotations_with_landmarks » de HaGRIDv2 (21 points MediaPipe par main,
`user_id` par personne). Licence : variante de CC BY-SA 4.0 (attribution, partage dans les mêmes
conditions) — voir docs/donnees_externes.md. Les fichiers produits ne sont PAS versionnés
(`data/external/` est ignoré par git) : ce script permet de les reproduire.

Choix documentés :
* découpage train / val / test de HaGRID conservé : il est fait par personne (`user_id`) → pas de fuite ;
* la résolution des images n'est pas fournie : le rapport hauteur/largeur des coordonnées normalisées est
  ESTIMÉ sans étiquette, sur la seule validation, comme celui qui rend la longueur des segments rigides de la
  main indépendante de leur orientation dans l'image (`estimate_aspect`) — un mauvais rapport étire les os
  selon leur angle. Résultat ≈ 0,9 (portrait 1080×1920 = 1,78 et paysage = 0,56 sont réfutés : corrélation
  longueur/orientation 0,51 et 0,39 contre 0,13). Hypothèse initiale « portrait » abandonnée ;
* au plus `--per-user` exemples par personne et par classe (évite qu'une personne domine) ;
* main trop petite dans l'image (poignet → base du majeur < 20 px) écartée (landmarks peu fiables) ;
* AUTRE = gestes HaGRID qui ne sont aucun de nos six gestes, échantillonnés à parts égales ;
* exclus : `point` (direction inconnue — n'est PAS assimilé à GAUCHE/DROITE), gestes inversés,
  gestes à deux mains. **GAUCHE / DROITE n'ont aucun équivalent** : collecte du groupe nécessaire.

Usage :
  python scripts/import_hagrid.py --ann-dir <dossier annotations/> [--max-per-class 1500]
Sortie : data/external/hagrid/{train,val,test}.csv (+ summary.json)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

MAPPING = {
    "palm": "MAIN_OUVERTE", "stop": "MAIN_OUVERTE",
    "fist": "POING_FERME",
    "peace": "SIGNE_V",
    "like": "POUCE_LEVE",
}
OTHER = ["one", "ok", "rock", "call", "three", "three2", "four", "mute", "dislike", "two_up", "no_gesture",
         "three3", "little_finger", "three_gun", "middle_finger", "grip", "grabbing", "thumb_index"]
EXCLUDED = ["point", "stop_inverted", "peace_inverted", "two_up_inverted", "hand_heart", "hand_heart2",
            "thumb_index2", "timeout", "holy", "take_picture", "xsign"]
IMG_W = 1000                     # largeur de référence ; la hauteur vient du rapport estimé
MIN_PALM_PX = 20.0
DEFAULT_CAPS = {"train": 1500, "val": 300, "test": 600}


def estimate_aspect(ann_dir: Path,
                    gestures=("palm", "stop", "fist", "like", "peace", "four", "one")) -> tuple[float, dict]:
    """Rapport h/w minimisant |corr(log longueur normalisée d'un segment rigide, |cos angle|)| (validation)."""
    pts = []
    for g in gestures:
        f = ann_dir / "val" / f"{g}.json"
        if f.exists():
            for it in json.loads(f.read_text(encoding="utf-8")).values():
                pts += [np.asarray(lm, float) for lm in (it.get("hand_landmarks") or []) if lm and len(lm) == 21]
    P = np.stack(pts)

    def score(k):
        Q = P * [1.0, k]
        size = np.log(np.linalg.norm(Q[:, 5] - Q[:, 17], axis=1) + np.linalg.norm(Q[:, 0] - Q[:, 9], axis=1))
        r = []
        for a, b in [(0, 9), (0, 5), (0, 17), (5, 17), (9, 13)]:
            v = Q[:, b] - Q[:, a]
            r.append(abs(np.corrcoef(np.log(np.linalg.norm(v, axis=1)) - size,
                                     np.abs(np.cos(np.arctan2(v[:, 1], v[:, 0]))))[0, 1]))
        return float(np.mean(r))
    ks = np.round(np.linspace(0.4, 3.0, 131), 3)
    sc = [score(k) for k in ks]
    best = float(ks[int(np.argmin(sc))])
    return best, {"n_hands": len(P), "best_h_over_w": best, "score_best": min(sc),
                  "score_portrait_1.778": score(1920 / 1080), "score_landscape_0.5625": score(1080 / 1920),
                  "score_square_1.0": score(1.0)}


def _rows(ann_dir: Path, split: str, gesture: str, target: str, cap: int, per_user: int, rng,
          img_h: int) -> list[dict]:
    f = ann_dir / split / f"{gesture}.json"
    if not f.exists():
        return []
    ann = json.loads(f.read_text(encoding="utf-8"))
    keys = list(ann)
    rng.shuffle(keys)
    out, per = [], {}
    for key in keys:
        item = ann[key]
        for k, (lab, lm) in enumerate(zip(item.get("labels", []), item.get("hand_landmarks") or [])):
            if lab != gesture or not lm or len(lm) != 21:
                continue
            uid = "H" + str(item.get("user_id", "anon"))[:12]
            if per.get(uid, 0) >= per_user:
                continue
            p = np.asarray(lm, float) * [IMG_W, img_h]
            if np.linalg.norm(p[9] - p[0]) < MIN_PALM_PX:
                continue
            per[uid] = per.get(uid, 0) + 1
            out.append({"sample_id": f"PUBLIC-hagrid-{split}-{key}-{k}", "participant": uid,
                        "session": f"hagrid-{split}", "label": target, "hand": "unknown",
                        "distance": "inconnue", "eclairage": "inconnu", "fond": "inconnu", "gants": "non",
                        "source": "PUBLIC", "timestamp": 0.0, "img_w": IMG_W, "img_h": img_h, "mirrored": 0,
                        "hagrid_gesture": gesture,
                        **{f"lx{i}": float(p[i, 0]) for i in range(21)},
                        **{f"ly{i}": float(p[i, 1]) for i in range(21)}})
            if len(out) >= cap:
                return out
    return out


def main() -> None:
    import pandas as pd
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    from gestbot.data.schema import RAW_COLUMNS
    ap = argparse.ArgumentParser()
    ap.add_argument("--ann-dir", required=True, type=Path, help="dossier contenant train/ val/ test/")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "external" / "hagrid")
    ap.add_argument("--max-per-class", type=int, default=None, help="plafond train (val/test proportionnels)")
    ap.add_argument("--per-user", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--aspect", type=float, default=None, help="h/w imposé (défaut : estimé sur la validation)")
    a = ap.parse_args()
    caps = dict(DEFAULT_CAPS)
    if a.max_per_class:
        caps = {"train": a.max_per_class, "val": max(1, a.max_per_class // 5), "test": max(1, 2 * a.max_per_class // 5)}
    a.out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    if a.aspect:
        k, est = a.aspect, {"imposed": a.aspect}
    else:
        k, est = estimate_aspect(a.ann_dir)
    img_h = int(round(IMG_W * k))
    print("rapport h/w :", k, est)
    summary = {"source": "HaGRIDv2 annotations_with_landmarks", "licence": "variante CC BY-SA 4.0",
               "aspect_estimation": est, "image_size_used": [IMG_W, img_h], "per_user": a.per_user, "splits": {}}
    for split, cap in caps.items():
        rows = []
        targets: dict[str, list[str]] = {}
        for g, t in MAPPING.items():
            targets.setdefault(t, []).append(g)
        for t, gs in targets.items():
            for g in gs:
                rows += _rows(a.ann_dir, split, g, t, cap // len(gs), a.per_user, rng, img_h)
        per_other = max(1, cap // len(OTHER))
        for g in OTHER:
            rows += _rows(a.ann_dir, split, g, "AUTRE", per_other, a.per_user, rng, img_h)
        df = pd.DataFrame(rows)
        df[RAW_COLUMNS + ["hagrid_gesture"]].to_csv(a.out / f"{split}.csv", index=False, float_format="%.2f")
        summary["splits"][split] = {"n": len(df), "persons": int(df["participant"].nunique()),
                                    "per_class": df["label"].value_counts().to_dict(),
                                    "per_hagrid_gesture": df["hagrid_gesture"].value_counts().to_dict()}
        print(split, len(df), "exemples,", df["participant"].nunique(), "personnes",
              df["label"].value_counts().to_dict())
    ids = {s: set(pd.read_csv(a.out / f"{s}.csv", usecols=["participant"])["participant"]) for s in caps}
    summary["user_overlap"] = {"train∩val": len(ids["train"] & ids["val"]),
                               "train∩test": len(ids["train"] & ids["test"]),
                               "val∩test": len(ids["val"] & ids["test"])}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("chevauchement de personnes :", summary["user_overlap"])


if __name__ == "__main__":
    main()
