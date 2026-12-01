"""Initial-heading handling test: one run.  (fgh.py; rules fixed before results)

usage: stageH_run.py ROUTE SEED MODE EST [--head-abs DEG] [--nmax N] [--arm U1A+krig|S-E]
  MODE base | rot | adapt | rotadapt
    rot    : before the route, an in-place rotation at the start: 36 packets of +10 deg (dt 0.2 s, gyro noise from the odometry model),
             then the route. Rotation observations = FFD at the true start pose and yaw + the RT error (e_s, e_r) and log_fp_power of the
             nearest sweep station at the same yaw (N2/N4 start on a station; the others are 0.07-0.16 m away, inside the s position
             correlation length 0.37-0.41 m).
    adapt  : fgh.ADAPT innovation-triggered heading-covariance inflation (m 20, gate 10.83, first 400 packets, cap 30 deg)
  arm U1A+krig (default): U1A with the 200-station kriging mean, the start station EXCLUDED from the kriging in every mode (otherwise
             the rotation errors would be removed by the mean); S-E: U1A with the 10-station table.
  x0: the seed's packet x0 (with --head-abs: heading = truth + DEG); P0 = packet P0 (heading 5 deg). nmax counts route packets (default 400).
  Metrics on the route part only (fgv.metrics, floor), plus the heading error at the end of the rotation and the trigger events.
Output: results/stageH/<ROUTE>_s<SEED>_<ARM>_<MODE>_<EST>_ha<DEG>_n<N>.json ("x" mode), manifest inside.
"""
import sys, os, json, math, time, hashlib, datetime
import numpy as np, pandas as pd
from common import *
import fgx, fgu, fgv, fgh
import mu_sweep_tiefix as MST

a, kw, i = [], {}, 1
while i < len(sys.argv):
    if sys.argv[i].startswith("--"): kw[sys.argv[i][2:]] = sys.argv[i + 1]; i += 2
    else: a.append(sys.argv[i]); i += 1
