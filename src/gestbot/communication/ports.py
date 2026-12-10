"""Détection des ports série : repère l'Arduino Uno (et ses clones CH340) par identifiants USB.

`gestbot ports` liste les ports ; `guess_arduino_port()` renvoie le plus probable (ou None).
"""
from __future__ import annotations

# (VID, PID) USB connus : Uno R3 officiel (ATmega16U2), Uno R4, clones CH340 / CP210x / FTDI
ARDUINO_IDS = {
    (0x2341, 0x0043): "Arduino Uno R3", (0x2341, 0x0001): "Arduino Uno", (0x2A03, 0x0043): "Arduino Uno (.org)",
    (0x2341, 0x0243): "Arduino Uno R3 (rév.)", (0x2341, 0x1002): "Arduino Uno R4",
    (0x1A86, 0x7523): "clone CH340", (0x10C4, 0xEA60): "convertisseur CP210x", (0x0403, 0x6001): "FTDI FT232",
}


def list_ports() -> list[dict]:
    try:
        from serial.tools import list_ports as lp
    except ImportError:  # pyserial absent
        return []
    out = []
    for p in lp.comports():
        kind = ARDUINO_IDS.get((p.vid, p.pid)) if p.vid is not None else None
        out.append({"port": p.device, "description": p.description,
                    "vid_pid": f"{p.vid:04X}:{p.pid:04X}" if p.vid is not None else None,
                    "arduino_probable": kind is not None, "type": kind})
    return sorted(out, key=lambda d: not d["arduino_probable"])


def guess_arduino_port() -> str | None:
    cands = [p["port"] for p in list_ports() if p["arduino_probable"]]
    return cands[0] if len(cands) == 1 else None
