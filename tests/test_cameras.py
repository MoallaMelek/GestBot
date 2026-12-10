"""Sélection de webcam : choix par défaut, mémorisation, reconnexion USB, changement à chaud dans le Studio."""
import numpy as np

from gestbot.vision import cameras as camlib
from gestbot.vision.cameras import CameraInfo, CameraSource, choose_camera

INTEGRATED = CameraInfo(0, "Integrated Webcam", r"\\?\usb#vid_0bda&pid_5573")
EXTERNAL = CameraInfo(1, "Eternico Webcam ET201", r"\\?\usb#vid_328f&pid_006d")


class FakeCap:
    def __init__(self, frames=10**9, opened=True):
        self.frames, self.opened, self.released = frames, opened, False

    def isOpened(self):
        return self.opened

    def read(self):
        if self.frames <= 0:
            return False, None
        self.frames -= 1
        return True, np.full((480, 640, 3), 100, np.uint8)

    def release(self):
        self.released = True


def test_default_prefers_external_then_saved_choice():
    assert choose_camera([INTEGRATED, EXTERNAL], None).name == "Eternico Webcam ET201"
    assert choose_camera([INTEGRATED], None).index == 0
    saved = {"key": INTEGRATED.key, "name": INTEGRATED.name}
    assert choose_camera([INTEGRATED, EXTERNAL], saved).name == "Integrated Webcam"
    # caméra mémorisée débranchée → repli sur la webcam externe disponible
    assert choose_camera([EXTERNAL], saved).name == "Eternico Webcam ET201"
    assert choose_camera([], saved) is None


def test_settings_roundtrip(tmp_path):
    p = tmp_path / "local" / "s.json"
    assert camlib.load_settings(p) == {}
    camlib.save_settings({"camera": {"key": "k", "name": "n"}}, p)
    camlib.save_settings({"other": 1}, p)
    assert camlib.load_settings(p) == {"camera": {"key": "k", "name": "n"}, "other": 1}


def test_unplug_then_replug_with_new_index(monkeypatch):
    present = [[INTEGRATED, EXTERNAL]]
    opened = []

    def opener(index):
        cap = FakeCap(frames=3 if not opened else 10**9)
        opened.append((index, cap))
        return cap

    src = CameraSource(EXTERNAL, lister=lambda: present[0], opener=opener)
    src.RETRY_S = 0.0
    assert src.ok and opened[0][0] == 1
    for _ in range(3):
        assert src.read()[0]
    present[0] = [INTEGRATED]                      # câble USB débranché
    for _ in range(src.MAX_FAILS):
        assert src.read() == (False, None)
    assert not src.ok and "débranchée" in src.error and opened[0][1].released
    assert src.read() == (False, None) and "introuvable" in src.error
    # rebranchée sur un autre port : nouvel index, même identifiant de périphérique
    present[0] = [CameraInfo(0, EXTERNAL.name, EXTERNAL.path), INTEGRATED]
    ok, frame = src.read()
    assert ok and frame.shape == (480, 640, 3) and src.ok and opened[-1][0] == 0
    assert src.status()["frame_size"] == (640, 480)


def test_busy_camera_reports_clear_error():
    src = CameraSource(EXTERNAL, lister=lambda: [EXTERNAL], opener=lambda i: FakeCap(opened=False))
    assert not src.ok and "ne s'ouvre pas" in src.error
    assert src.status()["ok"] is False


def test_studio_switches_camera_without_restart(tmp_path, monkeypatch):
    from gestbot.studio import server

    monkeypatch.setattr(camlib, "SETTINGS_PATH", tmp_path / "studio.json")
    monkeypatch.setattr(camlib, "list_cameras", lambda: [INTEGRATED, EXTERNAL])
    caps = []

    def fake_open(self, index):
        caps.append((index, FakeCap()))
        return caps[-1][1]

    monkeypatch.setattr(CameraSource, "_cv_open", fake_open)

    class FakeTracker:
        def __init__(self, cfg):
            pass

        def process(self, frame):
            return None

        def close(self):
            pass

    import gestbot.vision.hand_tracker as ht
    monkeypatch.setattr(ht, "HandTracker", FakeTracker)

    st = server.Studio("synthetic", "virtual")
    try:
        app = server.create_app(st).test_client()
        listing = app.get("/api/cameras").get_json()
        assert [c["name"] for c in listing["cameras"]] == ["Integrated Webcam", "Eternico Webcam ET201"]
        r = app.post("/api/camera", json={"key": EXTERNAL.key})
        assert r.status_code == 200 and r.get_json()["current"]["name"] == "Eternico Webcam ET201"
        assert st.source_kind == "webcam" and caps[-1][0] == 1
        r = app.post("/api/camera", json={"key": INTEGRATED.key})
        assert r.get_json()["current"]["index"] == 0
        assert caps[0][1].released                 # l'ancienne caméra a été libérée
        assert camlib.load_settings()["camera"]["name"] == "Integrated Webcam"   # choix mémorisé
        # au prochain démarrage, le choix mémorisé est repris
        st.switch()
        assert st.cap.cam.name == "Integrated Webcam"
    finally:
        st.stop.set()
        st.link.close()
