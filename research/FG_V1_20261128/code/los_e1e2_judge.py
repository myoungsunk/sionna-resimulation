"""VERIFY-LOS-001 local judgment of E1 (SWB-C observation model) and E2 (variance from the station scatter).
Plan: VERIFY_LOS_PLAN.md v1.1 sections 4, 5, 9.  Output results/STAGEL_E1E2_JUDGMENT.json (x mode, never overwritten).

usage: python3 los_e1e2_judge.py            (run from research/FG_V1_20261128/code)

Inputs
  SWEEP_FEATURES.csv.gz         200 stations x 36 yaws: x_eval, y_eval, yaw_deg, s_fp, e_s (= s_fp - h_FFD), e_r, rho
  OBSERVATION_FEATURES.csv.gz   N1-N6 packets: truth x, y, yaw, s_fp, range_m
  results/corr_check/N_HFFD.csv.gz   h_s = h_FFD(truth) = LOS-only s, h_r
Geometry: anchor (10, 0, 2.65), tag height 0.45, dz = 2.2; rho = horizontal distance; eps = atan(dz / rho).
Bins of rho: [0,1.5) [1.5,3) [3,6) [6,inf).  Late first path (sweep e_r > 1 m; N range_m - h_r > 1 m) is left out of every fit
and of the judged tables (tables with all rows are also written).

Model (section 5, E1).  No FFD and no e_s enter the fit.
  station fit   s_fp(psi) = sum_m k_m B_m(psi'),  B = [1, cos n psi', sin n psi' for n in ORDERS]
  elevation     every k_m is a polynomial of degree 3 in sin(eps) fitted over the K stations (degree 2 for K = 5)
  yaw reference psi' = psi - ref(x, y):
      M-a  ref = 0
      M-b  ref = beta, the azimuth from the tag to the anchor
      M-c  ref = azimuth of the anchor LP axis u = (1, -1, 0)/sqrt(2) projected on the plane normal to the line of sight
                 (short-dipole assumption; section 9-2)
  ORDERS   REG = (2,)            the preregistered form c + a cos 2psi' + b sin 2psi'
           EXT = (1, 2, 3, 4)    exploratory extension, not preregistered (written to the output as such)
Station sets (centre line y = 0):  K18p x = 10.2 .. 17.85 (judged, section 9-1); K18m x = 2.1 .. 9.75; K40 all;
  K10 the ten stations of U0 (results/STAGEU_MODEL.json); K5 every other one of K10 by rho.
Selection of the yaw reference (per ORDERS, with K18p): off-centre sweep stations (160), late rows out; the reference with the
  smallest geometric mean over the four bins of rms(s_fp - h_model).  This uses measured s at surveyed stations only.
E1 rule (N1-N6): rms(h_model - h_FFD) <= 0.5 x rms(e_s) in a bin, e_s = s_fp - h_FFD.  All four bins: L1 supported; the two
  near bins only: supported for near and mid range.
E2 (N1-N6): station deviations D_i = k_i - polynomial(eps_i); per bin Sigma = mean(D D^T) x K / (K - p) (p = polynomial
  coefficients per k_m); within-station residual variance w (x n / (n - len(B))) averaged per bin; predicted variance of a
  packet = B^T Sigma B + w for its bin.  Ratio = mean((s_fp - h_model)^2) / mean(predicted).  A bin with fewer than two stations
  takes Sigma and w pooled over all K stations (flagged).  Rule: ratio in [0.5, 2] in at least 3 of 4 bins: L2 supported.
Diagnostic (uses h_FFD on the centre stations, not a fit input): residual rms of h_FFD over yaw per station for several
  harmonic sets, to show how many harmonics the LOS curve itself needs.
"""
import datetime, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
REPO = HERE.parents[2]
P1 = "research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/"
F = {"sweep": REPO / (P1 + "step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz"),
     "obs": REPO / (P1 + "lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"),
     "hffd": BASE / "results/corr_check/N_HFFD.csv.gz",
     "stageu": BASE / "results/STAGEU_MODEL.json"}
