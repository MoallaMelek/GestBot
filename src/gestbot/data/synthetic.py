"""Générateur de landmarks de main SYNTHÉTIQUES.

⚠️  Ces données ne proviennent d'aucun participant réel. Elles servent
uniquement à développer et tester la chaîne complète (entraînement,
quantification, parité C, simulateur) en attendant la collecte réelle.
Chaque ligne produite porte `source = SYNTHETIC` et les rapports les
signalent comme tels. Aucun résultat obtenu sur ces données ne doit être
présenté comme une performance du système sur des personnes réelles.

Modèle : squelette 3D simplifié (21 points MediaPipe) dans le repère
utilisateur (x = droite de l'utilisateur, y = haut, z = vers la caméra),
angles de flexion par articulation, rotation globale, projection
perspective vers l'image d'une webcam NON miroir, bruit pixel.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

SOURCE_TAG = "SYNTHETIC"

# ---- géométrie de référence (main droite, paume vers la caméra) -----------------
# Bases des doigts (MCP) dans le plan de la paume, unité = poignet→MCP majeur.
_MCP = {
    "index": (-0.27, 0.93),
    "middle": (0.00, 1.00),
    "ring": (0.23, 0.94),
    "pinky": (0.42, 0.80),
}
_SEG = {  # longueurs phalanges proximale / moyenne / distale
    "index": (0.45, 0.27, 0.22),
    "middle": (0.50, 0.30, 0.23),
    "ring": (0.46, 0.28, 0.22),
    "pinky": (0.36, 0.21, 0.19),
}
_SPREAD = {"index": -10.0, "middle": 0.0, "ring": 8.0, "pinky": 16.0}  # degrés, base
_THUMB_CMC = (-0.24, 0.22)
_THUMB_SEG = (0.36, 0.30, 0.25)
FINGERS = ("index", "middle", "ring", "pinky")

EXT, HALF, FLEX = "ext", "half", "flex"


@dataclass
class Participant:
    pid: str
    size: float           # échelle globale de la main
    finger_scale: np.ndarray  # (4,) multiplicateur par doigt
    palm_width: float
    flex_style: float     # amplitude de flexion personnelle
    thumb_style: float
    left_ratio: float     # proportion d'exemples main gauche
    jitter: float         # variabilité de réalisation des gestes


def make_participants(n: int, seed: int = 0) -> list[Participant]:
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        out.append(
            Participant(
                pid=f"S{i + 1:02d}",
                # v2 (2026-12) : morphologies plus variées ; chaque participant utilise les deux mains
                size=float(rng.uniform(0.82, 1.18)),
                finger_scale=rng.uniform(0.86, 1.14, 4),
                palm_width=float(rng.uniform(0.84, 1.16)),
                flex_style=float(rng.uniform(0.8, 1.15)),
                thumb_style=float(rng.uniform(-15, 15)),
                left_ratio=float(rng.uniform(0.3, 0.5)),
                jitter=float(rng.uniform(0.6, 1.6)),
            )
        )
    return out


# ---- poses ---------------------------------------------------------------------
def _finger_angles(state: str, rng, p: Participant) -> tuple[float, float, float]:
    j = p.jitter
    if state == EXT:
        return (rng.normal(5, 6 * j), rng.normal(4, 5 * j), rng.normal(3, 4 * j))
    if state == HALF:
        return (rng.normal(40, 12 * j), rng.normal(45, 12 * j), rng.normal(25, 10 * j))
    k = p.flex_style
    return (rng.normal(80 * k, 8 * j), rng.normal(100 * k, 8 * j), rng.normal(55, 10 * j))


@dataclass
class Pose:
    fingers: dict          # doigt -> (mcp, pip, dip) degrés
    spread: dict           # doigt -> écart latéral degrés
    thumb: tuple           # (azimut, élévation, flexion) degrés
    roll: float            # rotation autour de z (vers l'utilisateur)
    yaw: float             # rotation autour de y
    pitch: float           # rotation autour de x
    absolute_roll: bool = False  # direction de pointage absolue (GAUCHE/DROITE) : non symétrisée main gauche
    variant: str = ""            # sous-type (AUTRE : index_haut, ok, …) — traçabilité des erreurs


def _thumb(state: str, rng, p: Participant):
    j = p.jitter
    if state == EXT:      # pouce écarté latéralement
        return (rng.normal(-55 + p.thumb_style, 8 * j), rng.normal(10, 8 * j), rng.normal(5, 6 * j))
    if state == "up":     # pouce dans l'axe, pour POUCE_LEVE après rotation
        return (rng.normal(-80 + p.thumb_style / 2, 7 * j), rng.normal(5, 6 * j), rng.normal(4, 5 * j))
    if state == "touch":  # pouce vers l'index (OK)
        return (rng.normal(-10, 8 * j), rng.normal(40, 8 * j), rng.normal(35, 8 * j))
    # replié devant les doigts
    return (rng.normal(25, 10 * j), rng.normal(45, 8 * j), rng.normal(40, 10 * j))


GESTURE_SPECS = {
    # nom: (états index, majeur, annulaire, auriculaire), pouce, roll moyen, (roll sd, yaw sd, pitch sd)
    "MAIN_OUVERTE": ((EXT, EXT, EXT, EXT), EXT, 0.0, (15, 30, 20)),
    "POING_FERME": ((FLEX, FLEX, FLEX, FLEX), "fold", 0.0, (20, 35, 20)),
    "GAUCHE": ((EXT, FLEX, FLEX, FLEX), "fold", 90.0, (14, 35, 25)),
    "DROITE": ((EXT, FLEX, FLEX, FLEX), "fold", -90.0, (14, 35, 25)),
    "SIGNE_V": ((EXT, EXT, FLEX, FLEX), "fold", 0.0, (15, 30, 20)),
    "POUCE_LEVE": ((FLEX, FLEX, FLEX, FLEX), "up", -90.0, (12, 25, 15)),
}

OTHER_SPECS = {
    "index_haut": ((EXT, FLEX, FLEX, FLEX), "fold", 0.0, (18, 30, 20)),
    "trois_doigts": ((EXT, EXT, EXT, FLEX), "fold", 0.0, (15, 30, 20)),
    "auriculaire": ((FLEX, FLEX, FLEX, EXT), "fold", 0.0, (15, 30, 20)),
    "rock": ((EXT, FLEX, FLEX, EXT), "fold", 0.0, (15, 30, 20)),
    "telephone": ((FLEX, FLEX, FLEX, EXT), EXT, 0.0, (20, 30, 20)),
    "ok": ((HALF, EXT, EXT, EXT), "touch", 0.0, (15, 30, 20)),
    "L": ((EXT, FLEX, FLEX, FLEX), EXT, 0.0, (15, 30, 20)),
    "griffe": ((HALF, HALF, HALF, HALF), EXT, 0.0, (15, 30, 20)),
    "pouce_bas": ((FLEX, FLEX, FLEX, FLEX), "up", 90.0, (12, 25, 15)),
    "index_bas": ((EXT, FLEX, FLEX, FLEX), "fold", 180.0, (18, 30, 20)),
    "quatre_doigts": ((EXT, EXT, EXT, EXT), "fold", 0.0, (15, 30, 20)),
    "aleatoire": (None, None, 0.0, (40, 40, 30)),
    "transition": (None, None, 0.0, (0, 0, 0)),
}


def sample_pose(gesture: str, rng, p: Participant) -> Pose:
    """Tire une réalisation aléatoire d'un geste pour un participant."""
    if gesture == "AUTRE":
        sub = rng.choice(list(OTHER_SPECS))
        if sub == "transition":
            a, b = rng.choice(list(GESTURE_SPECS), size=2, replace=False)
            mix = blend(sample_pose(a, rng, p), sample_pose(b, rng, p), float(rng.uniform(0.35, 0.65)))
            mix.variant = "transition"
            return mix
        spec = OTHER_SPECS[sub]
    else:
        spec = GESTURE_SPECS[gesture]
    states, thumb_state, roll_mu, (rs, ys, ps) = spec
    if states is None:  # combinaison aléatoire qui n'est pas un geste valide
        states = tuple(rng.choice([EXT, HALF, FLEX], size=4))
        thumb_state = str(rng.choice([EXT, "fold", "touch"]))
        roll_mu = float(rng.uniform(-180, 180))
    fingers = {f: _finger_angles(s, rng, p) for f, s in zip(FINGERS, states)}
    spread = {f: _SPREAD[f] * (1.6 if states[i] == EXT else 0.6) + rng.normal(0, 4 * p.jitter)
              for i, f in enumerate(FINGERS)}
    if gesture == "SIGNE_V":
        spread["index"] -= rng.uniform(6, 14)
        spread["middle"] += rng.uniform(6, 14)
    thumb = _thumb(thumb_state, rng, p)
    yaw = rng.normal(0, ys)
    if gesture == "POUCE_LEVE" or (gesture == "AUTRE" and roll_mu in (90.0,) and thumb_state == "up"):
        yaw = rng.normal(70, 15)  # paume de profil
    absolute = gesture in ("GAUCHE", "DROITE") or roll_mu == 180.0
    variant = str(sub) if gesture == "AUTRE" else gesture
    return Pose(fingers, spread, thumb, rng.normal(roll_mu, rs), yaw, rng.normal(0, ps), absolute, variant)


