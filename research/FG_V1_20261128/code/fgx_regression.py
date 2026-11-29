"""fgx regression checks (run before any stage 4-5 arm):
R1 arc transition = ekf3.transition (y, F, G) on random inputs
R2 rtm / legacy Jacobians F, G against central differences; rtm/legacy integrate the N / R truth exactly from clean increments
R3 fgx.ekf with a stub (packet Reff, muMB, every packet accepted, lateral 1e-4) = ekf3.replay(nstate=3, fixed_mask=all) on R5 seed10
   (tolerance 1e-7: fgx adds 1e-14 I to the odometry covariance, ekf3 does not)
R4 fgx.fg with the same stub = fg3.run_isam (no gate) on R5 seed10, first 300 packets (surrogate h)
R5 A arm with f = 1 (b decoupled) equals the white arm (EKF and FG, first 200 packets)
Output: results/FGX_REGRESSION.json"""
import json, math, sys
import numpy as np
from common import *
import ekf3, fg3, fgx, surrogate as S

out = {}; rng = np.random.default_rng(0)
# R1
d = 0.
for _ in range(200):
    x = rng.normal(size=3); ds = abs(rng.normal(0.04, 0.02)); a = rng.normal(0, 0.05)
    y0, F0, G0 = ekf3.transition(x, ds, a, 0.2); y1, F1, G1 = fgx.transition(x, ds, a, "arc")
    d = max(d, np.max(np.abs(y0 - y1)), np.max(np.abs(F0 - F1)), np.max(np.abs(G0 - G1)))
out["R1_arc_equals_ekf3_maxabs"] = float(d)
# R2
J = {}
for mo in ("rtm", "legacy", "arc"):
    e = 0.
    for _ in range(100):
        x = rng.normal(size=3); ds = abs(rng.normal(0.04, 0.02)); a = rng.normal(0, 0.1); _, F, G = fgx.transition(x, ds, a, mo); h = 1e-6
        Fn = np.column_stack([(fgx.transition(x + h * np.eye(3)[i], ds, a, mo)[0] - fgx.transition(x - h * np.eye(3)[i], ds, a, mo)[0]) / (2 * h) for i in range(3)])
        Gn = np.column_stack([(fgx.transition(x, ds + h, a, mo)[0] - fgx.transition(x, ds - h, a, mo)[0]) / (2 * h), (fgx.transition(x, ds, a + h, mo)[0] - fgx.transition(x, ds, a - h, mo)[0]) / (2 * h)])
        e = max(e, np.max(np.abs(F - Fn)), np.max(np.abs(G - Gn)))
    J[mo] = float(e)
out["R2_jacobian_maxabs"] = J
P = np.load(str(FGV1 / "packets_n/truth/N2.npz"))["truth"]; a = np.r_[0, fgx.wrap(np.diff(P[:, 2]))]; dp = np.diff(P[:, :2], axis=0)
ds = np.r_[0, dp[:, 0] * np.cos(P[1:, 2]) + dp[:, 1] * np.sin(P[1:, 2])]; x = P[0].copy(); e = 0.
for k in range(1, len(P)): x = fgx.transition(x, ds[k], a[k], "rtm")[0]; e = max(e, np.max(np.abs(x[:2] - P[k, :2])))
T = truth("R5"); a = np.r_[0, fgx.wrap(np.diff(T[:, 2]))]; dp = np.diff(T[:, :2], axis=0); dsl = np.r_[0, dp[:, 0] * np.cos(T[:-1, 2]) + dp[:, 1] * np.sin(T[:-1, 2])]
x = T[0].copy(); e2 = 0.
for k in range(1, len(T)): x = fgx.transition(x, dsl[k], a[k], "legacy")[0]; e2 = max(e2, np.max(np.abs(x[:2] - T[k, :2])))
out["R2_integrate_truth_maxabs"] = dict(rtm_N2=float(e), legacy_R5=float(e2))


class Stub:
    """packet Reff / muMB in fgx clothing (index advances on each at())"""
    def __init__(self, pkt, corr="white"):
        self.pkt = pkt; self.k = -1; self.corr = corr
    def at(self, xp, an):
        self.k += 1; R = self.pkt["R"][self.k].copy(); R[1, 1] += 0.005 ** 2
        return dict(R=R, mu=self.pkt["muMB"][self.k], s2=R[1, 1], f=1.)
    def phi(self, ds, a): return 0.5
    def R_white(self, m, ph): return m["R"]
    def c_b(self, m): return 0.


an = env()["spec"]["anchor"]; pkt = packet("B0", 10, "R5"); N = ekf3.GYRO_N["B0"]
ek = ekf3.replay(pkt, S.sur_h, "B0", nstate=3, anchor=an, lateral=1e-4, fixed_mask=np.ones(len(pkt["t"]), bool))
ex = fgx.ekf(pkt, S.sur_h, Stub(pkt), N, an, "arc", lateral=1e-4)
out["R3_ekf_maxabs"] = dict(x=float(np.max(np.abs(ek["x"] - ex["x"]))), P=float(np.max(np.abs(ek["P"] - ex["P"]))))
fr = fg3.run_isam(pkt, dict(ek, mask=np.ones(len(pkt["t"]), bool)), S.sur_h, N, lateral=1e-4, nmax=300)
fx = fgx.fg(pkt, S.sur_h, Stub(pkt), N, an, "arc", lateral=1e-4, nmax=300)
out["R4_fg_maxabs"] = dict(x=float(np.max(np.abs(fr["x"] - fx["x"]))), P=float(np.max(np.abs(fr["P"] - fx["P"]))))
# R5: A with f=1 (c_b = 0) vs white
class StubA(Stub):
    def __init__(self, pkt): super().__init__(pkt, corr="A")
w_e = fgx.ekf(pkt, S.sur_h, Stub(pkt), N, an, "arc", nmax=200); a_e = fgx.ekf(pkt, S.sur_h, StubA(pkt), N, an, "arc", nmax=200)
w_f = fgx.fg(pkt, S.sur_h, Stub(pkt), N, an, "arc", nmax=200); a_f = fgx.fg(pkt, S.sur_h, StubA(pkt), N, an, "arc", nmax=200)
out["R5_A_decoupled_equals_white_maxabs"] = dict(ekf=float(np.max(np.abs(w_e["x"] - a_e["x"]))), fg=float(np.max(np.abs(w_f["x"] - a_f["x"]))))
out["pass"] = bool(out["R1_arc_equals_ekf3_maxabs"] < 1e-12 and max(J.values()) < 1e-6 and max(out["R2_integrate_truth_maxabs"].values()) < 1e-9
                   and max(out["R3_ekf_maxabs"].values()) < 1e-7 and max(out["R4_fg_maxabs"].values()) < 1e-6 and max(out["R5_A_decoupled_equals_white_maxabs"].values()) < 1e-6)
import os
fn = OUT + "/" + os.environ.get("FGX_REGRESSION_OUT", "FGX_REGRESSION.json")
with open(fn, "w" if fn.endswith("/FGX_REGRESSION.json") else "x") as fh: json.dump(out, fh, indent=1)
print(json.dumps(out, indent=1)); sys.exit(0 if out["pass"] else 1)
