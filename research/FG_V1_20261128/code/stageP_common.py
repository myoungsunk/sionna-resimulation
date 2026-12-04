"""Stage P (2026-12-04, exploratory, not preregistered): reference observation model h for s rebuilt from a patch-antenna
structure and from station sweeps (SWB), and the split of s - h into model error, multipath leaked into the fit, and packet
multipath.  Shared data loading, geometry and models.  Scripts: stageP_ffd_structure.py, stageP_simple_fit.py,
stageP_patch_fit.py.  Summary: results/stageP/STAGEP_SUMMARY.md.

Data
  SWEEP_FEATURES.csv.gz        200 stations (5 lines y = 0, +-0.30, +-0.45; x = 1.2 .. 18.75 step 0.45) x 36 yaw; s_fp, e_s
  OBSERVATION_FEATURES.csv.gz  N1-N6 packets; truth pose, s_fp, range_m
  results/corr_check/N_HFFD.csv.gz   h_s = h_FFD(truth)
  native/LP_plus45_bank.npz, LP_minus45_bank.npz   antenna FFD (257 f x 181 theta x 361 phi); untracked local copies of the
      repository-root LFS objects LP_plus45_bank.npz (oid b29ae471...) and LP_minus45_bank.npz (oid 39729fe9...)
Conventions (qclean_uwb/scenarios/corridor.py, FFD_P0P3_20261016/source_model.py)
  anchor (10, 0, 2.65), rotation diag(1, -1, -1), boresight -z, TX = LP_plus45 bank; tag Rz(yaw), boresight +z, z 0.45,
  RX ports LP_plus45 / LP_minus45 (same antenna file as the anchor); s = (P+45 - P-45) / (P+45 + P-45) at the native30 FP tap
  of the Hann-windowed 1028-point CIR.  Late first-path rows (sweep e_r > 1 m, N range_m - h_r > 1 m) are left out.
"""
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
REPO = HERE.parents[2]
P1 = REPO / "research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8"
F = {"sweep": P1 / "step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz",
     "obs": P1 / "lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz",
     "hffd": BASE / "results/corr_check/N_HFFD.csv.gz"}
BANKS = {nm: BASE / f"native/{nm}_bank.npz" for nm in ("LP_plus45", "LP_minus45")}
OUT = BASE / "results/stageP"
AX, AY, AZ, TZ = 10.0, 0.0, 2.65, 0.45
DZ = AZ - TZ
BINS = [0, 1.5, 3, 6, np.inf]
LAB = ["0-1.5", "1.5-3", "3-6", "6+"]
RA = np.diag([1.0, -1.0, -1.0])
NF, NT = 257, 1028
WIN = np.hanning(NF)
C0 = 299792458.0
DF = 1.95e6
FREQ = 6250.4e6 + DF * np.arange(NF)
DT = 1e9 / (NT * DF)                                  # ns per tap


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def binof(rho):
    return pd.cut(np.asarray(rho, float), BINS, right=False, labels=LAB).astype(str)


def rms_by_bin(e, rb):
    g = pd.Series(np.asarray(e, float) ** 2).groupby(np.asarray(rb)).mean()
    return {b: float(np.sqrt(g[b])) for b in LAB if b in g.index}


def mean_by_bin(e, rb):
    g = pd.Series(np.asarray(e, float)).groupby(np.asarray(rb)).mean()
    return {b: float(g[b]) for b in LAB if b in g.index}


def load():
    sw = pd.read_csv(F["sweep"])
    sw = sw[sw.valid].copy()
    sw["late"] = sw.e_r > 1.0
    sw["h_ffd"] = sw.s_fp - sw.e_s
    sw["yaw_rad"] = np.radians(sw.yaw_deg)
    sw["rho"] = np.hypot(sw.x_eval - AX, sw.y_eval - AY)
    sw["rb"] = binof(sw.rho)
    n = pd.read_csv(F["obs"])[["route", "pose_id", "t", "x_eval", "y_eval", "yaw_eval_rad", "s_fp", "range_m"]]
    n = n.merge(pd.read_csv(F["hffd"]), on=["route", "pose_id"], validate="one_to_one")
    assert len(n) == 6389
    n["late"] = (n.range_m - n.h_r) > 1.0
    n["e_s"] = n.s_fp - n.h_s
    n["rho"] = np.hypot(n.x_eval - AX, n.y_eval - AY)
    n["rb"] = binof(n.rho)
    return sw, n


