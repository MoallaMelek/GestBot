"""Quantification post-entraînement INT8 et moteur d'inférence entier de référence.

Schéma (identique bit à bit à firmware/inference/gb_model.c) :

* entrées   : int8 symétriques, s_in = clip/127, zp = 0 (produites par le Raspberry Pi) ;
* poids     : int8 symétriques PAR NEURONE DE SORTIE, s_w[c] = max|W[:,c]| / 127, zp = 0 ;
* biais     : int32, s_b[c] = s_x · s_w[c], zp = 0 ;
* activations cachées : int8 asymétriques calibrées sur [0, max] (après ReLU), zp = -128 ;
* logits    : int8 asymétriques calibrés sur [min, max] ;
* accumulation int32 :  acc[c] = b[c] + Σ (x[i] - zp_x) · w[i,c] ;
* requantification : M = s_x·s_w[c]/s_y = M0 · 2^-(31+shift),  M0 ∈ [2^30, 2^31) int32,
      y = clamp( ((acc·M0 + 2^(n-1)) >> n) + zp_y ,  -128, 127 ),  n = 31 + shift
  (arrondi « demi vers +∞ », produit en int64, décalage arithmétique) ;
* ReLU fusionné : y = max(y, zp_y) ;
* confiance : softmax entier via une table exp en Flash :
      d_i = q_max - q_i ∈ [0, 255],  e_i = LUT[d_i] = round(65535 · exp(-d_i · s_out)),
      p_i = (e_i · 255 + S/2) // S  avec S = Σ e_i  → probabilité quantifiée uint8 (0..255).
  La classe prédite est l'argmax des logits int8 (premier indice en cas d'égalité).
"""
from __future__ import annotations

import json
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


def quantize_multiplier(m: float) -> tuple[int, int]:
    """m > 0 → (M0 int32 ∈ [2^30, 2^31), shift) avec m ≈ M0 · 2^-(31+shift)."""
    if m <= 0:
        raise ValueError("multiplicateur non positif")
    mant, exp = np.frexp(m)  # m = mant · 2^exp, mant ∈ [0.5, 1)
    m0 = int(round(mant * (1 << 31)))
    if m0 == (1 << 31):
        m0 //= 2
        exp += 1
    shift = -int(exp)
    if 31 + shift > 62:
        return 0, 0  # multiplicateur négligeable : la sortie vaut toujours zp (neurone inactif)
    if 31 + shift < 1:
        raise ValueError(f"multiplicateur hors plage : {m}")
    return m0, shift


@dataclass
class QLayer:
    w: np.ndarray        # int8 (out, in)  — disposition C : ligne = neurone de sortie
    b: np.ndarray        # int32 (out,)
    m0: np.ndarray       # int32 (out,)
    shift: np.ndarray    # int8 (out,)
    zp_in: int
    zp_out: int
    s_in: float
    s_w: np.ndarray
    s_out: float
    relu: bool

    @property
    def n_in(self) -> int:
        return int(self.w.shape[1])

    @property
    def n_out(self) -> int:
        return int(self.w.shape[0])


