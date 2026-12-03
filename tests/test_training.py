"""Modèles imposés (paramètres/MAC), entraînement reproductible, quantification d'un modèle frais."""
import numpy as np
import pytest

from gestbot.training.models import ARCHITECTURES, EXPECTED, count_params_macs


@pytest.mark.parametrize("arch", list(ARCHITECTURES))
def test_param_and_mac_counts_match_spec(arch):
    assert count_params_macs(arch) == EXPECTED[arch]


@pytest.mark.parametrize("arch", list(ARCHITECTURES))
def test_keras_model_matches_spec(arch):
    pytest.importorskip("tensorflow")
    from gestbot.training.models import build_model
    m = build_model(arch)
    assert m.count_params() == EXPECTED[arch][0]
    assert m.output_shape == (None, 7)


def _toy(seed=0, n=280):
    rng = np.random.default_rng(seed)
    y = np.arange(n) % 7
    centers = rng.normal(0, 1, (7, 42))
    X = (centers[y] + rng.normal(0, 0.3, (n, 42))).clip(-2.5, 2.5).astype(np.float32)
    return X, y


def test_training_is_reproducible_and_quantizes():
    pytest.importorskip("tensorflow")
    from gestbot.config import load_config
    from gestbot.quantization.int8 import float_forward, quantize_model
    from gestbot.training.models import dense_weights
    from gestbot.training.train import fit_one
    cfg = load_config(overrides={"training": {"epochs": 15, "patience": 5}})
    X, y = _toy()
    m1, _ = fit_one("B_mlp8", X, y, X[:70], y[:70], 0.01, 0.0, cfg, seed=1)
    m2, _ = fit_one("B_mlp8", X, y, X[:70], y[:70], 0.01, 0.0, cfg, seed=1)
    w1, w2 = dense_weights(m1), dense_weights(m2)
    for (a, b, _), (c, d, _) in zip(w1, w2):
        np.testing.assert_allclose(a, c, atol=1e-6)
        np.testing.assert_allclose(b, d, atol=1e-6)
    np.testing.assert_allclose(float_forward(w1, X[:5]), m1.predict(X[:5], verbose=0), atol=1e-4)
    qm = quantize_model("B_mlp8", w1, X, 2.5 / 127)
    xq = np.clip(np.rint(X / (2.5 / 127)), -127, 127).astype(np.int8)
    cls, *_ = qm.predict_q(xq)
    pf = np.argmax(float_forward(w1, X), 1)
    assert np.mean(cls == pf) > 0.95
