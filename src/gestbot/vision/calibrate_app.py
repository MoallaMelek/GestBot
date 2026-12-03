"""`gestbot calibrate` : pointer l'index vers SA droite pendant ~3 s, la config est mise à jour."""
from __future__ import annotations

import time

from ..config import load_config
from .calibration import infer_mirrored, write_mirrored


def run_calibration(seconds: float = 3.0) -> bool | None:
    import cv2

    from .hand_tracker import HandTracker, draw_hand
    cfg = load_config()
    tracker = HandTracker(cfg)
    cap = cv2.VideoCapture(int(cfg["camera"]["index"]))
    samples, t0 = [], None
    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        det = tracker.process(frame)
        view = frame.copy()
        if det is not None:
            draw_hand(view, det.landmarks_px)
            t0 = t0 or time.time()
            samples.append(det.landmarks_px)
        cv2.putText(view, "Pointez l'index vers VOTRE DROITE", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                    (0, 255, 255), 2)
        cv2.imshow("GestBot — calibration (image brute, non miroir)", view)
        if (cv2.waitKey(1) & 0xFF) in (27, ord("q")) or (t0 and time.time() - t0 > seconds):
            break
    cap.release()
    tracker.close()
    cv2.destroyAllWindows()
    mirrored, info = infer_mirrored(samples)
    if mirrored is None:
        print(f"Calibration non concluante {info} — recommencer avec un geste net.")
        return None
    write_mirrored(mirrored)
    print(f"camera.mirrored = {mirrored} écrit dans configs/gestbot.yaml ({info})")
    return mirrored
