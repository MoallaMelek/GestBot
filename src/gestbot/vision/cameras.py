"""Webcams : énumération avec leurs vrais noms, choix mémorisé, ouverture robuste (débranchement USB).

Sous Windows, l'ordre d'énumération DirectShow est exactement l'index qu'OpenCV utilise avec
``cv2.CAP_DSHOW`` : on lit donc les noms par DirectShow (ctypes, sans dépendance) et on ouvre toujours
la caméra avec ce même backend. Une caméra est identifiée par son chemin de périphérique (stable),
pas par son index (qui change quand on branche ou débranche une webcam USB).
"""
from __future__ import annotations

import ctypes
import json
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from ..config import REPO_ROOT

SETTINGS_PATH = REPO_ROOT / "data" / "local" / "studio_settings.json"
_INTEGRATED_HINTS = ("integrated", "intégrée", "integree", "built-in", "internal", "facetime")


@dataclass
class CameraInfo:
    index: int          # index OpenCV (backend DirectShow sous Windows)
    name: str           # nom réel donné par Windows
    path: str = ""      # chemin de périphérique (identifiant stable)

    @property
    def key(self) -> str:
        return self.path or self.name

    @property
    def external(self) -> bool:
        return not any(h in self.name.lower() for h in _INTEGRATED_HINTS)

    def as_dict(self) -> dict:
        return asdict(self) | {"key": self.key, "external": self.external}


# ---------------------------------------------------------------- énumération DirectShow (Windows)
class _GUID(ctypes.Structure):
    _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16),
                ("d4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, s: str) -> "_GUID":
        h = s.strip("{}").replace("-", "")
        return cls(int(h[:8], 16), int(h[8:12], 16), int(h[12:16], 16),
                   (ctypes.c_ubyte * 8)(*bytes.fromhex(h[16:])))


class _VARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                ("r3", ctypes.c_ushort), ("val", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


def _method(obj: ctypes.c_void_p, index: int, *argtypes):
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])


def _release(obj) -> None:
    if obj:
        _method(obj, 2)(obj)


def _dshow_devices() -> list[CameraInfo]:
    ole32, oleaut32 = ctypes.windll.ole32, ctypes.windll.oleaut32
    hr_init = ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED ; S_FALSE/changement de mode tolérés
    out: list[CameraInfo] = []
    dev_enum, enum_mon = ctypes.c_void_p(), ctypes.c_void_p()
    try:
        clsid_sde = _GUID.parse("62BE5D10-60EB-11d0-BD3B-00A0C911CE86")
        iid_cde = _GUID.parse("29840822-5B84-11D0-BD3B-00A0C911CE86")
        cat_video = _GUID.parse("860BB310-5D01-11d0-BD3B-00A0C911CE86")
        iid_bag = _GUID.parse("55272A00-42CB-11CE-8135-00AA004BB851")
        if ole32.CoCreateInstance(ctypes.byref(clsid_sde), None, 1, ctypes.byref(iid_cde),
                                  ctypes.byref(dev_enum)) != 0:
            return out
        hr = _method(dev_enum, 3, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p), ctypes.c_ulong)(
            dev_enum, ctypes.byref(cat_video), ctypes.byref(enum_mon), 0)
        if hr != 0 or not enum_mon:   # S_FALSE : aucune caméra
            return out
        nxt = _method(enum_mon, 3, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_ulong))
        idx = 0
        while True:
            mon, fetched = ctypes.c_void_p(), ctypes.c_ulong()
            if nxt(enum_mon, 1, ctypes.byref(mon), ctypes.byref(fetched)) != 0 or not mon:
                break
            bag = ctypes.c_void_p()
            props = {}
            try:
                bind = _method(mon, 9, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_GUID),
                               ctypes.POINTER(ctypes.c_void_p))
                if bind(mon, None, None, ctypes.byref(iid_bag), ctypes.byref(bag)) == 0:
                    read = _method(bag, 3, ctypes.c_wchar_p, ctypes.POINTER(_VARIANT), ctypes.c_void_p)
                    for prop in ("FriendlyName", "DevicePath"):
                        v = _VARIANT()
                        if read(bag, prop, ctypes.byref(v), None) == 0 and v.vt == 8 and v.val:  # VT_BSTR
                            props[prop] = ctypes.wstring_at(v.val)
                        oleaut32.VariantClear(ctypes.byref(v))
            finally:
                _release(bag)
                _release(mon)
            out.append(CameraInfo(idx, props.get("FriendlyName", f"Caméra {idx}"), props.get("DevicePath", "")))
            idx += 1
    finally:
        _release(enum_mon)
        _release(dev_enum)
        if hr_init in (0, 1):
            ole32.CoUninitialize()
    return out


def backend() -> int:
    import cv2
    return cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY


def list_cameras(max_probe: int = 4) -> list[CameraInfo]:
    """Caméras connectées. Windows : noms DirectShow ; ailleurs : sondage des premiers index."""
    if sys.platform == "win32":
        try:
            return _dshow_devices()
        except Exception:  # noqa: BLE001 — repli si COM indisponible
            pass
    import cv2
    found = []
    for i in range(max_probe):
        cap = cv2.VideoCapture(i, backend())
        if cap.isOpened():
            found.append(CameraInfo(i, f"Caméra {i}"))
        cap.release()
    return found


