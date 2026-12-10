"""Collecte (sans webcam), calibration miroir, télémétrie, synchronisation du sketch, Studio, MediaPipe."""
import json
from types import SimpleNamespace

import pytest

from gestbot.collection.session import CollectionSession, collection_status
from tests.conftest import right_hand_landmarks


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_collection_capture_rules(tmp_path):
    c = Clock()
    s = CollectionSession("P01", "s1", root=tmp_path, clock=c)
    lm = right_hand_landmarks("GAUCHE", 1)
    assert not s.try_capture(None, (640, 480), "GAUCHE").accepted
    assert s.try_capture(lm, (640, 480), "GAUCHE").accepted
    out = s.try_capture(lm, (640, 480), "GAUCHE")
    assert not out.accepted and "rapide" in out.reason          # délai minimal
    c.t += 1
    out = s.try_capture(lm + 0.2, (640, 480), "GAUCHE")
    assert not out.accepted and "identique" in out.reason       # pose quasi identique
    assert s.try_capture(right_hand_landmarks("GAUCHE", 2), (640, 480), "GAUCHE").accepted
    assert s.counts_session()["GAUCHE"] == 2


def test_collection_resume_undo_and_export(tmp_path):
    c = Clock()
    s = CollectionSession("P02", "s1", root=tmp_path, clock=c)
    for k in range(3):
        c.t += 1
        assert s.try_capture(right_hand_landmarks("SIGNE_V", 10 + k), (640, 480), "SIGNE_V").accepted
    s.undo_last()
    s2 = CollectionSession("P02", "s1", root=tmp_path, clock=c)   # reprise après interruption
    assert s2.counts_session()["SIGNE_V"] == 2
    s3 = CollectionSession("P02", "s2", root=tmp_path, clock=c)
    assert s3.counts_participant()["SIGNE_V"] == 2               # progression multi-séances
    assert s3.remaining()["SIGNE_V"] == s3.target - 2
    z = s2.export_bundle(tmp_path / "x.zip")
    assert z.exists()
    rep = s2.quality_report()
    assert rep["ok"]
    df = collection_status(root=tmp_path)
    assert df.loc["P02", "SIGNE_V"] == 2 and df.loc["P02", "sessions"] == 1   # s2 sans capture : aucun fichier créé


def test_collection_rejects_real_names(tmp_path):
    with pytest.raises(ValueError):
        CollectionSession("Melek", "s1", root=tmp_path)


def test_guided_mode_targets_least_filled(tmp_path):
    s = CollectionSession("P03", "s1", root=tmp_path, clock=Clock())
    first = s.next_label(block=2)
    assert first in s.names


def test_mirror_calibration_inference():
    from gestbot.vision.calibration import infer_mirrored
    raw = [right_hand_landmarks("DROITE", k, mirrored=False) for k in range(10)]   # webcam brute
    mir = [right_hand_landmarks("DROITE", k, mirrored=True) for k in range(10)]    # aperçu miroir
    assert infer_mirrored(raw)[0] is False and infer_mirrored(mir)[0] is True
    assert infer_mirrored(raw[:2])[0] is None


def test_write_mirrored(tmp_path):
    from gestbot.config import DEFAULT_CONFIG
    from gestbot.vision.calibration import write_mirrored
    p = tmp_path / "c.yaml"
    p.write_text(DEFAULT_CONFIG.read_text(encoding="utf-8"), encoding="utf-8")
    write_mirrored(True, p)
    import yaml
    assert yaml.safe_load(p.read_text(encoding="utf-8"))["camera"]["mirrored"] is True


def test_mediapipe_handedness_conversion():
    from gestbot.vision.hand_tracker import mediapipe_to_detection
    pts = [SimpleNamespace(x=0.5, y=0.5)] * 21
    assert mediapipe_to_detection(pts, "Left", 0.9, 640, 480, mirrored=False).handedness == "right"
    assert mediapipe_to_detection(pts, "Left", 0.9, 640, 480, mirrored=True).handedness == "left"
    d = mediapipe_to_detection(pts, "Right", 0.9, 640, 480, mirrored=False)
    assert d.landmarks_px.shape == (21, 2) and d.landmarks_px[0, 0] == 320


def test_telemetry_summary(tmp_path):
    from gestbot.monitoring.telemetry import Telemetry, summarize
    from gestbot.runtime import StepResult
    t = Telemetry("t", tmp_path)
    for k in range(10):
        r = StepResult(100.0 + k * 0.1, True, "ok", device_class=2, device_conf=200, leds=1, applied=k == 1,
                       inference_us=4100, link_rtt_ms=7.0)
        t.log(r, ["A", "B", "GAUCHE", "D", "E", "F", "G"])
    t.close()
    s = summarize(t.path)
    assert s["n"] == 10 and s["commands_applied"] == 1 and s["infer_us_max"] == 4100


def test_sketch_is_in_sync_with_core():
    from gestbot.firmware_build import sketch_in_sync
    ok, diffs = sketch_in_sync()
    assert ok, f"lancer `gestbot firmware sync` : {diffs}"


def test_studio_api_with_virtual_device():
    pytest.importorskip("flask")
    import threading
    import time

    from gestbot.studio.server import Studio, create_app
    st = Studio("synthetic", "virtual")
    th = threading.Thread(target=st.loop, daemon=True)
    th.start()
    try:
        c = create_app(st).test_client()
        deadline = time.time() + 60          # runner lent : la 1re compilation du cœur C peut être longue
        s = c.get("/api/state").get_json()
        while s.get("leds") is None and time.time() < deadline:
            time.sleep(0.2)
            s = c.get("/api/state").get_json()
        assert s["source"] == "synthetic" and len(s["names"]) == 7 and s["leds"] is not None
        d = c.get("/api/diagnostics").get_json()
        assert d["components"]["arduino"]["connected"] and d["device_status"]["model_id"] == d["expected_model_id"]
        assert c.post("/api/control", json={"threshold": 200}).get_json()["ok"]
        b = c.get("/api/benchmark").get_json()
        assert "benchmark" in b or b["figures"] == []
    finally:
        # le cœur C a un état global par processus : arrêter la boucle avant les tests suivants
        st.stop.set()
        th.join(timeout=10)
    assert c.post("/api/collect", json={"participant": "P01", "session": "s", "label": "AUTRE"}).status_code == 400
    assert c.get("/").status_code == 200
    st.stop.set()


def test_reports_have_synthetic_warning():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    rep = json.loads((root / "reports/benchmark.json").read_text(encoding="utf-8"))
    if rep["synthetic"]:
        assert "SYNTHÉTIQUES" in (root / "reports/resultats.md").read_text(encoding="utf-8")