def blend(a: Pose, b: Pose, t: float) -> Pose:
    lerp = lambda x, y: (1 - t) * np.asarray(x) + t * np.asarray(y)  # noqa: E731
    return Pose(
        {f: tuple(lerp(a.fingers[f], b.fingers[f])) for f in FINGERS},
        {f: float(lerp(a.spread[f], b.spread[f])) for f in FINGERS},
        tuple(lerp(a.thumb, b.thumb)),
        float(lerp(a.roll, b.roll)), float(lerp(a.yaw, b.yaw)), float(lerp(a.pitch, b.pitch)),
        a.absolute_roll if t < 0.5 else b.absolute_roll,
        a.variant if t < 0.5 else b.variant,
    )


# ---- cinématique ----------------------------------------------------------------
def _chain(base, direction_az, flex_angles, lengths):
    """Doigt : flexion cumulée qui fait tourner la direction vers +z (vers la caméra)."""
    pts = [np.asarray(base, float)]
    az = math.radians(direction_az)
    theta = 0.0
    for ang, L in zip(flex_angles, lengths):
        theta += math.radians(ang)
        d = np.array([math.sin(az) * math.cos(theta), math.cos(az) * math.cos(theta), math.sin(theta)])
        pts.append(pts[-1] + L * d)
    return pts


