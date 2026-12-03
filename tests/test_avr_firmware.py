"""Firmware COMPILÉ pour ATmega328P, exécuté dans un microcontrôleur simulé (simavr).

Vérifie le binaire réel (pas le code PC) : états des broches LED, protocole, budgets.
Simulation ≠ mesure physique : les valeurs restent des « hypothèses » tant qu'elles ne sont
pas mesurées sur l'Uno réel.
"""
import shutil

import numpy as np
import pytest

from gestbot.communication.protocol import EventCode, FrameParser, MsgType, Result, decode_device_frame, encode, \
    encode_features
from gestbot.config import classes, load_config

pytestmark = pytest.mark.skipif(not (shutil.which("avr-gcc") and shutil.which("pkg-config")),
                                reason="avr-gcc / simavr absents")
CL = {c.name: c for c in classes()}
ORDER = [c.name for c in classes()]


@pytest.fixture(scope="module")
def sizes():
    from gestbot.firmware_build import build_avr
    return build_avr("default")


@pytest.fixture(scope="module")
def sizes_wokwi():
    from gestbot.firmware_build import build_avr
    return build_avr("wokwi")


def run(schedule, sizes, extra=300):
    from gestbot.firmware_build import run_avr_sim
    r = run_avr_sim(schedule, sizes=sizes, extra_ms=extra)
    msgs = [decode_device_frame(f) for f in FrameParser().feed(r["tx"])]
    return r, msgs


def test_flash_and_static_ram_budget(sizes):
    from gestbot.firmware_build import ARDUINO_CORE_FLASH_EST, ARDUINO_SERIAL_RAM_EST
    b = load_config()["budgets"]
    assert sizes["flash_bytes"] + ARDUINO_CORE_FLASH_EST <= b["flash_bytes"]
    assert sizes["static_ram_bytes"] + ARDUINO_SERIAL_RAM_EST + 300 <= b["ram_bytes"]
    assert sizes["sections"].get(".data", 0) < 64     # chaînes et modèle en Flash, pas en RAM


def test_six_commands_on_simulated_uno_pins(sizes, test_vectors):
    sched, t = [], 50
    seq = 0
    plan = ["GAUCHE", "DROITE", "MAIN_OUVERTE", "SIGNE_V", "POUCE_LEVE", "POING_FERME"]
    for name in plan:
        for _ in range(2):
            sched.append((t, encode_features(seq, test_vectors[ORDER.index(name)])))
            t += 40
            seq += 1
    r, msgs = run(sched, sizes)
    leds = [m for _, m in r["leds"]]
    assert leds == [0] + [CL[n].led_mask for n in plan]      # broches PB1..PB3 de l'ATmega328P
    res = [m for m in msgs if isinstance(m, Result)]
    assert len(res) == 12 and [x.applied for x in res] == [False, True] * 6


def test_other_no_hand_corruption_and_timeout_on_avr(sizes, test_vectors):
    g, o = test_vectors[ORDER.index("GAUCHE")], test_vectors[ORDER.index("AUTRE")]
    bad = bytearray(encode_features(9, g))
    bad[20] ^= 0xFF
    sched = [(50, encode_features(0, g)), (90, encode_features(1, g)),        # GAUCHE appliqué
             (130, encode_features(2, o)), (170, encode_features(3, o)),      # AUTRE : inchangé
             (210, encode(MsgType.NO_HAND, 4)),                               # pas de main : inchangé
             (250, encode_features(5, g)), (290, bytes(bad)), (330, encode_features(6, g))]
    r, msgs = run(sched, sizes, extra=900)
    assert [m for _, m in r["leds"]] == [0, 1]                               # un seul changement
    codes = [m.code for m in msgs if hasattr(m, "code")]
    assert EventCode.BAD_CRC in codes and EventCode.LINK_TIMEOUT in codes
    last = [m for m in msgs if isinstance(m, Result)][-1]
    assert last.streak == 1  # trame corrompue → confirmation réinitialisée


def test_inference_time_and_stack_on_simulated_avr(sizes, qm):
    from gestbot.training.select import SELECTED
    X = np.load(SELECTED / "parity_inputs_int8.npy")[:40]
    sched = [(50 + 30 * i, encode_features(i, x)) for i, x in enumerate(X)]
    r, msgs = run(sched, sizes)
    res = [m for m in msgs if isinstance(m, Result)]
    cls, conf, probs, _ = qm.predict_q(X)
    assert [x.cls for x in res] == cls.tolist()                     # même classe que Python int8
    assert all(abs(int(a) - int(b)) <= 1 for x, p in zip(res, probs) for a, b in zip(x.scores, p))
    assert max(x.inference_us for x in res) <= load_config()["budgets"]["inference_ms"] * 1000
    stack = r["stats"]["stack_max_bytes"]
    assert 0 < stack < 400
    assert sizes["static_ram_bytes"] + stack + 157 <= load_config()["budgets"]["ram_bytes"]


def test_wokwi_scenario_replayed_in_simavr(sizes_wokwi):
    """Rejoue les commandes texte du scénario Wokwi (simulation/wokwi/gestbot.test.yaml) sur le
    firmware « wokwi » compilé, et vérifie les broches comme le ferait wokwi-cli."""
    cmds = [("t2", "GAUCHE"), ("t2", "GAUCHE"), ("t6", "AUTRE"), ("t6", "AUTRE"), ("n", None),
            ("t3", "DROITE"), ("t3", "DROITE"), ("t0", "MAIN_OUVERTE"), ("t0", "MAIN_OUVERTE"),
            ("t4", "SIGNE_V"), ("t4", "SIGNE_V"), ("t5", "POUCE_LEVE"), ("t5", "POUCE_LEVE"),
            ("t1", "POING_FERME"), ("t1", "POING_FERME")]
    sched = [(100 + 60 * i, f"!{c}\n".encode()) for i, (c, _) in enumerate(cmds)]
    r, _ = run(sched, sizes_wokwi)
    text = r["tx"].decode("latin-1")
    assert "S model=" in text and text.count("APPLIQUE") == 6 and "PAS_DE_MAIN" in text
    assert [m for _, m in r["leds"]] == [0, 0b001, 0b100, 0b111, 0b010, 0b101, 0b000]
