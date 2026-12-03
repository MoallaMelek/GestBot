"""Client PC : capture webcam, horodatage, envoi JPEG au Raspberry Pi, latence de bout en bout.

Lancement : `gestbot pc --host <ip_du_pi>`
"""
from __future__ import annotations

import logging
import socket
import threading
import time
from collections import deque

from .communication.video_stream import feedback_reader, send_frame
from .config import load_config

log = logging.getLogger("gestbot.pc")


class PCClient:
    def __init__(self, host: str, cfg: dict | None = None, source=None, preview: bool = True) -> None:
        self.cfg = cfg or load_config()
        self.host = host
        self.source = source          # objet .read() -> (ok, frame) ; webcam par défaut
        self.preview = preview
        self.stop = threading.Event()
        self.latencies_ms: deque[float] = deque(maxlen=500)
        self.last_feedback: dict = {}
        self.frame_id = 0

    def _open_camera(self):
        import cv2
        c = self.cfg["camera"]
        cap = cv2.VideoCapture(int(c["index"]))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, c["width"])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, c["height"])
        if not cap.isOpened():
            raise RuntimeError("webcam introuvable (camera.index dans configs/gestbot.yaml)")
        return cap

    def _on_feedback(self, rec: dict) -> None:
        self.last_feedback = rec
        if "t_capture" in rec:
            self.latencies_ms.append((time.time() - rec["t_capture"]) * 1000)

    def _connect(self) -> socket.socket:
        net = self.cfg["network"]
        s = socket.create_connection((self.host, net["port"]), timeout=net["connect_timeout_s"])
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(None)
        return s

    def run(self, max_frames: int | None = None) -> None:
        import cv2
        net = self.cfg["network"]
        cap = self.source or self._open_camera()
        period = 1.0 / float(net["max_fps"])
        backoff = 0.5
        sent = 0
        while not self.stop.is_set():
            try:
                sock = self._connect()
                backoff = 0.5
                log.info("connecté au Raspberry Pi %s:%s", self.host, net["port"])
            except OSError as e:
                log.warning("connexion impossible (%s) — nouvel essai dans %.1fs", e, backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, 5.0)
                continue
            threading.Thread(target=feedback_reader, args=(sock, self._on_feedback, self.stop),
                             daemon=True).start()
            try:
                while not self.stop.is_set():
                    t0 = time.time()
                    ok, frame = cap.read()
                    if not ok:
                        log.error("lecture webcam impossible")
                        time.sleep(0.1)
                        continue
                    ok, jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(net["jpeg_quality"])])
                    send_frame(sock, self.frame_id, t0, jpg.tobytes())
                    self.frame_id += 1
                    sent += 1
                    if self.preview:
                        self._draw_preview(frame)
                        if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                            self.stop.set()
                    if max_frames and sent >= max_frames:
                        self.stop.set()
                    time.sleep(max(0.0, period - (time.time() - t0)))
            except OSError as e:
                log.warning("liaison perdue (%s) — reconnexion", e)
            finally:
                sock.close()

    def _draw_preview(self, frame) -> None:
        import cv2
        fb = self.last_feedback
        lat = sorted(self.latencies_ms)
        p50 = lat[len(lat) // 2] if lat else float("nan")
        leds = fb.get("leds") or 0
        for i, col in enumerate([(0, 0, 255), (0, 220, 255), (0, 200, 0)]):
            cv2.circle(frame, (30 + 40 * i, 30), 14, col if leds & (1 << i) else (60, 60, 60), -1)
        cv2.putText(frame, f"latence p50 {p50:.0f} ms  {fb.get('reason', '')}", (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow("GestBot PC", cv2.flip(frame, 1))  # aperçu en miroir pour l'utilisateur uniquement
