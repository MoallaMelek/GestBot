"""Arduino virtuel de secours, en Python pur.

Utilisé quand aucun compilateur C n'est disponible (cas fréquent sous Windows) :
il reproduit le comportement du firmware (protocole série, inférence int8
bit-exacte, règle de confirmation) à partir du modèle quantifié sauvegardé.
La parité avec le cœur C est vérifiée par tests/test_py_core.py.
"""
from __future__ import annotations

import struct
import time
from collections import deque

import numpy as np

from ..communication.protocol import (
    FLAG_APPLIED, FLAG_LOW_CONF, FLAG_OTHER, SOF, VERSION, EventCode, FrameParser, MsgType, crc8,
)
from ..config import REPO_ROOT, classes, load_config

NO_CLASS = 0xFF
LINK_TIMEOUT_MS = 600


class PyArduino:
    backend = "python"

    def __init__(self, model=None, clock=None, threshold: int | None = None, confirmations: int | None = None) -> None:
        from ..quantization.int8 import QuantizedModel
        cfg = load_config()
        self.model = model or QuantizedModel.load(REPO_ROOT / "models" / "selected" / "model_int8")
        self.masks = [None if c.leds is None else (c.leds[0] | c.leds[1] << 1 | c.leds[2] << 2) for c in classes(cfg)]
        self.other = next(i for i, c in enumerate(classes(cfg)) if c.leds is None)
        self.n_conf = int(confirmations or cfg["decision"]["confirmations"])
        self.threshold = int(threshold if threshold is not None else self.model.threshold_u8)
        self._clock = clock or time.monotonic
        self._t0 = self._clock()
        self._rx: deque[int] = deque()
        self._parser = FrameParser()
        self._seq = 0
        self.rx_ok = self.rx_bad = 0
        self.leds = 0
        self.led_history: list[tuple[float, int]] = []
        self.connected = True
        self._reset_conf()
        self._last_rx = self.now_ms()
        self._link_ok = False
        self._event(EventCode.BOOT)
        self._status()

    # ------------------------------------------------------------ utilitaires
    def now_ms(self) -> int:
        return int((self._clock() - self._t0) * 1000)

    def model_id(self) -> int:
        return self.model.model_id()

    def _reset_conf(self) -> None:
        self.last_cls, self.streak = NO_CLASS, 0

    def _send(self, t: int, payload: bytes) -> None:
        body = bytes([VERSION, t, self._seq & 0xFF, len(payload)]) + payload
        self._seq += 1
        self._rx.extend(bytes([SOF]) + body + bytes([crc8(body)]))

    def _event(self, code: int, detail: int = 0) -> None:
        self._send(MsgType.EVENT, bytes([int(code), detail]))

    def _status(self) -> None:
        self._send(MsgType.STATUS, struct.pack("<BBBIBBHH", VERSION, 1, 0, self.model_id(), self.threshold,
                                               self.leds, self.rx_ok & 0xFFFF, self.rx_bad & 0xFFFF))

    def _set_leds(self, m: int) -> None:
        self.leds = m
        self.led_history.append((self._clock(), m))

    # ------------------------------------------------------------ logique firmware
    def _decide(self, cls: int, conf: int) -> int:
        if cls >= 7 or conf < self.threshold:
            self._reset_conf()
            return FLAG_LOW_CONF
        if cls == self.last_cls:
            self.streak = min(self.streak + 1, 255)
        else:
            self.last_cls, self.streak = cls, 1
        if cls == self.other:
            return FLAG_OTHER
        if self.streak >= self.n_conf:
            m = self.masks[cls]
            if m is not None and m != self.leds:
                self._set_leds(m)
                return FLAG_APPLIED
        return 0

    def _result(self, seq: int, cls: int, conf: int, probs, flags: int, us: int) -> None:
        self._send(MsgType.RESULT, struct.pack("<BBB7sBBHB", seq, cls, conf, bytes(probs), self.leds,
                                               flags, min(us, 65535), self.streak))

    def _handle(self, f) -> None:
        self.rx_ok += 1
        self._last_rx, self._link_ok = self.now_ms(), True
        if f.type == MsgType.FEATURES and len(f.payload) == 42:
            t0 = time.perf_counter()
            x = np.frombuffer(f.payload, np.int8)
            cls, conf, p, _ = self.model.predict_q(x)
            us = int((time.perf_counter() - t0) * 1e6)
            flags = self._decide(int(cls[0]), int(conf[0]))
            self._result(f.seq, int(cls[0]), int(conf[0]), p[0].tolist(), flags, us)
        elif f.type == MsgType.NO_HAND:
            self._reset_conf()
            self._result(f.seq, NO_CLASS, 0, [0] * 7, 0, 0)
        elif f.type == MsgType.PING:
            self._status()
        elif f.type == MsgType.RESET:
            self._reset_conf()
            self._set_leds(0)
            self._event(EventCode.RESET)
            self._status()
        elif f.type == MsgType.SET_THRESHOLD and len(f.payload) == 1:
            self.threshold = f.payload[0]
            self._reset_conf()
            self._status()
        else:
            self.rx_bad += 1
            self._reset_conf()
            self._event(EventCode.BAD_PAYLOAD if f.type in (MsgType.FEATURES, MsgType.SET_THRESHOLD)
                        else EventCode.UNKNOWN_TYPE)

    # ------------------------------------------------------------ interface transport
    def write(self, data: bytes) -> int:
        if not self.connected:
            raise ConnectionError("Arduino virtuel déconnecté")
        before = sum(self._parser.errors.values())
        for f in self._parser.feed(data):
            self._handle(f)
        bad = sum(self._parser.errors.values()) - before
        if bad:
            self.rx_bad += bad
            self._reset_conf()
        return len(data)

    def tick(self) -> None:
        if self._link_ok and self.now_ms() - self._last_rx > LINK_TIMEOUT_MS:
            self._link_ok = False
            self._reset_conf()
            self._event(EventCode.LINK_TIMEOUT)

    def read(self, n: int = 4096) -> bytes:
        self.tick()
        out = bytearray()
        while self._rx and len(out) < n:
            out.append(self._rx.popleft())
        return bytes(out)

    @property
    def in_waiting(self) -> int:
        return len(self._rx)

    def close(self) -> None:
        self.connected = False

    def reopen(self) -> None:
        self.connected = True
