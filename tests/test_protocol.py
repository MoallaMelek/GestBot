"""Protocole série : encodage, CRC, trames corrompues, resynchronisation, parité Python/C."""
import ctypes

import numpy as np

from gestbot.communication.protocol import (EventCode, FrameParser, MsgType, Result, Status, crc8,
                                            decode_device_frame, encode, encode_features)


def test_crc8_reference_value():
    assert crc8(b"123456789") == 0xF4  # CRC-8/SMBUS (poly 0x07, init 0)


def test_crc8_python_equals_c(lib):
    rng = np.random.default_rng(0)
    for _ in range(300):
        data = bytes(rng.integers(0, 256, rng.integers(0, 60)).astype(np.uint8))
        buf = (ctypes.c_uint8 * max(len(data), 1))(*data)
        assert lib.gb_crc8(buf, len(data), 0) == crc8(data)


def test_roundtrip():
    q = np.arange(-21, 21, dtype=np.int8)
    fr = FrameParser().feed(encode_features(7, q))
    assert len(fr) == 1 and fr[0].type == MsgType.FEATURES and fr[0].seq == 7
    assert np.array_equal(np.frombuffer(fr[0].payload, np.int8), q)


def test_resync_after_garbage_and_corruption():
    p = FrameParser()
    good = encode(MsgType.PING, 1)
    bad = bytearray(encode(MsgType.PING, 2))
    bad[-1] ^= 0xFF
    stream = b"\x00\x13garbage" + bytes(bad) + good + b"\xa5" + good
    frames = p.feed(stream)
    assert [f.seq for f in frames] == [1, 1]
    assert p.errors.get(EventCode.BAD_CRC, 0) >= 1


def test_oversized_length_rejected():
    p = FrameParser()
    assert p.feed(bytes([0xA5, 1, 1, 0, 200])) == []
    assert p.errors.get(EventCode.BAD_LEN) == 1


def test_wrong_version_rejected():
    p = FrameParser()
    p.feed(encode(MsgType.PING, 0, version=2))
    assert p.errors.get(EventCode.BAD_VERSION) == 1


def test_byte_by_byte_feeding():
    p = FrameParser()
    out = []
    for b in encode_features(3, np.zeros(42, np.int8)) * 3:
        out += p.feed(bytes([b]))
    assert len(out) == 3


def test_result_and_status_decoding():
    payload = bytes([5, 2, 200]) + bytes(range(7)) + bytes([1, 1]) + (1234).to_bytes(2, "little") + bytes([2])
    r = decode_device_frame(FrameParser().feed(encode(MsgType.RESULT, 0, payload))[0])
    assert isinstance(r, Result) and r.cls == 2 and r.inference_us == 1234 and r.applied
    sp = bytes([1, 1, 0]) + (0xDEADBEEF).to_bytes(4, "little") + bytes([150, 7]) + (3).to_bytes(2, "little") * 2
    s = decode_device_frame(FrameParser().feed(encode(MsgType.STATUS, 0, sp))[0])
    assert isinstance(s, Status) and s.model_id == 0xDEADBEEF and s.threshold == 150


def test_frame_size_and_bandwidth_budget():
    """48 octets/trame → 4,2 ms à 115200 bauds ; 20 i/s = 8 % de la bande passante."""
    n = len(encode_features(0, np.zeros(42, np.int8)))
    assert n == 48
    ms = n * 10 / 115200 * 1000
    assert ms < 5 and n * 10 * 20 / 115200 < 0.1
