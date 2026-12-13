"""Measured-trajectory RT (F6_RF_PACKAGE_MEASTRAJ_20261212, B and C2) through the measured-data EKF.

Same filter source as the measurement branch (run_ekf2 of ekf_v2.py with the v5common.py and rs/common_rs.py patches = run_ekf5f),
same real DR inputs (/imu rate, /odom position increments from the rosbags, standstill flags), same truth, same txn schedule
(range on pair leg A only). Two observation sets are run through it:
  MEAS : measured s and range (validation: must reproduce out/ekf_rs_summary.csv)
  RT   : first-path s and range read from the RT H_full at the same truth pose, plus measured-level packet noise
         (s 0.0906, range 0.0877 m, N_REAL realisations), with the station model built from the RT centre-line sweep.
usage: python run_meastraj_filter.py <meas code dir> <BC2_ROOT layout> <meastraj pkg> <RT sweep pkg> <out dir> [n_real]
"""
import os, sys, time
from pathlib import Path
import numpy as np, pandas as pd

CODE, ROOT, PKG, SWPKG, OUT = (Path(a) for a in sys.argv[1:6]); NREAL = int(sys.argv[6]) if len(sys.argv) > 6 else 5
OUT.mkdir(parents=True, exist_ok=True); os.environ["BC2_ROOT"] = str(ROOT)
sys.path.insert(0, str(CODE)); sys.path.insert(0, str(ROOT / "ekf_export"))
import load                                   # bag(), wmm(), txn() of the measurement code
from still import still_flags                 # standstill flag of the measurement code

# ---------- filter source, verbatim ----------
t2 = (CODE / "ekf_v2.py").read_text()
SRC0 = t2[t2.index("def run_ekf2("): t2.index("    return per,ex,trace\n") + len("    return per,ex,trace\n")]
v5 = (CODE / "v5common.py").read_text(); ns = {"SRC0": SRC0}
exec(v5[v5.index("src=inspect.getsource(ekf_v2.run_ekf2)"): v5.index("exec(src)")].replace("inspect.getsource(ekf_v2.run_ekf2)", "SRC0"), ns)
rs = (CODE / "rs" / "common_rs.py").read_text(); ns["V"] = type("V", (), {"src": ns["src"]})
exec(rs[rs.index("src=V.src.replace("): rs.index("exec(src,V.__dict__)")], ns); SRC = ns["src"]
em = (CODE / "ekf_meas.py").read_text(); INP = em[em.index("def inputs(run):"): em.index("def run_ekf(")]
gi = dict(np=np, pd=pd, bag=load.bag, wmm=load.wmm); exec(INP, gi); inputs = gi["inputs"]

def zidx(dx):
    a = np.abs(dx); return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))
def wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi
DYB = np.array([0.15, 0.35])
def dyfac(dy, fac): return fac[np.searchsorted(DYB, np.abs(dy))]
H = 1.568; GATE = 10.83; SEEDS = list(range(10, 30))
REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462

def make_filter(AXd, AYd):
    G = dict(np=np, pd=pd, SEEDS=SEEDS, GATE=GATE, zidx=zidx, wrap=wrap, AXd=AXd, AYd=AYd, dyfac=dyfac, DYB=DYB); exec(SRC, G); return G["run_ekf5f"]

class StModel:
    """Model.hs (model.py) and Model4('elev').hr (run_v4.py) on a station table with columns dx, dy, r_med and three s coefficients."""
    def __init__(s, T, cols, AXd, AYd):
        s.AX, s.AY = AXd, AYd; s.dx = T.dx.values; s.C0, s.A, s.B = (T[c].values for c in cols)
        s.dC0, s.dA, s.dB = (np.gradient(v, s.dx) for v in (s.C0, s.A, s.B))
        rho = np.sqrt(T.dx ** 2 + T.dy ** 2); d = np.sqrt(rho ** 2 + H ** 2); s.c = np.linalg.lstsq(np.c_[np.ones(len(d)), rho / d], T.r_med - d, rcond=None)[0]
    def hs(s, x, psi):
        d = x - s.AX; dc = np.clip(d, s.dx[0], s.dx[-1]); inr = (d > s.dx[0]) & (d < s.dx[-1])
        c2, s2 = np.cos(2 * psi), np.sin(2 * psi); a, b = np.interp(dc, s.dx, s.A), np.interp(dc, s.dx, s.B)
        hx = np.interp(dc, s.dx, s.dC0) + np.interp(dc, s.dx, s.dA) * c2 + np.interp(dc, s.dx, s.dB) * s2
        return np.interp(dc, s.dx, s.C0) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2
    def hr(s, x, y):
        dx, dy = x - s.AX, y - s.AY; d = np.sqrt(dx ** 2 + dy ** 2 + H ** 2); rho = np.hypot(dx, dy)
        b0, b1 = s.c; v = d + b0 + b1 * rho / d; g = b1 * (1 / (rho + 1e-9) / d - rho / d ** 3)
        return v, dx / d + g * dx, dy / d + g * dy

