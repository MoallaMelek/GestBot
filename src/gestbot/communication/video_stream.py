"""Flux vidéo PC → Raspberry Pi sur le réseau local (TCP) + canal retour.

Aller (PC → Pi), une trame par image :
    MAGIC "GBF1" | frame_id u32 | t_capture f64 (horloge PC, s) | len u32 | JPEG[len]
Retour (Pi → PC), une ligne JSON par image traitée :
    {"frame_id", "t_capture", "cls", "conf", "leds", "applied", "reason", "pi_ms"}
Le PC calcule la latence de bout en bout avec SA propre horloge (pas de synchronisation
d'horloges nécessaire) : maintenant − t_capture.
JPEG : ~15–30 Ko en 640×480 qualité 80 → ~0,5 Mo/s à 20 i/s, compatible Wi-Fi/Ethernet.
"""
from __future__ import annotations

import json
import math
import socket
import struct
import threading

MAGIC = b"GBF1"
HEADER = struct.Struct("<4sIdI")
MAX_JPEG = 2_000_000


def send_frame(sock: socket.socket, frame_id: int, t_capture: float, jpeg: bytes) -> None:
    if not 0 < len(jpeg) <= MAX_JPEG or not math.isfinite(t_capture):
        raise ValueError("trame vidéo invalide")
    sock.sendall(HEADER.pack(MAGIC, frame_id & 0xFFFFFFFF, t_capture, len(jpeg)) + jpeg)


def recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("connexion fermée")
        buf += chunk
    return bytes(buf)


def recv_frame(sock: socket.socket) -> tuple[int, float, bytes]:
    magic, fid, t, n = HEADER.unpack(recv_exact(sock, HEADER.size))
    if magic != MAGIC or not 0 < n <= MAX_JPEG or not math.isfinite(t):
        raise ValueError("en-tête de trame vidéo invalide")
    return fid, t, recv_exact(sock, n)


class LatestFrame:
    """Ne garde que l'image la plus récente : on privilégie la latence au débit."""

    def __init__(self) -> None:
        self._cv = threading.Condition()
        self._item = None
        self.dropped = 0
        self.received = 0

    def put(self, item) -> None:
        with self._cv:
            if self._item is not None:
                self.dropped += 1
            self._item = item
            self.received += 1
            self._cv.notify()

    def get(self, timeout: float = 1.0):
        with self._cv:
            if self._item is None:
                self._cv.wait(timeout)
            item, self._item = self._item, None
            return item


def send_feedback(sock: socket.socket, rec: dict) -> None:
    sock.sendall((json.dumps(rec) + "\n").encode())


def feedback_reader(sock: socket.socket, on_record, stop: threading.Event) -> None:
    f = sock.makefile("r", encoding="utf-8")
    try:
        for line in f:
            if stop.is_set():
                break
            try:
                on_record(json.loads(line))
            except json.JSONDecodeError:
                continue
    except (OSError, ValueError):
        pass
