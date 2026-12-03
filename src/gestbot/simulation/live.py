"""Démo Software-in-the-Loop sans interface web : vraie webcam, vrai MediaPipe, vraies
caractéristiques, vrai modèle int8 dans le cœur C du firmware, trois LED virtuelles.

`gestbot sim live` (Arduino virtuel) ou `gestbot sim live --device serial --port COM3` (vraie carte).
"""
from __future__ import annotations

import time

from ..communication.link import ArduinoLink, make_transport_factory
from ..config import class_names, load_config
from ..monitoring.telemetry import Telemetry
from ..runtime import GestBotRuntime


def run_live(device: str = "virtual", port: str | None = None) -> None:
    import cv2

    from ..vision.hand_tracker import HandTracker, draw_hand
    cfg = load_config()
    names = class_names(cfg)
    link = ArduinoLink(make_transport_factory(device, cfg, port))
    rt = GestBotRuntime(link, cfg, telemetry=Telemetry("live"))
    tracker = HandTracker(cfg)
    cap = cv2.VideoCapture(int(cfg["camera"]["index"]))
    if not cap.isOpened():
        raise RuntimeError("webcam introuvable")
    t_last, n, fps = time.time(), 0, 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        det = tracker.process(frame)
        r = rt.step(None if det is None else det.landmarks_px, None if det is None else det.image_size,
                    None if det is None else det.handedness, None if det is None else det.latency_ms)
        view = frame.copy()
        if det is not None:
            draw_hand(view, det.landmarks_px)
        if not cfg["camera"]["mirrored"]:
            view = cv2.flip(view, 1)
        leds = r.leds or 0
        for i, col in enumerate([(0, 0, 255), (0, 220, 255), (0, 200, 0)]):
            cv2.circle(view, (50 + 70 * i, 60), 26, col if leds & (1 << i) else (55, 55, 55), -1)
        label = "PAS DE MAIN" if not r.hand else (names[r.device_class] if r.device_class is not None else "?")
        cv2.putText(view, f"{label}  p={r.device_conf}", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        n += 1
        if time.time() - t_last > 1:
            fps, n, t_last = n / (time.time() - t_last), 0, time.time()
        cv2.putText(view, f"{fps:.1f} i/s  {device}  inf={r.inference_us}us", (20, 460),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.imshow("GestBot — simulation (LED virtuelles)", view)
        if cv2.waitKey(1) & 0xFF in (27, ord("q")):
            break
    cap.release()
    tracker.close()
    cv2.destroyAllWindows()
