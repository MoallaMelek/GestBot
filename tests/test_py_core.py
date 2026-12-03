"""L'Arduino virtuel Python (secours sans compilateur C) doit se comporter exactement comme le cœur C."""
import numpy as np

from gestbot.communication.link import ArduinoLink
from gestbot.simulation.py_core import PyArduino
from gestbot.simulation.virtual_arduino import ManualClock, VirtualArduino


def _run(transport_factory, seq):
    link = ArduinoLink(transport_factory)
    assert link.connect()
    out = []
    for x in seq:
        s = link.send_features(x) if x is not None else link.send_no_hand()
        r, _ = link.wait_result(s)
        out.append((r.cls, r.confidence, tuple(r.scores), r.led_state, r.flags, r.streak))
    link.close()
    return out


def test_python_core_matches_c_core():
    rng = np.random.default_rng(3)
    X = np.load("models/selected/parity_inputs_int8.npy")[:150]
    seq = []
    for x in X:                     # répétitions pour déclencher la confirmation
        seq += [x] * int(rng.integers(1, 4))
        if rng.random() < 0.15:
            seq.append(None)
    c = _run(lambda: VirtualArduino(clock=ManualClock()), seq)
    py = _run(lambda: PyArduino(clock=ManualClock()), seq)
    assert c == py
    assert any(f & 1 for *_, f, _ in c)   # au moins une commande appliquée
