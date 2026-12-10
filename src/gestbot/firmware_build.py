"""Construction et vérification du firmware.

* sync      : copie firmware/inference + firmware/generated dans le sketch Arduino ;
* avr       : compilation avr-gcc (ATmega328P) + budgets Flash/RAM/pile ;
* avr-sim   : exécution du firmware compilé dans un ATmega328P simulé (libsimavr) ;
* arduino   : compilation / téléversement avec arduino-cli (étape explicite, appareil requis).
"""
from __future__ import annotations

import filecmp
import json
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from .config import REPO_ROOT, load_config

FW = REPO_ROOT / "firmware"
INF, GEN = FW / "inference", FW / "generated"
SKETCH = FW / "arduino" / "gestbot"
SKETCH_CORE = SKETCH / "src" / "gestbot_core"
BUILD = REPO_ROOT / "build"
REPORTS = REPO_ROOT / "reports"
UNO_FLASH, UNO_SRAM = 32256, 2048       # Flash utilisable (bootloader Optiboot 512 o exclu), SRAM
ARDUINO_SERIAL_RAM_EST = 157            # HardwareSerial : 2 tampons de 64 o + état (estimation)
ARDUINO_CORE_FLASH_EST = 1500           # core Arduino (Serial, millis, digitalWrite…) — estimation


def core_files() -> list[Path]:
    return sorted(INF.glob("*.[ch]")) + sorted(p for p in GEN.glob("*.h"))


def sync_sketch() -> list[str]:
    SKETCH_CORE.mkdir(parents=True, exist_ok=True)
    names = []
    for p in core_files():
        shutil.copy2(p, SKETCH_CORE / p.name)
        names.append(p.name)
    for stale in SKETCH_CORE.iterdir():
        if stale.name not in names:
            stale.unlink()
    return names


def sketch_in_sync() -> tuple[bool, list[str]]:
    diffs = []
    for p in core_files():
        q = SKETCH_CORE / p.name
        if not q.exists() or not filecmp.cmp(p, q, shallow=False):
            diffs.append(p.name)
    return not diffs, diffs


# ------------------------------------------------------------------------------ AVR
def _need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise RuntimeError(f"{tool} introuvable (sudo apt install gcc-avr avr-libc binutils-avr)")
    return path


def build_avr(variant: str = "default") -> dict:
    cc = _need("avr-gcc")
    out = BUILD / "avr"
    out.mkdir(parents=True, exist_ok=True)
    name = "gestbot_uno" if variant == "default" else f"gestbot_uno_{variant}"
    elf = out / f"{name}.elf"
    su_dir = out / f"su_{variant}"
    shutil.rmtree(su_dir, ignore_errors=True)
    su_dir.mkdir()
    defines = ["-DGB_DEFAULT_TEXT=1"] if variant == "wokwi" else []
    srcs = [FW / "avr" / "main.c", *sorted(INF.glob("*.c"))]
    objs = []
    flags = ["-mmcu=atmega328p", "-DF_CPU=16000000UL", "-Os", "-std=gnu99", "-Wall", "-Wextra",
             "-ffunction-sections", "-fdata-sections", "-fstack-usage", f"-I{INF}", f"-I{GEN}", *defines]
    for s in srcs:
        o = su_dir / (s.stem + ".o")
        subprocess.run([cc, *flags, "-c", str(s), "-o", str(o)], check=True, capture_output=True, text=True,
                       cwd=su_dir)
        objs.append(str(o))
    subprocess.run([cc, "-mmcu=atmega328p", "-Wl,--gc-sections", *objs, "-o", str(elf)], check=True,
                   capture_output=True, text=True)
    subprocess.run([_need("avr-objcopy"), "-O", "ihex", "-R", ".eeprom", str(elf), str(elf.with_suffix(".hex"))],
                   check=True)
    sizes = avr_sizes(elf)
    sizes["stack_usage_static"] = stack_usage(su_dir)
    sizes["elf"] = str(elf.relative_to(REPO_ROOT))
    sizes["hex"] = str(elf.with_suffix(".hex").relative_to(REPO_ROOT))
    sizes["end_addr"] = symbol_addr(elf, "_end")
    sizes["variant"] = variant
    return sizes


def avr_sizes(elf: Path) -> dict:
    txt = subprocess.run([_need("avr-size"), "-A", str(elf)], check=True, capture_output=True, text=True).stdout
    sec = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\.\w+)\s+(\d+)", txt, re.M)}
    flash = sec.get(".text", 0) + sec.get(".data", 0)
    static_ram = sec.get(".data", 0) + sec.get(".bss", 0)
    return {"sections": sec, "flash_bytes": flash, "static_ram_bytes": static_ram}


