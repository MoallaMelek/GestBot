"""Scénario continu de 10 minutes (cahier des charges §4) exécuté en Software-in-the-Loop.

Chronologie : gestes valides tenus, transitions, gestes AUTRE, périodes sans main.
Chaque image traverse la VRAIE chaîne : caractéristiques → int8 → protocole série →
cœur C du firmware (décision + LED). Mesures : fausses actions, commandes réussies,
latence geste → LED (en temps simulé).

⚠️ Avec des landmarks SYNTHÉTIQUES, ce test valide la logique et l'intégration ;
il ne remplace pas l'essai réel de 10 minutes devant la webcam.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..communication.link import ArduinoLink
from ..config import classes, load_config
from ..data.synthetic import GESTURE_SPECS, blend, make_participants, random_condition, render_landmarks, \
    sample_pose
from ..runtime import GestBotRuntime
from .virtual_arduino import ManualClock, VirtualArduino


@dataclass
class Segment:
    kind: str          # "valid" | "other" | "transition" | "none"
    label: str | None
    start: float
    end: float


def _count(items) -> dict:
    out: dict = {}
    for it in items:
        out[it] = out.get(it, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def build_timeline(duration_s: float = 600.0, seed: int = 3) -> list[Segment]:
    rng = np.random.default_rng(seed)
    t, segs = 0.0, []
    valid = list(GESTURE_SPECS)
    prev = None
    while t < duration_s:
        r = rng.random()
        if r < 0.55:
            lab = str(rng.choice([v for v in valid if v != prev]))
            if prev is not None and rng.random() < 0.6:
                d = float(rng.uniform(0.25, 0.6))
                segs.append(Segment("transition", f"{prev}>{lab}", t, t + d))
                t += d
            d = float(rng.uniform(1.5, 4.0))
            segs.append(Segment("valid", lab, t, t + d))
            prev = lab
        elif r < 0.8:
            d = float(rng.uniform(1.0, 4.0))
            segs.append(Segment("other", "AUTRE", t, t + d))
            prev = None
        else:
            d = float(rng.uniform(1.0, 5.0))
            segs.append(Segment("none", None, t, t + d))
            prev = None
        t += d
    return segs


def run_scenario(participant_ids: list[str] | None = None, duration_s: float = 600.0, fps: float = 15.0,
                 seed: int = 3, link_rtt_ms: float = 8.0, lib=None,
                 threshold: int | None = None, device_factory=None, record_frames: bool = False) -> dict:
    """device_factory(clock) -> transport (défaut : cœur C du firmware). record_frames : journal image
    par image (classe, confiance, scores du firmware) pour rejouer d'autres règles de décision."""
    cfg = load_config()
    cl = {c.name: c for c in classes(cfg)}
    rng = np.random.default_rng(seed)
    parts = make_participants(cfg["collection"]["target_participants"], 0)
    if participant_ids:
        parts = [p for p in parts if p.pid in participant_ids] or parts
    clock = ManualClock()
    make = (lambda: device_factory(clock)) if device_factory else (lambda: VirtualArduino(clock=clock, lib=lib))
    link = ArduinoLink(make, clock=clock, sleep=lambda s: clock.advance(s))
    rt = GestBotRuntime(link, cfg)
    assert link.connect(), link.last_error
    if threshold is not None:
        link.set_threshold(threshold)
        link.poll()
    timeline = build_timeline(duration_s, seed)
    dt = 1.0 / fps
    applied_events = []
    seg_poses: dict = {}
    applied_info: dict = {}
    frame_log: list = []
    t = 0.0
    si = 0
    frames = 0
    p = parts[0]
    cond = random_condition(rng)
    left = False
    while t < duration_s and si < len(timeline):
        while si < len(timeline) and t >= timeline[si].end:
            si += 1
        if si >= len(timeline):
            break
        seg = timeline[si]
        if si not in seg_poses:  # changement de segment : nouveau participant/conditions parfois
            if rng.random() < 0.15:
                p = parts[int(rng.integers(len(parts)))]
                cond = random_condition(rng)
                left = bool(rng.random() < p.left_ratio)
            if seg.kind == "valid":
                seg_poses[si] = sample_pose(seg.label, rng, p)
            elif seg.kind == "other":
                seg_poses[si] = sample_pose("AUTRE", rng, p)
            elif seg.kind == "transition":
                a, b = seg.label.split(">")
                seg_poses[si] = (sample_pose(a, rng, p), sample_pose(b, rng, p))
            else:
                seg_poses[si] = None
        pose = seg_poses[si]
        if seg.kind == "none":
            lm = None
        else:
            if seg.kind == "transition":
                u = (t - seg.start) / max(seg.end - seg.start, 1e-6)
                pose = blend(pose[0], pose[1], float(np.clip(u, 0, 1)))
            # micro-variations image par image autour de la pose tenue
            jit = blend(pose, sample_pose(seg.label if seg.kind == "valid" else "AUTRE", rng, p), 0.08)
            lm = render_landmarks("", rng, p, cond, left, pose=jit)
        clock.advance(link_rtt_ms / 2000)
        r = rt.step(lm, (640, 480) if lm is not None else None)
        frames += 1
        if record_frames:
            frame_log.append({"t": t, "si": si, "hand": r.q_features is not None, "cls": r.device_class,
                              "conf": r.device_conf, "probs": list(r.device_scores or [])})
        if r.applied:
            applied_events.append((clock(), t, r.leds, si))
            applied_info[len(applied_events) - 1] = {"conf": r.device_conf, "cls": r.device_class,
                                                     "variant": getattr(seg_poses[si], "variant", "")
                                                     if seg.kind == "other" else ""}
        clock.advance(max(0.0, dt - link_rtt_ms / 2000))
        t += dt

    out = analyse(timeline, applied_events, duration_s, cl, applied_info)
    out.update({"data": "SYNTHETIC", "fps": fps, "frames": frames, "threshold_u8": int(link.status.threshold),
                "device_events": link.stats.device_events})
    if record_frames:
        out["frame_log"] = frame_log
        out["timeline"] = timeline
    return out


