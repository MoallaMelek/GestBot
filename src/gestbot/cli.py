"""Commande unique `gestbot` (voir `gestbot -h`)."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")


def _p(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def cmd_data(a):
    from . import pipeline
    if a.action == "synth":
        pipeline.data_synth()
    elif a.action == "version":
        pipeline.data_version(a.sources)
    elif a.action == "validate":
        from .preprocessing.dataset import load_raw, raw_files, validate_raw
        rep = validate_raw(load_raw(raw_files(a.sources)))
        _p({k: v for k, v in rep.items() if k != "counts_participant_class"})
        sys.exit(0 if rep["ok"] else 1)
    elif a.action == "status":
        from .collection.session import collection_status
        from .config import load_config
        df = collection_status()
        cfg = load_config()
        tgt = cfg["collection"]["samples_per_class"]
        if df.empty:
            print("Aucune donnée REAL collectée. Objectif : "
                  f"{cfg['collection']['target_participants']} participants × 7 classes × {tgt}.")
        else:
            print(df.to_string())
            missing = int((tgt - df.drop(columns=["sessions"])).clip(lower=0).to_numpy().sum())
            n_missing_p = max(0, cfg["collection"]["target_participants"] - len(df))
            print(f"\nReste à collecter : {missing} exemples chez les participants existants "
                  f"+ {n_missing_p} participants complets ({n_missing_p * 7 * tgt} exemples).")


def cmd_firmware(a):
    from . import firmware_build as fb
    from . import pipeline
    if a.action == "sync":
        print("\n".join(fb.sync_sketch()))
    elif a.action == "check":
        ok, d = fb.sketch_in_sync()
        print("sketch synchronisé" if ok else f"désynchronisé : {d}")
        sys.exit(0 if ok else 1)
    elif a.action == "budget":
        pipeline.firmware_budget()
    elif a.action == "compile":
        _p(fb.arduino_compile())
    elif a.action == "upload":
        if not a.port:
            sys.exit("--port requis (ex. COM3 ou /dev/ttyACM0) : le téléversement exige un Arduino branché")
        print(fb.arduino_upload(a.port))


def cmd_sim(a):
    if a.action == "scenario":
        from . import pipeline
        pipeline.scenario(a.duration)
    elif a.action == "live":
        from .simulation.live import run_live
        run_live(device=a.device, port=a.port)
    elif a.action == "avr":
        from .communication.protocol import FrameParser, decode_device_frame, encode
        from .firmware_build import run_avr_sim
        r = run_avr_sim([(50, encode(0x03, 0))])
        print([decode_device_frame(f) for f in FrameParser().feed(r["tx"])], r["stats"])


def _utf8_console() -> None:
    """Console Windows (cp1252) : accents et flèches sans UnicodeEncodeError."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv=None):
    _utf8_console()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    ap = argparse.ArgumentParser(prog="gestbot", description="GestBot — pipeline TinyMLOps")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("pipeline", help="tout le pipeline (données → … → simulation → rapport)")
    p.add_argument("--quick", action="store_true", help="entraînement court (CI)")
    p.add_argument("--skip-data", action="store_true")

    p = sp.add_parser("data", help="données : synth | validate | version | status")
    p.add_argument("action", choices=["synth", "validate", "version", "status"])
    p.add_argument("--sources", nargs="*", default=None, help="REAL SYNTHETIC PUBLIC")

    p = sp.add_parser("train", help="entraîner A/B/C")
    p.add_argument("--quick", action="store_true")
    sp.add_parser("select", help="benchmark + sélection + int8 + seuil + export C")
    sp.add_parser("parity", help="parité Python int8 ⇄ C int8")
    sp.add_parser("report", help="figures + reports/resultats.md")

    p = sp.add_parser("firmware", help="sync | check | budget | compile | upload")
    p.add_argument("action", choices=["sync", "check", "budget", "compile", "upload"])
    p.add_argument("--port")

    p = sp.add_parser("sim", help="scenario (10 min SIL) | live (webcam + LED virtuelles) | avr")
    p.add_argument("action", choices=["scenario", "live", "avr"])
    p.add_argument("--duration", type=float, default=600.0)
    p.add_argument("--device", default="virtual", choices=["virtual", "serial"])
    p.add_argument("--port")

    p = sp.add_parser("pi", help="service Raspberry Pi")
    p.add_argument("--port", help="port série Arduino")
    p.add_argument("--virtual", action="store_true", help="Arduino simulé (cœur C)")
    p.add_argument("--listen", default=None)
    p.add_argument("--tcp-port", type=int, default=None)

    p = sp.add_parser("pc", help="client PC (webcam → Pi)")
    p.add_argument("--host", required=True)
    p.add_argument("--no-preview", action="store_true")

    p = sp.add_parser("collect", help="application de collecte")
    p.add_argument("--participant", required=True, help="pseudonyme P01…P99")
    p.add_argument("--session", required=True)

    sp.add_parser("calibrate", help="calibration du sens horizontal (miroir)")

    p = sp.add_parser("studio", help="interface GestBot Studio")
    p.add_argument("--source", default="synthetic", choices=["synthetic", "webcam"])
    p.add_argument("--device", default="virtual", choices=["virtual", "serial"])
    p.add_argument("--port")
    p.add_argument("--http-port", type=int, default=8050)

    p = sp.add_parser("monitor", help="résumé d'un journal de télémétrie")
    p.add_argument("log")

    sp.add_parser("download-model", help="télécharger le modèle MediaPipe")

    p = sp.add_parser("ports", help="lister les ports série (détection de l'Arduino)")
    p = sp.add_parser("measure", help="mesures matérielles : inference | session (reports/physique/)")
    p.add_argument("what", choices=["inference", "session"])
    p.add_argument("--device", default="serial", choices=["serial", "virtual"])
    p.add_argument("--port", default=None)
    p.add_argument("--source", default="webcam", choices=["webcam", "scripted"])
    p.add_argument("--n", type=int, default=200, help="inference : nombre de vecteurs")
    p.add_argument("--rounds", type=int, default=3, help="session : tours de consignes")

    a = ap.parse_args(argv)
    from . import pipeline
    if a.cmd == "pipeline":
        pipeline.run_all(quick=a.quick, skip_data=a.skip_data)
    elif a.cmd == "data":
        cmd_data(a)
    elif a.cmd == "train":
        pipeline.train(quick=a.quick)
    elif a.cmd == "select":
        pipeline.select()
    elif a.cmd == "parity":
        pipeline.parity()
    elif a.cmd == "report":
        print(pipeline.report())
    elif a.cmd == "firmware":
        cmd_firmware(a)
    elif a.cmd == "sim":
        cmd_sim(a)
    elif a.cmd == "pi":
        from .monitoring.telemetry import Telemetry
        from .pi_server import PiServer
        mode = "virtual" if a.virtual else "serial"
        PiServer(mode=mode, serial_port=a.port, telemetry=Telemetry("pi")).serve(a.listen, a.tcp_port)
    elif a.cmd == "pc":
        from .pc_client import PCClient
        PCClient(a.host, preview=not a.no_preview).run()
    elif a.cmd == "collect":
        from .collection.app import run_app
        run_app(a.participant, a.session)
    elif a.cmd == "calibrate":
        from .vision.calibrate_app import run_calibration
        run_calibration()
    elif a.cmd == "studio":
        from .studio.server import run_studio
        run_studio(a.source, a.device, a.port, http_port=a.http_port)
    elif a.cmd == "monitor":
        from .monitoring.telemetry import summarize
        _p(summarize(a.log))
    elif a.cmd == "ports":
        from .communication.ports import list_ports
        _p(list_ports())
    elif a.cmd == "measure":
        from . import measure
        if a.what == "inference":
            _p(measure.measure_inference(a.device, a.port, a.n))
        else:
            _p(measure.run_session(a.device, a.port, a.source, measure.default_plan(a.rounds)))
    elif a.cmd == "download-model":
        from .vision.download import download
        print(download())


if __name__ == "__main__":
    main()
