"""Silhouettes de mains en SVG, calculées avec le générateur 3D du projet (aucune image externe)."""
import numpy as np

from gestbot.data.synthetic import make_participants, sample_pose, pose_to_3d, project

FINGERS = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)]
PALM = [0, 1, 5, 9, 13, 17]


def landmarks(gesture: str, seed: int = 4) -> np.ndarray:
    p = make_participants(1, seed=1)[0]
    rng = np.random.default_rng(seed)
    pose = sample_pose(gesture, rng, p)
    pts = project(pose_to_3d(pose, p, left=False), palm_px=100, center=(0, 0), image_mirrored=True)
    return pts


def fit(pts, size, pad):
    lo, hi = pts.min(0), pts.max(0)
    s = (size - 2 * pad) / max(hi - lo)
    off = (size - (hi - lo) * s) / 2
    return (pts - lo) * s + off, s


def hand_svg(gesture, size=160, skin="#F2C9A8", line="#C98E6A", seed=4, pad=None):
    pts, s = fit(landmarks(gesture, seed), size, pad or size * 0.12)
    w = 0.21 * 100 * s / 1.0  # largeur d'un doigt ~ 0,21 paume
    w = max(min(w, size * 0.13), size * 0.07)
    f = lambda i: f"{pts[i][0]:.1f},{pts[i][1]:.1f}"
    palm = " ".join(f(i) for i in PALM)
    out = [f'<svg viewBox="0 0 {size} {size}" class="hand" role="img" aria-label="{gesture}">']
    for stroke, width in ((line, w + 3), (skin, w)):
        out.append(f'<polygon points="{palm}" fill="{stroke}" stroke="{stroke}" stroke-width="{width*0.9:.1f}" stroke-linejoin="round"/>')
        for ch in FINGERS:
            d = f"M{f(ch[0] if ch[0] != 1 else 0)} " + " ".join(f"L{f(i)}" for i in ch)
            if ch[0] == 1:
                d = f"M{f(1)} " + " ".join(f"L{f(i)}" for i in ch[1:])
            out.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
    out.append("</svg>")
    return "".join(out)


def skeleton_svg(gesture="MAIN_OUVERTE", size=300, seed=4):
    pts, _ = fit(landmarks(gesture, seed), size, size * 0.1)
    f = lambda i: pts[i]
    bones = [(0, 1), (0, 5), (5, 9), (9, 13), (13, 17), (0, 17)] + \
        [(a, b) for ch in FINGERS for a, b in zip(ch, ch[1:])] + [(1, 2)]
    out = [f'<svg viewBox="0 0 {size} {size}" class="skel">']
    for a, b in bones:
        out.append(f'<line x1="{f(a)[0]:.1f}" y1="{f(a)[1]:.1f}" x2="{f(b)[0]:.1f}" y2="{f(b)[1]:.1f}" class="bone"/>')
    for i in range(21):
        x, y = f(i)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size*0.022:.1f}" class="{"wrist" if i == 0 else "tip" if i in (4, 8, 12, 16, 20) else "joint"}"/>')
    out.append("</svg>")
    return "".join(out)
