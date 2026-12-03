"""Application de collecte webcam (OpenCV). Lancement : `gestbot collect --participant P01 --session s1`

Touches :
  ESPACE capturer    A capture auto on/off (main stable + pose différente)   G mode guidé on/off
  1-7 choisir la classe   N classe suivante   U annuler la dernière   X vider la classe courante
  D distance   L éclairage   B fond   H main   W gants (cycle des valeurs)
  Q quitter (sauvegarde continue, reprise automatique)   E exporter + contrôle qualité
"""
from __future__ import annotations

import time

from ..config import load_config
from ..data.schema import CONDITION_VALUES
from .session import CollectionSession

GESTURE_HELP = {
    "MAIN_OUVERTE": "main ouverte, doigts écartés",
    "POING_FERME": "poing fermé",
    "GAUCHE": "index pointé vers VOTRE gauche",
    "DROITE": "index pointé vers VOTRE droite",
    "SIGNE_V": "index + majeur en V",
    "POUCE_LEVE": "pouce levé, autres doigts repliés",
    "AUTRE": "n'importe quel autre geste / transition",
}


def _cycle(values, cur):
    values = list(values)
    return values[(values.index(cur) + 1) % len(values)] if cur in values else values[0]


def run_app(participant: str, session: str, camera_index: int | None = None) -> None:
    import cv2
    import numpy as np

    from ..vision.hand_tracker import HandTracker, draw_hand

    cfg = load_config()
    sess = CollectionSession(participant, session, cfg=cfg)
    tracker = HandTracker(cfg)
    cap = cv2.VideoCapture(int(cfg["camera"]["index"] if camera_index is None else camera_index))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg["camera"]["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg["camera"]["height"])
    if not cap.isOpened():
        raise RuntimeError("webcam introuvable")
    names = sess.names
    label, guided, auto = sess.next_label() or names[0], True, False
    msg, msg_t = f"Reprise : {len(sess.rows)} exemples déjà dans cette session", time.time()
    prev_lm, stable_since = None, None
    while True:
        ok, frame = cap.read()
        if not ok:
            continue
        det = tracker.process(frame)
        view = frame.copy()
        if det is not None:
            draw_hand(view, det.landmarks_px)
        if not cfg["camera"]["mirrored"]:
            view = cv2.flip(view, 1)   # affichage miroir pour le confort ; les données restent brutes
        h, w = view.shape[:2]
        # stabilité de la main pour la capture auto
        if det is not None and prev_lm is not None:
            mv = float(np.abs(det.landmarks_px - prev_lm).mean())
            stable_since = stable_since or time.time()
            if mv > 4:
                stable_since = time.time()
        else:
            stable_since = None
        prev_lm = None if det is None else det.landmarks_px
        if auto and stable_since and time.time() - stable_since > 0.3:
            out = sess.try_capture(None if det is None else det.landmarks_px, (frame.shape[1], frame.shape[0]),
                                   label, det.handedness if det else None)
            if out.accepted:
                msg, msg_t = f"✓ {label} #{out.count}", time.time()
                if guided:
                    label = sess.next_label() or label
        # --------------------------------------------------------------- interface
        cv2.rectangle(view, (0, 0), (w, 64), (30, 30, 30), -1)
        cv2.putText(view, f"{label}", (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (80, 220, 120), 2)
        cv2.putText(view, GESTURE_HELP[label], (12, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)
        mode = ("AUTO " if auto else "") + ("GUIDE" if guided else "LIBRE")
        cv2.putText(view, f"{participant}/{session}  {mode}", (w - 230, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (200, 200, 200), 1)
        c = sess.conditions
        cv2.putText(view, f"{c['distance']} {c['eclairage']} fond:{c['fond']} gants:{c['gants']} main:{c['hand']}",
                    (w - 330, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (180, 180, 180), 1)
        cp = sess.counts_participant()
        for k, n in enumerate(names):
            y = 90 + 22 * k
            frac = min(1.0, cp[n] / sess.target)
            cv2.rectangle(view, (10, y - 12), (10 + 120, y + 4), (60, 60, 60), -1)
            cv2.rectangle(view, (10, y - 12), (10 + int(120 * frac), y + 4),
                          (80, 200, 120) if frac >= 1 else (60, 140, 230), -1)
            cv2.putText(view, f"{k + 1} {n} {cp[n]}/{sess.target}", (136, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (255, 255, 255) if n == label else (190, 190, 190), 1)
        if time.time() - msg_t < 2.5:
            cv2.putText(view, msg, (12, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        if det is None:
            cv2.putText(view, "aucune main", (w - 150, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.imshow("GestBot — collecte", view)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord(" "):
            out = sess.try_capture(None if det is None else det.landmarks_px, (frame.shape[1], frame.shape[0]),
                                   label, det.handedness if det else None)
            msg, msg_t = (f"✓ {label} #{out.count}" if out.accepted else f"✗ {out.reason}"), time.time()
            if out.accepted and guided:
                label = sess.next_label() or label
        elif ord("1") <= key <= ord("7"):
            label, guided = names[key - ord("1")], False
        elif key == ord("n"):
            label = names[(names.index(label) + 1) % len(names)]
        elif key == ord("g"):
            guided = not guided
            label = sess.next_label() or label if guided else label
        elif key == ord("a"):
            auto = not auto
        elif key == ord("u"):
            r = sess.undo_last()
            msg, msg_t = (f"annulé : {r['label']}" if r else "rien à annuler"), time.time()
        elif key == ord("x"):
            msg, msg_t = f"{sess.clear_label(label)} exemples {label} supprimés", time.time()
        elif key in (ord("d"), ord("l"), ord("b"), ord("w"), ord("h")):
            k = {"d": "distance", "l": "eclairage", "b": "fond", "w": "gants", "h": "hand"}[chr(key)]
            vals = CONDITION_VALUES.get(k, ("right", "left"))
            sess.set_condition(k, _cycle([v for v in vals if not v.startswith("incon")], c[k]))
        elif key == ord("e"):
            z = sess.export_bundle()
            rep = sess.quality_report()
            msg = f"export {z.name} — {len(rep['errors'])} erreurs, {len(rep['warnings'])} avertissements"
            msg_t = time.time()
        if sess.done():
            msg, msg_t = "Objectif atteint pour ce participant ✓", time.time()
    cap.release()
    tracker.close()
    cv2.destroyAllWindows()
    print(f"Session sauvegardée : {sess.path} ({len(sess.rows)} exemples)")
