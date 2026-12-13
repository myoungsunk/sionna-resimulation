"""X1: F6 corridor RT data through the measured-data EKF code (run_ekf2 + v5common + rs/common_rs patches, i.e. run_ekf5f).

The filter source is taken verbatim from the measurement branch (ekf_v2.py, patched by the replace chains in v5common.py and
rs/common_rs.py). Only the data interface is adapted:
  - one line, dpm = mean of two gyro samples * dt  ->  dpm = uw[k] * dt (the RT 'gyro' is given as the mean rate over the step);
  - the model object is an RT version of Model / Model4('elev') (same formulas, RT station table);
  - gyro, wheel and packet noise are generated here as in swbc_ekf_rss_verify.py (bias N(0, 0.01 deg/s), ARW by condition,
    wheel 1 %, s 0.12, range 0.07 m), one realisation per run; the filter itself injects nothing.
Filter settings are the measured-data ones: ARW 0.08, scale 1 %, bias sigma0 0.03 deg/s, range-bias state, kappa_s 7.309,
|dy| factor (1, 1.68, 1.27), elevation range bias, NIS gate 10.83, 20 initial-condition seeds.
usage: python x1_rt_in_meas_code.py <RT package> <measurement code dir> <eq5 station_fits.csv> <out dir> [n_real]
"""
import re, sys, time
from pathlib import Path
import numpy as np, pandas as pd

PK, CODE, FITS, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
NREAL = int(sys.argv[5]) if len(sys.argv) > 5 else 5
OUT.mkdir(parents=True, exist_ok=True)
C = 299792458.0
AXd, AYd, H = 5.3564, 0.0, 1.8 - 0.232
SIG_SP, SIG_RP, GATE, SEEDS = 0.12, 0.07, 10.83, list(range(10, 30))
KAPPA, DYF = 7.309, np.array([1.0, 1.68, 1.27])
ROUTES = {"A1": "A1/REPEAT", "A2": "A2/REPEAT", "B": "B", "C": "C", "C2": "C2", "D": "D"}
CONDS = {"B0": 0.015, "L2_GYRO_ARW": 0.060}

# ---------- filter source, verbatim from the measurement branch ----------
t2 = (CODE / "ekf_v2.py").read_text()
SRC0 = t2[t2.index("def run_ekf2("): t2.index("    return per,ex,trace\n") + len("    return per,ex,trace\n")]
v5 = (CODE / "v5common.py").read_text()
chain = v5[v5.index("src=inspect.getsource(ekf_v2.run_ekf2)"): v5.index("exec(src)")]
ns = {"SRC0": SRC0}
exec(chain.replace("inspect.getsource(ekf_v2.run_ekf2)", "SRC0"), ns)          # run_ekf5 (initial heading, ZUPT hook)
rs = (CODE / "rs" / "common_rs.py").read_text()
chain2 = rs[rs.index("src=V.src.replace("): rs.index("exec(src,V.__dict__)")]
ns["V"] = type("V", (), {"src": ns["src"]})
exec(chain2, ns)                                                                 # run_ekf5f (s_far_off)
src = ns["src"]
old = "dpm=0.5*(uw[k]+uw[k-1])*dt"
assert src.count(old) == 1
src = src.replace(old, "dpm=uw[k]*dt")
(OUT / "run_ekf5f_source_used.py").write_text(src)


def zidx(dx):
    a = np.abs(dx); return np.where(a < 0.8, 0, np.where(a < 2.0, 1, 2))
def wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi
DYB = np.array([0.15, 0.35])
def dyfac(dy, fac): return fac[np.searchsorted(DYB, np.abs(dy))]
G = dict(np=np, pd=pd, SEEDS=SEEDS, GATE=GATE, zidx=zidx, wrap=wrap, AXd=AXd, AYd=AYd, dyfac=dyfac, DYB=DYB)
exec(src, G); run_ekf5f = G["run_ekf5f"]

# ---------- RT observations (first-path rule of swbc_ekf_rss_verify.py) ----------
fq = np.load(PK / "frequencies_hz.npy"); NF = len(fq); NP = 4 * NF
dtau = 1 / (NP * (fq[1] - fq[0])); win = np.hanning(NF)
def fp_obs(Hf):
    cir = np.fft.ifft(Hf[:, :, :, 0] * win[None, :, None], n=NP, axis=1); P = np.abs(cir) ** 2
    A = np.sqrt(P[:, :, 0] + P[:, :, 1]); idx = np.argmax(A >= 0.3 * A.max(1, keepdims=True), 1)
    PA, PB = P[np.arange(len(P)), idx, 0], P[np.arange(len(P)), idx, 1]
    return (PB - PA) / (PA + PB), idx * dtau * C
OBS = {}
for key, fd in {"SWEEP": "CENTERLINE_STATION_SWEEP", **ROUTES}.items():
    s, r = fp_obs(np.load(PK / fd / "H_full.npy")); R = pd.read_csv(PK / fd / "RF_MEASUREMENTS.csv")
    R["s_fp"], R["r_fp"] = s[R.pose_id.values], r[R.pose_id.values]; OBS[key] = R

