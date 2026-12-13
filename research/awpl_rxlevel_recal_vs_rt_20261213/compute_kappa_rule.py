"""kappa_s rule from the recalibrated drive residuals only. Runs no EKF and reads no filter output.

Rule (same formula as fd350ad run_v3.py / rs/common_rs.py):
  rho_run   = lag-1 autocorrelation of the time-ordered M5 residual s - h_s(truth x, truth yaw) over the drive (zone all),
  kappa_run = (1 + rho_run) / (1 - rho_run),   kappa_s = mean(kappa_B, kappa_C2),
  with each calibration's own s and own M5 station coefficients.

Steps
  1. Recompute the S2 residual table with the unmodified S2 path of run_recal_ekf.py (d74370a) from its S2 inputs
     (rf_txn_*_recal.csv, station_model_recal.csv, zone_table_recal.csv) copied to a temporary directory.
     The S2 path builds the truth trajectory and the M5 model and computes residuals; it does not call the filter.
  2. Check the recomputed table against the published out/drive_residuals_recal.csv.
  3. Compute kappa_s from the recomputed table and write kappa_rule.json with the SHA256 of every input file.

usage: python -I compute_kappa_rule.py <recal code dir> <stage dir> <out dir>
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

CODE, STAGE, OUT = (Path(a).resolve() for a in sys.argv[1:4])
S2_INPUTS = ["rf_txn_B_recal.csv", "rf_txn_C2_recal.csv", "station_model_recal.csv", "zone_table_recal.csv"]
sys.path.insert(0, str(CODE))
import run_recal_ekf as R   # noqa: E402  (only its S2 path is called)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


with TemporaryDirectory(prefix="kappa_s2_", dir=STAGE.parent) as d:
    tmp = Path(d) / "out"; tmp.mkdir()
    for f in S2_INPUTS:
        shutil.copyfile(CODE / "out" / f, tmp / f)
    R.main("S2", STAGE, tmp)
    new = pd.read_csv(tmp / "drive_residuals_recal.csv")
pub = pd.read_csv(CODE / "out" / "drive_residuals_recal.csv")
key = ["run", "calibration", "model", "zone"]
m = new.merge(pub, on=key, suffixes=("", "_pub"))
assert len(m) == len(pub) == len(new)
dmax = max(np.nanmax(np.abs(m[c] - m[c + "_pub"])) for c in ("rms", "lag1_corr", "kappa_s_diagnostic"))
print(f"recomputed S2 residuals vs published drive_residuals_recal.csv: {len(m)} rows, max |delta| {dmax:.2e}")

sel = new.query("model == 'M5' and zone == 'all'").set_index(["calibration", "run"])
rho = sel.lag1_corr; kap = (1 + rho) / (1 - rho)
out = {
    "rule": "kappa_s = mean over runs B, C2 of (1+rho)/(1-rho); rho = lag-1 autocorr of time-ordered M5 residual (zone all), "
            "own s and own M5 coefficients per calibration; formula as fd350ad run_v3.py / rs/common_rs.py",
    "kappa_s": {c: float(kap[c].mean()) for c in ("CURRENT", "PRIMARY", "SENS")},
    "kappa_run": {c: {r: float(kap[c, r]) for r in ("B", "C2")} for c in ("CURRENT", "PRIMARY", "SENS")},
    "rho_run": {c: {r: float(rho[c, r]) for r in ("B", "C2")} for c in ("CURRENT", "PRIMARY", "SENS")},
    "kappa_s_used_for_CURRENT": R.KAPPA_S,
    "note_CURRENT": "the filter keeps the published 7.309 for CURRENT; this rule on the S2 table gives the value above (B excludes 5 txns)",
    "s2_recomputed_max_abs_delta_vs_published": float(dmax),
    "inputs_sha256": {**{f"out/{f}": sha(CODE / "out" / f) for f in S2_INPUTS},
                      "out/drive_residuals_recal.csv": sha(CODE / "out" / "drive_residuals_recal.csv"),
                      "run_recal_ekf.py": sha(CODE / "run_recal_ekf.py")},
    "reads_filter_output": False,
}
(OUT / "kappa_rule.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out["kappa_s"], indent=1))
