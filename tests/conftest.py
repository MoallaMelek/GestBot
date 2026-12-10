import os
import sys
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="session", autouse=True)
def _prebuild_c_core():
    """Compile le cœur C une fois avant les tests (la 1re compilation peut être lente sous Windows)."""
    from gestbot.simulation.native import build_shared, find_c_compiler
    if find_c_compiler():
        build_shared()


@pytest.fixture(scope="session")
def lib():
    from gestbot.simulation.native import load_library
    return load_library()


@pytest.fixture(scope="session")
def qm():
    from gestbot.training.select import load_selected
    return load_selected()


@pytest.fixture(scope="session")
def test_vectors():
    """Vecteurs int8 embarqués dans firmware/generated/test_vectors.h (un par classe)."""
    import re
    txt = (ROOT / "firmware" / "generated" / "test_vectors.h").read_text(encoding="utf-8")
    body = txt.split("GB_TV_X")[1].split("};")[0]
    rows = re.findall(r"\{([-0-9, ]+)\}", body)
    return [np.array([int(v) for v in r.split(",")], np.int8) for r in rows]


@pytest.fixture
def vclock():
    from gestbot.simulation.virtual_arduino import ManualClock
    return ManualClock()


@pytest.fixture
def device(vclock):
    from gestbot.simulation.virtual_arduino import VirtualArduino
    return VirtualArduino(clock=vclock)


def right_hand_landmarks(gesture="MAIN_OUVERTE", seed=0, left=False, mirrored=False):
    from gestbot.data.synthetic import make_participants, render_landmarks
    rng = np.random.default_rng(seed)
    p = make_participants(1, seed)[0]
    cond = {"distance": "moyenne", "eclairage": "bon", "fond": "uni", "gants": "non"}
    return render_landmarks(gesture, rng, p, cond, left, image_mirrored=mirrored)
