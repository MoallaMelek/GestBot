"""Liaison hôte ⇄ Arduino (réel via USB série, ou virtuel via le cœur C simulé).

Même code dans les deux modes : seul le « transport » change.
* connexion + poignée de main (STATUS) + contrôle de compatibilité modèle/firmware ;
* envoi FEATURES / NO_HAND avec numéro de séquence ;
* réception RESULT / STATUS / EVENT, latence par séquence ;
* reconnexion automatique avec temporisation croissante.
"""
from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from ..config import REPO_ROOT, load_config
from .protocol import EventCode, FrameParser, MsgType, Result, Status, decode_device_frame, encode, \
    encode_features


class SerialTransport:
    """Adaptateur pyserial ; DTR désactivé pour limiter le reset automatique de l'Uno."""

    def __init__(self, port: str, baudrate: int = 115200) -> None:
        import serial
        self._s = serial.Serial()
        self._s.port, self._s.baudrate, self._s.timeout, self._s.write_timeout = port, baudrate, 0, 0.5
        self._s.dtr = False
        self._s.open()

    def write(self, data: bytes) -> int:
        return self._s.write(data)

    def read(self, n: int = 4096) -> bytes:
        return self._s.read(min(n, max(self._s.in_waiting, 1)))

    def close(self) -> None:
        self._s.close()


def expected_model_id() -> int | None:
    p = REPO_ROOT / "firmware" / "generated" / "model_manifest.json"
    if not p.exists():
        return None
    return int(json.loads(p.read_text(encoding="utf-8"))["model_id"], 16)


@dataclass
class LinkStats:
    sent: int = 0
    results: int = 0
    timeouts: int = 0
    reconnects: int = 0
    device_events: dict = field(default_factory=dict)
    parse_errors: dict = field(default_factory=dict)


