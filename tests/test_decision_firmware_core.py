"""Logique embarquée (cœur C réel exécuté sur PC) : six états LED, AUTRE, absence de main,
seuil, confirmation sur deux prédictions, transitions, trames invalides, perte de liaison."""
import pytest

from gestbot.communication.protocol import (EventCode, FrameParser, MsgType, Result, Status, decode_device_frame,
                                            encode, encode_features)
from gestbot.config import classes

CL = {c.name: c for c in classes()}
ORDER = ["MAIN_OUVERTE", "POING_FERME", "GAUCHE", "DROITE", "SIGNE_V", "POUCE_LEVE", "AUTRE"]


class Host:
    def __init__(self, dev):
        self.dev, self.p, self.seq = dev, FrameParser(), 0

    def send(self, data):
        self.dev.write(data)
        return [decode_device_frame(f) for f in self.p.feed(self.dev.read())]

    def feat(self, x):
        self.seq += 1
        return [m for m in self.send(encode_features(self.seq, x)) if isinstance(m, Result)][-1]

    def no_hand(self):
        self.seq += 1
        return [m for m in self.send(encode(MsgType.NO_HAND, self.seq)) if isinstance(m, Result)][-1]

    def status(self):
        return [m for m in self.send(encode(MsgType.PING, 0)) if isinstance(m, Status)][-1]

    def events(self):
        return [m.code for m in (decode_device_frame(f) for f in self.p.feed(self.dev.read()))
                if hasattr(m, "code")]


@pytest.fixture
def host(device):
    h = Host(device)
    h.send(b"")  # consomme BOOT + STATUS
    return h


def tv(test_vectors, name):
    return test_vectors[ORDER.index(name)]


def test_boot_leds_off_and_status(device, host):
    assert device.leds == 0 and device.led_history[0][1] == 0
    s = host.status()
    assert s.led_state == 0 and s.protocol_version == 1 and s.model_id == device.lib.gb_core_model_id()


@pytest.mark.parametrize("name", ["MAIN_OUVERTE", "POING_FERME", "GAUCHE", "DROITE", "SIGNE_V", "POUCE_LEVE"])
def test_six_commands_after_two_confirmations(host, device, test_vectors, name):
    host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    if name == "MAIN_OUVERTE":     # partir d'un autre état pour observer le changement
        host.feat(tv(test_vectors, "POING_FERME"))
        host.feat(tv(test_vectors, "POING_FERME"))
    before = device.leds
    r1 = host.feat(tv(test_vectors, name))
    assert r1.cls == ORDER.index(name) and device.leds == before and not r1.applied  # 1re : pas encore
    r2 = host.feat(tv(test_vectors, name))
    assert device.leds == CL[name].led_mask and r2.led_state == CL[name].led_mask
    assert r2.applied == (before != CL[name].led_mask)


def test_expected_led_patterns():
    assert {n: c.led_mask for n, c in CL.items() if c.leds} == {
        "MAIN_OUVERTE": 0b111, "POING_FERME": 0b000, "GAUCHE": 0b001, "DROITE": 0b100, "SIGNE_V": 0b010,
        "POUCE_LEVE": 0b101}


def test_other_keeps_leds(host, device, test_vectors):
    for _ in range(2):
        host.feat(tv(test_vectors, "GAUCHE"))
    for _ in range(5):
        r = host.feat(tv(test_vectors, "AUTRE"))
        assert r.cls == ORDER.index("AUTRE") and device.leds == CL["GAUCHE"].led_mask and not r.applied


def test_no_hand_keeps_leds_and_resets_confirmation(host, device, test_vectors):
    for _ in range(2):
        host.feat(tv(test_vectors, "DROITE"))
    host.feat(tv(test_vectors, "SIGNE_V"))
    r = host.no_hand()
    assert r.cls == 0xFF and device.leds == CL["DROITE"].led_mask
    host.feat(tv(test_vectors, "SIGNE_V"))           # la confirmation a été remise à zéro
    assert device.leds == CL["DROITE"].led_mask
    host.feat(tv(test_vectors, "SIGNE_V"))
    assert device.leds == CL["SIGNE_V"].led_mask