OUT = BASE / "results" / "STAGEL_E1E2_JUDGMENT.json"
BINS = [0.0, 1.5, 3.0, 6.0, np.inf]
LAB = ["0-1.5", "1.5-3", "3-6", "6+"]
AX, AY, DZ = 10.0, 0.0, 2.2
U = np.array([1.0, -1.0, 0.0]) / np.sqrt(2.0)
ORDER_SETS = {"REG": (2,), "EXT": (1, 2, 3, 4)}
REFS = ["M-a", "M-b", "M-c"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rho_of(x, y):
    return np.hypot(np.asarray(x, float) - AX, np.asarray(y, float) - AY)


def bin_of(rho):
    return pd.cut(np.asarray(rho, float), BINS, right=False, labels=LAB).astype(str)


def sin_eps(rho):
    return DZ / np.hypot(DZ, rho)


def ref_angle(x, y, ref):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if ref == "M-a":
        return np.zeros_like(x)
    if ref == "M-b":
        return np.arctan2(AY - y, AX - x)
    k = np.stack([x - AX, y - AY, np.full_like(x, -DZ)], axis=-1)          # anchor -> tag
    k /= np.linalg.norm(k, axis=-1, keepdims=True)
    e = U[None, :] - (k @ U)[:, None] * k
    return np.arctan2(e[:, 1], e[:, 0])


def basis(psi, orders):
    cols = [np.ones_like(psi)]
    for n in orders:
        cols += [np.cos(n * psi), np.sin(n * psi)]
    return np.stack(cols, axis=-1)


def rms(v):
    return float(np.sqrt(np.mean(np.square(np.asarray(v, float)))))


def rms_by_bin(e, rb):
    g = pd.Series(np.asarray(e, float) ** 2).groupby(np.asarray(rb)).mean()
    return {b: float(np.sqrt(g[b])) for b in LAB if b in g.index}


class Model:
    def __init__(self, st, ref, orders, deg):
        """st: sweep rows of the K stations (late rows already removed)"""
        self.ref, self.orders, self.deg = ref, orders, deg
        rows = []
        for (x, y), g in st.groupby(["x_eval", "y_eval"]):
            psi = np.radians(g.yaw_deg.to_numpy(float)) - ref_angle(g.x_eval, g.y_eval, ref)
            B = basis(psi, orders)
            k = np.linalg.lstsq(B, g.s_fp.to_numpy(float), rcond=None)[0]
            r = g.s_fp.to_numpy(float) - B @ k
            rows.append(dict(x=x, y=y, rho=float(rho_of(x, y)), k=k, w=float(np.sum(r ** 2) / max(len(g) - B.shape[1], 1))))
        self.st = rows
        self.K = len(rows)
        rho = np.array([r["rho"] for r in rows])
        V = np.vander(sin_eps(rho), deg + 1, increasing=True)
        Kmat = np.array([r["k"] for r in rows])
        self.P = np.linalg.lstsq(V, Kmat, rcond=None)[0]                   # (deg+1, n_basis)
        self.D = Kmat - V @ self.P
        self.rb = bin_of(rho)
        self.w = np.array([r["w"] for r in rows])

    def predict(self, x, y, psi):
        rho = rho_of(x, y)
        V = np.vander(sin_eps(rho), self.deg + 1, increasing=True)
        B = basis(np.asarray(psi, float) - ref_angle(x, y, self.ref), self.orders)
        return np.sum((V @ self.P) * B, axis=1)

    def predicted_var(self, x, y, psi):
        corr = self.K / max(self.K - (self.deg + 1), 1)
        Sig_all = self.D.T @ self.D / self.K * corr
        w_all = float(self.w.mean())
        B = basis(np.asarray(psi, float) - ref_angle(x, y, self.ref), self.orders)
        rb = bin_of(rho_of(x, y))
        out = np.empty(len(B)); pooled = {}
        for b in LAB:
            m = self.rb == b
            if m.sum() >= 2:
                Sig, w = self.D[m].T @ self.D[m] / m.sum() * corr, float(self.w[m].mean()); pooled[b] = False
            else:
                Sig, w = Sig_all, w_all; pooled[b] = True
            sel = rb == b
            out[sel] = np.einsum("ij,jk,ik->i", B[sel], Sig, B[sel]) + w
        return out, pooled, {b: int((self.rb == b).sum()) for b in LAB}


def main():
    sw = pd.read_csv(F["sweep"])
    sw = sw[sw.valid].copy()
    sw["late"] = sw.e_r > 1.0
    sw["rb"] = bin_of(sw.rho)
    sw["h_ffd"] = sw.s_fp - sw.e_s
    centre = sw[(sw.y_eval.abs() < 1e-9) & ~sw.late]
    off = sw[(sw.y_eval.abs() > 1e-9) & ~sw.late]
    xs = np.sort(centre.x_eval.unique())
    u0 = [float(s["pos"].split("_")[0]) for s in json.load(open(F["stageu"]))["stations"]]
    u0 = sorted(u0, key=lambda x: abs(x - AX))
    KSETS = {"K18p": [x for x in xs if 10.2 - 1e-9 <= x <= 17.85 + 1e-9], "K18m": [x for x in xs if 2.1 - 1e-9 <= x <= 9.75 + 1e-9],
             "K40": list(xs), "K10": u0, "K5": u0[::2]}
    assert len(KSETS["K18p"]) == 18 and len(KSETS["K18m"]) == 18 and len(KSETS["K40"]) == 40 and len(KSETS["K10"]) == 10

    n = pd.read_csv(F["obs"])[["route", "pose_id", "x_eval", "y_eval", "yaw_eval_rad", "s_fp", "range_m"]]
    n = n.merge(pd.read_csv(F["hffd"]), on=["route", "pose_id"], validate="one_to_one")
    assert len(n) == 6389
    n["rb"] = bin_of(rho_of(n.x_eval, n.y_eval))
    n["late"] = (n.range_m - n.h_r) > 1.0
    n["e_s"] = n.s_fp - n.h_s
    res = {"plan": "VERIFY_LOS_PLAN.md v1.1 sections 4, 5, 9", "station_sets": {k: [float(x) for x in v] for k, v in KSETS.items()},
           "N_rows_per_bin": {b: int(c) for b, c in n.rb.value_counts().items()}, "N_late_rows": int(n.late.sum()),
           "N_rms_e_s": {"late_excluded": rms_by_bin(n[~n.late].e_s, n[~n.late].rb), "all_rows": rms_by_bin(n.e_s, n.rb)}}

    # diagnostic: how many yaw harmonics does h_FFD itself need (centre stations)
    diag = {}
    for name, orders in {"2": (2,), "1-2": (1, 2), "1-4": (1, 2, 3, 4), "1-6": (1, 2, 3, 4, 5, 6)}.items():
        sq = {b: [] for b in LAB}
        for (x, y), g in centre.groupby(["x_eval", "y_eval"]):
            B = basis(np.radians(g.yaw_deg.to_numpy(float)), orders)
            hf = g.h_ffd.to_numpy(float)
            sq[g.rb.iloc[0]].append(np.mean((hf - B @ np.linalg.lstsq(B, hf, rcond=None)[0]) ** 2))
        diag[name] = {b: float(np.sqrt(np.mean(v))) for b, v in sq.items() if v}
    res["diagnostic_hffd_yaw_residual_rms_centre"] = diag

    def evaluate(model):
        nn = n[~n.late]
        hm_all = model.predict(n.x_eval, n.y_eval, n.yaw_eval_rad)
        hm = hm_all[(~n.late).to_numpy()]
        err = rms_by_bin(hm - nn.h_s, nn.rb)
        es = res["N_rms_e_s"]["late_excluded"]
        ratio = {b: err[b] / es[b] for b in LAB}
        pv, pooled, nst = model.predicted_var(nn.x_eval, nn.y_eval, nn.yaw_eval_rad)
        msq = pd.Series((nn.s_fp.to_numpy() - hm) ** 2).groupby(nn.rb.to_numpy()).mean()
        mpv = pd.Series(pv).groupby(nn.rb.to_numpy()).mean()
        e2 = {b: float(msq[b] / mpv[b]) for b in LAB}
        ok = [ratio[b] <= 0.5 for b in LAB]
        return {"E1_rms_model_error": err, "E1_ratio_to_e_s": ratio,
                "E1_all_rows_rms_model_error": rms_by_bin(hm_all - n.h_s, n.rb),
                "L1": "supported" if all(ok) else ("near_mid_only" if ok[0] and ok[1] else "not_supported"),
                "E2_ratio": e2, "E2_rms_s_minus_model": {b: float(np.sqrt(msq[b])) for b in LAB},
                "E2_rms_predicted": {b: float(np.sqrt(mpv[b])) for b in LAB}, "E2_pooled_bin": pooled, "stations_per_bin": nst,
                "L2_supported": bool(sum(0.5 <= e2[b] <= 2.0 for b in LAB) >= 3)}

    res["runs"] = {}
    for oname, orders in ORDER_SETS.items():
        # selection of the yaw reference on the off-centre stations, K18p
        st = centre[centre.x_eval.isin(KSETS["K18p"])]
        selt = {}
        for ref in REFS:
            m = Model(st, ref, orders, 3)
            hm = m.predict(off.x_eval, off.y_eval, np.radians(off.yaw_deg))
            r = rms_by_bin(off.s_fp - hm, off.rb)
            selt[ref] = {"rms_s_minus_model": r, "geo_mean": float(np.exp(np.mean([np.log(r[b]) for b in LAB]))),
                         "rms_model_minus_hffd_info": rms_by_bin(hm - off.h_ffd, off.rb)}
        chosen = min(REFS, key=lambda k: selt[k]["geo_mean"])
        entry = {"orders": list(orders), "preregistered": oname == "REG", "selection_offcentre": selt, "selected_ref": chosen, "K": {}}
        for kname, stations in KSETS.items():
            deg = 2 if kname == "K5" else 3
            m = Model(centre[centre.x_eval.isin(stations)], chosen, orders, deg)
            entry["K"][kname] = {"n_stations": m.K, "degree": deg, **evaluate(m)}
        entry["all_refs_K18p"] = {ref: evaluate(Model(st, ref, orders, 3)) for ref in REFS}
        res["runs"][oname] = entry

    j = res["runs"]["REG"]["K"]["K18p"]
    res["verdict"] = {"judged": "REG orders (2,), K18p, selected ref " + res["runs"]["REG"]["selected_ref"],
                      "L1": j["L1"], "L2_supported": j["L2_supported"],
                      "exploratory_EXT_K18p": {"ref": res["runs"]["EXT"]["selected_ref"], "L1": res["runs"]["EXT"]["K"]["K18p"]["L1"],
                                               "L2_supported": res["runs"]["EXT"]["K"]["K18p"]["L2_supported"]}}
    res["manifest"] = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": sys.argv, "numpy": np.__version__,
                       "pandas": pd.__version__, "sha256": {"los_e1e2_judge.py": sha256(__file__), **{k: sha256(p) for k, p in F.items()}}}
    with open(OUT, "x") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["verdict"], indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