# ---------- measured model (as the measurement branch: M5, elevation range bias) ----------
MO = CODE / "out"
AXm, AYm = 5.3586 - REAR0, 0.0156 - LAT0
STm = pd.read_csv(MO / "station_model.csv").sort_values("dx").reset_index(drop=True)
Mm = {k: StModel(STm, c, AXm, AYm) for k, c in {"M5": ("e0", "ea", "eb"), "M4": ("c0", "a", "b")}.items()}
Z = pd.read_csv(MO / "zone_table.csv"); ZSm = {k: Z[Z.model == k].R_ss.values for k in ("M4", "M5")}
RRm = np.array([0.127, 0.165, 0.211]) ** 2          # LOSO range residual by zone, elevation model (out/range_geometry_v4.csv)
DYF = np.array([1.0, 1.68, 1.27]); KAP_ALL = 7.309; KAP_RUN = {"B": 8.3, "C2": 6.3}
SIG_SP, SIG_RP = 0.0906, 0.0877
print("measured elev range bias b0,b1:", Mm["M5"].c.round(4), "(README: 0.843, 0.305)")

# ---------- RT observations and RT station model ----------
C = 299792458.0
fq = np.load(PKG / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF; dtau = 1 / (NP * (fq[1] - fq[0])); win = np.hanning(NF)
def fp_obs(Hf):
    cir = np.fft.ifft(Hf[:, :, :, 0] * win[None, :, None], n=NP, axis=1); P = np.abs(cir) ** 2
    A = np.sqrt(P[:, :, 0] + P[:, :, 1]); idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
    PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
    return (PB - PA) / (PA + PB), idx * dtau * C
AXr, AYr = 5.3564 - REAR0, 0.0 - LAT0
s, r = fp_obs(np.load(SWPKG / "CENTERLINE_STATION_SWEEP" / "H_full.npy")); SW = pd.read_csv(SWPKG / "CENTERLINE_STATION_SWEEP" / "RF_MEASUREMENTS.csv")
SW["s_fp"], SW["r_fp"] = s[SW.pose_id.values], r[SW.pose_id.values]; SW = SW[SW.rf_usable == 1].copy()
SW["xd"], SW["yd"] = SW.x_m - REAR0, SW.y_m - LAT0; SW["dx"], SW["dy"] = SW.xd - AXr, SW.yd - AYr
st = []
for sid, g in SW.groupby("station_id"):
    p = np.deg2rad(g.yaw_deg.values); c = np.linalg.lstsq(np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)], g.s_fp.values, rcond=None)[0]
    st.append(dict(station_id=sid, dx=g.dx.mean(), dy=g.dy.mean(), n=len(g), c0=c[0], a=c[1], b=c[2], r_med=np.median(g.r_fp)))
STr = pd.DataFrame(st); STr = STr[(STr.n >= 12) & ~STr.station_id.str.contains("superseded")].sort_values("dx").reset_index(drop=True)
Mr = StModel(STr, ("c0", "a", "b"), AXr, AYr)
es, er = [], []
for i, q in STr.iterrows():
    Mi = StModel(STr.drop(i).reset_index(drop=True), ("c0", "a", "b"), AXr, AYr); g = SW[SW.station_id == q.station_id]
    es += list(zip(g.dx, g.s_fp.values - Mi.hs(g.xd.values, np.deg2rad(g.yaw_deg.values))[0])); er += list(zip(g.dx, g.r_fp.values - Mi.hr(g.xd.values, g.yd.values)[0]))