def test_transition_needs_consecutive_identical(host, device, test_vectors):
    seq = ["GAUCHE", "DROITE", "GAUCHE", "DROITE", "GAUCHE"]
    for n in seq:
        host.feat(tv(test_vectors, n))
    assert device.leds == 0  # jamais deux identiques consécutives


def test_other_between_two_identical_breaks_confirmation(host, device, test_vectors):
    host.feat(tv(test_vectors, "GAUCHE"))
    host.feat(tv(test_vectors, "AUTRE"))
    host.feat(tv(test_vectors, "GAUCHE"))
    assert device.leds == 0


def test_threshold_blocks_low_confidence(host, device, test_vectors):
    host.send(encode(MsgType.SET_THRESHOLD, 1, bytes([255])))
    for _ in range(4):
        r = host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    assert device.leds == 0 or r.confidence == 255
    host.send(encode(MsgType.SET_THRESHOLD, 2, bytes([0])))
    host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    assert device.leds == 0b111


def test_corrupted_frame_resets_confirmation(host, device, test_vectors):
    host.feat(tv(test_vectors, "POUCE_LEVE"))
    bad = bytearray(encode_features(9, tv(test_vectors, "POUCE_LEVE")))
    bad[10] ^= 0x55
    host.send(bytes(bad))
    host.feat(tv(test_vectors, "POUCE_LEVE"))
    assert device.leds == 0
    assert device.state().rx_bad == 1
    host.feat(tv(test_vectors, "POUCE_LEVE"))
    assert device.leds == 0b101


def test_wrong_payload_length_and_unknown_type(host, device):
    out = host.send(encode(MsgType.FEATURES, 1, bytes(10)))
    assert any(getattr(m, "code", None) == EventCode.BAD_PAYLOAD for m in out)
    out = host.send(encode(0x42, 2))
    assert any(getattr(m, "code", None) == EventCode.UNKNOWN_TYPE for m in out)


def test_link_timeout_keeps_leds_resets_confirmation(host, device, vclock, test_vectors):
    for _ in range(2):
        host.feat(tv(test_vectors, "GAUCHE"))
    host.feat(tv(test_vectors, "DROITE"))
    vclock.advance(1.0)                         # > link_timeout_ms (600 ms)
    assert EventCode.LINK_TIMEOUT in host.events()
    assert device.leds == CL["GAUCHE"].led_mask and device.state().link_ok == 0
    host.feat(tv(test_vectors, "DROITE"))        # reconnexion : confirmation repartie de zéro
    assert device.leds == CL["GAUCHE"].led_mask and device.state().link_ok == 1
    host.feat(tv(test_vectors, "DROITE"))
    assert device.leds == CL["DROITE"].led_mask


def test_truncated_frame_times_out(host, device, vclock, test_vectors):
    data = encode_features(1, tv(test_vectors, "GAUCHE"))
    host.feat(tv(test_vectors, "GAUCHE"))
    device.write(data[:20])                       # trame interrompue (câble débranché)
    vclock.advance(0.1)
    assert EventCode.FRAME_TIMEOUT in host.events()
    host.feat(tv(test_vectors, "GAUCHE"))
    assert device.leds == 0                       # confirmation réinitialisée
    host.feat(tv(test_vectors, "GAUCHE"))
    assert device.leds == 1


def test_reset_command(host, device, test_vectors):
    for _ in range(2):
        host.feat(tv(test_vectors, "MAIN_OUVERTE"))
    host.send(encode(MsgType.RESET, 1))
    assert device.leds == 0


def test_text_commands_for_wokwi(device):
    device.write(b"!v1\n!t2\n!t2\n")
    out = device.read().decode("latin-1")
    assert "GAUCHE" in out and "APPLIQUE" in out and device.leds == 1
    device.write(b"!n\n")
    assert "PAS_DE_MAIN" in device.read().decode("latin-1") and device.leds == 1


def test_demo_runs_all_test_vectors(device, vclock):
    device.write(b"!v1\n!d\n")
    seen = set()
    for _ in range(40):
        vclock.advance(0.75)
        device.tick()
        seen.add(device.leds)
    assert {0b111, 0b000, 0b001, 0b100, 0b010, 0b101} <= seen | {0}
    assert "FIN DEMO" in device.read().decode("latin-1")
