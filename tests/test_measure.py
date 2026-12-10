"""Outils de mesure matérielle : vérifiés sur l'Arduino virtuel (aucune mesure physique ici)."""
import json

from gestbot import measure
from gestbot.communication.ports import guess_arduino_port, list_ports


def test_inference_measure_virtual(tmp_path):
    d = measure.measure_inference("virtual", n=60, out_dir=tmp_path)
    assert d["parite_classes"]["ecarts"] == 0 and d["n"] == 60
    assert d["nature"].startswith("SIMULATION")              # jamais présenté comme physique
    assert json.loads(open(d["fichier"], encoding="utf-8").read())["model_id"] == d["model_id"]


def test_guided_session_scripted(tmp_path):
    plan = measure.default_plan(rounds=1, hold_s=2.5, seed=1)
    d = measure.run_session("virtual", source="scripted", plan=plan, out_dir=tmp_path, seed=1)
    assert d["nature"].startswith("SIMULATION")
    assert d["commandes_attendues"] >= 5 and d["taux_reussite"] >= 0.8
    assert d["latence_geste_led_ms"]["p50"] is not None and d["images_par_s"] > 10


def test_analyse_counts_false_command():
    P, F = measure.Prompt, measure.Frame
    log = measure.SessionLog([P("valid", "GAUCHE", 2), P("other", None, 2)], [0.0, 2.0])
    log.frames = [F(0.0, 0.01, 0, True, 2, 0, False), F(0.5, 0.51, 0, True, 2, 1, True),
                  F(1.9, 1.91, 0, True, 2, 1, False), F(3.0, 3.01, 1, True, 3, 4, True)]
    r = measure.analyse_session(log)
    assert r["commandes_reussies"] == 1 and r["fausses_commandes"] == 1


def test_port_listing_does_not_crash():
    assert isinstance(list_ports(), list)
    guess_arduino_port()
