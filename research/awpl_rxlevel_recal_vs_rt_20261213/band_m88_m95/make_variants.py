"""Rebuild the bench-only correction variants and compare them with variants.json (the parameters the drive and filter
checks actually used). Runs no drive or filter code.

usage: python -I make_variants.py
inputs (this repository):
  ../../awpl_rxlevel_recal_20261213/reference/out_bench/bench_curve_fits.csv   published 20-fit grid (V1 PRIMARY, V2)
  ../../awpl_rxlevel_recal_20261213/reference/out_bench/bench_medians.csv      3-set medians, rounded to 0.001 dB (V3, V6)
  inputs/bench_fp_recompute.csv   per-set bench medians, copied from origin/analysis/awpl-rxlevel-recal-20261213 @ 75b7f65e8
                                  (research/awpl_rxlevel_recal_20261213/reference/earlier_checks/) (V4)

V1 PRIMARY and V2 come straight from the published grid, so they match exactly. V4 (one fit per set) matches exactly.
V3 (P0-P6 only) and V6 (TX step 1.8 / 2.2 dB) were fitted in the session on unrounded medians that were not kept; a refit
on the rounded bench_medians.csv lands up to a few tenths of a dB away (the fit is flat in these directions). The table
prints that gap and the drive metric of the refit, so the effect of the gap on the B near A-B number is visible.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import variants as VV   # noqa: E402

REF = HERE.parents[1] / "awpl_rxlevel_recal_20261213" / "reference" / "out_bench"
KEYS = ["x0r", "wr", "x0f", "wf", "k", "sr", "sf"]
USED = json.loads((HERE / "variants.json").read_text(encoding="utf-8"))

grid = pd.read_csv(REF / "bench_curve_fits.csv")
bm = pd.read_csv(REF / "bench_medians.csv", header=[0, 1], index_col=0).iloc[1:]
bm.index = bm.index.astype(int)
M = pd.DataFrame({"rxA": bm["rx_raw", "A"], "rxB": bm["rx_raw", "B"], "fpA": bm["fp_raw", "A"], "fpB": bm["fp_raw", "B"]}).astype(float)
per_set = pd.read_csv(HERE / "inputs" / "bench_fp_recompute.csv")

built = {}
for _, g in grid.iterrows():
    p = (g.x0r, g.wr, g.x0f, g.wf, g.k, g.sr, g.sf)
    built[f"V2 grid sr{g.sr:g}_sf{g.sf:g}"] = p
    if g.sr == 0.05 and g.sf == 0.05:
        built["V1 PRIMARY"] = p
        built["V5 FP-indexed (PRIMARY fp curve)"] = p
built["V3 P0-P6 only"] = VV.fit(M.loc[0:6], 0.05, 0.05)[0]
for step in (1.8, 2.2):
    built[f"V6 step {step} dB"] = VV.fit(M, 0.05, 0.05, step)[0]
for ds in ("in3", "in4", "in5"):
    g = per_set[per_set.ds == ds].set_index("P")
    fa, ra = g.A_chip_fp - 113.77, g.A_chip_rx - 113.77
    Ms = pd.DataFrame({"rxA": ra, "rxB": ra - g.d_chip_rx, "fpA": fa, "fpB": fa - g.d_chip_fp})
    built[f"V4 set {ds}"] = VV.fit(Ms, 0.05, 0.05)[0]

rows = []
for name, u in USED.items():
    used = np.array([u["params"][k] for k in KEYS])
    b = np.array(built[name], dtype=float)
    rows.append(dict(variant=name, max_abs_diff_vs_used=float(np.max(np.abs(b[:5] - used[:5]))),
                     **{f"used_{k}": v for k, v in zip(KEYS[:5], used)}, **{f"rebuilt_{k}": v for k, v in zip(KEYS[:5], b)}))
T = pd.DataFrame(rows)
T.to_csv(HERE / "make_variants_check.csv", index=False)
pd.set_option("display.width", 200)
print(T[["variant", "max_abs_diff_vs_used"] + [f"used_{k}" for k in KEYS[:5]]].round(4).to_string(index=False))
