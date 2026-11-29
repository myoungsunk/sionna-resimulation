"""Stage 3: I_A vs I_E on N1-N6 (plan v2 §0.6 step 3; decision A -> N routes only).

Linear covariance analysis along the truth (no data): h Jacobian = FFD at truth, odometry linearized at truth (rtm),
true error model = A (GM b + white part, frozen LORO-fold parameters for the route, floor 0.05, phi_max 0.99).
  A filter (4-state, consistent): its own P is the true error covariance -> heading MSE_A(k) = P_A[2,2]
  E filter (3-state, kappa-inflated white): gains K_E from its own recursion; the TRUE error covariance of
       [pose error; b] is propagated jointly under the A truth -> heading MSE_E(k); E's claimed P_E[2,2] also reported
  I_X = 1 / mean_k MSE_X(k) (heading); ratio I_E / I_A. Also the white arm (T1') for reference.
Rule (preregistered, §0.6): if |I_E/I_A - 1| <= 0.10 on all six routes, E is the main method.
Also reported: E's expected NEES-heading inflation = mean MSE_E / mean P_E (> 1 means E overconfident).
B0 gyro (N = 0.015 deg/sqrt(s)); P0 as M7 (5 deg). Output: results/STAGE3_INFO.json. Never overwrites.
"""
import json, math, time
import numpy as np
from common import *
import fgx

C = json.load(open(OUT + "/STAGE2_CORR.json")); FR = json.load(open(OUT + "/STAGE2_FROZEN_PARAMS.json"))
RM = json.load(open(OUT + "/STAGE3_RANGE_MODEL.json")); e = env(); m, sp = e["model"], e["spec"]; an = np.array(sp["anchor"], float)
N = 0.015; LAT = 1e-4; NUG = np.maximum([0., .072, 0.], fgx.FLOOR)


