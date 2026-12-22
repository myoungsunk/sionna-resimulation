"""Independent P3 audit recompute: own 30% LE, own harmonic fit. Reuses only the frozen FFD library (pattern_apply) for H synthesis."""
import sys, json
from pathlib import Path
from multiprocessing import Pool
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]; P3 = ROOT / "P3"; REPO = ROOT.parents[1]
sys.path.insert(0, str(P3 / "code/ref")); sys.dont_write_bytecode = True
import pattern_apply as P
FREQ = 6250.4e6 + 1.95e6 * np.arange(257); PSI = np.arange(0, 360, 5.0)
WIN = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(257) / 256)
AROT = np.diag([1.0, -1.0, -1.0])

def banks():
    out = []
    for port in ("LP_plus45", "LP_minus45"):
        with np.load(REPO / f"artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/{port}_bank.npz") as z:
            out.append(P.Bank({k: z[k] for k in z.files}))
    return out

def traces(folder):
    parts = [np.load(f) for f in sorted(Path(folder).glob("shard_*.npz"))]
    for p in parts: assert np.allclose(p["freqs_hz"], FREQ, atol=1e-3, rtol=0)
    t = {k: np.concatenate([p[k] for p in parts]) for k in ("cond", "jones", "tau", "ang")}
    o = np.argsort(t["cond"]); t = {k: v[o] for k, v in t.items()}; t["node"] = parts[0]["node_freq_hz"]; return t

def chan(B, jones, node, tau, ang, yaws_deg):
    """(path, yaw, freq, rxport), TX port 0 (+45) of the anchor."""
    J = P.interp_jones(jones, node, FREQ)                       # (f, n, 3, 3)
    tx = P.field_world(B[0], AROT, ang[0], ang[1])              # (f, n, 3)
    ph = np.exp(-2j * np.pi * FREQ[:, None] * tau[None, :])
    H = np.empty((len(tau), len(yaws_deg), 257, 2), complex)
    for k, y in enumerate(np.deg2rad(yaws_deg)):
        R = np.array([[np.cos(y), -np.sin(y), 0], [np.sin(y), np.cos(y), 0], [0, 0, 1.0]])
        for q in range(2):
            rx = P.field_world(B[q], R, ang[2], ang[3])
            H[:, k, :, q] = (np.einsum("fni,fnij,fnj->fn", rx, J, tx) * ph).T
    return H

def le(H):
    """H (..., 257, 2) -> s (A=RX1, B=RX0), tap. Full 1028-pt IFFT, no truncation."""
    c = np.fft.ifft(H * WIN[:, None], n=1028, axis=-2); m = np.abs(c)
    strong = m.max(-2).argmax(-1)
    ref = np.take_along_axis(m, strong[..., None, None], -1)[..., 0]
    first = (ref >= 0.30 * ref.max(-1, keepdims=True)).argmax(-1)
    p = np.take_along_axis(m, first[..., None, None], -2)[..., 0, :] ** 2
    return (p[..., 1] - p[..., 0]) / (p[..., 0] + p[..., 1]), first

X = np.column_stack((np.ones(72), np.cos(2 * np.deg2rad(PSI)), np.sin(2 * np.deg2rad(PSI))))
def fit(s):
    c = np.linalg.lstsq(X, np.atleast_2d(s).T, rcond=None)[0].T
    u = np.atleast_2d(s) - c @ X.T
    return c[:, 0], np.hypot(c[:, 1], c[:, 2]), np.rad2deg(np.arctan2(c[:, 2], c[:, 1])) / 2, u

def dist(s, s0, pre=""):
    b0, e0, p0, u0 = fit(s0); b, e, p, u = fit(s)
    return {pre + "db": b - b0, pre + "deta": e - e0, pre + "dpsi0": (p - p0 + 90) % 180 - 90, pre + "eta": e,
            pre + "du_rms": np.sqrt(((u - u0) ** 2).mean(-1)), pre + "ds_rms": np.sqrt(((s - s0) ** 2).mean(-1))}

def ps(p): return (p[..., 1] - p[..., 0]) / p.sum(-1)

def init():
    global B, T, D
    B = banks(); T = traces(P3 / "runs/full")
    D = pd.read_csv(P3 / "runs/distortion_all.csv.gz", usecols=["cond", "kind", "rho", "beta"])
    D = {c: g for c, g in D.groupby("cond")}

def one(i):
    c = int(T["cond"][i])
    if c not in D: return None
    Hd, Hr = chan(B, T["jones"][i], T["node"], T["tau"][i], T["ang"][i], PSI)
    rho0 = float(np.sqrt((abs(Hr) ** 2).sum() / (abs(Hd) ** 2).sum()))
    s0, t0 = le(Hd); m0 = ps(abs(Hd[:, 128]) ** 2); g = D[c]; rows = []
    a = np.where(g.kind.isin(["rt", "nat", "synth"]), 1.0, g.rho.to_numpy() / rho0) * np.exp(1j * np.deg2rad(g.beta.to_numpy()))
    for k in range(0, len(a), 16):
        w = a[k:k + 16]
        s, t = le(Hd[None] + w[:, None, None, None] * Hr[None])
        r = dist(s, s0); r["late_frac"] = ((t - t0) > 1).mean(1)
        r |= dist(ps(abs(Hd[None, :, 128] + w[:, None, None] * Hr[None, :, 128]) ** 2), m0, "mid_")
        r |= dist(ps(abs(Hd[:, 128]) ** 2 + abs(w[:, None, None] * Hr[None, :, 128]) ** 2), m0, "inc_")
        rows.append(pd.DataFrame(r))
    out = pd.concat(rows).reset_index(drop=True)
    out.insert(0, "cond", c); out["kind"] = g.kind.to_numpy(); out["rho"] = g.rho.to_numpy(); out["beta"] = g.beta.to_numpy(); out["rho_nat"] = rho0
    f0 = fit(s0); out["eta_los"] = f0[1][0]
    return out

if __name__ == "__main__":
    # (b) parity on the gate run
    Bk = banks(); G = traces(P3 / "runs/gate")
    cond = pd.read_csv(P3 / "runs/conditions.csv").set_index("cond")
    poses = pd.read_csv(ROOT / "P0/runs/pose_levels/pose_levels_899.csv"); used = np.zeros(len(poses), bool); diffs = []
    for i, c in enumerate(G["cond"]):
        assert cond.geom[c] == "none" and abs(G["jones"][i][:, 1]).max() == 0 and G["tau"][i, 1] == 0
        sel = ((poses.x_m - cond.x[c]).abs() < 1e-9) & ((poses.y_m - cond.y[c]).abs() < 1e-9); assert not used[sel].any(); used |= sel
        H = chan(Bk, G["jones"][i][:, :1], G["node"], G["tau"][i][:1], G["ang"][i][:, :1], poses.psi_deg[sel].to_numpy())[0]
        diffs.append(le(H)[0] - poses.s_L4[sel].to_numpy())
    d = np.concatenate(diffs); print("PARITY n", len(d), "all used", used.all(), "max", abs(d).max(), "rms", np.sqrt((d ** 2).mean()))
    stored = pd.read_csv(P3 / "runs/parity_899.csv"); print("stored parity csv max", stored["diff"].abs().max())
    init(); n = len(T["cond"]); print("n traces", n)
    with Pool(6, initializer=init) as pool:
        res = [r for r in pool.map(one, range(n), chunksize=16) if r is not None]
    pd.concat(res).to_csv(Path(__file__).parent / "my_rows.csv.gz", index=False, float_format="%.8g"); print("done", len(res))
