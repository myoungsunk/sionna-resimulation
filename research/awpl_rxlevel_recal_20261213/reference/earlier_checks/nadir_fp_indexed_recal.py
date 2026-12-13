"""One station: reproduce the published s_meas from the raw probes, then try an FP-indexed inverse of the bench FP curve.
usage: python nadir_fp_indexed_recal.py <station capture dir (.../<campaign>/<station>)> <station name in the csv> <station_sweep_points.csv> <bench dir (in3 in4 in5)> <out csv>
This FP-indexed variant was superseded by the RX-level-indexed correction (see ../README.md): its result depends on the assumed top slope."""
import sys, glob, os, re, json, numpy as np, pandas as pd
from scipy.optimize import least_squares
SD, STN, SPF, BD, OUT = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3], sys.argv[4].rstrip("/") + "/", sys.argv[5]
dec = json.JSONDecoder(); pat = re.compile(r'\{"event":"RESULT"'); rows = []
for f in sorted(glob.glob(SD + "/F6_execute_E1/collection/capture/mode6_rf/*/capture/route_*/point_0001/attempt_01/tag_raw.rfb5")):
    t = open(f, "rb").read().decode("latin-1"); rf = f.split("/mode6_rf/")[1].split("/")[0]
    for m in pat.finditer(t):
        try: d, _ = dec.raw_decode(t, m.start())
        except Exception: continue
        for r in d.get("rx", []):
            if r.get("type") == "POLL" or not r.get("received", True) or r.get("fp_dbm_uncorrected") is None: continue
            rows.append(dict(rf_dir=rf, txn=d["txn"], ok=bool(d.get("ok")), port="A" if r.get("ctrl") == 1 else "B", fp_raw=r["fp_dbm_uncorrected"]))
R = pd.DataFrame(rows); S = pd.read_csv(SPF); S = S[S.station == STN].set_index("rf_dir")
def fitst(s, psi):
    p = np.radians(psi); X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]; c = np.linalg.lstsq(X, s, rcond=None)[0]
    c6 = np.linalg.lstsq(np.c_[X, np.cos(6 * p), np.sin(6 * p)], s, rcond=None)[0]; ph = np.arctan2(c[2], c[1])
    return dict(eta=np.hypot(c[1], c[2]), psi0=np.degrees(ph / 2), rms=np.sqrt(np.mean((s - X @ c) ** 2)), h6=c6[3] * np.cos(3 * ph) + c6[4] * np.sin(3 * ph))
def pose(fn):
    Q = R[R.ok].copy(); Q["v"] = fn(Q.fp_raw.values); g = Q.groupby(["rf_dir", "txn", "port"]).v.mean().unstack("port"); g["s"] = np.tanh((g.A - g.B) * np.log(10) / 20)
    q = g.groupby("rf_dir").s.agg(["mean", "std", "size"]).join(S[["psi_deg", "s_meas"]], how="inner"); return q[q["size"] >= 15]
cur = lambda y: np.where(y > -88, y + 2.3334 * (y + 88), y); q = pose(cur)
print("poses", len(q), "max |s(current) - s_meas| =", float(np.abs(q["mean"] - q.s_meas).max()))
rec = []
for ds in ["in3", "in4", "in5"]:
    for f in sorted(glob.glob(BD + ds + "/**/rx_records.csv", recursive=True)):
        m = re.search(r"_P(\d)", os.path.basename(os.path.dirname(f)))
        if not m: continue
        d = pd.read_csv(f); d = d[(d.cir_bytes == 3968) & (d.cir_crc_ok == True)]; k = np.floor(d.fp_index); d = d[(k >= 320) & (k <= 960) & d.type.isin(["A1", "A2", "B"])]
        rec.append(pd.DataFrame(dict(ds=ds, P=int(m.group(1)), port=np.where(d.type == "B", "B", "A"), fp_raw=10 * np.log10((d.f1 ** 2 + d.f2 ** 2 + d.f3 ** 2) / d.rxpacc ** 2) - 113.77)))
Mall = pd.concat(rec).groupby(["ds", "P", "port"]).fp_raw.median().unstack("port")
def fwd(x, x0, w, s): return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)
def fitbench(M, smin):
    Pn = M.index.values.astype(float); res = lambda q: np.r_[fwd(q[3] - 2 * Pn, *q[:3]) - M.A.values, fwd(q[3] - q[4] - 2 * Pn, *q[:3]) - M.B.values]; best = None
    for x00 in (-96, -92, -88, -84):
        f = least_squares(res, [x00, 2.0, max(smin, 0.2), -70, 7], bounds=([-105, 0.3, smin, -95, 0], [-78, 10, 0.9, -40, 25]))
        if best is None or f.cost < best.cost: best = f
    return best.x, np.sqrt(np.mean(best.fun ** 2))
out = []
for nm, M in [("all sets", Mall.groupby("P").median())] + [(ds, Mall.loc[ds]) for ds in ["in3", "in4", "in5"]]:
    for smin in (0.0, 0.1, 0.2):
        qb, rms = fitbench(M, smin)
        for xmax in (qb[3] + 3, -20):
            xg = np.linspace(-120, xmax, 4001); yg = fwd(xg, *qb[:3]); p = pose(lambda y: np.interp(y, yg, xg))
            out.append(dict(bench=nm, slope_min=smin, x0=qb[0], w=qb[1], sinf=qb[2], bench_AB=qb[4], fit_rms=rms, inv_max_in=xmax, **fitst(p["mean"].values, p.psi_deg.values), txn_std=p["std"].median()))
pd.DataFrame(out).round(4).to_csv(OUT, index=False)
