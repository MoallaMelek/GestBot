"""Quantification INT8 : requantification, parité Python INT8 ⇄ C INT8 (≥ 200 exemples, ±1),
écart FLOAT32 → INT8, export des en-têtes."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

from gestbot.config import load_config
from gestbot.quantization.int8 import quantize_multiplier
from gestbot.simulation.native import c_infer
from gestbot.training.select import SELECTED

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("m", [1e-6, 3.3e-4, 0.0123, 0.5, 0.99999, 1.7])
def test_quantize_multiplier_precision(m):
    m0, sh = quantize_multiplier(m)
    assert (1 << 30) <= m0 < (1 << 31)
    assert abs(m0 * 2.0 ** -(31 + sh) - m) / m < 1e-9


def test_requant_python_equals_c(lib, qm):
    rng = np.random.default_rng(1)
    L = qm.layers[0]
    for _ in range(2000):
        acc = int(rng.integers(-(2**21), 2**21))
        c = int(rng.integers(0, L.n_out))
        n = 31 + int(L.shift[c])
        py = ((acc * int(L.m0[c]) + (1 << (n - 1))) >> n) + L.zp_out
        py = max(-128, min(127, py))
        assert lib.gb_requant(acc, int(L.m0[c]), int(L.shift[c]), L.zp_out) == py


@pytest.mark.synthetic
def test_parity_python_int8_vs_c_int8_200plus(lib, qm):
    X = np.load(SELECTED / "parity_inputs_int8.npy")
    cfg = load_config()
    assert len(X) >= cfg["quantization"]["parity_min_samples"]
    tol = cfg["quantization"]["parity_tolerance"]
    cls, conf, probs, logits = qm.predict_q(X)
    mism = 0
    for i, x in enumerate(X):
        lg, pr, c = c_infer(lib, x)
        assert np.abs(np.array(lg) - logits[i].astype(int)).max() <= tol
        assert np.abs(np.array(pr) - probs[i].astype(int)).max() <= tol
        mism += c != cls[i]
    assert mism == 0


def test_parity_on_random_inputs(lib, qm):
    """Entrées hors distribution (saturation, extrêmes) : toujours bit-exact."""
    rng = np.random.default_rng(5)
    X = rng.integers(-127, 128, (300, 42)).astype(np.int8)
    X[:10] = 127
    X[10:20] = -127
    cls, _, probs, logits = qm.predict_q(X)
    for i, x in enumerate(X):
        lg, pr, c = c_infer(lib, x)
        assert list(lg) == logits[i].tolist() and list(pr) == probs[i].tolist() and c == cls[i]


def test_model_id_matches_firmware(lib, qm):
    assert lib.gb_model_id() == qm.model_id()
    man = json.loads((ROOT / "firmware/generated/model_manifest.json").read_text(encoding="utf-8"))
    assert int(man["model_id"], 16) == qm.model_id()


def test_float_to_int8_drop_within_budget():
    rep = json.loads((ROOT / "reports/benchmark.json").read_text(encoding="utf-8"))
    sel = rep["selected"]
    budget = load_config()["quantization"]["max_accuracy_drop_pts"]
    assert rep["benchmark_val"][sel]["val_drop_pts"] <= budget
    assert rep["test"][sel]["drop_pts"] <= budget


def test_generated_headers_consistent(qm):
    gen = ROOT / "firmware" / "generated"
    for f in ["model_data.h", "model_config.h", "quantization_config.h", "labels.h", "test_vectors.h"]:
        txt = (gen / f).read_text(encoding="utf-8")
        assert "AUTO-GENERATED" in txt
    data = (gen / "model_data.h").read_text(encoding="utf-8")
    assert data.count("GB_PROGMEM") >= 4 * len(qm.layers) + 2   # tout le modèle en Flash
    cfgh = (gen / "model_config.h").read_text(encoding="utf-8")
    assert f"#define GB_N_PARAMS {qm.n_params}" in cfgh
    assert re.search(rf"GB_DEFAULT_THRESHOLD_U8 {qm.threshold_u8}\b", cfgh)
    w0 = re.search(r"GB_L0_W\[\d+\] GB_PROGMEM = \{([^}]*)\}", data).group(1)
    vals = np.array([int(v) for v in w0.replace("\n", " ").split(",") if v.strip()])
    assert np.array_equal(vals, qm.layers[0].w.reshape(-1))


def test_int8_inference_constraints(qm):
    for L in qm.layers:
        assert L.w.dtype == np.int8 and L.b.dtype == np.int32 and np.abs(L.w).max() <= 127
        if L.relu:
            assert L.zp_out == -128
    assert qm.softmax_lut[0] == 65535 and np.all(np.diff(qm.softmax_lut.astype(int)) <= 0)