class ArduinoLink:
    def __init__(self, transport_factory, strict_model_check: bool = False, result_timeout_s: float = 0.25,
                 clock=time.monotonic, sleep=time.sleep, expected_id: int | None = None) -> None:
        self._factory = transport_factory
        self.expected_id = expected_id
        self._t = None
        self._parser = FrameParser()
        self._seq = 0
        self._sent_at: dict[int, float] = {}
        self.results: deque[Result] = deque(maxlen=200)
        self.events: deque[tuple[float, int, int]] = deque(maxlen=200)
        self.status: Status | None = None
        self.stats = LinkStats()
        self.strict = strict_model_check
        self.result_timeout_s = result_timeout_s
        self.clock, self.sleep = clock, sleep
        self.compatible: bool | None = None
        self.last_error = ""
        self._backoff = 0.5
        self._next_retry = 0.0

    # ---------------------------------------------------------------- connexion
    @property
    def connected(self) -> bool:
        return self._t is not None

    def connect(self, handshake_timeout_s: float = 3.0) -> bool:
        try:
            self._t = self._factory()
        except Exception as e:  # port absent, carte débranchée…
            self._t, self.last_error = None, f"ouverture impossible : {e}"
            return False
        self._parser.reset()
        deadline = self.clock() + handshake_timeout_s
        last_ping = 0.0
        while self.clock() < deadline:
            if self.clock() - last_ping > 0.5:
                self._send(MsgType.PING)
                last_ping = self.clock()
            self.poll()
            if self.status is not None:
                break
            self.sleep(0.02)
        if self.status is None:
            self.last_error = "pas de réponse STATUS (firmware absent ou mauvais débit ?)"
            self.close()
            return False
        exp = self.expected_id if self.expected_id is not None else expected_model_id()
        self.compatible = (self.status.protocol_version == 1) and (exp is None or exp == self.status.model_id)
        if not self.compatible:
            self.last_error = (f"incompatibilité : firmware modèle 0x{self.status.model_id:08X}, "
                               f"attendu 0x{(exp or 0):08X} → ré-exporter et téléverser")
            if self.strict:
                self.close()
                return False
        self._backoff = 0.5
        return True

    def ensure_connected(self) -> bool:
        if self.connected:
            return True
        now = self.clock()
        if now < self._next_retry:
            return False
        ok = self.connect()
        if not ok:
            self._next_retry = now + self._backoff
            self._backoff = min(self._backoff * 2, 5.0)
        else:
            self.stats.reconnects += 1
        return ok

    def close(self) -> None:
        if self._t is not None:
            try:
                self._t.close()
            except Exception:
                pass
        self._t = None
        self.status = None
        self.compatible = None
        self._sent_at.clear()

    # ---------------------------------------------------------------- émission
    def _send(self, msg_type: int, payload: bytes = b"") -> int:
        seq = self._seq
        self._seq = (self._seq + 1) & 0xFF
        self._write(encode(msg_type, seq, payload))
        return seq

    def _write(self, data: bytes) -> None:
        try:
            self._t.write(data)
        except Exception as e:
            self.last_error = f"écriture : {e}"
            self.close()
            raise ConnectionError(self.last_error) from e

    def send_features(self, q_features) -> int:
        seq = self._seq
        data = encode_features(seq, q_features)
        self._seq = (self._seq + 1) & 0xFF
        self._sent_at[seq] = self.clock()
        self._write(data)
        self.stats.sent += 1
        return seq

    def send_no_hand(self) -> int:
        seq = self._seq
        self._sent_at[seq] = self.clock()
        self._send(MsgType.NO_HAND)
        self.stats.sent += 1
        return seq

    def set_threshold(self, value: int) -> None:
        self._send(MsgType.SET_THRESHOLD, bytes([value & 0xFF]))

    def ping(self) -> None:
        """Demande un STATUS (compteurs de trames, seuil, modèle) sans attendre la réponse."""
        self._send(MsgType.PING)

    def reset_device(self) -> None:
        self._send(MsgType.RESET)

    # ---------------------------------------------------------------- réception
    def poll(self) -> list:
        if self._t is None:
            return []
        try:
            data = self._t.read(4096)
        except Exception as e:
            self.last_error = f"lecture : {e}"
            self.close()
            return []
        out = []
        for fr in self._parser.feed(data):
            try:
                msg = decode_device_frame(fr)
            except ValueError:
                code = int(EventCode.BAD_PAYLOAD)
                self._parser.errors[code] = self._parser.errors.get(code, 0) + 1
                continue
            if isinstance(msg, Result):
                self.results.append(msg)
                self.stats.results += 1
            elif isinstance(msg, Status):
                self.status = msg
            elif hasattr(msg, "code"):
                self.events.append((self.clock(), msg.code, msg.detail))
                name = EventCode(msg.code).name if msg.code in EventCode._value2member_map_ else str(msg.code)
                self.stats.device_events[name] = self.stats.device_events.get(name, 0) + 1
            out.append(msg)
        self.stats.parse_errors = dict(self._parser.errors)
        return out

    def wait_result(self, seq: int) -> tuple[Result | None, float | None]:
        """Attend le RESULT de `seq` ; retourne (résultat, latence aller-retour en ms)."""
        deadline = self.clock() + self.result_timeout_s
        while True:
            for msg in self.poll():
                if isinstance(msg, Result) and msg.seq == seq:
                    t0 = self._sent_at.pop(seq, None)
                    return msg, (None if t0 is None else (self.clock() - t0) * 1000)
            if self._t is None or self.clock() >= deadline:
                self.stats.timeouts += 1
                self._sent_at.pop(seq, None)
                return None, None
            self.sleep(0.001)


def make_transport_factory(mode: str, cfg: dict | None = None, port: str | None = None):
    """mode : 'serial' (Arduino réel) ou 'virtual' (cœur C du firmware simulé sur PC)."""
    cfg = cfg or load_config()
    if mode == "serial":
        if port is None:  # détection automatique si un seul Arduino probable est branché
            from .ports import guess_arduino_port
            port = guess_arduino_port()
        p = port or cfg["serial"]["port"]
        return lambda: SerialTransport(p, cfg["serial"]["baudrate"])
    if mode == "virtual":
        return virtual_factory()
    raise ValueError(mode)


def model_manifest() -> dict:
    p = Path(REPO_ROOT / "firmware" / "generated" / "model_manifest.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def virtual_factory(model=None, gen_dir=None):
    """Arduino virtuel : cœur C du firmware si un compilateur C existe, sinon équivalent Python bit-exact."""
    def make():
        if model is None or gen_dir is not None:
            try:
                from ..simulation.native import build_shared, load_library
                from ..simulation.virtual_arduino import VirtualArduino
                return VirtualArduino(lib=load_library(build_shared(gen_dir=gen_dir)))
            except Exception:  # pas de gcc/clang (Windows), compilation impossible…
                pass
        from ..simulation.py_core import PyArduino
        return PyArduino(model=model)
    return make
