"""Mesures sur le matériel (ou, pour répéter le protocole, sur l'Arduino virtuel).

Deux mesures, chacune écrite dans `reports/physique/<mesure>_<date>.json` :

* `gestbot measure inference --port COM3` : envoie les vecteurs int8 de parité à la carte et relève
  le temps d'inférence mesuré PAR LE FIRMWARE (`micros()`, champ `us` de RESULT), puis compare la
  classe de la carte à la classe Python int8 (parité matérielle, sans webcam).
* `gestbot measure session --device serial --port COM3` : protocole guidé devant la webcam
  (consignes à l'écran : gestes valides, AUTRE, sans main). Calcule images/s, latence de traitement
  capture → réponse de la carte, latence geste → LED, taux de réussite des commandes et fausses
  commandes ramenées à 10 minutes.

La nature de chaque fichier est écrite dedans : « MESURE PHYSIQUE » seulement si la carte réelle
(`--device serial`) ET la webcam (`--source webcam`) ont été utilisées. Les modes `virtual` /
`scripted` servent à vérifier l'outil et à répéter le protocole ; ce ne sont pas des mesures physiques.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from .config import REPO_ROOT, classes, load_config

OUT_DIR = REPO_ROOT / "reports" / "physique"
LATE_TOLERANCE_S = 0.6     # une commande juste après une consigne relève encore de la consigne précédente


def _nature(device: str, source: str | None = None) -> str:
    if device == "serial" and source in (None, "webcam"):
        return "MESURE PHYSIQUE"
    return "SIMULATION (vérification de l'outil, pas une mesure physique)"


def _save(name: str, data: dict, out_dir: Path | None = None) -> Path:
    out_dir = Path(out_dir or OUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{name}_{datetime.now():%Y%m%d-%H%M%S}.json"
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def _pct(v: list[float], q: float) -> float | None:
    return float(np.percentile(v, q)) if v else None


# --------------------------------------------------------------------------- inférence
def measure_inference(device: str = "serial", port: str | None = None, n: int = 200,
                      out_dir: Path | None = None, link=None) -> dict:
    """Temps d'inférence relevé par le firmware + parité carte / Python int8."""
    from .communication.link import ArduinoLink, make_transport_factory
    from .training.select import load_selected
    qm = load_selected()
    X = np.load(REPO_ROOT / "models" / "selected" / "parity_inputs_int8.npy")[:n]
    ref_cls = np.asarray(qm.predict_q(X)[0]).astype(int)
    link = link or ArduinoLink(make_transport_factory(device, load_config(), port))
    if not link.connect():
        raise RuntimeError(f"carte injoignable : {link.last_error}")
    us, cls = [], []
    for x in X:
        seq = link.send_features(x)
        res, _ = link.wait_result(seq)
        if res is None:
            raise RuntimeError("pas de réponse RESULT de la carte")
        us.append(int(res.inference_us))
        cls.append(int(res.cls))
    link.close()
    cls_arr = np.array(cls)
    data = {
        "mesure": "temps d'inférence int8 (micros() du firmware) + parité carte / Python",
        "nature": _nature(device), "device": device, "port": port, "n": int(len(X)),
        "model_id": f"0x{qm.model_id():08X}",
        "inference_us": {"p50": _pct(us, 50), "p95": _pct(us, 95), "max": int(max(us)), "min": int(min(us)),
                         "resolution_us": 4 if device == "serial" else None},
        "cible_ms": 20, "ok": bool(max(us) <= 20_000),
        "parite_classes": {"ecarts": int((cls_arr != ref_cls).sum()), "n": int(len(X))},
    }
    data["fichier"] = str(_save("inference", data, out_dir))
    return data


# --------------------------------------------------------------------------- protocole guidé
@dataclass
class Prompt:
    kind: str            # "valid" | "other" | "none"
    label: str | None    # classe attendue (valid) ou None
    duration_s: float


@dataclass
class Frame:
    t: float             # fin de lecture de l'image (s, horloge du PC)
    t_done: float        # réponse de la carte reçue
    prompt: int
    hand: bool
    device_class: int | None
    leds: int | None
    applied: bool
    vision_ms: float | None = None


