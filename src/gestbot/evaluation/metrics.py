"""Métriques de classification (sans dépendance lourde)."""
from __future__ import annotations

import numpy as np


def confusion(y, p, n=7) -> np.ndarray:
    y, p = np.asarray(y), np.asarray(p)
    if n < 1 or y.ndim != 1 or p.shape != y.shape:
        raise ValueError("labels and predictions must be paired one-dimensional arrays")
    for values in (y, p):
        if not np.issubdtype(values.dtype, np.number) or np.iscomplexobj(values):
            raise ValueError("class labels must be numeric integers")
        if (not np.isfinite(values).all() or (values != np.floor(values)).any()
                or (values < 0).any() or (values >= n).any()):
            raise ValueError("class labels must be integers in [0, n)")
    cm = np.zeros((n, n), np.int64)
    np.add.at(cm, (y.astype(np.intp), p.astype(np.intp)), 1)
    return cm


def classification_report(y, p, names: list[str]) -> dict:
    n = len(names)
    y, p = np.asarray(y), np.asarray(p)
    cm = confusion(y, p, n)
    per = {}
    for c, name in enumerate(names):
        tp = cm[c, c]
        fp = cm[:, c].sum() - tp
        fn = cm[c, :].sum() - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per[name] = {"precision": float(prec), "recall": float(rec), "f1": float(f1), "support": int(cm[c].sum())}
    supported = [v for v in per.values() if v["support"] > 0]
    return {
        "n": int(len(y)),
        "accuracy": float(np.mean(y == p)) if len(y) else float("nan"),
        "balanced_accuracy": float(np.mean([v["recall"] for v in supported])) if supported else float("nan"),
        "macro_f1": float(np.mean([v["f1"] for v in supported])) if supported else float("nan"),
        "per_class": per,
        "confusion": cm.tolist(),
    }


def pair_confusions(cm: np.ndarray, names: list[str], pairs) -> dict:
    idx = {n: i for i, n in enumerate(names)}
    out = {}
    for a, b in pairs:
        if a == "AUTRE" and b == "VALIDES":
            o = idx["AUTRE"]
            valid = [i for i in range(len(names)) if i != o]
            out["AUTRE→valide"] = int(sum(cm[o, i] for i in valid))
            out["valide→AUTRE"] = int(sum(cm[i, o] for i in valid))
        else:
            out[f"{a}→{b}"] = int(cm[idx[a], idx[b]])
            out[f"{b}→{a}"] = int(cm[idx[b], idx[a]])
    return out


CRITICAL_PAIRS = [("GAUCHE", "DROITE"), ("POUCE_LEVE", "POING_FERME"), ("SIGNE_V", "MAIN_OUVERTE"),
                  ("AUTRE", "VALIDES")]


def command_outcomes(y, pred, conf, threshold: int, other_idx: int) -> dict:
    """Effet d'une décision unitaire avec seuil : commande correcte / erronée / ignorée.

    Une « commande erronée » = classe valide prédite au-dessus du seuil alors que
    la vérité est différente (y compris AUTRE) → LED dans un mauvais état.
    """
    y, pred, conf = map(np.asarray, (y, pred, conf))
    accept = (conf >= threshold) & (pred != other_idx)
    correct = accept & (pred == y)
    wrong = accept & (pred != y)
    valid = y != other_idx
    return {
        "threshold_u8": int(threshold),
        "accepted_rate": float(accept.mean()),
        "correct_command_rate_on_valid": float(correct[valid].mean()) if valid.any() else float("nan"),
        "wrong_command_rate": float(wrong.mean()),
        "wrong_command_on_other": float(wrong[~valid].mean()) if (~valid).any() else float("nan"),
    }


def tune_threshold(y, pred, conf, other_idx: int, penalty: float = 5.0) -> tuple[int, list]:
    """Seuil uint8 maximisant  bonnes commandes − penalty × mauvaises commandes  (VALIDATION uniquement)."""
    curve = []
    best_t, best_score = 0, -1e9
    for t in range(0, 256, 3):
        o = command_outcomes(y, pred, conf, t, other_idx)
        valid = np.asarray(y) != other_idx
        score = o["correct_command_rate_on_valid"] * valid.mean() - penalty * o["wrong_command_rate"]
        curve.append({**o, "score": float(score)})
        if score > best_score + 1e-12:
            best_t, best_score = t, score
    return best_t, curve
