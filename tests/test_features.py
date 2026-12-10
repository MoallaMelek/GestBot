"""Extraction / normalisation des landmarks, mains gauche/droite, calibration horizontale."""
import numpy as np
import pytest

from gestbot.features import (INVALID_NAN, INVALID_PARTIAL, INVALID_SCALE, INVALID_SHAPE, FeatureSpec,
                              dequantize_features, landmarks_to_features, quantize_features)
from tests.conftest import right_hand_landmarks

SPEC = FeatureSpec(clip=2.5, min_scale_px=12, max_out_of_frame=4)


def test_centered_on_wrist_and_42_values():
    r = landmarks_to_features(right_hand_landmarks(), (640, 480), False, SPEC)
    assert r.valid and r.features.shape == (42,) and r.features.dtype == np.float32
    assert r.features[0] == 0 and r.features[1] == 0


def test_scale_and_translation_invariance():
    lm = right_hand_landmarks()
    a = landmarks_to_features(lm, None, False, SPEC).features
    c = lm.mean(axis=0)
    lm2 = (lm - c) * 0.6 + c + np.array([37.0, -21.0])
    b = landmarks_to_features(lm2, None, False, SPEC).features
    np.testing.assert_allclose(a, b, atol=1e-5)


def test_reference_distance_is_unit():
    r = landmarks_to_features(right_hand_landmarks(), None, False, SPEC)
    p9 = r.features.reshape(21, 2)[9]
    assert abs(np.linalg.norm(p9) - 1.0) < 1e-5


@pytest.mark.synthetic
def test_mirror_calibration_gives_identical_features():
    """La même main vue par une webcam brute ou en miroir donne les mêmes caractéristiques si le
    drapeau `mirrored` est correct."""
    raw = right_hand_landmarks("GAUCHE", seed=3, mirrored=False)
    mir = raw.copy()
    mir[:, 0] = 640 - mir[:, 0]
    a = landmarks_to_features(raw, (640, 480), False, SPEC).features
    b = landmarks_to_features(mir, (640, 480), True, SPEC).features
    np.testing.assert_allclose(a, b, atol=1e-4)
    wrong = landmarks_to_features(mir, (640, 480), False, SPEC).features
    assert np.sign(wrong[16]) != np.sign(a[16])  # mauvaise calibration = sens inversé


@pytest.mark.synthetic
@pytest.mark.parametrize("left", [False, True])
def test_left_right_direction_from_user_point_of_view(left):
    """GAUCHE : index vers la gauche DE L'UTILISATEUR → x < 0 ; DROITE → x > 0 ; quelle que soit la main."""
    for seed in range(5):
        g = landmarks_to_features(right_hand_landmarks("GAUCHE", seed, left), None, False, SPEC).features
        d = landmarks_to_features(right_hand_landmarks("DROITE", seed, left), None, False, SPEC).features
        assert g[16] < -0.5 and d[16] > 0.5   # f16 = x du bout de l'index


def test_horizontal_sign_is_kept_not_symmetrized():
    lm = right_hand_landmarks("MAIN_OUVERTE", 1, left=False)
    lml = right_hand_landmarks("MAIN_OUVERTE", 1, left=True)
    a = landmarks_to_features(lm, None, False, SPEC).features.reshape(21, 2)
    b = landmarks_to_features(lml, None, False, SPEC).features.reshape(21, 2)
    assert np.sign(a[4, 0]) != np.sign(b[4, 0])  # pouce de chaque côté


def test_invalid_inputs():
    lm = right_hand_landmarks()
    assert landmarks_to_features(lm[:20], None, False, SPEC).reason == INVALID_SHAPE
    bad = lm.copy()
    bad[3, 0] = np.nan
    assert landmarks_to_features(bad, None, False, SPEC).reason == INVALID_NAN
    tiny = (lm - lm[0]) * 0.01 + lm[0]
    assert landmarks_to_features(tiny, None, False, SPEC).reason == INVALID_SCALE


def test_partially_visible_hand_is_rejected():
    lm = right_hand_landmarks()
    shifted = lm + np.array([0, 480 - lm[:, 1].min() - 30])  # main qui sort par le bas
    r = landmarks_to_features(shifted, (640, 480), False, SPEC)
    assert not r.valid and r.reason == INVALID_PARTIAL
    ok = landmarks_to_features(lm, (640, 480), False, SPEC)
    assert ok.valid


def test_quantization_range_and_roundtrip():
    x = np.linspace(-3, 3, 42).astype(np.float32)
    q = quantize_features(x, SPEC)
    assert q.dtype == np.int8 and q.min() == -127 and q.max() == 127
    inside = np.abs(x) <= SPEC.clip
    err = np.abs(dequantize_features(q, SPEC) - x)[inside]
    assert err.max() <= SPEC.input_scale / 2 + 1e-6


def test_single_preprocessing_implementation():
    """Aucun autre module ne doit réimplémenter la normalisation (anti-divergence)."""
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "src" / "gestbot"
    offenders = [p for p in src.rglob("*.py") if p.name != "features.py"
                 and "def landmarks_to_features" in p.read_text(encoding="utf-8")]
    assert not offenders