def symbol_addr(elf: Path, sym: str) -> int:
    txt = subprocess.run([_need("avr-nm"), str(elf)], check=True, capture_output=True, text=True).stdout
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == sym:
            return int(parts[0], 16) & 0xFFFF
    raise KeyError(sym)


def stack_usage(su_dir: Path) -> dict:
    """Pile par fonction (gcc -fstack-usage) + pire chaîne d'appels connue (analyse manuelle du graphe)."""
    per = {}
    for f in su_dir.glob("*.su"):
        for line in f.read_text(encoding="utf-8").splitlines():
            loc, n, kind = line.rsplit("\t", 2)
            per[loc.split(":")[-1]] = int(n)
    # chaîne la plus profonde : main → gb_core_feed → handle_frame → handle_features → gb_model_infer
    #                            → gb_requant (+ send_result → send_frame → hal_write)
    chain = ["main", "gb_core_feed", "handle_frame", "handle_features", "gb_model_infer", "gb_requant"]
    chain2 = ["main", "gb_core_feed", "handle_frame", "handle_features", "send_result", "send_frame",
              "hal_write"]
    s1 = sum(per.get(f, 0) for f in chain)
    s2 = sum(per.get(f, 0) for f in chain2)
    # chaque appel empile aussi l'adresse de retour (2 o) ; ISR : 2 o retour + registres sauvegardés (≈ 20 o)
    worst = max(s1 + 2 * len(chain), s2 + 2 * len(chain2)) + 24
    return {"per_function": per, "worst_chain_bytes_estimate": worst,
            "note": "estimation statique (frames + adresses de retour + 1 ISR) ; "
                    "fonctions inlinées absentes du .su"}


# ------------------------------------------------------------------------------ simavr
def build_avr_sim() -> Path:
    exe = BUILD / "host" / "avr_sim"
    exe.parent.mkdir(parents=True, exist_ok=True)
    src = FW / "host" / "avr_sim.c"
    if exe.exists() and exe.stat().st_mtime > src.stat().st_mtime:
        return exe
    flags = subprocess.run(["pkg-config", "--cflags", "--libs", "simavr"], capture_output=True, text=True)
    extra = flags.stdout.split() if flags.returncode == 0 else ["-lsimavr"]
    subprocess.run(["gcc", "-O2", "-std=gnu99", str(src), "-o", str(exe), *extra, "-lelf"], check=True,
                   capture_output=True, text=True)
    return exe


def run_avr_sim(schedule: list[tuple[int, bytes]], variant: str = "default", extra_ms: int = 200,
                sizes: dict | None = None) -> dict:
    """schedule : [(t_ms, octets)] → {'tx': bytes, 'leds': [(t_ms, masque)], 'stats': {...}}."""
    sizes = sizes or build_avr(variant)
    exe = build_avr_sim()
    with tempfile.TemporaryDirectory() as td:
        inp = Path(td) / "in.bin"
        with open(inp, "wb") as f:
            for t, data in schedule:
                for k in range(0, len(data), 255):
                    chunk = data[k:k + 255]
                    f.write(struct.pack("<IB", int(t), len(chunk)) + chunk)
        pre = Path(td) / "out"
        r = subprocess.run([str(exe), str(REPO_ROOT / sizes["elf"]), str(inp), str(pre),
                            str(sizes["end_addr"]), str(extra_ms)], capture_output=True, text=True, timeout=600)
        if r.returncode not in (0,):
            raise RuntimeError(f"simavr : {r.stderr}")
        tx = (pre.with_suffix(".tx")).read_bytes()
        leds = []
        for line in pre.with_suffix(".leds").read_text(encoding="utf-8").splitlines():
            c, m = line.split()
            leds.append((int(c) / 16000.0, int(m)))
        stats = json.loads(pre.with_suffix(".json").read_text(encoding="utf-8"))
    return {"tx": tx, "leds": leds, "stats": stats}