Ls, Lr = (pd.DataFrame(v, columns=["dx", "e"]).assign(z=lambda q: zidx(q.dx)) for v in (es, er))
zs = Ls.groupby("z").e.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values; zr = Lr.groupby("z").e.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
ZSr, RRr = zs ** 2 + SIG_SP ** 2, zr ** 2 + SIG_RP ** 2
print("RT station model: stations", len(STr), "| LOSO s", zs.round(4), "range", zr.round(4), "| R_ss", ZSr.round(4), "R_rr", RRr.round(4), "| elev bias", Mr.c.round(4))

Fm, Fr = make_filter(AXm, AYm), make_filter(AXr, AYr)
STARTS = pd.read_csv(CODE / "short_routes" / "route_start_times.csv").set_index("run")
REF = pd.read_csv(MO / "ekf_rs_summary.csv")
rows, match = [], []; t00 = time.time()
for run in ["B", "C2"]:
    U = inputs(run); U = U.assign(still=still_flags(run, len(U), U.ds.values))
    X = load.txn(run); X = X[X.ok == True].copy().reset_index(drop=True)
    Pk = pd.read_csv(PKG / run / "RF_MEASUREMENTS.csv"); assert (Pk.txn.values == X.txn.values).all()
    Tr = pd.DataFrame(dict(t=Pk.t_mono_s.values, x=Pk.x_map_m.values - REAR0, y=Pk.y_map_m.values - LAT0, yaw=np.unwrap(np.deg2rad(Pk.yaw_deg.values))))
    print(run, "txn time vs package |dt| max", np.abs(X.t.values - Pk.t_mono_s.values).max().round(6), "| U rate Hz", round(1 / np.median(np.diff(U.t)), 1), "| still share", U.still.mean().round(3))
    s_rt, r_rt = fp_obs(np.load(PKG / run / "H_full.npy")); s_rt, r_rt = s_rt[Pk.pose_id.values], r_rt[Pk.pose_id.values]
    # pose-matched comparison at truth pose
    hm = Mm["M5"].hs(Tr.x.values, Tr.yaw.values)[0]; hr_ = Mr.hs(Tr.x.values, Tr.yaw.values)[0]; em_, er_ = X.s.values - hm, s_rt - hr_
    zz = zidx(Tr.x.values - AXm); ok = np.isfinite(em_)
    for zname, k in [("all", ok), ("near", ok & (zz == 0)), ("mid", ok & (zz == 1)), ("far", ok & (zz == 2))]:
        match.append(dict(run=run, zone=zname, n=int(k.sum()), corr_s_meas_vs_s_rt=np.corrcoef(X.s.values[k], s_rt[k])[0, 1], rms_s_meas_minus_s_rt=np.sqrt(np.mean((X.s.values[k] - s_rt[k]) ** 2)),
                          resid_rms_meas=np.sqrt(np.mean(em_[k] ** 2)), resid_rms_rt=np.sqrt(np.mean(er_[k] ** 2)), corr_resid=np.corrcoef(em_[k], er_[k])[0, 1],
                          lag1_meas=np.corrcoef(em_[k][:-1], em_[k][1:])[0, 1], lag1_rt=np.corrcoef(er_[k][:-1], er_[k][1:])[0, 1]))
    Xm = X.copy(); Xm.loc[Xm.pair_leg != "A", "range_direct_m"] = np.nan
    t1 = min(X.t.max(), Tr.t.max()); starts = {"P01": max(X.t.min(), Tr.t.min()) - 0.5, "R2": float(STARTS.r2_mono[run])}
    def go(F, Xo, model, rss, rrr, arm, a, kap, zupt, far=False):
        per, ex, tr, (tt, eh) = F(U=U, X=Xo, Tr=Tr, model=model, arm=arm, t0=a, t1=t1, rss=rss, rrr=rrr, dyf=DYF, variant="A", kappa_s=kap, zupt=zupt, s_far_off=far)
        l60 = (tt - tt[0]) > (tt[-1] - tt[0] - 60)
        return dict(duration_s=tt[-1] - tt[0], head_rmse_deg=per.head_rmse.median(), last60_rmse_deg=np.median(np.sqrt((eh[l60] ** 2).mean(0))), xy_rmse_cm=100 * per.xy_rmse.median(),
                    mirror_seeds=int(per.mirror.sum()), nees3=per.nees3.median(), nis_s=ex.get("nis_s"), nis_r=ex.get("nis_r"))
    CFG = {"v5 (kappa_s 7.31, ZUPT)": dict(kap=KAP_ALL, zupt=True), "v4 as in the interim PDF (kappa_s per run, no ZUPT)": dict(kap=KAP_RUN[run], zupt=False)}
    for cfg, kw in CFG.items():
        for basis, a in starts.items():
            if cfg.startswith("v4") and basis == "R2": continue
            for arm in ["H0", "H1", "H2"]:
                mk = "M5" if (cfg.startswith("v5") or run == "B") else "M4"      # interim PDF: B M5, C2 M4
                rows.append(dict(run=run, data="MEAS", config=cfg, basis=basis, arm=arm, model=mk, real=0, **go(Fm, Xm, Mm[mk], ZSm[mk], RRm, arm, a, **kw)))
                for rr in range(NREAL if arm != "H0" else 1):
                    g = np.random.default_rng(2000 + rr); Xr = Xm.copy()
                    Xr["s"] = s_rt + g.normal(0, SIG_SP, len(Xr)); Xr["range_direct_m"] = np.where(Xm.range_direct_m.notna(), r_rt + g.normal(0, SIG_RP, len(Xr)), np.nan)
                    rows.append(dict(run=run, data="RT", config=cfg, basis=basis, arm=arm, model="M4 (RT sweep)", real=rr, **go(Fr, Xr, Mr, ZSr, RRr, arm, a, **kw)))
            print(run, cfg, basis, "done", round(time.time() - t00), "s", flush=True)
    # RT without added packet noise (v5, R2)
    Xr = Xm.copy(); Xr["s"] = s_rt; Xr["range_direct_m"] = np.where(Xm.range_direct_m.notna(), r_rt, np.nan)
    rows.append(dict(run=run, data="RT no packet noise", config="v5 (kappa_s 7.31, ZUPT)", basis="R2", arm="H2", model="M4 (RT sweep)", real=0, **go(Fr, Xr, Mr, ZSr, RRr, "H2", starts["R2"], kap=KAP_ALL, zupt=True)))