def station_sets(sw):
    ok = sw[~sw.late]
    centre = ok[ok.y_eval.abs() < 1e-9]
    k18p = centre[(centre.x_eval >= 10.2 - 1e-9) & (centre.x_eval <= 17.85 + 1e-9)]
    assert k18p.x_eval.nunique() == 18 and centre.x_eval.nunique() == 40
    return {"K18p": k18p, "K40": centre, "ALL200": ok}


# ---------------------------------------------------------------- simple linear models (yaw harmonics x elevation [x azimuth])
def basis(psi, orders):
    cols = [np.ones_like(psi)]
    for m in orders:
        cols += [np.cos(m * psi), np.sin(m * psi)]
    return np.stack(cols, -1)


def sin_eps(rho):
    return DZ / np.hypot(DZ, rho)


def beta(x, y):                                       # azimuth tag -> anchor (world)
    return np.arctan2(AY - np.asarray(y, float), AX - np.asarray(x, float))


def design(x, y, psi, orders, bterms, deg=3):
    """columns = poly(sin eps, deg) x [1, cos m beta, sin m beta for m <= bterms] x yaw basis; psi = world yaw (M-a)"""
    V = np.vander(sin_eps(np.hypot(np.asarray(x, float) - AX, np.asarray(y, float) - AY)), deg + 1, increasing=True)
    b = beta(x, y)
    W = [np.ones_like(b)]
    for m in range(1, bterms + 1):
        W += [np.cos(m * b), np.sin(m * b)]
    W = np.stack(W, 1)
    B = basis(np.asarray(psi, float), orders)
    return np.einsum("nv,nw,nb->nvwb", V, W, B).reshape(len(V), -1)


class Linear:
    """Model A (bterms = 0) or B (bterms = 2): one global least-squares fit over all rows of the given stations"""
    def __init__(self, st, target, orders, bterms, deg=3):
        self.orders, self.bterms, self.deg = orders, bterms, deg
        X = design(st.x_eval, st.y_eval, st.yaw_rad, orders, bterms, deg)
        self.p = np.linalg.lstsq(X, st[target].to_numpy(), rcond=None)[0]
        self.npar = X.shape[1]

    def predict(self, x, y, psi):
        return design(x, y, psi, self.orders, self.bterms, self.deg) @ self.p


class Grid:
    """Model C (map-like): per-station yaw-harmonic coefficients, bilinear in (x, y) over the station grid"""
    def __init__(self, st, target, orders):
        from scipy.interpolate import RegularGridInterpolator
        self.orders = orders
        xs = np.sort(st.x_eval.unique()); ys = np.sort(st.y_eval.unique()); nc = 1 + 2 * len(orders)
        K = np.full((len(xs), len(ys), nc), np.nan)
        for (x, y), g in st.groupby(["x_eval", "y_eval"]):
            B = basis(g.yaw_rad.to_numpy(), orders)
            K[np.searchsorted(xs, x), np.searchsorted(ys, y)] = np.linalg.lstsq(B, g[target].to_numpy(), rcond=None)[0]
        for j in range(nc):
            kk = K[:, :, j]; m = np.isnan(kk)
            if m.any():
                kk[m] = pd.DataFrame(kk).interpolate(axis=0, limit_direction="both").to_numpy()[m]
        self.xs, self.ys = xs, ys
        self.it = RegularGridInterpolator((xs, ys), K, bounds_error=False, fill_value=None)
        self.npar = K.size

    def predict(self, x, y, psi):
        q = np.stack([np.clip(np.asarray(x, float), self.xs[0], self.xs[-1]), np.clip(np.asarray(y, float), self.ys[0], self.ys[-1])], 1)
        return np.sum(self.it(q) * basis(np.asarray(psi, float), self.orders), 1)