# ---------- station table from the RT centre-line sweep ----------
SW = OBS["SWEEP"]; SW = SW[SW.rf_usable == 1].copy(); SW["dx"] = SW.x_m - AXd; SW["dy"] = SW.y_m - AYd
SW["rho"] = np.hypot(SW.dx, SW.dy); SW["d"] = np.sqrt(SW.rho ** 2 + H ** 2)
st = []
for sid, g in SW.groupby("station_id"):
    p = np.deg2rad(g.yaw_deg.values); X = np.c_[np.ones(len(p)), np.cos(2 * p), np.sin(2 * p)]
    c = np.linalg.lstsq(X, g.s_fp.values, rcond=None)[0]
    st.append(dict(station_id=sid, dx=g.dx.mean(), dy=g.dy.mean(), n=len(g), c0=c[0], a=c[1], b=c[2], r_med=np.median(g.r_fp), rho=g.rho.mean(), d=g.d.mean()))
ST = pd.DataFrame(st); ST = ST[(ST.n >= 12) & ~ST.station_id.str.contains("superseded")].sort_values("dx").reset_index(drop=True)
F = pd.read_csv(FITS); F = F[F.source == "sim"].copy()
sid_col = "station_id" if "station_id" in F.columns else "station"
F["sid"] = F[sid_col].astype(str).str.extract(r"(P\d{3})$")[0] if sid_col == "station" else F[sid_col]
M5OK = False
try:   # eq.(5) coefficients (M5), matched to the station table by nearest dx
    dxc = "dx_m" if "dx_m" in F.columns else "dx"
    j = [int(np.argmin(np.abs(F[dxc].values - v))) for v in ST.dx.values]
    assert np.max(np.abs(F[dxc].values[j] - ST.dx.values)) < 0.02
    pe = np.deg2rad(F.eq5_psi0_deg.values[j]); ST["e0"] = F.eq5_s0.values[j]; ST["ea"] = F.eq5_eta.values[j] * np.cos(2 * pe); ST["eb"] = F.eq5_eta.values[j] * np.sin(2 * pe)
    M5OK = bool(np.isfinite(ST[["e0", "ea", "eb"]].values).all())
except Exception as ex:
    print("M5 table not built:", repr(ex))
KIND = "M5" if M5OK else "M4"
if M5OK: print("M5 vs M4 coefficient max abs diff:", np.abs(ST[["e0", "ea", "eb"]].values - ST[["c0", "a", "b"]].values).max().round(4))


class RTModel:
    """Model.hs of model.py and Model4('elev').hr of run_v4.py, on the RT station table."""
    def __init__(s, T, kind):
        s.dx = T.dx.values; cols = {"M4": ("c0", "a", "b"), "M5": ("e0", "ea", "eb")}[kind]
        s.C0, s.A, s.B = (T[c].values for c in cols); s.dC0, s.dA, s.dB = (np.gradient(v, s.dx) for v in (s.C0, s.A, s.B))
        s.c = np.linalg.lstsq(np.c_[np.ones(len(T)), T.rho / T.d], T.r_med - T.d, rcond=None)[0]
    def hs(s, x, psi):
        d = x - AXd; dc = np.clip(d, s.dx[0], s.dx[-1]); inr = (d > s.dx[0]) & (d < s.dx[-1])
        c2, s2 = np.cos(2 * psi), np.sin(2 * psi); a, b = np.interp(dc, s.dx, s.A), np.interp(dc, s.dx, s.B)
        hx = np.interp(dc, s.dx, s.dC0) + np.interp(dc, s.dx, s.dA) * c2 + np.interp(dc, s.dx, s.dB) * s2
        return np.interp(dc, s.dx, s.C0) + a * c2 + b * s2, np.where(inr, hx, 0.0), -2 * a * s2 + 2 * b * c2
    def hr(s, x, y):
        dx, dy = x - AXd, y - AYd; d = np.sqrt(dx ** 2 + dy ** 2 + H ** 2); rho = np.hypot(dx, dy)
        b0, b1 = s.c; v = d + b0 + b1 * rho / d; g = b1 * (1 / (rho + 1e-9) / d - rho / d ** 3)
        return v, dx / d + g * dx, dy / d + g * dy


es, er = [], []
for i, r in ST.iterrows():   # leave-one-station-out residuals, as model.loso / run_v4.rrr4
    Mi = RTModel(ST.drop(i).reset_index(drop=True), KIND); g = SW[SW.station_id == r.station_id]
    es += list(zip(g.dx, g.s_fp.values - Mi.hs(g.x_m.values, np.deg2rad(g.yaw_deg.values))[0]))
    er += list(zip(g.dx, g.r_fp.values - Mi.hr(g.x_m.values, g.y_m.values)[0]))
