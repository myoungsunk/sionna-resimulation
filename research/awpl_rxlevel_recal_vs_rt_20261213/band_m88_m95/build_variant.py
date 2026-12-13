"""Build a variant recal code dir (copy of research/awpl_rxlevel_recal_mw_20261213 with its out/) in which PRIMARY and SENS
use given bench-fit parameters. The result feeds compute_kappa_rule.py and run_recal_ekf_kappa.py unchanged.
  station pose s : rebuilt from rf_probes_r5.csv with station_repro.py (reproduces the published table exactly)
  station models : the unmodified station_recal.station_models, EQ5 code read from station_sweep_eq5.py and hash-checked
  drive rf_txn s : per-reception correction from drive_receptions.pkl (load_rec.py), mW mean per port, s=(A-B)/(A+B)
usage: python -I build_variant.py <recal code dir with out/> <stage> <probes.pkl> <drive_receptions.pkl> <station_sweep_eq5.py>
                                  <dest dir> <PRIMARY variant name> <SENS variant name>      (names as in variants.json)
station_sweep_eq5.py: git blob a091b2552a0cbf6e2f38105bd2cbbc4d95db5559, branch analysis/awpl-station-sweep-eq5-20261209.
This study: PRIMARY = "V3 P0-P6 only", SENS = "V4 set in3"."""
import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SRC, STAGE, PROBES, RECS, EQ5, DEST = (Path(a).resolve() for a in sys.argv[1:7])
VJ = json.loads((HERE / "variants.json").read_text(encoding="utf-8"))
KEYS = ["x0r", "wr", "x0f", "wf", "k", "sr", "sf"]
PARAMS = {cal: tuple(VJ[name]["params"][k] for k in KEYS) for cal, name in (("PRIMARY", sys.argv[7]), ("SENS", sys.argv[8]))}
DEST.mkdir(parents=True); (DEST / "out").mkdir()
for f in SRC.glob("*.py"):
    shutil.copy(f, DEST / f.name)
for f in ("ekf_recal_summary.csv", "recal_manifest.json"):
    shutil.copy(SRC / "out" / f, DEST / "out" / f)
sys.path.insert(0, str(DEST)); sys.path.insert(0, str(HERE))
import recal                                  # noqa: E402  (the copy in DEST)
recal.PARAMETERS.update(PARAMS)
from recal import fp_recal                    # noqa: E402
from station_repro import drop_bad_txn, pose_s  # noqa: E402

# station table
q = drop_bad_txn(pd.read_pickle(PROBES))
T = pd.read_csv(SRC / "out" / "station_sweep_points_recal.csv")
for name in ("PRIMARY", "SENS"):
    s = pose_s(q, fp_recal(q.fp_unc.values, q.rx_unc.values, name)).reset_index().rename(columns={"new_name": "station"})
    j = T[["station", "rf_dir"]].merge(s, on=["station", "rf_dir"], how="left")
    T[f"s_{name}"] = np.where(T.eligible_recal, j["mean"], np.nan)
    T[f"packet_std_{name}"] = np.where(T.eligible_recal, j["std"], np.nan)
T.to_csv(DEST / "out" / "station_sweep_points_recal.csv", index=False)

import station_recal as SR                    # noqa: E402
SR.OUT = DEST / "out"


def published_eq5():
    source = EQ5.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest() == "a091b2552a0cbf6e2f38105bd2cbbc4d95db5559"
    body = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in ("model", "eq5", "port_fit")]
    ns = dict(np=np, least_squares=SR.least_squares, RHO_MAX=0.999)
    exec(compile(ast.Module(body=body, type_ignores=[]), "station_sweep_eq5.py", "exec"), ns)
    return ns["port_fit"], ns["eq5"]


SR.published_eq5 = published_eq5
SR.station_models(pd.read_csv(DEST / "out" / "station_sweep_points_recal.csv"), STAGE)

# drive rf_txn (string round trip keeps the large integer columns byte-identical)
R = pd.read_pickle(RECS)
for run in ("B", "C2"):
    m = pd.read_csv(SRC / "out" / f"rf_txn_{run}_recal.csv", dtype=str, keep_default_na=False)
    g = R[R.run == run]; new = {}
    for name in ("PRIMARY", "SENS"):
        cor = fp_recal(g.fp_unc.values, g.rx_unc.values, name); vals = {}
        for (txn, port), c in g.assign(c=cor).groupby(["txn", "port"], sort=False).c:
            pw = [10 ** (float(v) / 10) for v in c]; vals[txn, port] = sum(pw) / len(pw)
        new[name] = {t: round((vals[t, "A"] - vals[t, "B"]) / (vals[t, "A"] + vals[t, "B"]), 5) for t in g.txn.unique()}
    valid = (m.ok.str.lower() == "true") & (m.s_common_valid == "True")
    assert set(m.txn[valid].astype(int)) == set(new["PRIMARY"])
    for name in ("PRIMARY", "SENS"):
        m.loc[valid, f"s_{name}"] = [str(v) for v in m.txn[valid].astype(int).map(new[name])]
    m.to_csv(DEST / "out" / f"rf_txn_{run}_recal.csv", index=False)
print("built", DEST.name, {k: [round(v, 4) for v in p] for k, p in PARAMS.items()})
