"""GestBot Studio — interface de démonstration connectée au vrai système.

`gestbot studio [--source webcam|synthetic] [--device virtual|serial --port COM3]`
puis ouvrir http://127.0.0.1:8050

Aucune métrique n'est inventée : tout provient du runtime (firmware réel ou cœur C simulé),
des rapports générés (reports/*.json) ou du tableau de collecte.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np

from ..communication.link import ArduinoLink, expected_model_id, make_transport_factory
from ..config import REPO_ROOT, classes, load_config
from ..monitoring.telemetry import Telemetry
from ..runtime import GestBotRuntime

STATIC = Path(__file__).parent / "static"


class SyntheticSource:
    """Source de DÉMO sans caméra : squelettes synthétiques suivant une chronologie de gestes."""

    label = "SYNTHÉTIQUE (démo sans caméra)"

    def __init__(self, fps: float = 15.0, seed: int = 11) -> None:
        from ..data.synthetic import make_participants, random_condition
        from ..simulation.scenario import build_timeline
        self.rng = np.random.default_rng(seed)
        self.timeline = build_timeline(3600, seed)
        self.p = make_participants(10, 0)[6]
        self.cond = random_condition(self.rng) | {"distance": "moyenne"}
        self.t0 = time.time()
        self.fps = fps
        self._poses: dict = {}
        self.truth = None

    def read(self):
        from ..data.synthetic import blend, render_landmarks, sample_pose
        time.sleep(1 / self.fps)
        t = (time.time() - self.t0) % 3600
        si = next(i for i, s in enumerate(self.timeline) if s.end > t)
        seg = self.timeline[si]
        self.truth = seg.label if seg.kind != "transition" else "transition"
        img = np.full((480, 640, 3), 24, np.uint8)
        if seg.kind == "none":
            return True, img, None
        if si not in self._poses:
            if seg.kind == "transition":
                a, b = seg.label.split(">")
                self._poses[si] = (sample_pose(a, self.rng, self.p), sample_pose(b, self.rng, self.p))
            else:
                self._poses[si] = sample_pose(seg.label if seg.kind == "valid" else "AUTRE", self.rng, self.p)
        pose = self._poses[si]
        if seg.kind == "transition":
            pose = blend(pose[0], pose[1], float(np.clip((t - seg.start) / (seg.end - seg.start), 0, 1)))
        lm = render_landmarks("", self.rng, self.p, self.cond, False, pose=pose)
        return True, img, lm


class Studio:
    def __init__(self, source: str = "synthetic", device: str = "virtual", port: str | None = None) -> None:
        self.cfg = load_config()
        self.names = [c.name for c in classes(self.cfg)]
        self.lock = threading.Lock()
        self.source_kind, self.device_kind, self.port = source, device, port
        self.display = "int8"
        self.history: deque = deque(maxlen=40)
        self.events: deque = deque(maxlen=60)
        self.jpeg = b""
        self.state: dict = {}
        self.fps = 0.0
        self.stop = threading.Event()
        self.telemetry = Telemetry("studio")
        self.last_det = None
        self.last_size = None
        self._float = self._load_float()
        self._build()

    def _load_float(self):
        p = REPO_ROOT / "models" / "selected" / "float_weights.npz"
        if not p.exists():
            return None
        z = np.load(p)
        return [(z[f"W{k}"], z[f"b{k}"], bool(z["relu"][k])) for k in range(len(z["relu"]))]

    def _build(self) -> None:
        self.link = ArduinoLink(make_transport_factory(self.device_kind, self.cfg, self.port))
        self.runtime = GestBotRuntime(self.link, self.cfg, float_model=self._float, telemetry=self.telemetry)
        self.tracker = None
        if self.source_kind == "webcam":
            import cv2

            from ..vision.hand_tracker import HandTracker
            self.tracker = HandTracker(self.cfg)
            c = self.cfg["camera"]
            self.cap = cv2.VideoCapture(int(c["index"]))
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, c["width"])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, c["height"])
            if not self.cap.isOpened():
                raise RuntimeError("webcam introuvable")
        else:
            self.cap = SyntheticSource()
        self._event("info", f"source={self.source_kind} arduino={self.device_kind}")

    def _event(self, level: str, text: str) -> None:
        self.events.appendleft({"t": time.strftime("%H:%M:%S"), "level": level, "text": text})

    def switch(self, source: str | None = None, device: str | None = None, port: str | None = None) -> None:
        with self.lock:
            self.link.close()
            if getattr(self, "tracker", None):
                self.tracker.close()
            if hasattr(self.cap, "release"):
                self.cap.release()
            self.source_kind = source or self.source_kind
            self.device_kind = device or self.device_kind
            self.port = port or self.port
            self._build()

    # ------------------------------------------------------------------ boucle
    def loop(self) -> None:
        import cv2

        from ..vision.hand_tracker import draw_hand
        n, t_fps = 0, time.time()
        prev_leds = None
        t_ping = 0.0
        while not self.stop.is_set():
            with self.lock:
                try:
                    ok, frame, *rest = self.cap.read()
                except Exception as e:  # noqa: BLE001
                    self._event("error", f"source : {e}")
                    time.sleep(0.5)
                    continue
                if not ok:
                    continue
                t0 = time.perf_counter()
                handed = None
                if self.tracker is not None:
                    det = self.tracker.process(frame)
                    lm = None if det is None else det.landmarks_px
                    handed = None if det is None else det.handedness
                else:
                    lm = rest[0] if rest else None
                vis_ms = (time.perf_counter() - t0) * 1000
                size = (frame.shape[1], frame.shape[0])
                self.last_det, self.last_size = lm, size
                r = self.runtime.step(lm, size if lm is not None else None, handed, vis_ms)
                if self.link.connected and time.time() - t_ping > 2.0:
                    try:
                        self.link.ping()   # STATUS rafraîchi pour l'onglet Diagnostics
                    except ConnectionError:
                        pass
                    t_ping = time.time()
            view = frame.copy()
            if lm is not None:
                draw_hand(view, lm)
            if not self.cfg["camera"]["mirrored"]:
                view = cv2.flip(view, 1)
            if self.source_kind != "webcam":
                cv2.putText(view, "SOURCE SYNTHETIQUE", (10, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (90, 90, 230), 1)
            ok, jpg = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 75])
            n += 1
            if time.time() - t_fps > 1.0:
                self.fps = n / (time.time() - t_fps)
                n, t_fps = 0, time.time()
            name = self.names[r.device_class] if r.device_class is not None else None
            if r.applied:
                self._event("command", f"commande appliquée : {name} → LED {r.leds:03b}")
            if r.leds is not None and prev_leds is not None and r.leds != prev_leds and not r.applied:
                self._event("warn", "LED modifiées sans drapeau APPLIED")
            prev_leds = r.leds if r.leds is not None else prev_leds
            if not self.link.connected and self.link.last_error:
                self._event("error", self.link.last_error)
            st = {
                "t": time.time(), "hand": r.hand, "reason": r.reason, "handedness": r.handedness, "cls": name,
                "conf": r.device_conf, "scores_int8": r.device_scores, "scores_float": r.float_probs,
                "leds": r.leds, "applied": r.applied, "low_conf": bool(r.flags & 2), "infer_us": r.inference_us,
                "rtt_ms": r.link_rtt_ms, "vision_ms": r.vision_ms, "fps": self.fps,
                "truth": getattr(self.cap, "truth", None),
            }
            if r.device_class is not None or not r.hand:
                self.history.appendleft({"t": time.strftime("%H:%M:%S"), "cls": name or "—", "conf": r.device_conf,
                                         "applied": r.applied, "reason": r.reason})
            with self.lock:
                self.jpeg = jpg.tobytes()
                self.state = st

    # ------------------------------------------------------------------ vues
    def diagnostics(self) -> dict:
        s = self.link.status
        exp = expected_model_id()
        man_p = REPO_ROOT / "firmware" / "generated" / "model_manifest.json"
        man = json.loads(man_p.read_text()) if man_p.exists() else {}
        return {
            "components": {
                "source": {"kind": self.source_kind, "ok": True,
                           "label": getattr(self.cap, "label", "webcam")},
                "vision": {"ok": self.tracker is not None or self.source_kind != "webcam",
                           "kind": "MediaPipe Hand Landmarker" if self.tracker else "landmarks synthétiques"},
                "arduino": {"kind": self.device_kind, "connected": self.link.connected,
                            "compatible": self.link.compatible, "error": self.link.last_error},
            },
            "device_status": None if s is None else {
                "protocol": s.protocol_version, "fw": f"{s.fw_major}.{s.fw_minor}",
                "model_id": f"0x{s.model_id:08X}", "threshold": s.threshold, "rx_ok": s.rx_ok, "rx_bad": s.rx_bad},
            "expected_model_id": None if exp is None else f"0x{exp:08X}",
            "model_manifest": man,
            "link_stats": self.link.stats.__dict__,
            "events": list(self.events),
            "telemetry_file": str(self.telemetry.path.relative_to(REPO_ROOT)),
        }

    def benchmark(self) -> dict:
        out = {}
        for k in ["benchmark", "firmware_budget", "parity", "scenario_10min"]:
            p = REPO_ROOT / "reports" / f"{k}.json"
            if p.exists():
                d = json.loads(p.read_text())
                if k == "benchmark":
                    d = {kk: d[kk] for kk in ["run_id", "dataset_version", "synthetic", "selected", "threshold_u8",
                                               "model_id", "split"]} | {
                        "models": {a: {"params": b["params"], "macs": b["macs"], "flash": b["flash_param_bytes"],
                                       "val_f1_int8": b["val"]["int8"]["macro_f1"],
                                       "test_acc_f32": d["test"][a]["float32"]["accuracy"],
                                       "test_acc_int8": d["test"][a]["int8"]["accuracy"],
                                       "drop": d["test"][a]["drop_pts"]}
                                   for a, b in d["benchmark_val"].items()}}
                out[k] = d
        figs = REPO_ROOT / "reports" / "figures"
        out["figures"] = sorted(p.name for p in figs.glob("*.png")) if figs.exists() else []
        return out


def create_app(studio: Studio):
    from flask import Flask, Response, jsonify, request, send_from_directory

    app = Flask(__name__, static_folder=None)

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/video")
    def video():
        def gen():
            last = None
            while not studio.stop.is_set():
                with studio.lock:
                    j = studio.jpeg
                if j and j is not last:
                    last = j
                    yield b"--f\r\nContent-Type: image/jpeg\r\n\r\n" + j + b"\r\n"
                time.sleep(0.03)
        return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=f")

    @app.get("/api/state")
    def state():
        with studio.lock:
            st = dict(studio.state)
        st.update({"names": studio.names, "history": list(studio.history)[:20],
                   "threshold": studio.link.status.threshold if studio.link.status else None,
                   "display": studio.display, "source": studio.source_kind, "device": studio.device_kind,
                   "led_patterns": {c.name: c.leds for c in classes(studio.cfg)}})
        return jsonify(st)

    @app.post("/api/control")
    def control():
        d = request.get_json(force=True)
        try:
            if "display" in d:
                studio.display = "float32" if d["display"] == "float32" else "int8"
            if "threshold" in d and studio.link.connected:
                studio.link.set_threshold(int(d["threshold"]))
                studio._event("info", f"seuil → {int(d['threshold'])}")
            if d.get("reset") and studio.link.connected:
                studio.link.reset_device()
                studio._event("info", "RESET envoyé à l'Arduino")
            if "source" in d or "device" in d:
                studio.switch(d.get("source"), d.get("device"), d.get("port"))
            return jsonify({"ok": True})
        except Exception as e:  # noqa: BLE001
            studio._event("error", str(e))
            return jsonify({"ok": False, "error": str(e)}), 400

    @app.get("/api/diagnostics")
    def diagnostics():
        return jsonify(studio.diagnostics())

    @app.get("/api/benchmark")
    def benchmark():
        return jsonify(studio.benchmark())

    @app.get("/figures/<path:name>")
    def figures(name):
        return send_from_directory(REPO_ROOT / "reports" / "figures", name)

    @app.get("/api/collection")
    def collection():
        from ..collection.session import collection_status
        df = collection_status(cfg=studio.cfg)
        return jsonify({"target": studio.cfg["collection"]["samples_per_class"],
                        "target_participants": studio.cfg["collection"]["target_participants"],
                        "names": studio.names, "rows": df.reset_index().to_dict("records")})

    @app.post("/api/collect")
    def collect():
        from ..collection.session import CollectionSession
        d = request.get_json(force=True)
        if studio.source_kind != "webcam":
            return jsonify({"ok": False, "error": "collecte réelle : passer la source sur « webcam »"}), 400
        try:
            sess = CollectionSession(d["participant"], d["session"], cfg=studio.cfg, conditions=d.get("conditions"))
            with studio.lock:
                lm, size = studio.last_det, studio.last_size
            out = sess.try_capture(lm, size, d["label"])
            return jsonify({"ok": out.accepted, "reason": out.reason, "count": out.count})
        except Exception as e:  # noqa: BLE001
            return jsonify({"ok": False, "error": str(e)}), 400

    return app


def run_studio(source="synthetic", device="virtual", port=None, host="127.0.0.1", http_port=8050) -> None:
    studio = Studio(source, device, port)
    threading.Thread(target=studio.loop, daemon=True).start()
    app = create_app(studio)
    print(f"GestBot Studio → http://{host}:{http_port}")
    app.run(host=host, port=http_port, threaded=True, debug=False)