@dataclass
class SessionLog:
    prompts: list[Prompt]
    prompt_starts: list[float]
    frames: list[Frame] = field(default_factory=list)


def default_plan(rounds: int = 3, hold_s: float = 4.0, seed: int = 0) -> list[Prompt]:
    """Consignes : chaque geste valide `rounds` fois dans un ordre aléatoire, entrecoupé de AUTRE et
    d'absences de main (≈ 2 min 30 pour 3 tours)."""
    names = [c.name for c in classes(load_config()) if c.name != "AUTRE"]
    rng = np.random.default_rng(seed)
    plan: list[Prompt] = []
    for _ in range(rounds):
        for lab in rng.permutation(names):
            plan.append(Prompt("valid", str(lab), hold_s))
            r = rng.random()
            if r < 0.35:
                plan.append(Prompt("other", None, hold_s))
            elif r < 0.55:
                plan.append(Prompt("none", None, 2.5))
    return plan


def analyse_session(log: SessionLog) -> dict:
    """Indicateurs du protocole guidé (fonction pure, testée)."""
    masks = {c.name: c.led_mask for c in classes(load_config())}
    names = [c.name for c in classes(load_config())]
    frames = log.frames
    if not frames:
        return {"erreur": "aucune image"}
    dur = frames[-1].t - frames[0].t
    proc_ms = [(f.t_done - f.t) * 1000 for f in frames]
    applied = [f for f in frames if f.applied]
    false_cmd, reached, expected = [], 0, 0
    lat_prompt, lat_recog = [], []
    state = 0
    for i, pr in enumerate(log.prompts):
        t0 = log.prompt_starts[i]
        t1 = log.prompt_starts[i + 1] if i + 1 < len(log.prompt_starts) else frames[-1].t + 1e-6
        evs = [f for f in applied if t0 <= f.t < t1]
        if pr.kind == "valid":
            target = masks[pr.label]
            if target != state:
                expected += 1
                hit = [f for f in evs if f.leds == target]
                if hit:
                    reached += 1
                    lat_prompt.append((hit[0].t_done - t0) * 1000)
                    rec = [f for f in frames if t0 <= f.t <= hit[0].t and f.device_class is not None
                           and names[f.device_class] == pr.label]
                    if rec:
                        lat_recog.append((hit[0].t_done - rec[0].t) * 1000)
        for f in evs:
            late = i > 0 and f.t - t0 < LATE_TOLERANCE_S and log.prompts[i - 1].kind == "valid" \
                and f.leds == masks[log.prompts[i - 1].label]
            ok = pr.kind == "valid" and f.leds == masks[pr.label]
            if not ok and not late:
                false_cmd.append({"t": round(f.t - frames[0].t, 2), "consigne": pr.kind, "attendu": pr.label,
                                  "leds": f.leds})
            state = f.leds
    minutes = max(dur / 60, 1e-9)
    return {
        "duree_s": round(dur, 1), "images": len(frames), "images_par_s": round(len(frames) / max(dur, 1e-9), 2),
        "latence_traitement_ms": {"p50": _pct(proc_ms, 50), "p95": _pct(proc_ms, 95),
                                  "definition": "image lue → réponse RESULT de la carte (vision + envoi + "
                                                "inférence + retour)"},
        "latence_geste_led_ms": {"p50": _pct(lat_recog, 50), "p95": _pct(lat_recog, 95), "cible": 400,
                                 "definition": "1re image reconnue comme le geste demandé → LED commandées "
                                               "(2 confirmations incluses, réaction humaine exclue)"},
        "latence_consigne_led_ms": {"p50": _pct(lat_prompt, 50), "p95": _pct(lat_prompt, 95),
                                    "definition": "affichage de la consigne → LED (inclut la réaction humaine)"},
        "commandes_attendues": expected, "commandes_reussies": reached,
        "taux_reussite": round(reached / expected, 4) if expected else None,
        "fausses_commandes": len(false_cmd), "fausses_commandes_par_10min": round(len(false_cmd) / minutes * 10, 2),
        "cible_fausses_par_10min": 2, "exemples_fausses": false_cmd[:20],
    }


