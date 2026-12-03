"""Validation des données, versionnement, découpage par participant et absence de fuite."""
import numpy as np
import pandas as pd
import pytest

from gestbot.data.schema import FEATURE_COLUMNS, LANDMARK_COLUMNS, RAW_COLUMNS
from gestbot.preprocessing.dataset import load_processed, process, validate_raw
from gestbot.preprocessing.split import (LeakageError, Split, assert_no_leakage, leave_one_participant_out,
                                         make_split, split_participants)
from gestbot.training.train import augment


def _raw(n=4, label="GAUCHE", participant="P01"):
    from tests.conftest import right_hand_landmarks
    rows = []
    for k in range(n):
        lm = right_hand_landmarks(label, seed=k)
        rows.append({"sample_id": f"{participant}-{k}", "participant": participant, "session": "s1", "label": label,
                     "hand": "right", "distance": "moyenne", "eclairage": "bon", "fond": "uni", "gants": "non",
                     "source": "REAL", "timestamp": 0.0, "img_w": 640, "img_h": 480, "mirrored": 0,
                     **{f"lx{i}": lm[i, 0] for i in range(21)}, **{f"ly{i}": lm[i, 1] for i in range(21)}})
    return pd.DataFrame(rows)[RAW_COLUMNS]


def test_validation_detects_problems():
    df = pd.concat([_raw(3), _raw(1)])            # sample_id dupliqué
    df.iloc[0, df.columns.get_loc("label")] = "INCONNU"
    df.iloc[1, df.columns.get_loc("lx3")] = np.nan
    rep = validate_raw(df)
    assert not rep["ok"]
    assert any("labels inconnus" in e for e in rep["errors"])
    assert any("dupliqués" in e for e in rep["errors"])
    assert rep["non_finite_rows"] == 1


def test_validation_near_duplicates():
    df = _raw(3)
    df.loc[1, LANDMARK_COLUMNS] = df.loc[0, LANDMARK_COLUMNS].to_numpy() + 0.01
    rep = validate_raw(df)
    assert rep["near_duplicates"] >= 1 and rep["exact_duplicate_landmarks"] == 0


def test_process_rejects_invalid_rows():
    df = _raw(4)
    df.loc[2, "lx5"] = np.nan
    out, tr = process(df)
    assert len(out) == 3 and tr["rejected"]["non_finite"] == 1
    assert list(out.columns[-42:]) == FEATURE_COLUMNS


def test_split_7_1_2_disjoint():
    s = split_participants([f"P{i:02d}" for i in range(10)])
    assert (len(s.train), len(s.val), len(s.test)) == (7, 1, 2)
    assert not (set(s.train) & set(s.test)) and not (set(s.val) & set(s.test)) and not (set(s.train) & set(s.val))


def test_split_is_deterministic():
    ids = [f"P{i:02d}" for i in range(10)]
    assert split_participants(ids, seed=42).as_dict() == split_participants(ids, seed=42).as_dict()


def test_leakage_detected():
    with pytest.raises(LeakageError):
        assert_no_leakage(Split(["P1", "P2"], ["P3"], ["P2"]))


@pytest.mark.synthetic
def test_versioned_dataset_has_no_leakage():
    df, man = load_processed()
    split = make_split(df)
    assert_no_leakage(split, df)
    assert man["contains_synthetic"] and "features_sha256" in man and man["raw_files"]


def test_lopo_never_validates_on_training_participant():
    for tr, va in leave_one_participant_out(["A", "B", "C"]):
        assert va[0] not in tr


def test_augmentation_only_increases_training_and_keeps_wrist():
    from gestbot.config import load_config
    cfg = load_config()
    X = np.random.default_rng(0).normal(0, 0.5, (20, 42)).astype(np.float32)
    X[:, :2] = 0
    y = np.arange(20) % 7
    Xa, ya = augment(X, y, cfg, 2.5, 0)
    assert len(Xa) == 20 * (1 + cfg["training"]["augment"]["copies"])
    assert np.all(Xa[:, :2] == 0) and np.abs(Xa).max() <= 2.5
    assert np.array_equal(Xa[:20], X)          # données originales intactes
