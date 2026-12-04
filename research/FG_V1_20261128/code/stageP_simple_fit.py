"""Stage P: simple linear reference models for h_s fitted to station sweeps (SWB), evaluated on N1-N6, and the measurable
residual metrics proposed for R_s (exploratory, not preregistered).

1. SWB-C (centre line): StationPoly (per-station yaw harmonics, coefficients cubic in sin eps), K18p and K40,
   yaw orders 2 / 1-2 / 1-4 / 1-6.
2. All 200 stations: A = poly(sin eps); B = poly(sin eps) x azimuth harmonics 0-2 (global least squares);
   C = station grid, bilinear (map-like).  Yaw orders 2 / 1-4 / 1-6.
   Each model is fitted twice: to the sweep s_fp (SWB) and to h_FFD (no multipath).  On N (late rows out):
   tot = rms(s - h_fit), bias = mean(s - h_fit), h-hFFD = rms(h_fit - h_FFD), mp = rms(h_fit(s_fp) - h_fit(h_FFD)) = multipath
   that leaked into the fit, model = rms(h_fit(h_FFD) - h_FFD) = model-form error.
3. Sweep e_s structure on the centre line: correlation between stations at the same yaw by lag; share of e_s energy inside a
   station that a station-wise yaw fit absorbs.
4. Measurable residual metrics for B (1-6) on ALL200 (no truth needed): in-sample residual, leave-one-line-out residual
   (5 lines), leave-block-out residual (8 x-blocks of 5 stations), residual semivariogram between stations at the same yaw;
   compared with the actual N error.  Also on N: corr(h_fit - h_FFD, e_s), heading-equivalent error |s - h| / |dh/dpsi|.
Output (x mode): results/stageP/STAGEP_SIMPLE_FIT.json, SWBC_SIMPLE_FIT_N.csv, ALL200_FIT_N.csv.
"""
import json
import numpy as np
import pandas as pd
from stageP_common import *

ORD_C = {"2": (2,), "1-2": (1, 2), "1-4": (1, 2, 3, 4), "1-6": tuple(range(1, 7))}
ORD_A = {"2": (2,), "1-4": (1, 2, 3, 4), "1-6": tuple(range(1, 7))}


def evaluate(fS, fH, nn, rb):
    hS = fS.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad); hH = fH.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad)
    s = nn.s_fp.to_numpy(); ht = nn.h_s.to_numpy()
    return {"tot": rms_by_bin(s - hS, rb), "tot_if_fit_on_hFFD": rms_by_bin(s - hH, rb), "bias": mean_by_bin(s - hS, rb),
            "h_minus_hFFD": rms_by_bin(hS - ht, rb), "model_form": rms_by_bin(hH - ht, rb), "multipath_leak": rms_by_bin(hS - hH, rb)}, hS


