"""Arduino virtuel : le cœur C du firmware exécuté sur PC, derrière la même
interface « transport série » que le vrai port USB (write / read).

Les LED virtuelles reflètent exactement ce que le firmware commande.
"""
from __future__ import annotations

import threading
import time
from collections import deque

from .native import HAL, LEDS_CB, MICROS_CB, WRITE_CB, load_library

_LOCK = threading.Lock()   # une seule instance du cœur C par processus (état global C)


class VirtualArduino:
    backend = "c"

    def __init__(self, clock=None, lib=None) -> None:
        self.lib = lib or load_library()
        self._clock = clock or (lambda: time.monotonic())
        self._t0 = self._clock()
        self._rx = deque()           # octets émis par le « firmware » vers l'hôte
        self.led_history: list[tuple[float, int]] = []
        self.leds = 0
        self.connected = True
        self._cb_write = WRITE_CB(self._on_write)
        self._cb_leds = LEDS_CB(self._on_leds)
        self._cb_micros = MICROS_CB(self._on_micros)
        self._hal = HAL(self._cb_write, self._cb_leds, self._cb_micros)
        with _LOCK:
            self.lib.gb_core_init(self._hal, self.now_ms())

    # ---- horloge virtuelle
    def now_ms(self) -> int:
        return int((self._clock() - self._t0) * 1000) & 0xFFFFFFFF

    def _on_micros(self) -> int:
        return int((self._clock() - self._t0) * 1e6) & 0xFFFFFFFF

    def _on_write(self, data, n) -> None:
        self._rx.extend(data[i] for i in range(n))

    def _on_leds(self, mask: int) -> None:
        self.leds = int(mask)
        self.led_history.append((self._clock(), self.leds))

    # ---- interface transport (identique à serial.Serial pour l'hôte)
    def write(self, data: bytes) -> int:
        if not self.connected:
            raise ConnectionError("Arduino virtuel déconnecté")
        with _LOCK:
            now = self.now_ms()
            for b in data:
                self.lib.gb_core_feed(b, now)
        return len(data)

    def read(self, n: int = 4096) -> bytes:
        self.tick()
        out = bytearray()
        while self._rx and len(out) < n:
            out.append(self._rx.popleft())
        return bytes(out)

    @property
    def in_waiting(self) -> int:
        return len(self._rx)

    def tick(self) -> None:
        with _LOCK:
            self.lib.gb_core_tick(self.now_ms())

    def state(self):
        return self.lib.gb_core_state().contents

    def close(self) -> None:
        self.connected = False

    def reopen(self) -> None:
        self.connected = True


class ManualClock:
    """Horloge contrôlée par les tests (déterministe)."""

    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds
