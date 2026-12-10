"""Journalisation (cahier des charges §6) : classes, scores, temps d'inférence, états des LED.

Format JSON Lines, un fichier par session dans logs/ ; `summarize` produit les
statistiques utilisées pour la surveillance et le ciblage de la recollecte.
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from ..config import REPO_ROOT

LOG_DIR = REPO_ROOT / "logs"


class Telemetry:
    def __init__(self, name: str = "session", directory: Path | None = None, max_bytes: int = 20_000_000):
        d = Path(directory or LOG_DIR)
        d.mkdir(parents=True, exist_ok=True)
        self.path = d / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}.jsonl"
        self._f = open(self.path, "a", encoding="utf-8")
        self.max_bytes = max_bytes
        self.n = 0

    def log(self, r, names: list[str]) -> None:
        rec = {
            "t": round(r.t, 4), "hand": r.hand, "reason": r.reason, "handedness": r.handedness,
            "cls": names[r.device_class] if r.device_class is not None else None, "conf_u8": r.device_conf,
            "scores_u8": r.device_scores, "leds": r.leds, "applied": r.applied, "flags": r.flags,
            "infer_us": r.inference_us, "rtt_ms": None if r.link_rtt_ms is None else round(r.link_rtt_ms, 2),
            "vision_ms": None if r.vision_ms is None else round(r.vision_ms, 2), **r.timings,
        }
        self.event(rec)

    def event(self, rec: dict) -> None:
        if self._f.tell() > self.max_bytes:  # rotation simple
            self._f.close()
            self.path = self.path.with_name(self.path.stem + f"-{self.n}.jsonl")
            self._f = open(self.path, "a", encoding="utf-8")
        self._f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._f.flush()
        self.n += 1

    def close(self) -> None:
        self._f.close()


def summarize(path: Path) -> dict:
    recs = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not recs:
        return {"n": 0}
    dur = recs[-1]["t"] - recs[0]["t"]
    infer = [r["infer_us"] for r in recs if r.get("infer_us")]
    rtt = sorted(r["rtt_ms"] for r in recs if r.get("rtt_ms") is not None)
    applied = [r for r in recs if r.get("applied")]
    return {
        "n": len(recs), "duration_s": round(dur, 1),
        "fps": round(len(recs) / dur, 1) if dur > 0 else None,
        "classes": dict(Counter(r["cls"] for r in recs if r.get("cls"))),
        "reasons": dict(Counter(r["reason"] for r in recs)),
        "commands_applied": len(applied),
        "commands_per_10min": round(len(applied) / dur * 600, 2) if dur > 0 else None,
        "infer_us_max": max(infer) if infer else None,
        "rtt_ms_p50": rtt[len(rtt) // 2] if rtt else None,
        "rtt_ms_p95": rtt[int(len(rtt) * 0.95)] if rtt else None,
        "low_conf_rate": sum(1 for r in recs if (r.get("flags") or 0) & 2) / len(recs),
    }
