"""Offline synthesis (frozen pattern_apply), 30% LE via the original fp_proxy, and the harmonic fit."""
from importlib import import_module
from pathlib import Path
import sys
import numpy as np

P3 = Path(__file__).resolve().parents[1]
REPO = P3.parents[2]
sys.path[:0] = [str(P3 / "code/ref"), str(REPO / "deliverables/AWPL_3ZONE_GITHUB_20261210/payload"), str(REPO)]
import pattern_apply as P
fp_proxy = import_module("run_station_transfer").fp_proxy

BANK_DIR = REPO / "artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git"
ANCHOR_ROT = np.diag([1.0, -1.0, -1.0])
FREQ = 6250.4e6 + 1.95e6 * np.arange(257)
MID = 128
PSI = np.arange(0.0, 360.0, 5.0)
C0 = 299792458.0


def load_banks():
    out = []
    for port in ("LP_plus45", "LP_minus45"):
        with np.load(BANK_DIR / f"{port}_bank.npz") as z:
            out.append(P.Bank({k: z[k] for k in z.files}))
        assert np.allclose(out[-1].freqs_hz, FREQ, atol=1e-5, rtol=0)
    return out


def load_traces(folder):
    parts = [np.load(f) for f in sorted(Path(folder).glob("shard_*.npz"))]
    t = {k: np.concatenate([p[k] for p in parts]) for k in ("cond", "jones", "tau", "ang")}
    order = np.argsort(t["cond"])
    return {k: v[order] for k, v in t.items()} | {"node": parts[0]["node_freq_hz"]}


def path_channels(banks, jones, node, tau, ang, yaws):
    """Per-path H at anchor TX port 0: (path, yaw, freq, tag port)."""
    j = P.interp_jones(jones, node, FREQ)
    phase = np.exp(-2j * np.pi * FREQ[:, None] * tau)
    tx = P.field_world(banks[0], ANCHOR_ROT, ang[0], ang[1])
    jt = np.einsum("bnij,bnj,bn->bni", j, tx, phase)
    # One call with the yaw absorbed in the direction set would change the basis; rotate per yaw like the original.
    h = np.empty((len(tau), len(yaws), len(FREQ), 2), complex)
    for k, yaw in enumerate(np.deg2rad(yaws)):
        rot = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1.0]])
        for q, bank in enumerate(banks):
            h[:, k, :, q] = np.einsum("bni,bni->nb", P.field_world(bank, rot, ang[2], ang[3]), jt)
    return h


def s_le(h):
    """30% LE s with A = RX1, B = RX0 (TX0_swapped). h: (pose, freq, tag port)."""
    return -fp_proxy(h[..., None], 0)


BASIS = np.column_stack((np.ones(72), np.cos(2 * np.deg2rad(PSI)), np.sin(2 * np.deg2rad(PSI)))) if len(PSI) == 72 else None


def fit(s):
    """s (..., 72) -> b, eta, psi0_deg, u."""
    c = s @ BASIS / np.array([72.0, 36.0, 36.0])
    return c[..., 0], np.hypot(c[..., 1], c[..., 2]), np.rad2deg(np.arctan2(c[..., 2], c[..., 1])) / 2, s - c @ BASIS.T


def distortion(s, s0):
    b0, e0, p0, u0 = fit(s0)
    b, e, p, u = fit(s)
    dpsi = (p - p0 + 90) % 180 - 90
    dc, dt = e * np.cos(2 * np.deg2rad(dpsi)) - e0, e * np.sin(2 * np.deg2rad(dpsi))
    r = dict(db=b - b0, deta=e - e0, dpsi0=dpsi, du_rms=np.sqrt(((u - u0)**2).mean(-1)), u_rms=np.sqrt((u**2).mean(-1)),
             eta=e, dC=dc, dT=dt, ds_rms=np.sqrt(((s - s0)**2).mean(-1)))
    total = r["db"]**2 + (dc**2 + dt**2) / 2 + r["du_rms"]**2
    assert np.allclose(total, r["ds_rms"]**2, atol=1e-9)
    return r