route, seed, mode, est = a[0], int(a[1]), a[2], a[3]; assert mode in ("base", "rot", "adapt", "rotadapt") and est in ("E", "F")
hab = float(kw["head-abs"]) if "head-abs" in kw else None; nmax = int(kw.get("nmax", 400)); arm = kw.get("arm", "U1A+krig")
dpsi = kw.get("dpsi", "off"); assert dpsi in ("off", "rot", "all")
jmode = kw.get("jump", "keep"); assert jmode in ("keep", "drop")
rsmode = kw.get("rs", "geo"); assert rsmode in ("geo", "kvar")
# rs kvar (STAGE K): R_s = c_fold * var_krig(x, y, psi) * kappa(phi_s) instead of sigma_s,geo^2 * kappa(phi_s); c_fold = LORO scale from
# results/STAGEK_CALIB.json (all packets, krig_all|K for jump keep, krig_nojump|K for jump drop; fitted without the held-out route).
# jump rule (fixed 2026-12-01, before rerun): sweep row with first-path tap >= station median tap + 5 (late first-path pick; 23 of 7200 rows,
# 7 stations; 1.2_0.0 has 7). drop: those rows leave the kriging set, and rotation packets at those yaws are not used (oracle detection).     # yaw term in the S-E correlation: none | rotation packets only | all packets
ROOT = os.environ.get("STAGEH_OUT", f"{OUT}/stageH"); os.makedirs(ROOT, exist_ok=True)
tag = f"{route}_s{seed}_{arm}{'' if dpsi == 'off' else '_dpsi' + dpsi}{'' if jmode == 'keep' else '_jdrop'}{'' if rsmode == 'geo' else '_kvar'}_{mode}_{est}_ha{'nat' if hab is None else f'{hab:+g}'}_n{nmax}"; fout = f"{ROOT}/{tag}.json"
if os.path.exists(fout): print("exists:", fout); sys.exit(0)
an = np.array(env()["spec"]["anchor"], float); N = .015; MOD = json.load(open(OUT + "/STAGEU_MODEL.json")); RB = json.load(open(OUT + "/STAGEU1_RANGE_BIAS.json"))
T = np.load(str(FGV1 / f"packets_n/truth/{route}.npz"))["truth"]; pk = dict(np.load(str(FGV1 / f"packets_n/B0/seed{seed}/{route}_partial.npz")))
pk = {k: np.array(v).copy() for k, v in pk.items()}
if hab is not None: pk["x0"][2] = fgx.wrap(T[0, 2] + math.radians(hab))
FEAT = I + "/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz"
o = pd.read_csv(FEAT, usecols=["route", "pose_id", "log_fp_power"]); logP = o[o.route == route].set_index("pose_id").loc[pk["pose_id"]].log_fp_power.to_numpy()
SW = MST.SW; JUMP = (SW.tap - SW.groupby("pos").tap.transform("median")) >= 5; st = SW.groupby("pos").agg(x=("x_eval", "first"), y=("y_eval", "first")).reset_index()
spos = st.pos[int(np.argmin(np.hypot(st.x - T[0, 0], st.y - T[0, 1])))]; S0 = SW[SW.pos == spos].set_index(SW[SW.pos == spos].yaw_deg.round().astype(int) % 360)
NR = 36 if mode in ("rot", "rotadapt") else 0
if NR:
    e = env(); rng = np.random.default_rng([4401, seed, int(route[1:])]); dtr = 0.2; sa = math.sqrt(fgx.q_input(0., dtr, N)[1, 1])
    Tr = np.array([[T[0, 0], T[0, 1], fgx.wrap(T[0, 2] + math.radians(10 * j))] for j in range(NR)])
    hr, _ = e["model"].batch(np.c_[Tr, np.zeros(NR)], e["spec"]); yaws = [int(round(math.degrees(t))) % 360 for t in Tr[:, 2]]; yaws = [(y_ // 10 * 10) % 360 for y_ in yaws]
    zr = np.c_[hr[:, 0] + S0.loc[yaws].e_r.to_numpy(), hr[:, 1] + S0.loc[yaws].e_s.to_numpy()]
    gyr = np.r_[0., np.full(NR - 1, math.radians(10.)) + rng.normal(0, sa, NR - 1)]
    first_gy = math.radians(10.) + rng.normal(0, sa)                                   # last rotation step back to the start heading
    pk2 = dict(t=np.r_[np.arange(NR) * dtr, pk["t"] + NR * dtr], ds=np.r_[np.zeros(NR), 0., pk["ds"][1:]], gy=np.r_[gyr, first_gy, pk["gy"][1:]],
               dt=np.r_[np.full(NR, dtr), dtr, pk["dt"][1:]], z=np.r_[zr, pk["z"]], x0=pk["x0"], P0=pk["P0"])
    logP2 = np.r_[S0.loc[yaws].log_fp_power.to_numpy(), logP]; Tfull = np.r_[Tr, T]
    J0 = JUMP[SW.pos == spos].set_axis(S0.index); ROT_DROP = {j for j, y_ in enumerate(yaws) if jmode == "drop" and bool(J0.loc[y_])}
else:
    pk2 = pk; logP2 = logP; Tfull = T
if not NR: ROT_DROP = set()
if jmode == "drop": MST.SW = SW[~JUMP].copy()          # kriging set without jump rows (krige_s reads the module-level SW)
pn, _ = fgu.regime_pnlos(pk2["z"][:, 0], logP2, MOD["power_baseline"])


LPSI = float(json.load(open(OUT + "/STAGEV_S_LENGTHS.json"))["S"]["L_psi"])    # sweep yaw-only length of s (rad), VERIFY-HC S


CK = json.load(open(OUT + "/STAGEK_CALIB.json"))["res"][f"all_packets|krig_{'all' if jmode == 'keep' else 'nojump'}|K"]["c_per_fold"][route] if rsmode == "kvar" else None


class HProv(fgv.SProv):
    def meas(self, k, xp, ds, a, an):
        # S-E with a yaw term: phi_s = exp(-D g / L_s - |d psi| / L_psi). Implemented exactly by adding the equivalent path length
        # |a| L_s / (L_psi g) to the accumulated D (fgv.SProv E branch: phi_s = exp(-D g / L_s)).
        if self.dsd is not None and (dpsi == "all" or (dpsi == "rot" and k < NR)):
            rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); g = rho / math.sqrt(rho * rho + self.dz * self.dz)
            self.dsd += abs(a) * self.Ls / (LPSI * g)
        idx, mu, R, C = super().meas(k, xp, ds, a, an)
        if rsmode == "kvar" and len(idx) == 2:
            rho = math.hypot(xp[0] - an[0], xp[1] - an[1]); ss2 = float(np.exp(np.interp(math.degrees(math.atan2(self.dz, rho)), self.kn, self.th)))
            R = R.copy(); R[1, 1] *= CK * self._var / ss2               # kappa(phi_s) kept: R_s = c var_krig kappa
        if k in ROT_DROP: R = R * 1e12                     # packet not used (oracle drop of a detected jump)
        return idx, mu, R, C

    def mean(self, xp, rho):
        if self.o["mean"] != "krig": return super().mean(xp, rho)
        q = np.array([[xp[0], xp[1], xp[2]]]); ex = np.array([spos]); ms, vs = MST.krige_s(q, exclude_pos=ex); self._var = float(vs[0])
        return np.array([float(MST.krige_s(q, lab="e_r", exclude_pos=ex)[0][0]), float(ms[0])])


prov = HProv("S-E", MOD, MOD["folds"][route], pn, RB, RB["folds"][route])
if arm == "U1A+krig": prov.o["mean"] = "krig"
adapt = fgh.ADAPT if mode in ("adapt", "rotadapt") else None; t0 = time.time()
run = fgh.ekf if est == "E" else fgh.fg
r = run(pk2, ffd_h, prov, N, an, "rtm", nmax=NR + nmax, adapt=dict(adapt, W=NR + adapt["W"]) if adapt else None)
x, P = r["x"][NR:], r["P"][NR:]; mt = fgv.metrics(x, P, T, an, float(MOD["sigma_alpha0"]["rad"]))
rot_end = float(math.degrees(fgx.wrap(r["x"][NR - 1, 2] - Tfull[NR - 1, 2]))) if NR else None
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
out = dict(route=route, seed=seed, mode=mode, dpsi=dpsi, jump=jmode, rs=rsmode, c_kvar=CK, rot_dropped=sorted(ROT_DROP), L_psi=LPSI, est=est, arm=arm, head_abs_deg=hab, nmax=nmax, start_station=spos, x0_heading_err_deg=float(math.degrees(fgx.wrap(pk["x0"][2] - T[0, 2]))),
           heading_err_after_rotation_deg=rot_end, events=[(int(k), float(d), float(s)) for k, d, s in r["events"]], wall_s=time.time() - t0, **mt,
           manifest=dict(argv=sys.argv, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), host=os.uname().nodename,
                         sha256={p.split("/")[-1]: sha(p) for p in [__file__, fgh.__file__, fgv.__file__, fgu.__file__, OUT + "/STAGEU_MODEL.json", OUT + "/STAGEU1_RANGE_BIAS.json"]}))
with open(fout, "x") as fh: json.dump(out, fh, indent=1)
print(tag, "fail", mt["floor"]["fail"], "lock", mt["floor"]["nh_lock1083_max"], "rec", mt["recovery_k"], "yaw %.2f pos %.3f ANEES %.2f" % (mt["yaw_rmse_deg"], mt["pos_rmse"], mt["floor"]["anees"]),
      "rot_end", None if rot_end is None else round(rot_end, 2), "events", len(r["events"]), "wall %.0f" % out["wall_s"])