def _rot(roll, yaw, pitch):
    r, y, p = map(math.radians, (roll, yaw, pitch))
    Rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    Ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    return Rz @ Ry @ Rx


def pose_to_3d(pose: Pose, p: Participant, left: bool) -> np.ndarray:
    """Retourne (21, 3) dans le repère utilisateur, poignet à l'origine."""
    pts = np.zeros((21, 3))
    cmc = np.array([_THUMB_CMC[0] * p.palm_width, _THUMB_CMC[1], 0.0])
    az, el, fl = pose.thumb
    pts[1] = cmc
    t = _chain(cmc, az, (el, fl * 0.6, fl * 0.4), np.array(_THUMB_SEG) * p.size)
    pts[2:5] = t[1:]
    for k, f in enumerate(FINGERS):
        bx, by = _MCP[f]
        base = np.array([bx * p.palm_width, by, 0.0])
        ch = _chain(base, pose.spread[f], pose.fingers[f], np.array(_SEG[f]) * p.finger_scale[k] * p.size)
        i0 = 5 + 4 * k
        pts[i0:i0 + 4] = ch
    pts[5:] *= 1.0  # paume unité
    if left:
        pts[:, 0] *= -1.0  # main gauche = anatomie symétrique
        # pointage GAUCHE/DROITE : direction absolue (point de vue utilisateur) ; sinon rotation symétrisée
        R = _rot(pose.roll if pose.absolute_roll else -pose.roll, -pose.yaw, pose.pitch)
    else:
        R = _rot(pose.roll, pose.yaw, pose.pitch)
    return pts @ R.T


