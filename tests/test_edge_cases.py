"""Cas limites du flux (cœur C réel) : gestes rapides alternés, transition ambiguë, redémarrage de l'Arduino."""
import pytest

from gestbot.simulation.virtual_arduino import VirtualArduino
from tests.test_decision_firmware_core import CL, Host, tv


@pytest.fixture
def hst(device):
    h = Host(device)
    h.send(b"")
    return h


def test_rapid_alternation_never_commands(hst, device, test_vectors):
    """Deux gestes alternés image par image : aucune paire consécutive identique → aucune commande."""
    for k in range(40):
        hst.feat(tv(test_vectors, "GAUCHE" if k % 2 else "DROITE"))
    assert device.leds == 0


def test_ambiguous_transition_through_other(hst, device, test_vectors):
    """GAUCHE confirmé, puis transition passant par AUTRE et une image isolée de DROITE : état conservé ;
    DROITE n'est appliqué qu'après deux images consécutives."""
    hst.feat(tv(test_vectors, "GAUCHE"))
    hst.feat(tv(test_vectors, "GAUCHE"))
    assert device.leds == CL["GAUCHE"].led_mask
    hst.feat(tv(test_vectors, "AUTRE"))
    hst.feat(tv(test_vectors, "DROITE"))
    hst.feat(tv(test_vectors, "AUTRE"))
    assert device.leds == CL["GAUCHE"].led_mask
    hst.feat(tv(test_vectors, "DROITE"))
    hst.feat(tv(test_vectors, "DROITE"))
    assert device.leds == CL["DROITE"].led_mask


def test_arduino_restart_mid_stream(hst, device, vclock, test_vectors):
    """Redémarrage (réinitialisation du cœur) : LED éteintes, confirmation à zéro, reprise normale."""
    hst.feat(tv(test_vectors, "SIGNE_V"))
    hst.feat(tv(test_vectors, "SIGNE_V"))
    assert device.leds == CL["SIGNE_V"].led_mask
    hst.feat(tv(test_vectors, "POUCE_LEVE"))            # 1re confirmation, perdue au redémarrage
    dev2 = VirtualArduino(clock=vclock)                    # nouvelle mise sous tension
    h2 = Host(dev2)
    h2.send(b"")
    assert dev2.leds == 0
    h2.feat(tv(test_vectors, "POUCE_LEVE"))
    assert dev2.leds == 0                                  # une seule image après le redémarrage
    h2.feat(tv(test_vectors, "POUCE_LEVE"))
    assert dev2.leds == CL["POUCE_LEVE"].led_mask
