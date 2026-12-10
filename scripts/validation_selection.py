#!/usr/bin/env python3
"""Comparaison des candidats sur les seules VALIDATIONS (synthétique S01, HaGRID val) : base de la décision de remplacement."""
# ruff: noqa: E401, E402, E501, E702
import pickle, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import experiment_benchmark as eb
from gestbot.preprocessing.split import make_split
sys.stdout.reconfigure(encoding="utf-8")
tr = pickle.loads((eb.WORK / "trained.pkl").read_bytes())
syn3 = eb.synthetic("syn_v2_autre3", other_factor=3); sp = make_split(syn3, eb.CFG)
hag = eb.hagrid()
sv = eb.xy(syn3[syn3.participant.isin(sp.val)]); hv = eb.xy(hag["val"])
res = {}
for n, m in [("REF_v1_B", eb.reference_v1())] + [(k, tr[k]) for k in ("SYN_B", "SYN_A3_B", "SYN_A3+REAL_B", "SYN_A3+REAL_C")]:
    a = eb.evaluate(m, *sv); b = eb.evaluate(m, *hv)
    res[n] = {"synth_val_acc_int8_7cl": a["acc_int8"], "synth_val_macroF1": a["macro_f1_int8"],
              "hagrid_val_acc_5cl": b["restricted5"]["acc_int8"], "hagrid_val_F1_5cl": b["restricted5"]["macro_f1_int8"],
              "hagrid_val_autre_to_command": b["autre_accepted_as_command"]}
    print(n, {k: round(v, 3) for k, v in res[n].items()})
(eb.OUT / "validation_selection.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
