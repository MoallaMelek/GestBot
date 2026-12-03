"""Studio : « Apprendre ma main » entraîne un modèle personnel et le charge dans l'Arduino virtuel."""
import time

import numpy as np
import pytest

pytest.importorskip("flask")
from gestbot.studio.server import Studio, create_app  # noqa: E402
from gestbot.training.personal import _reference_data  # noqa: E402


def test_personal_model_train_and_swap(tmp_path, monkeypatch):
    import gestbot.training.personal as personal
    monkeypatch.setattr(personal, "OUT", tmp_path)
    st = Studio("synthetic", "virtual")
    app = create_app(st).test_client()
    X, y = _reference_data()
    for k, n in enumerate(st.names):
        st.samples[n] = list(X[y == k][:40])
    assert app.post("/api/personal/train", json={}).get_json()["ok"]
    for _ in range(100):
        if st.train_job.get("state") in ("done", "error"):
            break
        time.sleep(0.1)
    assert st.train_job["state"] == "done", st.train_job
    assert st.model_kind == "personal"
    assert st.link.ensure_connected() and st.link.compatible
    seq = st.link.send_features(np.zeros(42, np.int8))
    res, _ = st.link.wait_result(seq)
    assert res is not None
    state = app.get("/api/state").get_json()
    assert state["model_kind"] == "personal" and state["train"]["state"] == "done"
    assert app.post("/api/personal/use", json={"model": "official"}).get_json()["model_kind"] == "official"
