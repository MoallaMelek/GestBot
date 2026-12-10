"""Compilation et chargement du cœur C embarqué (firmware/inference) sur PC.

Le simulateur logiciel exécute CE code C — le même que celui flashé sur
l'Arduino — via ctypes, au lieu d'une ré-implémentation Python.
"""
from __future__ import annotations

import ctypes
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from ..config import REPO_ROOT

INF = REPO_ROOT / "firmware" / "inference"
GEN = REPO_ROOT / "firmware" / "generated"
BUILD = REPO_ROOT / "build" / "host"


def _sources_digest(gen: Path = GEN) -> str:
    h = hashlib.sha256()
    for p in sorted(list(INF.glob("*.[ch]")) + list(Path(gen).glob("*.h"))):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:12]


def find_c_compiler() -> list[str] | None:
    """Compilateur C hôte : gcc/cc/clang du système, sinon `zig cc` (paquet pip `ziglang`,
    utile sous Windows où aucun compilateur n'est installé par défaut)."""
    cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
    if cc:
        return [cc]
    try:
        import ziglang  # noqa: F401  (pip install ziglang)
        return [sys.executable, "-m", "ziglang", "cc"]
    except ImportError:
        return None


def build_shared(force: bool = False, gen_dir: Path | None = None) -> Path:
    gen = Path(gen_dir or GEN)
    cc = find_c_compiler()
    if not cc:
        raise RuntimeError("compilateur C introuvable (gcc/clang, ou `pip install ziglang`) "
                           "pour le simulateur logiciel")
    BUILD.mkdir(parents=True, exist_ok=True)
    ext = ".dll" if sys.platform == "win32" else ".so"
    out = BUILD / f"libgestbot_core_{_sources_digest(gen)}{ext}"
    if out.exists() and not force:
        return out
    srcs = [str(p) for p in sorted(INF.glob("*.c"))]
    pic = [] if sys.platform == "win32" else ["-fPIC"]
    cmd = [*cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", *pic,
           f"-I{INF}", f"-I{gen}", *srcs, "-o", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"compilation du cœur C échouée : {r.stderr.strip()[:2000]}")
    return out


WRITE_CB = ctypes.CFUNCTYPE(None, ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint8)
LEDS_CB = ctypes.CFUNCTYPE(None, ctypes.c_uint8)
MICROS_CB = ctypes.CFUNCTYPE(ctypes.c_uint32)


class HAL(ctypes.Structure):
    _fields_ = [("write", WRITE_CB), ("set_leds", LEDS_CB), ("micros", MICROS_CB)]


class State(ctypes.Structure):
    _fields_ = [
        ("leds", ctypes.c_uint8), ("threshold", ctypes.c_uint8), ("streak", ctypes.c_uint8),
        ("last_cls", ctypes.c_uint8), ("link_ok", ctypes.c_uint8), ("text_mode", ctypes.c_uint8),
        ("rx_ok", ctypes.c_uint16), ("rx_bad", ctypes.c_uint16),
        ("res_cls", ctypes.c_uint8), ("res_conf", ctypes.c_uint8), ("res_flags", ctypes.c_uint8),
        ("res_us", ctypes.c_uint16), ("logits", ctypes.c_int8 * 7), ("probs", ctypes.c_uint8 * 7),
    ]


def load_library(path: Path | None = None) -> ctypes.CDLL:
    lib = ctypes.CDLL(str(path or build_shared()))
    lib.gb_model_infer.argtypes = [ctypes.POINTER(ctypes.c_int8), ctypes.POINTER(ctypes.c_int8)]
    lib.gb_model_probs.argtypes = [ctypes.POINTER(ctypes.c_int8), ctypes.POINTER(ctypes.c_uint8)]
    lib.gb_model_argmax.argtypes = [ctypes.POINTER(ctypes.c_int8)]
    lib.gb_model_argmax.restype = ctypes.c_uint8
    lib.gb_requant.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int8, ctypes.c_int8]
    lib.gb_requant.restype = ctypes.c_int8
    lib.gb_model_id.restype = ctypes.c_uint32
    lib.gb_core_init.argtypes = [ctypes.POINTER(HAL), ctypes.c_uint32]
    lib.gb_core_feed.argtypes = [ctypes.c_uint8, ctypes.c_uint32]
    lib.gb_core_tick.argtypes = [ctypes.c_uint32]
    lib.gb_core_state.restype = ctypes.POINTER(State)
    lib.gb_core_model_id.restype = ctypes.c_uint32
    lib.gb_crc8.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint8, ctypes.c_uint8]
    lib.gb_crc8.restype = ctypes.c_uint8
    return lib


def c_infer(lib, xq) -> tuple[list[int], list[int], int]:
    """Inférence C pour un vecteur int8 (42,) → (logits, probs, classe)."""
    x = (ctypes.c_int8 * 42)(*[int(v) for v in xq])
    lg = (ctypes.c_int8 * 7)()
    pr = (ctypes.c_uint8 * 7)()
    lib.gb_model_infer(x, lg)
    lib.gb_model_probs(lg, pr)
    return list(lg), list(pr), int(lib.gb_model_argmax(lg))