def analyse(timeline: list[Segment], applied_events: list, duration_s: float, cl: dict,
            applied_info: dict | None = None) -> dict:
    """Fausses actions, commandes atteintes et latences à partir des commandes appliquées
    (tuples (horloge, t, leds, indice_de_segment))."""
    applied_info = applied_info or {}
    false_actions, correct, latencies = [], 0, []
    tol = 0.6
    for k_ev, (_, ts, leds, si) in enumerate(applied_events):
        seg = timeline[si]
        ok = seg.kind == "valid" and cl[seg.label].led_mask == leds
        if not ok and seg.kind == "transition":
            nxt = seg.label.split(">")[1]
            ok = cl[nxt].led_mask == leds
        if not ok and si > 0 and ts - seg.start < tol:     # décision tardive du segment précédent
            prev = timeline[si - 1]
            ok = prev.kind == "valid" and cl[prev.label].led_mask == leds
        if ok:
            correct += 1
        else:
            false_actions.append({"t": round(ts, 2), "segment": seg.kind, "label": seg.label, "leds": leds,
                                  **applied_info.get(k_ev, {})})
    # commandes attendues : segments valides dont le motif diffère de l'état précédent
    expected = reached = 0
    state = 0
    ev_by_seg: dict[int, list] = {}
    for e in applied_events:
        ev_by_seg.setdefault(e[3], []).append(e)
    for si, seg in enumerate(timeline):
        if seg.end > duration_s:
            break
        evs = ev_by_seg.get(si, []) + (ev_by_seg.get(si - 1, []) if si > 0 and timeline[si - 1].kind == "transition"
                                         else [])
        if seg.kind == "valid":
            target = cl[seg.label].led_mask
            if target != state:
                expected += 1
                hit = [e for e in evs if e[2] == target]
                if hit:
                    reached += 1
                    latencies.append((hit[0][1] - seg.start) * 1000)
        for e in ev_by_seg.get(si, []):
            state = e[2]
    lat = sorted(latencies)
    minutes = duration_s / 60
    return {
        "duration_s": duration_s, "segments": len(timeline),
        "commands_applied": len(applied_events), "commands_correct": correct,
        "false_actions": len(false_actions), "false_actions_per_10min": len(false_actions) / minutes * 10,
        "expected_commands": expected, "reached_commands": reached,
        "command_success_rate": reached / expected if expected else None,
        "latency_ms_from_segment_start": {
            "p50": lat[len(lat) // 2] if lat else None, "p95": lat[int(0.95 * (len(lat) - 1))] if lat else None,
            "note": "temps simulé : 2 images de confirmation à fps donné + aller-retour série simulé ; "
                    "hors capture caméra, réseau et MediaPipe"},
        "false_action_examples": false_actions[:20],
        "false_actions_by_variant": _count([f.get("variant") or f["segment"] for f in false_actions]),
    }


def replay_decisions(frame_log: list[dict], threshold: int, led_masks: list[int], other_idx: int,
                     confirmations: int = 2, other_max: int | None = None, margin: int | None = None,
                     ema: float | None = None) -> list:
    """Rejoue la décision du firmware sur un journal d'images (mêmes classes/scores) avec une règle
    éventuellement modifiée. Avec les paramètres par défaut, reproduit exactement gb_decision.c.
    other_max : rejet si score(AUTRE) > other_max ; margin : rejet si top1 − top2 < margin ;
    ema : lissage exponentiel des scores avant décision (référence, non embarqué)."""
    leds, last, streak, events, avg = 0, None, 0, [], None
    for f in frame_log:
        if not f["hand"] or f["cls"] is None:
            last, streak, avg = None, 0, None              # absence de main : confirmation réinitialisée
            continue
        probs = np.asarray(f["probs"], float)
        if ema is not None:
            avg = probs if avg is None else ema * probs + (1 - ema) * avg
            probs = avg
            cls, conf = int(np.argmax(probs)), int(round(probs.max()))
        else:
            cls, conf = int(f["cls"]), int(f["conf"])
        srt = np.sort(probs)[::-1]
        reject = conf < threshold
        if not reject and cls != other_idx:
            if other_max is not None and probs[other_idx] > other_max:
                reject = True
            if margin is not None and srt[0] - srt[1] < margin:
                reject = True
        if reject:
            last, streak = None, 0
            continue
        streak = streak + 1 if cls == last else 1
        last = cls
        if cls == other_idx:
            continue
        if streak >= confirmations and led_masks[cls] != leds:
            leds = led_masks[cls]
            events.append((None, f["t"], leds, f["si"]))
    return events