# ------------------------------------------------------------------------------ budgets
def budget_report(sizes: dict, sim_stats: dict | None = None, infer_us: list[int] | None = None,
                  arduino: dict | None = None) -> dict:
    cfg = load_config()
    b = cfg["budgets"]
    stack_meas = sim_stats["stack_max_bytes"] if sim_stats else None
    stack_static = sizes["stack_usage_static"]["worst_chain_bytes_estimate"]
    stack = max(x for x in (stack_meas, stack_static) if x is not None)
    ram_bare = sizes["static_ram_bytes"] + stack
    rep = {
        "measurement_kind": "avr-gcc (bare-metal) + simulation simavr — PAS une mesure sur carte",
        "flash_bytes_baremetal": sizes["flash_bytes"],
        "static_ram_bytes_baremetal": sizes["static_ram_bytes"],
        "stack_bytes_simavr_measured": stack_meas,
        "stack_bytes_static_estimate": stack_static,
        "ram_total_baremetal": ram_bare,
        "flash_bytes_arduino_estimate": sizes["flash_bytes"] + ARDUINO_CORE_FLASH_EST,
        "ram_total_arduino_estimate": ram_bare + ARDUINO_SERIAL_RAM_EST,
        "budget_flash": b["flash_bytes"], "budget_ram": b["ram_bytes"], "budget_inference_ms": b["inference_ms"],
        "flash_pct_uno": round(100 * (sizes["flash_bytes"] + ARDUINO_CORE_FLASH_EST) / UNO_FLASH, 1),
        "ram_pct_uno": round(100 * (ram_bare + ARDUINO_SERIAL_RAM_EST) / UNO_SRAM, 1),
    }
    if infer_us:
        rep["inference_us_simavr"] = {"min": min(infer_us), "max": max(infer_us),
                                      "mean": sum(infer_us) / len(infer_us), "n": len(infer_us),
                                      "resolution_us": 4}
    if arduino:
        rep["arduino_cli"] = arduino
    rep["flash_ok"] = rep["flash_bytes_arduino_estimate"] <= b["flash_bytes"]
    rep["ram_ok"] = rep["ram_total_arduino_estimate"] <= b["ram_bytes"]
    if infer_us:
        rep["inference_ok"] = max(infer_us) <= b["inference_ms"] * 1000
    return rep


# ------------------------------------------------------------------------------ arduino-cli
def arduino_cli() -> str | None:
    return shutil.which("arduino-cli")


def arduino_compile(fqbn: str = "arduino:avr:uno") -> dict:
    cli = arduino_cli()
    if not cli:
        raise RuntimeError("arduino-cli introuvable : voir docs/installation.md (étape « Arduino »)")
    sync_sketch()
    out = BUILD / "arduino"
    r = subprocess.run([cli, "compile", "--fqbn", fqbn, "--output-dir", str(out), str(SKETCH)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr or r.stdout)
    txt = r.stdout
    m1 = re.search(r"uses (\d+) bytes .*?Maximum is (\d+)", txt)
    m2 = re.search(r"Global variables use (\d+) bytes", txt)
    return {"flash_bytes": int(m1.group(1)) if m1 else None, "flash_max": int(m1.group(2)) if m1 else None,
            "static_ram_bytes": int(m2.group(1)) if m2 else None, "output": txt.strip()}


def arduino_upload(port: str, fqbn: str = "arduino:avr:uno") -> str:
    cli = arduino_cli()
    if not cli:
        raise RuntimeError("arduino-cli introuvable")
    r = subprocess.run([cli, "upload", "-p", port, "--fqbn", fqbn, "--input-dir", str(BUILD / "arduino"),
                        str(SKETCH)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr or r.stdout)
    return r.stdout


# ------------------------------------------------------------------------------ Wokwi
WOKWI = REPO_ROOT / "simulation" / "wokwi"


def export_wokwi(sizes_wokwi: dict | None = None) -> list[str]:
    """Copie le firmware « texte » compilé pour Wokwi (VS Code / wokwi-cli) et génère un projet
    « à plat » pour wokwi.com (sketch.ino + fichiers du cœur, mode texte activé)."""
    sizes_wokwi = sizes_wokwi or build_avr("wokwi")
    out = []
    for ext in (".hex", ".elf"):
        src = REPO_ROOT / sizes_wokwi["elf"].replace(".elf", ext)
        shutil.copy2(src, WOKWI / f"gestbot_uno_wokwi{ext}")
        out.append(f"gestbot_uno_wokwi{ext}")
    web = WOKWI / "web"
    web.mkdir(exist_ok=True)
    for p in core_files():
        txt = p.read_text(encoding="utf-8")
        if p.name == "gb_core.c":
            txt = "#define GB_DEFAULT_TEXT 1 /* projet wokwi.com : sorties lisibles */\n" + txt
        (web / p.name).write_text(txt, encoding="utf-8")
    ino = (SKETCH / "gestbot.ino").read_text(encoding="utf-8")
    ino = ino.replace('#include "src/gestbot_core/gb_core.h"', '#include "gb_core.h"')
    (web / "sketch.ino").write_text(ino, encoding="utf-8")
    shutil.copy2(WOKWI / "diagram.json", web / "diagram.json")
    return out
