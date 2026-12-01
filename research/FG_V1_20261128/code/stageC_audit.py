"""STAGE C: audit of the correlation handling (E / A) on the initial segment, by a linear batch analysis.
Output results/STAGEC_AUDIT.json (never overwritten).

Question: on the first N packets of each route, does each correlation model claim a heading information that the actual RT
residual supports?  No filter is run; this is the linearized batch (smoother) version of each model, so it is an upper bound
on what the EKF/FG can extract with that model.

Parameters theta = (delta, dx0, dy0): start heading error and start position error. With them the dead-reckoned poses are
  p_k(theta) = p_0 + (dx0, dy0) + R(delta) (p_k - p_0),  psi_k(theta) = psi_k + delta     (odometry noise left out)
Rows: every packet the provider uses (range always; s when the regime filter does not flag NLOS), evaluated at the truth poses.
  A = d h / d theta  (FFD Jacobian x pose derivative),  e = z - h_FFD(truth) - mu  (the actual RT residual: packets z == RT)
Error covariance models, built exactly from the provider used by the filter (fgv.SProv on the truth poses; kriging mean, U1A+krig):
  S-white  R from the provider with no correlation (S-white arm)
  S-E      diagonal kappa inflation (U1A+krig, the deployed P4 structure)
  S-Ag-S   GM state on s with the static-sweep lengths (L_pos 0.366 m, L_psi 0.236 rad), f_white 0.05
  S-Ag-L   GM state on s with the drive (LORO) lengths
  every model includes the U1A range-bias GM state exactly: Sigma = blockdiag(R_k) + C Gamma C^T, Gamma_ij = prod phi.
Outputs per (route, model, N):
  sigma_delta  posterior heading std claimed by the model (with the packet P0 prior)
  z_proj       g_delta / sqrt(I_delta,delta), g = A^T Sigma^-1 e: the heading-direction projection of the actual residual,
               in units of its model std (|z| >> 1: the model under-states how persistent the residual is along heading)
  err_D        linear posterior heading error for a start error D in {0, -10, -15} deg: C (P0^-1 (D,0,0) + A^T Sigma^-1 e),
               with z_D = err_D / sigma_delta
  split        z_proj from s rows only and from r rows only (same model, other rows removed)
Rules fixed before results: a model is consistent on the segment if |z_proj| <= 2 and |z_0| <= 2 for all routes at N = 400.
"""
import sys, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgu, fgv
import mu_sweep_tiefix as MST

t0 = time.time(); fo = OUT + "/STAGEC_AUDIT.json"
MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json")); SL = json.load(open(OUT + "/STAGEV_S_LENGTHS.json"))
an = np.array(env()["spec"]["anchor"], float)
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"; o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power"])
NS = [100, 200, 400]; NMAX = max(NS); DEL = [0., -10., -15.]
ARMS = ["S-white", "S-E", "S-Ag-S", "S-Ag-L"]


def build(route, arm, pk, T, logP):
    pn, _ = fgu.regime_pnlos(pk["z"][:, 0], logP, MOD["power_baseline"])
    sl = SL["S"] if arm == "S-Ag-S" else SL["L"][route] if arm == "S-Ag-L" else None
    prov = fgv.SProv(arm, MOD, MOD["folds"][route], pn, RB, RB["folds"][route], s_lengths=sl); prov.o["mean"] = "krig"
    rows = []; na = prov.n_aug; phis = []
    for k in range(NMAX):
        ds, a = (0., 0.) if k == 0 else (float(pk["ds"][k]), float(pk["gy"][k]))
        if k: phis.append(prov.aug_phis(T[k - 1], T[k], an, ds, a))
        idx, mu, R, C = prov.meas(k, T[k], ds, a, an); h, J = ffd_h(T[k])
        dp = np.array([[-(T[k, 1] - T[0, 1]), 1., 0.], [T[k, 0] - T[0, 0], 0., 1.], [1., 0., 0.]])   # d pose / d (delta, dx0, dy0)
        for i, m in enumerate(idx):
            rows.append(dict(k=k, kind="rs"[m], a=J[m] @ dp, e=float(pk["z"][k][m] - h[m] - mu[i]), R=float(R[i, i]), c=np.array(C[i], float)))
    n = len(rows); A = np.array([r["a"] for r in rows]); e = np.array([r["e"] for r in rows]); K = np.array([r["k"] for r in rows])
    Cm = np.array([r["c"] for r in rows]).reshape(n, na); S = np.diag([r["R"] for r in rows])
    if na:
        lg = np.zeros((NMAX, na))                               # Gamma_ij = prod_{l=i+1..j} phi_l = exp(cum log phi)
        lg[1:] = np.cumsum(np.log(np.maximum(np.array(phis), 1e-300)), axis=0)
        for j in range(na):
            G = np.exp(-np.abs(lg[K][:, j][:, None] - lg[K][:, j][None, :])); S = S + np.outer(Cm[:, j], Cm[:, j]) * G
    return A, e, S, K, np.array([r["kind"] for r in rows])