def main():
    OUT.mkdir(parents=True, exist_ok=True); fo = OUT / "STAGEP_SIMPLE_FIT.json"
    if fo.exists():
        raise SystemExit(f"exists, not overwritten: {fo}")
    sw, n = load(); S = station_sets(sw); nn = n[~n.late].copy(); rb = nn.rb.to_numpy(); es = nn.e_s.to_numpy()
    res = {"note": "exploratory, not preregistered; N1-N6 late rows excluded", "N_e_s_rms": rms_by_bin(es, rb)}
    rows = []
    # 1. SWB-C
    res["swbc"] = {}
    for sn in ("K18p", "K40"):
        for on, o in ORD_C.items():
            m, _ = evaluate(StationPoly(S[sn], "s_fp", o), StationPoly(S[sn], "h_ffd", o), nn, rb)
            res["swbc"][f"{sn}|{on}"] = m; rows.append({"set": sn, "orders": on, **{f"{k} {b}": v[b] for k, v in m.items() for b in LAB}})
    pd.DataFrame(rows).to_csv(OUT / "SWBC_SIMPLE_FIT_N.csv", index=False, float_format="%.5f")
    # 2. all 200 stations
    A = S["ALL200"]; rows = []; res["all200"] = {}; keep = {}
    mk = {"A": lambda t, o: Linear(A, t, o, 0), "B": lambda t, o: Linear(A, t, o, 2), "C": lambda t, o: Grid(A, t, o)}
    for mn, f in mk.items():
        for on, o in ORD_A.items():
            fS, fH = f("s_fp", o), f("h_ffd", o)
            m, hS = evaluate(fS, fH, nn, rb)
            m["n_param"] = fS.npar
            m["swb_insample_resid"] = rms_by_bin(A.s_fp.to_numpy() - fS.predict(A.x_eval, A.y_eval, A.yaw_rad), A.rb)
            res["all200"][f"{mn}|{on}"] = m; keep[f"{mn}|{on}"] = (fS, hS)
            rows.append({"model": mn, "orders": on, "n_param": fS.npar, **{f"{k} {b}": v[b] for k, v in m.items() if isinstance(v, dict) for b in LAB}})
    pd.DataFrame(rows).to_csv(OUT / "ALL200_FIT_N.csv", index=False, float_format="%.5f")
    # 3. e_s structure on the centre line
    c = S["K40"].copy(); c["ix"] = np.round((c.x_eval - 1.2) / 0.45).astype(int); c["iy"] = np.round(c.yaw_deg).astype(int)
    E = c.pivot_table(index="ix", columns="iy", values="e_s"); xst = 1.2 + 0.45 * E.index.to_numpy(); rst = np.abs(xst - AX)
    lag = {}
    for lo, hi in ((0, 3), (3, 6), (6, 99)):
        out = {}
        for L in (1, 2, 3, 4, 6, 8):
            a, b = [], []
            for i, x in zip(E.index, xst):
                if not (lo <= abs(x - AX) < hi) or (i + L) not in E.index or np.sign(x - AX) != np.sign(x + 0.45 * L - AX):
                    continue
                u = E.loc[i].to_numpy(); v = E.loc[i + L].to_numpy(); ok = np.isfinite(u) & np.isfinite(v)
                a.append(u[ok] - u[ok].mean()); b.append(v[ok] - v[ok].mean())
            a = np.concatenate(a); b = np.concatenate(b); out[f"{0.45 * L:.2f}"] = float(np.sum(a * b) / np.sqrt(np.sum(a * a) * np.sum(b * b)))
        lag[f"{lo}-{hi}"] = out
    absorb = {}
    for on, o in (("2", (2,)), ("1-4", (1, 2, 3, 4))):
        num = {b: 0.0 for b in LAB}; den = {b: 0.0 for b in LAB}
        for (x, y), g in c.groupby(["x_eval", "y_eval"]):
            B = basis(g.yaw_rad.to_numpy(), o); e = g.e_s.to_numpy(); fit = B @ np.linalg.lstsq(B, e, rcond=None)[0]
            bb = g.rb.iloc[0]; num[bb] += np.sum(fit ** 2); den[bb] += np.sum(e ** 2)
        absorb[on] = {b: float(num[b] / den[b]) for b in LAB}
    res["sweep_e_s_structure"] = {"corr_same_yaw_by_lag_m": lag, "share_absorbed_by_station_yaw_fit": absorb}
    # 4. measurable residual metrics for B (1-6)
    o = ORD_A["1-6"]; fS, hS = keep["B|1-6"]
    def oos(groups):
        r = np.full(len(A), np.nan)
        for gval in np.unique(groups):
            m = groups == gval; f = Linear(A[~m], "s_fp", o, 2)
            r[m] = A.s_fp.to_numpy()[m] - f.predict(A.x_eval[m], A.y_eval[m], A.yaw_rad[m])
        return rms_by_bin(r, A.rb), r
    lolo, _ = oos(np.round(A.y_eval.to_numpy(), 2))
    lobo, r_lobo = oos(np.floor((A.x_eval.to_numpy() - 1.2) / 2.25).astype(int))
    r_in = A.s_fp.to_numpy() - fS.predict(A.x_eval, A.y_eval, A.yaw_rad)
    # semivariogram of the in-sample residual between stations at the same yaw, by horizontal distance
    R = A.assign(r=r_in).pivot_table(index=["x_eval", "y_eval"], columns=np.round(A.yaw_deg).astype(int), values="r")
    P = np.array(R.index.tolist()); V = R.to_numpy(); edges = [0, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]
    dmat = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1]); iu = np.triu_indices(len(P), 1)
    gam = {}
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (dmat[iu] > lo) & (dmat[iu] <= hi)
        if sel.sum() == 0:
            continue
        d2 = (V[iu[0][sel]] - V[iu[1][sel]]) ** 2
        gam[f"{lo}-{hi}"] = {"pairs": int(sel.sum()), "semivariance": float(0.5 * np.nanmean(d2))}
    res["residual_semivariogram_B16_insample"] = {"total_variance": float(np.nanvar(V)), "by_distance_m": gam}
    s = nn.s_fp.to_numpy(); eps = np.radians(0.5)
    slope = (fS.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad + eps) - fS.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad - eps)) / (2 * eps)
    fH = Linear(A, "h_ffd", o, 2); hH = fH.predict(nn.x_eval, nn.y_eval, nn.yaw_eval_rad)
    def head(e):
        v = np.abs(np.degrees(e / slope))
        return {b: {"median": float(np.median(v[rb == b])), "p90": float(np.percentile(v[rb == b], 90))} for b in LAB}
    res["metrics_B16_all200"] = {
        "swb_insample_resid": rms_by_bin(r_in, A.rb), "swb_leave_one_line_out_resid": lolo, "swb_leave_block_out_resid": lobo,
        "N_actual_s_minus_h": rms_by_bin(s - hS, rb), "N_bias": mean_by_bin(s - hS, rb),
        "N_corr_fit_error_vs_e_s": {b: float(np.corrcoef((hS - nn.h_s.to_numpy())[rb == b], es[rb == b])[0, 1]) for b in LAB},
        "N_heading_equiv_deg_fit": head(s - hS), "N_heading_equiv_deg_ffd": head(es),
        "N_share_abs_dh_dpsi_lt_0p3": {b: float((np.abs(slope[rb == b]) < 0.3).mean()) for b in LAB}}
    res["manifest"] = manifest(__file__)
    with open(fo, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["metrics_B16_all200"], indent=1)); print(json.dumps(res["residual_semivariogram_B16_insample"], indent=1))


if __name__ == "__main__":
    main()