Ls, Lr = (pd.DataFrame(v, columns=["dx", "e"]).assign(z=lambda q: zidx(q.dx)) for v in (es, er))
zs = Ls.groupby("z").e.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
zr = Lr.groupby("z").e.apply(lambda v: np.sqrt(np.mean(v ** 2))).reindex([0, 1, 2]).values
RSS = zs ** 2 + SIG_SP ** 2; RRR = zr ** 2 + SIG_RP ** 2
MODEL = RTModel(ST, KIND)
print("model", KIND, "| stations", len(ST), "| elev range bias b0,b1", MODEL.c.round(4), "| LOSO s", zs.round(4), "r", zr.round(4), "| R_ss", RSS.round(4), "R_rr", RRR.round(4))
pd.DataFrame(dict(zone=["near", "mid", "far"], loso_s_rms=zs, loso_r_rms=zr, R_ss=RSS, R_rr=RRR)).round(6).to_csv(OUT / "x1_zone_table.csv", index=False)


def make_inputs(R, arw_deg, seed):
    """one noise realisation of DR inputs and observations, generated as in swbc_ekf_rss_verify.run_route"""
    R = R.sort_values("sequence_index").reset_index(drop=True); g = np.random.default_rng(seed)
    x, y, p, t = R.x_m.values, R.y_m.values, np.unwrap(np.deg2rad(R.yaw_deg.values)), R.time_s.values.astype(float)
    dt = np.maximum(np.diff(t), 1e-3); dpsi = np.diff(p); pm = p[:-1] + dpsi / 2
    ds = np.diff(x) * np.cos(pm) + np.diff(y) * np.sin(pm)
    bias = g.normal(0, np.deg2rad(0.01)); ARW = np.deg2rad(arw_deg)
    wz = np.r_[0.0, (dpsi + bias * dt + g.normal(0, ARW * np.sqrt(dt))) / dt]; dsm = np.r_[0.0, ds * (1 + g.normal(0, 0.01, len(ds)))]
    U = pd.DataFrame(dict(t=t, wz=wz, ds=dsm))
    X = pd.DataFrame(dict(t=t, s=R.s_fp.values + g.normal(0, SIG_SP, len(R)), range_direct_m=R.r_fp.values + g.normal(0, SIG_RP, len(R)), pair_leg="A", ok=True)).iloc[1:].reset_index(drop=True)
    Tr = pd.DataFrame(dict(t=t, x=x, y=y, yaw=p))
    return U, X, Tr, R


def r2_index(R, route):
    """first row of the route proper (after the entry from P01), from the plan's phase / step columns; None if not identifiable"""
    return None


ARMS = {"H0": ("H0", False), "H1": ("H1", False), "H2": ("H2", False), "H2-F": ("H2", True)}
VAR = {"meas settings (kappa_s 7.31, dy factor)": (KAPPA, DYF), "kappa_s 1, no dy factor": (1.0, np.ones(3))}
rows = []; t00 = time.time()
for cn, arw in CONDS.items():
    for rt in ROUTES:
        for rr in range(NREAL):
            U, X, Tr, R = make_inputs(OBS[rt], arw, 1000 + rr)
            for vn, (kap, dyf) in VAR.items():
                for an, (arm, far) in ARMS.items():
                    if vn != list(VAR)[0] and an in ("H0", "H1", "H2-F"): continue
                    per, ex, tr, (tt, eh) = run_ekf5f(U=U, X=X, Tr=Tr, model=MODEL, arm=arm, t0=U.t.iloc[0], t1=U.t.iloc[-1], rss=RSS, rrr=RRR, dyf=dyf,
                                                      variant="A", kappa_s=kap, zupt=False, s_far_off=far)
                    l60 = (tt - tt[0]) > (tt[-1] - tt[0] - 60)
                    rows.append(dict(cond=cn, route=rt, real=rr, variant=vn, arm=an, duration_s=tt[-1] - tt[0], n=len(tt), head_rmse_deg=per.head_rmse.median(),
                                     last60_rmse_deg=np.median(np.sqrt((eh[l60] ** 2).mean(0))), xy_rmse_cm=100 * per.xy_rmse.median(), nees3=per.nees3.median(),
                                     mirror_seeds=int(per.mirror.sum()), nis_s=ex.get("nis_s"), nis_r=ex.get("nis_r")))
        print(cn, rt, "done", round(time.time() - t00), "s", flush=True)
D = pd.DataFrame(rows); D.round(4).to_csv(OUT / "x1_rt_in_meas_code_runs.csv", index=False)
S = D.groupby(["cond", "route", "variant", "arm"]).agg(n_real=("real", "size"), duration_s=("duration_s", "first"), head_rmse_deg=("head_rmse_deg", "median"), head_min=("head_rmse_deg", "min"),
      head_max=("head_rmse_deg", "max"), last60_rmse_deg=("last60_rmse_deg", "median"), xy_rmse_cm=("xy_rmse_cm", "median"), nees3=("nees3", "median"), mirror_seeds=("mirror_seeds", "sum"),
      nis_s=("nis_s", "median"), nis_r=("nis_r", "median")).reset_index()
S.round(3).to_csv(OUT / "x1_rt_in_meas_code_summary.csv", index=False)
print(S[S.cond == "B0"].round(2).to_string())