class StationPoly:
    """VERIFY-LOS E1 form: per-station yaw harmonics, coefficients = polynomial in sin(eps) (no azimuth)"""
    def __init__(self, st, target, orders, deg=3):
        self.orders, self.deg = orders, deg
        rows = []
        for (x, y), g in st.groupby(["x_eval", "y_eval"]):
            B = basis(g.yaw_rad.to_numpy(), orders)
            rows.append((np.hypot(x - AX, y - AY), np.linalg.lstsq(B, g[target].to_numpy(), rcond=None)[0]))
        rho = np.array([r[0] for r in rows]); K = np.array([r[1] for r in rows])
        self.P = np.linalg.lstsq(np.vander(sin_eps(rho), deg + 1, increasing=True), K, rcond=None)[0]
        self.npar = self.P.size

    def predict(self, x, y, psi):
        V = np.vander(sin_eps(np.hypot(np.asarray(x, float) - AX, np.asarray(y, float) - AY)), self.deg + 1, increasing=True)
        return np.sum((V @ self.P) * basis(np.asarray(psi, float), self.orders), 1)


# ---------------------------------------------------------------- geometry and the parametric wideband patch model
def sph(d):
    th = np.arccos(np.clip(d[:, 2], -1, 1)); ph = np.arctan2(d[:, 1], d[:, 0])
    t = np.stack([np.cos(th) * np.cos(ph), np.cos(th) * np.sin(ph), -np.sin(th)], 1)
    p = np.stack([-np.sin(ph), np.cos(ph), np.zeros_like(ph)], 1)
    return th, ph, t, p


def geo(x, y, yaw):
    """anchor-local and tag-local directions, the four unit-vector dot products (world) and the delay in taps"""
    x = np.asarray(x, float); y = np.asarray(y, float); yaw = np.asarray(yaw, float)
    k = np.stack([x - AX, y - AY, np.full_like(x, TZ - AZ)], 1); dist = np.linalg.norm(k, axis=1); k /= dist[:, None]
    tha, pha, ta, pa = sph(k @ RA); ta = ta @ RA.T; pa = pa @ RA.T
    c, s = np.cos(yaw), np.sin(yaw)
    dlt = np.stack([-(c * k[:, 0] + s * k[:, 1]), -(-s * k[:, 0] + c * k[:, 1]), -k[:, 2]], 1)
    tht, pht, tt, pt = sph(dlt)
    rot = lambda v: np.stack([c * v[:, 0] - s * v[:, 1], s * v[:, 0] + c * v[:, 1], v[:, 2]], 1)
    tt, pt = rot(tt), rot(pt)
    dots = {("t", "t"): np.sum(ta * tt, 1), ("t", "p"): np.sum(ta * pt, 1), ("p", "t"): np.sum(pa * tt, 1), ("p", "p"): np.sum(pa * pt, 1)}
    return dict(tha=tha, pha=pha, tht=tht, pht=pht, dots=dots, D=dist / C0 * 1e9 / DT, n=len(x), dist=dist, k=k, c=c, s=s)


GD = np.arange(-30, 30.0005, 0.001)
GT = (NF / NT) * (np.exp(2j * np.pi * np.outer(GD, np.arange(NF)) / NT) @ WIN)    # CIR of a unit point path vs offset (taps)


def gtab(d):
    x = (d - GD[0]) / 0.001; i = np.clip(np.floor(x).astype(int), 0, len(GD) - 2); a = x - i
    return (1 - a) * GT[i] + a * GT[i + 1]


