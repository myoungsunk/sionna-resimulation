"""Drive-side metrics of every bench-only variant (no filter): mean per-reception correction in B near, A-B (dB) and
s RMSE vs RT (first path) by run and zone.
usage: python -I drive_metrics.py <recal code dir> <drive_receptions.pkl from load_rec.py>
writes drive_metrics_variants.csv here. Rows "... (rebuilt)" use the make_variants.py refit of V3 / V6 on the rounded
bench_medians.csv, to show how much the unkept-input gap moves the numbers."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import variants as VV          # noqa: E402
from recal import fp_current   # noqa: E402

KEYS = ["x0r", "wr", "x0f", "wf", "k", "sr", "sf"]
R = pd.read_pickle(sys.argv[2])
V = {k: (tuple(v["params"][q] for q in KEYS), v["fn"]) for k, v in json.loads((HERE / "variants.json").read_text(encoding="utf-8")).items()}
chk = HERE / "make_variants_check.csv"
if chk.exists():
    C = pd.read_csv(chk).set_index("variant")
    for k in [k for k in V if k.startswith(("V3", "V6"))]:
        p = tuple(C.loc[k, [f"rebuilt_{q}" for q in KEYS[:5]]]) + V[k][0][5:]
        V[k + " (rebuilt)"] = (p, V[k][1])

def txn_table(cor):
    d = R.assign(mw=10 ** (cor / 10)).groupby(["run", "txn", "zone", "port"]).mw.mean().unstack("port")
    t = d.reset_index(); t["AmB"] = 10 * np.log10(t.A / t.B); t["s"] = (t.A - t.B) / (t.A + t.B)
    rt = R.groupby(["run", "txn"])[["rt_AmB", "s_rt"]].first().reset_index()
    return t.merge(rt, on=["run", "txn"])

cands = {"CURRENT": fp_current(R.fp_unc.values)}
for k, (p, fn) in V.items():
    cands[k] = getattr(VV, fn)(R.fp_unc.values, R.rx_unc.values, p)
rows = []
for k, cor in cands.items():
    t = txn_table(cor); r = dict(variant=k)
    sel = (R.run == "B") & (R.zone == "near")
    for port in "AB":
        m = sel & (R.port == port); r[f"Bnear_corr_{port}"] = (cor[m] - R.fp_unc[m]).mean()
    for (run, zone), g in pd.concat([t, t.assign(zone="all")]).groupby(["run", "zone"]):
        if zone in ("near", "all"):
            r[f"{run}_{zone}_AmB"] = g.AmB.mean()
        r[f"{run}_{zone}_rmse"] = np.sqrt(((g.s - g.s_rt) ** 2).mean())
    rows.append(r)
T = pd.DataFrame(rows).set_index("variant")
T.to_csv(HERE / "drive_metrics_variants.csv")
rt = txn_table(cands["CURRENT"]).groupby(["run", "zone"]).rt_AmB.mean()
print("RT A-B near: B %.2f C2 %.2f" % (rt["B", "near"], rt["C2", "near"]))
pd.set_option("display.width", 300)
print(T[["Bnear_corr_A", "Bnear_corr_B", "B_near_AmB", "C2_near_AmB", "B_near_rmse", "B_all_rmse", "C2_near_rmse", "C2_all_rmse"]].round(3).to_string())
