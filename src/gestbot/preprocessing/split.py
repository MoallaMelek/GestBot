"""Découpage PAR PARTICIPANT (cahier des charges §4) + contrôle anti-fuite.

7 participants entraînement / 1 validation / 2 test jamais vus.
Le test n'est jamais utilisé pour choisir modèle, hyperparamètres ou seuil.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..config import class_names, load_config
from ..data.schema import FEATURE_COLUMNS


class LeakageError(AssertionError):
    pass


@dataclass
class Split:
    train: list[str]
    val: list[str]
    test: list[str]

    def as_dict(self) -> dict:
        return {"train": self.train, "val": self.val, "test": self.test}


def split_participants(participants, n_train=7, n_val=1, n_test=2, seed=42) -> Split:
    ps = sorted(set(participants))
    if len(ps) < n_train + n_val + n_test:
        # Peu de participants (début de collecte) : on garde au moins 1 val et 1 test.
        if len(ps) < 3:
            raise ValueError(f"au moins 3 participants requis, {len(ps)} disponibles")
        n_test = max(1, min(n_test, len(ps) // 4))
        n_val = 1
        n_train = len(ps) - n_val - n_test
    rng = np.random.default_rng(seed)
    perm = list(rng.permutation(ps))
    test = sorted(perm[:n_test])
    val = sorted(perm[n_test:n_test + n_val])
    train = sorted(perm[n_test + n_val:n_test + n_val + n_train])
    s = Split(train, val, test)
    assert_no_leakage(s)
    return s


def assert_no_leakage(split: Split, df: pd.DataFrame | None = None) -> None:
    a, b, c = set(split.train), set(split.val), set(split.test)
    if a & b or a & c or b & c:
        raise LeakageError(f"participant dans plusieurs ensembles : {(a & b) | (a & c) | (b & c)}")
    if df is not None:
        parts = {name: set(df[df["participant"].isin(ids)]["participant"]) for name, ids in split.as_dict().items()}
        if parts["train"] & parts["test"] or parts["val"] & parts["test"] or parts["train"] & parts["val"]:
            raise LeakageError("fuite détectée dans le DataFrame")
        # mêmes caractéristiques présentes dans deux ensembles = fuite par duplication
        keys = {}
        for name, ids in split.as_dict().items():
            sub = df[df["participant"].isin(ids)][FEATURE_COLUMNS].round(5)
            keys[name] = set(map(tuple, sub.to_numpy()))
        if keys["train"] & keys["test"] or keys["val"] & keys["test"]:
            raise LeakageError("un même vecteur de caractéristiques apparaît en entraînement et en test")


def arrays(df: pd.DataFrame, ids: list[str], cfg: dict | None = None):
    names = class_names(cfg or load_config())
    sub = df[df["participant"].isin(ids)]
    X = sub[FEATURE_COLUMNS].to_numpy(np.float32)
    y = sub["label"].map({n: i for i, n in enumerate(names)}).to_numpy(np.int64)
    return X, y, sub.reset_index(drop=True)


def make_split(df: pd.DataFrame, cfg: dict | None = None) -> Split:
    """Validation et test ne contiennent que des participants du projet (REAL, ou SYNTHETIC en
    développement) ; les données PUBLIC (ex. HaGRID) ne servent qu'à l'entraînement."""
    cfg = cfg or load_config()
    s = cfg["split"]
    core = df[df["source"] != "PUBLIC"]["participant"].unique()
    public = sorted(set(df[df["source"] == "PUBLIC"]["participant"]) - set(core))
    split = split_participants(core, s["n_train"], s["n_val"], s["n_test"], s["seed"])
    split = Split(sorted(split.train + public), split.val, split.test)
    assert_no_leakage(split, df)
    return split


def leave_one_participant_out(participants: list[str]):
    """Validation croisée par participant sur les données de développement (train+val)."""
    ps = sorted(participants)
    for p in ps:
        yield [q for q in ps if q != p], [p]
