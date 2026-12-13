"""Rebuild station pose s from rf_probes_r5.csv (station_sweep/DATA_FUSION_20261206, drive data b2438d9) for any FP
correction, and check CURRENT / PRIMARY against the published station_sweep_points_recal.csv.
usage: python -I station_repro.py <recal code dir with out/> <rf_probes_r5.csv> <out probes.pkl>
Matches exactly once transactions with cir_pwr = 0 (rx NaN) are dropped, as station_recal.py does."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def load(pr):
    p = pd.read_csv(pr, low_memory=False)
    p = p[(p.probe != "POLL") & (p.txn_ok == 1) & p.ctrl.isin([0, 1])].copy()
    p["fp_unc"] = 10 * np.log10((p.f1.astype(float) ** 2 + p.f2.astype(float) ** 2 + p.f3.astype(float) ** 2) / p.rxpacc.astype(float) ** 2) - 113.77
    p["rx_unc"] = 10 * np.log10(p.cir_pwr.astype(float) * 2 ** 17 / p.rxpacc.astype(float) ** 2) - 113.77
    return p


def drop_bad_txn(p):
    bad = ~np.isfinite(p.rx_unc) | p.rx_dbm.isna() | p.cir_pwr.isna()
    badtx = p.loc[bad, ["new_name", "rf_dir", "txn"]].drop_duplicates().assign(_x=1)
    q = p.merge(badtx, how="left", on=["new_name", "rf_dir", "txn"])
    return q[q._x.isna()].drop(columns="_x")


def pose_s(p, cor):
    q = p.assign(c=np.round(cor, 4)).groupby(["new_name", "rf_dir", "txn", "ctrl"]).c.mean().unstack("ctrl").dropna()
    q["s"] = np.tanh((q[1] - q[0]) * math.log(10) / 20)
    return q.groupby(["new_name", "rf_dir"]).s.agg(["mean", "std", "count"])


if __name__ == "__main__":
    code = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(code))
    from recal import fp_current, fp_recal
    p = load(sys.argv[2]); p.to_pickle(sys.argv[3])
    t = pd.read_csv(code / "out" / "station_sweep_points_recal.csv").set_index(["station", "rf_dir"])
    for name, q in (("CURRENT", p), ("PRIMARY", drop_bad_txn(p))):
        cor = fp_current(q.fp_unc.values) if name == "CURRENT" else fp_recal(q.fp_unc.values, q.rx_unc.values, name)
        j = t.join(pose_s(q, cor).rename_axis(["station", "rf_dir"]), how="left"); ok = t[f"s_{name}"].notna()
        d = (j["mean"] - j[f"s_{name}"]).abs()[ok]
        print(name, "poses", int(ok.sum()), "max|d s|", float(d.max()))