@dataclass
class QuantizedModel:
    arch: str
    layers: list[QLayer]
    input_scale: float
    softmax_lut: np.ndarray            # uint16 (256,)
    class_names: list[str] = field(default_factory=list)
    threshold_u8: int = 153

    # ------------------------------------------------------------------ inférence
    def logits_q(self, xq: np.ndarray) -> np.ndarray:
        """xq : int8 (N, 42) → logits int8 (N, 7). Arithmétique entière exacte."""
        a = np.asarray(xq, np.int64)
        if a.ndim == 1:
            a = a[None]
        for L in self.layers:
            acc = (a - L.zp_in) @ L.w.astype(np.int64).T + L.b.astype(np.int64)
            n = (31 + L.shift.astype(np.int64))
            prod = acc * L.m0.astype(np.int64)
            y = ((prod + (np.int64(1) << (n - 1))) >> n) + L.zp_out
            y = np.clip(y, -128, 127)
            if L.relu:
                y = np.maximum(y, L.zp_out)
            a = y
        return a.astype(np.int8)

    def probs_u8(self, logits: np.ndarray) -> np.ndarray:
        q = np.asarray(logits, np.int64)
        if q.ndim == 1:
            q = q[None]
        d = q.max(axis=1, keepdims=True) - q
        e = self.softmax_lut.astype(np.int64)[d]
        s = e.sum(axis=1, keepdims=True)
        return ((e * 255 + s // 2) // s).astype(np.uint8)

    def predict_q(self, xq: np.ndarray):
        lg = self.logits_q(xq)
        p = self.probs_u8(lg)
        cls = np.argmax(lg, axis=1)
        conf = p[np.arange(len(cls)), cls]
        return cls, conf, p, lg

    def logits_float_from_q(self, lg: np.ndarray) -> np.ndarray:
        L = self.layers[-1]
        return (np.asarray(lg, np.float32) - L.zp_out) * L.s_out

    # ------------------------------------------------------------------ métadonnées
    @property
    def n_params(self) -> int:
        return int(sum(L.w.size + L.b.size for L in self.layers))

    @property
    def n_macs(self) -> int:
        return int(sum(L.w.size for L in self.layers))

    def flash_bytes(self) -> dict:
        w = sum(L.w.size for L in self.layers)            # int8
        b = sum(L.b.size * 4 for L in self.layers)        # int32
        m = sum(L.m0.size * 4 + L.shift.size for L in self.layers)
        lut = self.softmax_lut.size * 2
        return {"weights": int(w), "biases": int(b), "requant": int(m), "softmax_lut": int(lut),
                "total": int(w + b + m + lut)}

    def model_id(self) -> int:
        """CRC32 des paramètres quantifiés : identifiant de compatibilité modèle/firmware."""
        h = 0
        for L in self.layers:
            for arr in (L.w.astype(np.int8), L.b.astype("<i4"), L.m0.astype("<i4"), L.shift.astype(np.int8)):
                h = zlib.crc32(arr.tobytes(), h)
            h = zlib.crc32(bytes([L.zp_in & 0xFF, L.zp_out & 0xFF, int(L.relu)]), h)
        h = zlib.crc32(self.softmax_lut.astype("<u2").tobytes(), h)
        return h & 0xFFFFFFFF

    # ------------------------------------------------------------------ sérialisation
    def save(self, path: Path) -> None:
        path = Path(path)
        arrays = {}
        meta = {"arch": self.arch, "input_scale": self.input_scale, "class_names": self.class_names,
                "threshold_u8": int(self.threshold_u8), "layers": []}
        for k, L in enumerate(self.layers):
            arrays[f"w{k}"], arrays[f"b{k}"] = L.w, L.b
            arrays[f"m0{k}"], arrays[f"sh{k}"], arrays[f"sw{k}"] = L.m0, L.shift, L.s_w
            meta["layers"].append({"zp_in": L.zp_in, "zp_out": L.zp_out, "s_in": L.s_in,
                                   "s_out": L.s_out, "relu": L.relu})
        arrays["lut"] = self.softmax_lut
        np.savez(path.with_suffix(".npz"), **arrays)
        path.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> QuantizedModel:
        path = Path(path)
        meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        z = np.load(path.with_suffix(".npz"))
        layers = []
        for k, m in enumerate(meta["layers"]):
            layers.append(QLayer(z[f"w{k}"], z[f"b{k}"], z[f"m0{k}"], z[f"sh{k}"], m["zp_in"], m["zp_out"],
                                 m["s_in"], z[f"sw{k}"], m["s_out"], m["relu"]))
        return cls(meta["arch"], layers, meta["input_scale"], z["lut"], meta["class_names"],
                   meta.get("threshold_u8", 153))


# ---------------------------------------------------------------------- float de référence
def float_forward(weights: list[tuple], X: np.ndarray, return_all: bool = False):
    """Propagation float32 numpy (identique à Keras) ; sert au calibrage."""
    a = np.asarray(X, np.float32)
    acts = []
    for W, b, relu in weights:
        a = a @ W + b
        if relu:
            a = np.maximum(a, 0)
        acts.append(a)
    return acts if return_all else a


def _act_qparams(lo: float, hi: float) -> tuple[float, int]:
    lo, hi = min(lo, 0.0), max(hi, 0.0)
    if hi - lo < 1e-8:
        hi = lo + 1e-3
    scale = (hi - lo) / 255.0
    zp = int(np.clip(round(-128 - lo / scale), -128, 127))
    return float(scale), zp


def quantize_model(arch: str, weights: list[tuple], X_calib: np.ndarray, input_scale: float,
                   class_names: list[str] | None = None) -> QuantizedModel:
    """Quantification post-entraînement (poids + activations) calibrée sur X_calib (train)."""
    acts = float_forward(weights, np.clip(X_calib, -127 * input_scale, 127 * input_scale), return_all=True)
    layers: list[QLayer] = []
    s_x, zp_x = input_scale, 0
    for (W, b, relu), A in zip(weights, acts):
        if relu:
            s_y, zp_y = _act_qparams(0.0, float(np.percentile(A, 99.99)))
            zp_y = -128
        else:
            s_y, zp_y = _act_qparams(float(A.min()), float(A.max()))
        maxabs = np.abs(W).max(axis=0)                             # par neurone de sortie
        maxabs = np.where(maxabs < 1e-6, 1.0, maxabs)              # neurone « mort » : poids nuls
        s_w = (maxabs / 127.0).astype(np.float64)
        wq = np.clip(np.rint(W / s_w), -127, 127).astype(np.int8).T  # (out, in)
        bq = np.rint(b / (s_x * s_w)).astype(np.int64)
        bq = np.clip(bq, -(2**31), 2**31 - 1).astype(np.int32)
        m0s, shs = zip(*(quantize_multiplier(s_x * sw / s_y) for sw in s_w))
        layers.append(QLayer(wq, bq, np.array(m0s, np.int32), np.array(shs, np.int8), zp_x, zp_y,
                             s_x, s_w, s_y, relu))
        s_x, zp_x = s_y, zp_y
    s_out = layers[-1].s_out
    lut = np.rint(65535.0 * np.exp(-np.arange(256) * s_out)).astype(np.uint16)
    return QuantizedModel(arch, layers, input_scale, lut, list(class_names or []))