D = pd.DataFrame(rows); D.round(4).to_csv(OUT / "meastraj_filter_runs.csv", index=False)
S = D.groupby(["run", "data", "config", "basis", "arm", "model"], sort=False).agg(n_real=("real", "size"), duration_s=("duration_s", "first"), head_rmse_deg=("head_rmse_deg", "median"), head_min=("head_rmse_deg", "min"),
      head_max=("head_rmse_deg", "max"), last60_rmse_deg=("last60_rmse_deg", "median"), xy_rmse_cm=("xy_rmse_cm", "median"), mirror_seeds=("mirror_seeds", "max"), nees3=("nees3", "median"),
      nis_s=("nis_s", "median"), nis_r=("nis_r", "median")).reset_index()
S.round(3).to_csv(OUT / "meastraj_filter_summary.csv", index=False); pd.DataFrame(match).round(4).to_csv(OUT / "meastraj_pose_matched_s.csv", index=False)
print(S.drop(columns=["model", "nis_r"]).round(2).to_string())
print(pd.DataFrame(match).round(3).to_string())
print("\nvalidation against out/ekf_rs_summary.csv (same filter, measured data):")
for run in ["B", "C2"]:
    for basis in ["P01", "R2"]:
        for arm in ["H0", "H1", "H2"]:
            a = S[(S.run == run) & (S.data == "MEAS") & S.config.str.startswith("v5") & (S.basis == basis) & (S.arm == arm)].iloc[0]; b = REF[(REF.run == run) & (REF.basis == basis) & (REF.arm == arm)].iloc[0]
            print(f"  {run:3s} {basis} {arm}: here {a.head_rmse_deg:6.2f} deg {a.xy_rmse_cm:6.1f} cm | branch {b.head_rmse_deg:6.2f} deg {b.xy_rmse_cm:6.1f} cm")
