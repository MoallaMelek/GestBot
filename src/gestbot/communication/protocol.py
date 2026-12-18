"""Protocole série GestBot v1 (Raspberry Pi ⇄ Arduino) — implémentation Python.

L'implémentation C de référence est firmware/inference/gb_protocol.c. Les deux
sont testées l'une contre l'autre (tests/test_protocol_parity.py).

Trame :  SOF | VER | TYPE | SEQ | LEN | PAYLOAD[LEN] | CRC8
          A5    01    xx     xx    xx    ...            CRC-8/ATM (poly 0x07, init 0)
CRC calculé sur VER..PAYLOAD. Voir docs/protocole_serie.md.
"""
from __future__ import annotations

import struct
from operator import index
from dataclasses import dataclass
from enum import IntEnum

SOF = 0xA5
VERSION = 1
MAX_PAYLOAD = 48
HEADER_LEN = 5  # SOF VER TYPE SEQ LEN


class MsgType(IntEnum):
    # hôte → Arduino
    FEATURES = 0x01
    NO_HAND = 0x02
    PING = 0x03
    RESET = 0x04
    SET_THRESHOLD = 0x05
    # Arduino → hôte
    RESULT = 0x81
    STATUS = 0x82
    EVENT = 0x83


class EventCode(IntEnum):
    BAD_CRC = 1
    BAD_LEN = 2
    BAD_VERSION = 3
    UNKNOWN_TYPE = 4
    LINK_TIMEOUT = 5
    NO_HAND = 6
    RESET = 7
    BOOT = 8
    BAD_PAYLOAD = 9
    FRAME_TIMEOUT = 10


FLAG_APPLIED = 0x01        # une commande vient d'être appliquée aux LED
FLAG_LOW_CONF = 0x02       # confiance < seuil → confirmation réinitialisée
FLAG_OTHER = 0x04          # classe AUTRE → LED inchangées


def crc8(data: bytes | bytearray, crc: int = 0) -> int:
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def encode(msg_type: int, seq: int, payload: bytes = b"", version: int = VERSION) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload trop long")
    body = bytes([version & 0xFF, int(msg_type) & 0xFF, seq & 0xFF, len(payload)]) + bytes(payload)
    return bytes([SOF]) + body + bytes([crc8(body)])


def encode_features(seq: int, q_features) -> bytes:
    try:
        values = [index(v) for v in q_features]
    except TypeError as exc:
        raise ValueError("42 caractéristiques int8 attendues") from exc
    if len(values) != 42 or any(v < -128 or v > 127 for v in values):
        raise ValueError("42 caractéristiques int8 attendues")
    data = bytes(v & 0xFF for v in values)
    return encode(MsgType.FEATURES, seq, data)


@dataclass
class Frame:
    version: int
    type: int
    seq: int
    payload: bytes


@dataclass
class Result:
    seq: int
    cls: int
    confidence: int          # probabilité quantifiée 0..255
    scores: list[int]        # 7 probabilités quantifiées 0..255
    led_state: int           # bit0 rouge, bit1 jaune, bit2 verte
    flags: int
    inference_us: int
    streak: int

    FORMAT = "<BBB7sBBHB"
    SIZE = struct.calcsize(FORMAT)

    @classmethod
    def decode(cls, payload: bytes) -> Result:
        seq, c, conf, scores, leds, flags, us, streak = struct.unpack(cls.FORMAT, payload)
        return cls(seq, c, conf, list(scores), leds, flags, us, streak)

    @property
    def applied(self) -> bool:
        return bool(self.flags & FLAG_APPLIED)


@dataclass
class Status:
    protocol_version: int
    fw_major: int
    fw_minor: int
    model_id: int
    threshold: int
    led_state: int
    rx_ok: int
    rx_bad: int

    FORMAT = "<BBBIBBHH"
    SIZE = struct.calcsize(FORMAT)

    @classmethod
    def decode(cls, payload: bytes) -> Status:
        return cls(*struct.unpack(cls.FORMAT, payload))


@dataclass
class Event:
    code: int
    detail: int

    @classmethod
    def decode(cls, payload: bytes) -> Event:
        return cls(payload[0], payload[1])


class FrameParser:
    """Analyseur à états, resynchronisation sur SOF après toute erreur.

    Les erreurs sont comptées dans `errors` (clé = EventCode).
    """

    def __init__(self) -> None:
        self.reset()
        self.errors: dict[int, int] = {}
        self.ok = 0

    def reset(self) -> None:
        self._state = 0
        self._buf = bytearray()
        self._need = 0

    def _err(self, code: EventCode) -> None:
        self.errors[int(code)] = self.errors.get(int(code), 0) + 1
        self.reset()

    def feed(self, data: bytes) -> list[Frame]:
        frames: list[Frame] = []
        for b in data:
            if self._state == 0:
                if b == SOF:
                    self._buf = bytearray()
                    self._state = 1
            elif self._state == 1:  # en-tête VER TYPE SEQ LEN
                if not self._buf and b == SOF:
                    continue  # SOF répété : on reste synchronisé sur le dernier
                self._buf.append(b)
                if len(self._buf) == 4:
                    if self._buf[0] != VERSION:
                        self._err(EventCode.BAD_VERSION)
                    elif self._buf[3] > MAX_PAYLOAD:
                        self._err(EventCode.BAD_LEN)
                    else:
                        self._need = self._buf[3]
                        self._state = 2 if self._need else 3
            elif self._state == 2:  # payload
                self._buf.append(b)
                self._need -= 1
                if self._need == 0:
                    self._state = 3
            else:  # CRC
                if crc8(self._buf) == b:
                    self.ok += 1
                    frames.append(Frame(self._buf[0], self._buf[1], self._buf[2], bytes(self._buf[4:])))
                    self.reset()
                else:
                    self._err(EventCode.BAD_CRC)
        return frames


def decode_device_frame(frame: Frame):
    if frame.type == MsgType.RESULT:
        if len(frame.payload) != Result.SIZE:
            raise ValueError("taille RESULT invalide")
        return Result.decode(frame.payload)
    if frame.type == MsgType.STATUS:
        if len(frame.payload) != Status.SIZE:
            raise ValueError("taille STATUS invalide")
        return Status.decode(frame.payload)
    if frame.type == MsgType.EVENT:
        if len(frame.payload) != 2:
            raise ValueError("taille EVENT invalide")
        return Event.decode(frame.payload)
    return frame
