"""Boucle GestBot partagée par le Raspberry Pi, le Studio et le simulateur.

image → (HandTracker) → Detection → caractéristiques → int8 → ArduinoLink → résultat + LED

La classification qui pilote les LED est TOUJOURS celle du firmware (Arduino réel ou
cœur C simulé). Les scores float32 / int8 Python ne sont calculés qu'à titre de
comparaison dans le Studio (mode « FLOAT32 / INT8 »).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from .communication.link import ArduinoLink
from .config import class_names, load_config
from .features import FeatureSpec, landmarks_to_features, quantize_features


@dataclass
class StepResult:
    t: float
    hand: bool
    reason: str
    handedness: str | None = None
    features: np.ndarray | None = None
    q_features: np.ndarray | None = None
    device_class: int | None = None
    device_conf: int | None = None
    device_scores: list[int] | None = None
    leds: int | None = None
    applied: bool = False
    flags: int = 0
    inference_us: int | None = None
    link_rtt_ms: float | None = None
    vision_ms: float | None = None
    float_probs: list[float] | None = None
    sent: bool = False
    streak: int = 0
    timings: dict = field(default_factory=dict)


class GestBotRuntime:
    def __init__(self, link: ArduinoLink, cfg: dict | None = None, float_model=None, mirrored: bool | None = None,
                 telemetry=None) -> None:
        self.cfg = cfg or load_config()
        self.spec = FeatureSpec.from_config(self.cfg)
        self.mirrored = bool(self.cfg["camera"]["mirrored"] if mirrored is None else mirrored)
        self.link = link
        self.names = class_names(self.cfg)
        self.float_model = float_model       # liste [(W, b, relu)] optionnelle (comparaison)
        self.telemetry = telemetry
        self.last: StepResult | None = None

    def step(self, landmarks_px: np.ndarray | None, image_size=None, handedness: str | None = None,
             vision_ms: float | None = None) -> StepResult:
        t = time.time()
        if landmarks_px is None:
            r = StepResult(t, False, "no_hand", vision_ms=vision_ms)
        else:
            fr = landmarks_to_features(landmarks_px, image_size, self.mirrored, self.spec)
            r = StepResult(t, fr.valid, fr.reason, handedness, fr.features if fr.valid else None,
                           vision_ms=vision_ms)
            if fr.valid:
                r.q_features = quantize_features(fr.features, self.spec)
                if self.float_model is not None:
                    from .quantization.int8 import float_forward
                    lg = float_forward(self.float_model, fr.features[None])[0]
                    e = np.exp(lg - lg.max())
                    r.float_probs = (e / e.sum()).tolist()
        if not self.link.ensure_connected():
            r.reason = r.reason if r.reason != "ok" else "link_down"
            self._log(r)
            return r
        try:
            # main absente / partielle / invalide : aucune commande, confirmation réinitialisée côté Arduino
            seq = self.link.send_features(r.q_features) if r.q_features is not None else self.link.send_no_hand()
            r.sent = True
            res, rtt = self.link.wait_result(seq)
        except ConnectionError:
            res, rtt = None, None
        if res is not None:
            r.device_class = res.cls if res.cls < 7 else None
            r.device_conf = res.confidence
            r.device_scores = res.scores
            r.leds = res.led_state
            r.applied = res.applied
            r.flags = res.flags
            r.inference_us = res.inference_us
            r.streak = res.streak
            r.link_rtt_ms = rtt
        self.last = r
        self._log(r)
        return r

    def _log(self, r: StepResult) -> None:
        if self.telemetry is not None:
            self.telemetry.log(r, self.names)