def run_session(device: str = "serial", port: str | None = None, source: str = "webcam",
                plan: list[Prompt] | None = None, fps: float = 15.0, out_dir: Path | None = None,
                seed: int = 0, show: bool = True) -> dict:
    """Protocole guidé. source = 'webcam' (mesure) ou 'scripted' (landmarks synthétiques qui suivent
    les consignes : vérification de l'outil sans caméra)."""
    from .communication.link import ArduinoLink, make_transport_factory
    from .runtime import GestBotRuntime
    cfg = load_config()
    plan = plan or default_plan(seed=seed)
    link = ArduinoLink(make_transport_factory(device, cfg, port))
    rt = GestBotRuntime(link, cfg)
    if not link.connect():
        raise RuntimeError(f"carte injoignable : {link.last_error}")
    log = SessionLog(plan, [])
    if source == "webcam":
        _session_webcam(rt, log, cfg, show)
    elif source == "scripted":
        _session_scripted(rt, log, fps, seed)
    else:
        raise ValueError(source)
    link.close()
    res = analyse_session(log)
    data = {"mesure": "protocole guidé (FPS, latences, réussite, fausses commandes)",
            "nature": _nature(device, source), "device": device, "port": port, "source": source,
            "consignes": [asdict(p) for p in plan], **res}
    data["fichier"] = str(_save("session", data, out_dir))
    return data


def _session_scripted(rt, log: SessionLog, fps: float, seed: int) -> None:
    from .data.synthetic import make_participants, render_landmarks, sample_pose
    rng = np.random.default_rng(seed)
    p = make_participants(1, seed + 100)[0]
    cond = {"distance": "moyenne", "eclairage": "bon", "fond": "uni", "gants": "non"}
    t = time.time()
    for i, pr in enumerate(log.prompts):
        log.prompt_starts.append(t)
        pose = sample_pose(pr.label if pr.kind == "valid" else "AUTRE", rng, p) if pr.kind != "none" else None
        react = 0.4                                   # réaction humaine simulée
        t_end = t + pr.duration_s
        while t < t_end:
            lm = None
            if pose is not None and t - log.prompt_starts[-1] >= react:
                lm = render_landmarks("", rng, p, cond, False, pose=pose)
            r = rt.step(lm, (640, 480) if lm is not None else None)
            log.frames.append(Frame(t, t + (r.link_rtt_ms or 0) / 1000, i, r.hand, r.device_class, r.leds,
                                    r.applied))
            t += 1.0 / fps


def _session_webcam(rt, log: SessionLog, cfg: dict, show: bool) -> None:
    import cv2

    from .vision.hand_tracker import HandTracker, draw_hand
    tracker = HandTracker(cfg)
    cap = cv2.VideoCapture(int(cfg["camera"]["index"]))
    if not cap.isOpened():
        raise RuntimeError("webcam introuvable")
    try:
        for i, pr in enumerate(log.prompts):
            t0 = time.time()
            log.prompt_starts.append(t0)
            text = {"valid": f"FAITES : {pr.label}", "other": "AUTRE geste (libre, pas un des 6)",
                    "none": "RETIREZ LA MAIN"}[pr.kind]
            while time.time() - t0 < pr.duration_s:
                ok, frame = cap.read()
                t_read = time.time()
                if not ok:
                    continue
                det = tracker.process(frame)
                r = rt.step(None if det is None else det.landmarks_px, None if det is None else det.image_size,
                            None if det is None else det.handedness, None if det is None else det.latency_ms)
                log.frames.append(Frame(t_read, time.time(), i, r.hand, r.device_class, r.leds, r.applied,
                                        r.vision_ms))
                if show:
                    view = frame.copy()
                    if det is not None:
                        draw_hand(view, det.landmarks_px)
                    if not cfg["camera"]["mirrored"]:
                        view = cv2.flip(view, 1)
                    left = pr.duration_s - (time.time() - t0)
                    cv2.putText(view, f"{text}  ({left:.1f} s)", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                                (0, 255, 255), 2)
                    cv2.putText(view, f"consigne {i + 1}/{len(log.prompts)}", (20, 470),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
                    cv2.imshow("GestBot - protocole de mesure", view)
                    if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                        raise KeyboardInterrupt
    finally:
        cap.release()
        tracker.close()
        if show:
            cv2.destroyAllWindows()