def analyse(A, e, S, P0, sel):
    A, e, S = A[sel], e[sel], S[np.ix_(sel, sel)]
    L = np.linalg.cholesky(S + 1e-12 * np.eye(len(e))); Aw = np.linalg.solve(L, A); ew = np.linalg.solve(L, e)
    Ifi = Aw.T @ Aw; g = Aw.T @ ew; Pi = np.linalg.inv(P0); C = np.linalg.inv(Pi + Ifi); sd = math.sqrt(C[0, 0])
    out = dict(sigma_delta_deg=math.degrees(sd), z_proj=float(g[0] / math.sqrt(Ifi[0, 0])) if Ifi[0, 0] > 0 else None,
               info_delta=float(Ifi[0, 0]), n_rows=int(len(e)))
    for D in DEL:
        err = C @ (Pi @ np.array([math.radians(D), 0., 0.]) + g); out[f"err_{D:+g}_deg"] = math.degrees(err[0]); out[f"z_{D:+g}"] = float(err[0] / sd)
    return out


def main():
    res = {}
    for route in ["N1", "N2", "N3", "N4", "N5", "N6"]:
        pk = dict(np.load(str(FGV1 / f"packets_n/B0/seed10/{route}_partial.npz"))); T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]
        logP = o[o.route == route].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy(); P0 = pk["P0"][:3, :3]
        for arm in ARMS:
            A, e, S, K, kind = build(route, arm, pk, T, logP)
            for N in NS:
                m = K < N; r = analyse(A, e, S, P0, np.flatnonzero(m))
                for nm, kk in (("s_only", "s"), ("r_only", "r")):
                    q = analyse(A, e, S, P0, np.flatnonzero(m & (kind == kk))); r[f"z_proj_{nm}"] = q["z_proj"]; r[f"sigma_delta_{nm}_deg"] = q["sigma_delta_deg"]
                res[f"{route}|{arm}|{N}"] = r
            print(route, arm, {N: (round(res[f'{route}|{arm}|{N}']['sigma_delta_deg'], 2), round(res[f'{route}|{arm}|{N}']['z_proj'], 2),
                                   round(res[f'{route}|{arm}|{N}']['err_-10_deg'], 2)) for N in NS}, flush=True)
    cons = {arm: all(abs(res[f"{r}|{arm}|400"]["z_proj"]) <= 2 and abs(res[f"{r}|{arm}|400"]["z_+0"]) <= 2 for r in ["N1", "N2", "N3", "N4", "N5", "N6"]) for arm in ARMS}
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    out = dict(note=__doc__, consistent_at_400=cons, res=res, manifest=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_s=time.time() - t0,
               sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgv.__file__, fgu.__file__, OUT + "/STAGEU_MODEL.json", OUT + "/STAGEU1_RANGE_BIAS.json", OUT + "/STAGEV_S_LENGTHS.json"]}))
    if "--dry" not in sys.argv:
        with open(fo, "x") as fh: json.dump(out, fh, indent=1)
    print("consistent at N=400:", cons)


if __name__ == "__main__":
    main()