def analyse(route):
    prm = C["candidates"]["C0s"]["folds"][route]["params"]; th = np.array(prm["theta"]); L = prm["L_m_by_bin"][0]; Lp = math.radians(prm["Lpsi_deg_by_bin"][0])
    T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]; n = len(T)
    a = np.r_[0, fgx.wrap(np.diff(T[:, 2]))]; dp = np.diff(T[:, :2], axis=0); ds = np.r_[0, dp[:, 0] * np.cos(T[1:, 2]) + dp[:, 1] * np.sin(T[1:, 2])]
    h, H = m.batch(np.c_[T, np.zeros(n)], sp)
    rho = np.hypot(T[:, 0] - an[0], T[:, 1] - an[1]); b = np.clip(np.searchsorted(fgx.EDG, rho, side="right") - 1, 0, 2)
    r = np.clip(rho, 0, 10); j = np.clip(np.searchsorted(fgx.KN, r, side="right") - 1, 0, 3); t = (r - fgx.KN[j]) / (fgx.KN[j + 1] - fgx.KN[j])
    s2 = np.exp((1 - t) * th[j] + t * th[j + 1]); f = NUG[b]; rr = np.array(RM["R_rr_by_bin"])[b]
    phi = np.r_[0, np.minimum(np.exp(-np.abs(ds[1:]) / L - np.abs(a[1:]) / Lp), fgx.PHI_MAX)]
    P0 = np.diag([.1 ** 2, .1 ** 2, math.radians(5) ** 2])
    # A filter (consistent)
    PA = np.zeros((4, 4)); PA[:3, :3] = P0; PA[3, 3] = 1.; mA = []
    # E filter claimed P and joint true covariance Sigma of [e (3), b]; white arm likewise
    PE, PW = P0.copy(), P0.copy(); SE = np.zeros((4, 4)); SE[:3, :3] = P0; SE[3, 3] = 1.; SW = SE.copy(); mE, cE, mW, cW = [], [], [], []
    for k in range(n):
        if k:
            _, F3, G = fgx.transition(T[k - 1], ds[k], a[k], "rtm"); Q3 = fgx.odom_cov(T[k - 1], ds[k], a[k], 0.2, N, "rtm", LAT)
            F = np.eye(4); F[:3, :3] = F3; F[3, 3] = phi[k]; Q = np.zeros((4, 4)); Q[:3, :3] = Q3; Q[3, 3] = 1 - phi[k] ** 2
            PA = F @ PA @ F.T + Q; SE = F @ SE @ F.T + Q; SW = F @ SW @ F.T + Q; PE = F3 @ PE @ F3.T + Q3; PW = F3 @ PW @ F3.T + Q3
        cb = math.sqrt(s2[k] * (1 - f[k])); Hx = H[k, :, :3]; Rt = np.diag([rr[k], s2[k] * f[k]])        # true white part
        HA = np.zeros((2, 4)); HA[:, :3] = Hx; HA[1, 3] = cb
        S = HA @ PA @ HA.T + Rt; K = np.linalg.solve(S, HA @ PA).T; PA = (np.eye(4) - K @ HA) @ PA; PA = (PA + PA.T) / 2; mA.append(PA[2, 2])
        for nm, Pc, Sg, Rm in (("E", PE, SE, np.diag([rr[k], s2[k] * ((1 - f[k]) * (1 + phi[k]) / (1 - phi[k]) + f[k])])), ("W", PW, SW, np.diag([rr[k], s2[k]]))):
            Sc = Hx @ Pc @ Hx.T + Rm; Kc = np.linalg.solve(Sc, Hx @ Pc).T; Pn = (np.eye(3) - Kc @ Hx) @ Pc; Pn = (Pn + Pn.T) / 2
            # true error: e+ = (I-KH) e- - K cb b - K v_true ; b unchanged at the update
            A_ = np.zeros((4, 4)); A_[:3, :3] = np.eye(3) - Kc @ Hx; A_[:3, 3] = -Kc[:, 1] * cb; A_[3, 3] = 1.
            Kt = np.zeros((4, 2)); Kt[:3] = Kc; Sn = A_ @ Sg @ A_.T + Kt @ Rt @ Kt.T; Sn = (Sn + Sn.T) / 2
            if nm == "E": PE, SE = Pn, Sn; mE.append(Sn[2, 2]); cE.append(Pn[2, 2])
            else: PW, SW = Pn, Sn; mW.append(Sn[2, 2]); cW.append(Pn[2, 2])
    mA, mE, cE, mW, cW = map(np.array, (mA, mE, cE, mW, cW))
    IA, IE, IW = 1 / mA.mean(), 1 / mE.mean(), 1 / mW.mean()
    return dict(n=n, L_m=L, Lpsi_deg=math.degrees(Lp), I_A=float(IA), I_E=float(IE), I_W=float(IW), ratio_E_over_A=float(IE / IA), ratio_W_over_A=float(IW / IA),
                within_10pct=bool(abs(IE / IA - 1) <= 0.10), E_overconfidence_heading=float(mE.mean() / cE.mean()), W_overconfidence_heading=float(mW.mean() / cW.mean()),
                rmse_heading_deg=dict(A=float(math.degrees(math.sqrt(mA.mean()))), E=float(math.degrees(math.sqrt(mE.mean()))), W=float(math.degrees(math.sqrt(mW.mean())))))


t0 = time.time(); out = dict(note=__doc__, routes={})
for rt in ("N1", "N2", "N3", "N4", "N5", "N6"):
    out["routes"][rt] = analyse(rt); v = out["routes"][rt]
    print(rt, "I_E/I_A", round(v["ratio_E_over_A"], 3), "I_W/I_A", round(v["ratio_W_over_A"], 3), "E over", round(v["E_overconfidence_heading"], 2),
          "W over", round(v["W_overconfidence_heading"], 2), "rmse deg", {k: round(x, 2) for k, x in v["rmse_heading_deg"].items()}, flush=True)
out["E_main_method"] = all(v["within_10pct"] for v in out["routes"].values()); out["wall_s"] = time.time() - t0
with open(OUT + "/STAGE3_INFO.json", "x") as fh: json.dump(out, fh, indent=1)
print("E main method (all within 10%):", out["E_main_method"])