# ---------------------------------------------------------------- préférences
def load_settings(path: Path | None = None) -> dict:
    path = path or SETTINGS_PATH
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def save_settings(update: dict, path: Path | None = None) -> None:
    path = path or SETTINGS_PATH
    d = load_settings(path) | update
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def choose_camera(cams: list[CameraInfo], saved: dict | None, fallback_index: int = 0) -> CameraInfo | None:
    """Caméra mémorisée si elle est branchée, sinon une webcam externe, sinon l'index de la configuration."""
    if not cams:
        return None
    if saved:
        for c in cams:
            if saved.get("key") and c.key == saved["key"]:
                return c
        for c in cams:
            if saved.get("name") and c.name == saved["name"]:
                return c
    ext = [c for c in cams if c.external]
    if ext:
        return ext[0]
    return next((c for c in cams if c.index == fallback_index), cams[0])


# ---------------------------------------------------------------- source vidéo robuste
class CameraSource:
    """Lecture d'une webcam identifiée par sa clé ; reconnexion automatique après un débranchement USB.

    ``read()`` ne bloque jamais longtemps et ne lève pas : en cas de perte, il renvoie ``(False, None)``
    et ``status`` explique la situation ; la caméra est rouverte dès qu'elle réapparaît.
    """

    RETRY_S = 2.0
    MAX_FAILS = 15

    def __init__(self, cam: CameraInfo, width: int = 640, height: int = 480,
                 lister=None, opener=None) -> None:
        self.cam = cam
        self.width, self.height = width, height
        self._lister = lister or (lambda: list_cameras())
        self._opener = opener or self._cv_open
        self._cap = None
        self._fails = 0
        self._next_try = 0.0
        self._lock = threading.Lock()
        self.error: str | None = None
        self.frame_size: tuple[int, int] | None = None
        self._open()

    @property
    def label(self) -> str:
        return self.cam.name

    @property
    def ok(self) -> bool:
        return self._cap is not None and self.error is None

    def status(self) -> dict:
        return self.cam.as_dict() | {"ok": self.ok, "error": self.error, "frame_size": self.frame_size}

    def _cv_open(self, index: int):
        import cv2
        cap = cv2.VideoCapture(index, backend())
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _open(self) -> bool:
        # l'index a pu changer (branchement/débranchement) : on le retrouve par la clé
        cams = self._lister()
        match = next((c for c in cams if c.key == self.cam.key), None) \
            or next((c for c in cams if c.name == self.cam.name), None)
        if match is None:
            self.error = f"« {self.cam.name} » est introuvable : vérifie le câble USB."
            self._next_try = time.time() + self.RETRY_S
            return False
        self.cam = match
        cap = self._opener(match.index)
        if cap is None or not cap.isOpened():
            if cap is not None:
                cap.release()
            self.error = f"« {self.cam.name} » ne s'ouvre pas (déjà utilisée par une autre application ?)."
            self._next_try = time.time() + self.RETRY_S
            return False
        self._cap, self._fails, self.error = cap, 0, None
        return True

    def read(self):
        with self._lock:
            if self._cap is None:
                if time.time() < self._next_try:
                    time.sleep(0.05)
                    return False, None
                if not self._open():
                    return False, None
            ok, frame = self._cap.read()
            if ok and frame is not None and frame.size:
                self._fails = 0
                if self.error and self.error.startswith("Plus d'image"):
                    self.error = None
                self.frame_size = (int(frame.shape[1]), int(frame.shape[0]))
                return True, frame
            self._fails += 1
            if self._fails >= self.MAX_FAILS:     # caméra débranchée ou figée
                self._cap.release()
                self._cap = None
                self.error = f"Plus d'image de « {self.cam.name} » : caméra débranchée ? Reconnexion automatique…"
                self._next_try = time.time() + self.RETRY_S
            else:
                time.sleep(0.01)
            return False, None

    def release(self) -> None:
        with self._lock:
            if self._cap is not None:
                self._cap.release()
                self._cap = None


def probe(cam: CameraInfo, frames: int = 40, width: int = 640, height: int = 480) -> dict:
    """Vérifie qu'une caméra donne de vraies images : résolution, débit, image ni noire ni figée."""
    import numpy as np
    src = CameraSource(cam, width, height)
    try:
        if not src.ok:
            return {"ok": False, "error": src.error, **cam.as_dict()}
        got, t0, means, last, changes = 0, None, [], None, 0
        deadline = time.time() + 10
        while got < frames and time.time() < deadline:
            ok, f = src.read()
            if not ok:
                continue
            if t0 is None:
                t0 = time.time()       # on ignore le délai de démarrage de la caméra
            got += 1
            g = f.mean(axis=2)
            means.append(float(g.mean()))
            if last is not None and float(np.abs(g[::8, ::8] - last[::8, ::8]).mean()) > 0.2:
                changes += 1
            last = g
        dt = (time.time() - t0) if t0 else 0
        w, h = src.frame_size or (0, 0)
        res = {**cam.as_dict(), "frames": got, "fps": round((got - 1) / dt, 1) if got > 1 and dt else 0.0,
               "width": w, "height": h, "landscape": w >= h, "mean_brightness": round(float(np.mean(means)), 1)
               if means else 0.0, "live": changes > 0}
        res["ok"] = got >= frames // 2 and w > 0 and 5 < res["mean_brightness"] < 250
        return res
    finally:
        src.release()
