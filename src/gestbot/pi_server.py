"""Service Raspberry Pi : réception du flux, landmarks, normalisation, int8, envoi à l'Arduino.

Lancement : `gestbot pi --port /dev/ttyACM0`  (ou `--virtual` pour simuler l'Arduino).
"""
from __future__ import annotations

import logging
import socket
import threading
import time

import numpy as np

from .communication.link import ArduinoLink, make_transport_factory
from .communication.video_stream import LatestFrame, recv_frame, send_feedback
from .config import load_config
from .monitoring.telemetry import Telemetry
from .runtime import GestBotRuntime

log = logging.getLogger("gestbot.pi")


class PiServer:
    def __init__(self, cfg: dict | None = None, mode: str = "serial", serial_port: str | None = None,
                 tracker=None, telemetry: Telemetry | None = None) -> None:
        self.cfg = cfg or load_config()
        self.link = ArduinoLink(make_transport_factory(mode, self.cfg, serial_port))
        self.tracker = tracker
        self.runtime = GestBotRuntime(self.link, self.cfg, telemetry=telemetry)
        self.frames = LatestFrame()
        self.stop = threading.Event()
        self.client: socket.socket | None = None
        self.health = {"client": False, "arduino": False, "fps": 0.0, "last_error": ""}
        self._lock = threading.Lock()

    def _get_tracker(self):
        if self.tracker is None:
            from .vision.hand_tracker import HandTracker
            self.tracker = HandTracker(self.cfg)
        return self.tracker

    # ------------------------------------------------------------------ réseau
    def _receiver(self, conn: socket.socket) -> None:
        try:
            while not self.stop.is_set():
                self.frames.put(recv_frame(conn) + (time.time(),))
        except (ConnectionError, OSError, ValueError) as e:
            self.health["last_error"] = f"flux vidéo : {e}"
        finally:
            with self._lock:
                self.client = None
            self.health["client"] = False

    def _acceptor(self, srv: socket.socket) -> None:
        while not self.stop.is_set():
            try:
                conn, addr = srv.accept()
            except OSError:
                continue
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with self._lock:
                if self.client is not None:
                    try:
                        self.client.close()
                    except OSError:
                        pass
                self.client = conn
            self.health["client"] = True
            log.info("PC connecté : %s", addr)
            threading.Thread(target=self._receiver, args=(conn,), daemon=True).start()

    # ------------------------------------------------------------------ traitement
    def process_one(self, timeout: float = 1.0) -> dict | None:
        import cv2
        item = self.frames.get(timeout)
        if item is None:
            return None
        fid, t_cap, jpeg, t_rx = item
        frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return {"frame_id": fid, "reason": "jpeg_invalide"}
        t0 = time.perf_counter()
        det = self._get_tracker().process(frame, int(t_rx * 1000))
        vis_ms = (time.perf_counter() - t0) * 1000
        r = self.runtime.step(None if det is None else det.landmarks_px,
                              None if det is None else det.image_size,
                              None if det is None else det.handedness, vis_ms)
        self.health["arduino"] = self.link.connected
        rec = {"frame_id": fid, "t_capture": t_cap, "cls": r.device_class, "conf": r.device_conf,
               "leds": r.leds, "applied": r.applied, "reason": r.reason,
               "pi_ms": round((time.time() - t_rx) * 1000, 2), "vision_ms": round(vis_ms, 2),
               "infer_us": r.inference_us}
        with self._lock:
            c = self.client
        if c is not None:
            try:
                send_feedback(c, rec)
            except OSError:
                pass
        return rec

    def serve(self, host: str | None = None, port: int | None = None, max_frames: int | None = None) -> None:
        net = self.cfg["network"]
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((host or net["host"], port or net["port"]))
        srv.listen(1)
        srv.settimeout(0.5)
        self.bound_port = srv.getsockname()[1]
        threading.Thread(target=self._acceptor, args=(srv,), daemon=True).start()
        log.info("En écoute sur %s:%s", host or net["host"], self.bound_port)
        self.link.ensure_connected()
        n, t_last, k = 0, time.time(), 0
        try:
            while not self.stop.is_set():
                rec = self.process_one(0.5)
                if rec is None:
                    self.link.ensure_connected()
                    if self.link.connected:
                        self.link.poll()   # détection de timeout côté Arduino visible dans la télémétrie
                    continue
                n += 1
                k += 1
                if time.time() - t_last > 2:
                    self.health["fps"] = k / (time.time() - t_last)
                    log.info("fps=%.1f arduino=%s %s", self.health["fps"], self.link.connected,
                             self.link.last_error)
                    t_last, k = time.time(), 0
                if max_frames and n >= max_frames:
                    break
        finally:
            self.stop.set()
            srv.close()
            self.link.close()