CONDITIONS = {
    "distance": {"proche": (150, 190), "moyenne": (85, 120), "loin": (45, 65)},  # px poignet→MCP9
    "eclairage": {"bon": 1.0, "faible": 2.2},     # multiplicateur de bruit
    "fond": {"uni": 1.0, "charge": 1.6},
    "gants": {"non": 1.0, "oui": 1.8},
}


def project(points3d: np.ndarray, palm_px: float, center=(320.0, 260.0), cam_dist=6.0,
            image_mirrored: bool = False) -> np.ndarray:
    """Projection perspective vers une image 640x480 (x image vers la droite, y vers le bas)."""
    z = cam_dist - points3d[:, 2]          # +z utilisateur = vers la caméra → plus proche
    f = palm_px * cam_dist
    x_user = f * points3d[:, 0] / z
    y_user = f * points3d[:, 1] / z
    sx = 1.0 if image_mirrored else -1.0   # webcam brute : droite de l'utilisateur = gauche de l'image
    return np.stack([center[0] + sx * x_user, center[1] - y_user], axis=1)


def render_landmarks(gesture: str, rng, p: Participant, cond: dict, left: bool,
                     pose: Pose | None = None, image_mirrored: bool = False) -> np.ndarray:
    pose = pose or sample_pose(gesture, rng, p)
    pts3 = pose_to_3d(pose, p, left)
    lo, hi = CONDITIONS["distance"][cond["distance"]]
    palm_px = rng.uniform(lo, hi)
    center = (rng.uniform(200, 440), rng.uniform(200, 320))
    lm = project(pts3, palm_px, center, image_mirrored=image_mirrored)
    noise = 1.3 * CONDITIONS["eclairage"][cond["eclairage"]] * CONDITIONS["fond"][cond["fond"]] \
        * CONDITIONS["gants"][cond["gants"]]
    lm += rng.normal(0, noise, lm.shape)
    if rng.random() < 0.03 * noise:  # glitch ponctuel d'un landmark (tracker)
        lm[rng.integers(1, 21)] += rng.normal(0, 6 * noise, 2)
    return lm


def balanced_conditions(n: int, rng) -> list[dict]:
    """Plan d'expérience équilibré : éclairage × fond en plan factoriel 2 × 2 (indépendants par
    construction, chaque combinaison ≈ n/4 fois), gants 15 % et distance tirés indépendamment."""
    combos = [(e, f) for e in ("bon", "faible") for f in ("uni", "charge")]
    cells = [combos[i % 4] for i in range(n)]
    rng.shuffle(cells)
    out = []
    for e, f in cells:
        out.append({"distance": str(rng.choice(list(CONDITIONS["distance"]), p=[0.3, 0.45, 0.25])),
                    "eclairage": e, "fond": f, "gants": str(rng.choice(["non", "oui"], p=[0.85, 0.15]))})
    return out


def random_condition(rng) -> dict:
    return {
        "distance": str(rng.choice(list(CONDITIONS["distance"]), p=[0.3, 0.45, 0.25])),
        "eclairage": str(rng.choice(["bon", "faible"], p=[0.7, 0.3])),
        "fond": str(rng.choice(["uni", "charge"], p=[0.6, 0.4])),
        "gants": str(rng.choice(["non", "oui"], p=[0.85, 0.15])),
    }
