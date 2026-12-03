"""Intégration de bout en bout (Software-in-the-Loop) :
landmarks → caractéristiques → int8 → protocole → cœur C du firmware → LED,
et chaîne réseau PC → Raspberry Pi → Arduino virtuel avec canal retour de latence."""
import socket
import threading
import time

import numpy as np
import pytest

from gestbot.communication.link import ArduinoLink
from gestbot.config import classes, load_config
from gestbot.runtime import GestBotRuntime
from gestbot.simulation.virtual_arduino import ManualClock, VirtualArduino
from tests.conftest import right_hand_landmarks

CL = {c.name: c for c in classes()}


def make_runtime():
    clock = ManualClock()
    link = ArduinoLink(lambda: VirtualArduino(clock=clock), clock=clock, sleep=lambda s: clock.advance(s))
    assert link.connect()
    return GestBotRuntime(link), link, clock


@pytest.mark.synthetic
def test_pipeline_drives_leds_through_c_core(qm):
    rt, link, clock = make_runtime()
    link.set_threshold(0)                              # isole la logique (le seuil est testé ailleurs)
    link.poll()
    for name in ["GAUCHE", "DROITE", "MAIN_OUVERTE", "SIGNE_V", "POUCE_LEVE", "POING_FERME"]:
        lm = right_hand_landmarks(name, seed=21)
        r1 = rt.step(lm, (640, 480))
        clock.advance(0.066)
        r2 = rt.step(lm, (640, 480))
        clock.advance(0.066)
        # la classe vient du firmware ; elle doit égaler la prédiction Python int8 de ces caractéristiques
        cls, _, _, _ = qm.predict_q(r2.q_features[None])
        assert r2.device_class == int(cls[0])
        if r1.device_class == r2.device_class and r2.device_class != CL["AUTRE"].index:
            assert r2.leds == list(CL.values())[r2.device_class].led_mask


def test_no_hand_and_partial_hand_send_no_command():
    rt, link, clock = make_runtime()
    r = rt.step(None)
    assert r.sent and r.device_class is None and r.leds == 0
    lm = right_hand_landmarks("GAUCHE") + np.array([0, 400])     # main sortie du cadre
    r = rt.step(lm, (640, 480))
    assert r.reason == "partial_hand" and r.device_class is None


def test_disconnect_and_reconnect():
    clock = ManualClock()
    state = {"fail": False}

    def factory():
        if state["fail"]:
            raise OSError("port absent")
        return VirtualArduino(clock=clock)

    link = ArduinoLink(factory, clock=clock, sleep=lambda s: clock.advance(s))
    rt = GestBotRuntime(link)
    assert link.ensure_connected()
    link.close()
    state["fail"] = True
    r = rt.step(None)
    assert r.reason == "no_hand" and not r.sent and not link.connected
    state["fail"] = False
    clock.advance(1.0)
    r = rt.step(None)
    assert r.sent and link.connected and link.stats.reconnects >= 1


def test_incompatible_model_detected(monkeypatch):
    import gestbot.communication.link as L
    monkeypatch.setattr(L, "expected_model_id", lambda: 0x12345678)
    clock = ManualClock()
    link = ArduinoLink(lambda: VirtualArduino(clock=clock), strict_model_check=True, clock=clock,
                       sleep=lambda s: clock.advance(s))
    assert not link.connect() and "incompatibilité" in link.last_error


class FakeTracker:
    """Remplace MediaPipe : renvoie des landmarks synthétiques (pas de caméra en CI)."""

    def __init__(self, seq):
        self.seq, self.i = seq, 0

    def process(self, frame, ts):
        from gestbot.vision.hand_tracker import Detection
        name = self.seq[min(self.i, len(self.seq) - 1)]
        self.i += 1
        if name is None:
            return None
        return Detection(right_hand_landmarks(name, seed=5), "right", 0.99, (640, 480), 1.0)


@pytest.mark.synthetic
def test_network_pc_to_pi_to_virtual_arduino():
    import cv2

    from gestbot.communication.video_stream import feedback_reader, send_frame
    from gestbot.pi_server import PiServer
    cfg = load_config()
    seq = ["GAUCHE"] * 4 + [None] * 2 + ["DROITE"] * 4
    pi = PiServer(cfg, mode="virtual", tracker=FakeTracker(seq))
    pi.link.result_timeout_s = 1.0
    th = threading.Thread(target=pi.serve, kwargs={"host": "127.0.0.1", "port": 0, "max_frames": len(seq)},
                          daemon=True)
    th.start()
    for _ in range(100):
        if hasattr(pi, "bound_port"):
            break
        time.sleep(0.05)
    feedback, stop = [], threading.Event()
    s = socket.create_connection(("127.0.0.1", pi.bound_port))
    threading.Thread(target=feedback_reader, args=(s, feedback.append, stop), daemon=True).start()
    jpg = cv2.imencode(".jpg", np.zeros((48, 64, 3), np.uint8))[1].tobytes()
    for i in range(len(seq)):
        send_frame(s, i, time.time(), jpg)
        deadline = time.time() + 5
        while len(feedback) <= i and time.time() < deadline:
            time.sleep(0.005)
    th.join(5)
    stop.set()
    s.close()
    assert len(feedback) == len(seq)
    assert [f["reason"] for f in feedback[4:6]] == ["no_hand", "no_hand"]
    lat = [(f["frame_id"], f["pi_ms"]) for f in feedback]
    assert all(ms < 1000 for _, ms in lat)
    leds = [f["leds"] for f in feedback]
    assert leds[-1] in (CL["DROITE"].led_mask, CL["GAUCHE"].led_mask, 0)
