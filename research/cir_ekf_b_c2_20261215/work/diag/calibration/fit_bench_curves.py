"""Fit the RX-level and FP compression curves on the bench power sweep (RF_LP_SELECTED_7_DATASETS_20261002, absorber sets 3, 4, 5).
usage: python fit_bench_curves.py <dir with the extracted sets in3 in4 in5> <out dir>
Per probe (rx_records.csv, types A1/A2 = port A, B = port B, CIR present and CRC ok, 320 <= floor(fp_index) <= 960):
  fp_raw = 10log10((f1^2+f2^2+f3^2)/rxpacc^2) - 113.77 ,  rx_raw = 10log10(cir_pwr*2^17/rxpacc^2) - 113.77
Median per (set, TX step P, port), then median over the three sets. TX step = 2 dB nominal (P0..P8).
Model: raw = fwd(input; x0, w, s), fwd(x)=x-(1-s)*w*ln(1+exp((x-x0)/w)); port B input = port A input - Delta. Top slopes (sr, sf) are fixed per fit."""
import sys, glob, os, re, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
R, OUT = sys.argv[1].rstrip("/") + "/", sys.argv[2]; os.makedirs(OUT, exist_ok=True)
rec = []
for ds in ["in3", "in4", "in5"]:
    for f in sorted(glob.glob(R + ds + "/**/rx_records.csv", recursive=True)):
        m = re.search(r"_P(\d)", os.path.basename(os.path.dirname(f)))
        if not m: continue
        d = pd.read_csv(f); d = d[(d.cir_bytes == 3968) & (d.cir_crc_ok == True)]; k = np.floor(d.fp_index); d = d[(k >= 320) & (k <= 960) & d.type.isin(["A1", "A2", "B"])]
        rec.append(pd.DataFrame(dict(ds=ds, P=int(m.group(1)), port=np.where(d.type == "B", "B", "A"),
                   fp_raw=10 * np.log10((d.f1 ** 2 + d.f2 ** 2 + d.f3 ** 2) / d.rxpacc ** 2) - 113.77, rx_raw=10 * np.log10(d.cir_pwr * 2 ** 17 / d.rxpacc ** 2) - 113.77)))
T = pd.concat(rec); M = T.groupby(["ds", "P", "port"])[["fp_raw", "rx_raw"]].median().unstack("port").groupby("P").median(); Pn = M.index.values.astype(float)
M.round(3).to_csv(OUT + "/bench_medians.csv")
def fwd(x, x0, w, s): return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)
def fit(sr, sf):
    def res(q):
        x0r, wr, x0f, wf, c, dr, df, k = q; xa = c - 2 * Pn
        return np.r_[fwd(xa, x0r, wr, sr) - M[("rx_raw", "A")], fwd(xa - dr, x0r, wr, sr) - M[("rx_raw", "B")], fwd(xa - k, x0f, wf, sf) - M[("fp_raw", "A")], fwd(xa - k - df, x0f, wf, sf) - M[("fp_raw", "B")]]
    best = None
    for x0 in (-92, -86, -82):
        f = least_squares(res, [x0, 3, x0 - 3, 3, -70, 8, 7, 3], bounds=([-105, 0.3, -105, 0.3, -95, 0, 0, -5], [-70, 12, -70, 12, -40, 25, 25, 12]))
        if best is None or f.cost < best.cost: best = f
    return best.x, float(np.sqrt(np.mean(best.fun ** 2)))
rows = []
for sr in (0.02, 0.05, 0.1, 0.2, 0.3):
    for sf in (0.02, 0.05, 0.1, 0.2):
        q, r = fit(sr, sf); rows.append(dict(sr=sr, sf=sf, x0r=q[0], wr=q[1], x0f=q[2], wf=q[3], k=q[7], A_input_at_P0=q[4], delta_rx=q[5], delta_fp=q[6], fit_rms_dB=r))
D = pd.DataFrame(rows); D.round(3).to_csv(OUT + "/bench_curve_fits.csv", index=False); print(D.round(3).to_string())