class PatchModel:
    """Port +45 far field E_c(theta, phi) = sum_m P_{c,m}(u) e^{i m phi}, u = 1 - cos(theta), c in {theta, phi}, P a complex
    polynomial of degree deg; every term has its own delay tau_{c,m} (ns).  Port -45 = mirror image (y -> -y) of port +45;
    the anchor uses the port +45 pattern (same antenna file).  Normalisation: P_{theta,-1}(0) = 1, tau_{theta,-1} = 0.
    s is read as in h_FFD: the two port CIRs are built from the point-path template, native30 FP tap."""
    def __init__(self, mth, mph, deg=2, delays=True):
        self.terms = [("t", m) for m in mth] + [("p", m) for m in mph]
        self.deg, self.delays = deg, delays
        self.ref = self.terms.index(("t", -1))

    def nparam(self):
        nt = len(self.terms)
        return nt * (self.deg + 1) * 2 - 2 + (nt - 1 if self.delays else 0)

    def unpack(self, p):
        nt = len(self.terms); k = 0; C = np.zeros((nt, self.deg + 1), complex); tau = np.zeros(nt)
        for j in range(nt):
            for d in range(self.deg + 1):
                if j == self.ref and d == 0:
                    C[j, d] = 1.0; continue
                C[j, d] = p[k] + 1j * p[k + 1]; k += 2
        if self.delays:
            for j in range(nt):
                if j == self.ref:
                    continue
                tau[j] = p[k]; k += 1
        return C, tau

    def init(self):
        """ideal (cavity, isotropic E/H) +45 port: no FFD information"""
        p = np.zeros(self.nparam()); ideal = {("t", -1): 1.0, ("t", 1): -1j, ("p", 1): 1.0, ("p", -1): -1j}; k = 0
        for j, tm in enumerate(self.terms):
            for d in range(self.deg + 1):
                if j == self.ref and d == 0:
                    continue
                if d == 0:
                    p[k], p[k + 1] = np.real(ideal.get(tm, 0)), np.imag(ideal.get(tm, 0))
                k += 2
        return p

    def comps(self, C, th, ph, mirror=False):
        V = np.vander(1 - np.cos(th), self.deg + 1, increasing=True) @ C.T
        out = np.empty_like(V)
        for j, (c, m) in enumerate(self.terms):
            out[:, j] = V[:, j] * np.exp(1j * m * ph) if not mirror else (1 if c == "t" else -1) * V[:, j] * np.exp(-1j * m * ph)
        return out

    def s(self, p, G, nrel=np.arange(-12, 13)):
        C, tau = self.unpack(p); tau_t = tau / DT
        A = self.comps(C, G["tha"], G["pha"]); frac = G["D"] - np.round(G["D"]); ports = []
        for mir in (False, True):
            T = self.comps(C, G["tht"], G["pht"], mirror=mir); cir = np.zeros((G["n"], len(nrel)), complex)
            for ja, (ca, _) in enumerate(self.terms):
                for jt, (ct, _) in enumerate(self.terms):
                    amp = A[:, ja] * T[:, jt] * G["dots"][(ca, ct)]
                    if np.any(amp):
                        cir += amp[:, None] * gtab(nrel[None, :] - frac[:, None] - tau_t[ja] - tau_t[jt])
            ports.append(cir)
        return s_fp_from_cir(np.stack(ports, -1))


def s_fp_from_cir(cir):
    """native30 FP tap s of an (N, taps, 2) CIR"""
    amp = np.abs(cir); pw = amp ** 2; pk = amp.max(axis=1); port = pk.argmax(axis=1); i = np.arange(len(cir))
    tap = (amp >= .3 * pk[:, None, :]).argmax(axis=1)[i, port]
    q = pw[i, tap]
    return (q[:, 0] - q[:, 1]) / q.sum(1)


def manifest(script, extra_inputs=()):
    import datetime, platform, sys
    ins = {k: sha256(v) for k, v in F.items()}
    for p in extra_inputs:
        ins[Path(p).name] = sha256(p)
    return {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "argv": sys.argv, "python": platform.python_version(),
            "numpy": np.__version__, "pandas": pd.__version__, "code_sha256": {Path(script).name: sha256(script), "stageP_common.py": sha256(__file__)},
            "input_sha256": ins}
