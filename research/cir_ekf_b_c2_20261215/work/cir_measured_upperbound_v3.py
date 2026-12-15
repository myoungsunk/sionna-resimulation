#!/usr/bin/env python3
"""
CIR v3: Measured Theoretical Upper Bound & Angle-Dependent / Super-Resolution Decomposition
Tests directly on MEASURED data (R5_sweep 26,090 txns, C2 1,407 txns, absorber_03, reflection_02)
+ Full Simulation FFD-equalized Matrix Pencil (R2 979f, R5 1,415f) if present.

Dependencies: Python 3.9+, NumPy only.

Example:
  python cir_measured_upperbound_v3.py \
      --cir-dir <folder with full *.npz files> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --out-dir ./gemini_cir_v3_output
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path
import numpy as np

C_LIGHT = 299792458.0
TS_MEAS = 1.0016025641025641e-9  # DW1000 tap spacing (s)


# ============================================================
# 1. Loaders & Calibration Helpers
# ============================================================

def load_pair(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as f:
        x = {k: f[k] for k in f.files if k != "iq"}
        if "iq" in f.files:
            a = f["iq"]
            assert a.dtype == np.int16 and a.shape[1:] == (3, 992, 2)
            c = np.empty(a.shape[:-1], dtype=np.complex64)
            c.real = a[..., 0]
            c.imag = a[..., 1]
            c[~x["has_cir"]] = complex(float("nan"), float("nan"))
            x["cir"] = c[:, :2, :]
            x["repeat_cir"] = c[:, 2, :]
        else:
            x["valid_pair"] = np.isfinite(x["cir"]).all(axis=(1, 2))
    return x


def load_diag(diag_dir: Path, name: str, n_rows: int) -> dict | None:
    sub = "sample" if n_rows <= 256 else "full"
    for p in (
        diag_dir / sub / f"{name}_diag.npz",
        diag_dir / "full" / f"{name}_diag.npz",
        diag_dir / "sample" / f"{name}_diag.npz",
        diag_dir / f"{name}_diag.npz",
    ):
        if p.exists():
            with np.load(p, allow_pickle=False) as f:
                d = {k: f[k] for k in f.files}
            if len(d["frame_id"]) == n_rows:
                return d
    return None


def align_diag_by_frame_id(x: dict, d: dict) -> dict:
    xf, df = x["frame_id"], d["frame_id"]
    if np.array_equal(xf, df):
        return d
    order = np.argsort(df)
    df_s = df[order]
    pos = np.searchsorted(df_s, xf)
    valid = (pos < len(df_s)) & (df_s[np.minimum(pos, len(df_s) - 1)] == xf)
    if not np.all(valid):
        raise ValueError("diag frame_id mismatch")
    idx = order[pos]
    return {
        k: (v[idx] if hasattr(v, "shape") and v.ndim >= 1 and v.shape[0] == len(df) else v)
        for k, v in d.items()
    }


def load_rx_params(diag_dir: Path) -> dict:
    p = diag_dir / "calibration" / "rx_indexed_correction.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))["params_sr0.05_sf0.05"]
    return {"x0r": -79.678, "wr": 7.989, "x0f": -84.693, "wf": 5.927, "k": 2.697, "sr": 0.05, "sf": 0.05}


def _fwd_curve(x: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    return x - (1.0 - s) * w * np.logaddexp(0.0, (x - x0) / w)


def _inv_fwd_curve(y: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    x = np.array(y, dtype=np.float64, copy=True)
    for _ in range(25):
        z = (x - x0) / w
        sig = 1.0 / (1.0 + np.exp(-np.clip(z, -60.0, 60.0)))
        x -= (x - (1.0 - s) * w * np.logaddexp(0.0, z) - y) / (1.0 - (1.0 - s) * sig)
    return x


def rx_corr_db(rx_unc: np.ndarray, params: dict) -> np.ndarray:
    out = np.full(rx_unc.shape, np.nan, dtype=np.float64)
    m = np.isfinite(rx_unc)
    if not np.any(m):
        return out
    x = _inv_fwd_curve(rx_unc[m], params["x0r"], params["wr"], params["sr"])
    u = x - params["k"]
    out[m] = u - _fwd_curve(u, params["x0f"], params["wf"], params["sf"])
    return out


def summarize_errors(err: np.ndarray) -> dict:
    e = np.asarray(err, dtype=np.float64)
    e = e[np.isfinite(e)]
    if e.size == 0:
        return {"n": 0}
    return {
        "n": int(e.size),
        "mae": round(float(np.mean(e)), 5),
        "rmse": round(float(np.sqrt(np.mean(e ** 2))), 5),
        "median": round(float(np.median(e)), 5),
        "p90": round(float(np.percentile(e, 90)), 5),
        "p95": round(float(np.percentile(e, 95)), 5),
        "max": round(float(np.max(e)), 5),
    }


def extract_aligned_64_batch(cir_arr: np.ndarray, fp_arr: np.ndarray, valid_mask: np.ndarray,
                             L: int = 64, pre: int = 16) -> np.ndarray:
    """
    Vectorized fractional alignment of CIR segments [M, 992] -> [M, L], placing fp_index at index `pre`.
    """
    M = cir_arr.shape[0]
    out = np.zeros((M, L), dtype=np.complex128)
    idx_m = np.where(valid_mask)[0]
    if len(idx_m) == 0:
        return out
    fp_v = fp_arr[idx_m]
    f0 = np.floor(fp_v).astype(np.int64)
    frac = fp_v - f0
    ok = (f0 - pre >= 0) & (f0 - pre + L <= cir_arr.shape[1])
    idx_m = idx_m[ok]
    f0 = f0[ok]
    frac = frac[ok]
    if len(idx_m) == 0:
        return out
    taps = (f0 - pre)[:, None] + np.arange(L)[None, :]
    segs = cir_arr[idx_m[:, None], taps].astype(np.complex128)
    freqs = np.fft.fftfreq(L)
    phase = np.exp(1j * 2.0 * np.pi * frac[:, None] * freqs[None, :])
    shifted = np.fft.ifft(np.fft.fft(segs, axis=1) * phase, axis=1)
    out[idx_m] = shifted
    return out


def corridor_excess_delays_taps(dx_m: np.ndarray, ha: float = 1.800, ht: float = 0.232,
                                y_wall: float = 0.990) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic corridor floor and side-wall excess delays in DW1000 taps."""
    dx = np.asarray(dx_m, dtype=np.float64)
    d_los = np.hypot(dx, ha - ht)
    d_floor = np.hypot(dx, ha + ht)
    d_wall = np.sqrt(dx ** 2 + (2.0 * y_wall) ** 2 + (ha - ht) ** 2)
    dt_floor = ((d_floor - d_los) / C_LIGHT) / TS_MEAS
    dt_wall = ((d_wall - d_los) / C_LIGHT) / TS_MEAS
    return dt_floor, dt_wall


def shift_template_64(tpl_64: np.ndarray, lag_taps: float) -> np.ndarray:
    L = len(tpl_64)
    freqs = np.fft.fftfreq(L)
    return np.fft.ifft(np.fft.fft(tpl_64) * np.exp(-1j * 2.0 * np.pi * freqs * lag_taps))


# ============================================================
# 2. Build Clean Absorber Low-Power & 4-Bin Templates (64-tap)
# ============================================================

def build_absorber_64_templates(cir_dir: Path, diag_dir: Path, L: int = 64, pre: int = 16) -> dict:
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag(diag_dir, "absorber_03", len(x_abs["frame_id"])))
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has = x_abs["has_cir"]
    fp = x_abs["fp_index"]
    rx = d_abs["rx_dbm_uncorrected"]

    segs_all, rx_all = [], []
    core = slice(pre - 2, pre + 7)
    for slot in range(3):
        m = has[:, slot] & np.isfinite(fp[:, slot]) & np.isfinite(rx[:, slot])
        al = extract_aligned_64_batch(c3[:, slot, :], fp[:, slot], m, L=L, pre=pre)
        idx = np.where(m)[0]
        if len(idx) == 0:
            continue
        sub = al[idx]
        pk = pre + np.argmax(np.abs(sub[:, pre:pre + 5]), axis=1)
        ph = np.angle(sub[np.arange(len(idx)), pk])
        sub = sub * np.exp(-1j * ph)[:, None]
        nrm = np.linalg.norm(sub[:, core], axis=1)
        good = nrm > 0
        segs_all.append(sub[good] / nrm[good, None])
        rx_all.append(rx[idx[good], slot])

    A = np.vstack(segs_all)
    rx_arr = np.concatenate(rx_all)

    def _mk(mask: np.ndarray) -> np.ndarray:
        t = np.mean(A[mask], axis=0)
        # Window cleanly to [-4 .. +14] around pre so spectrum is free of wrap noise
        tw = np.zeros(L, dtype=np.complex128)
        tw[pre - 4:pre + 14] = t[pre - 4:pre + 14]
        # Normalize so 3-tap energy [pre+1:pre+4] equals 1.0!
        e3 = np.sum(np.abs(tw[pre + 1:pre + 4]) ** 2)
        return tw / math.sqrt(max(e3, 1e-12))

    m_low = rx_arr < -89.0
    if np.sum(m_low) < 30:
        m_low = rx_arr <= np.percentile(rx_arr, 25)
    tpl_low = _mk(m_low)
    tpl_all = _mk(np.ones(len(A), dtype=bool))

    phys_edges = [-89.0, -86.5, -84.0]
    counts = [
        int(np.sum(rx_arr < phys_edges[0])),
        int(np.sum((rx_arr >= phys_edges[0]) & (rx_arr < phys_edges[1]))),
        int(np.sum((rx_arr >= phys_edges[1]) & (rx_arr < phys_edges[2]))),
        int(np.sum(rx_arr >= phys_edges[2])),
    ]
    edges = phys_edges if min(counts) >= 30 else [float(v) for v in np.percentile(rx_arr, [25, 50, 75])]
    bounds = [(-1e9, edges[0]), (edges[0], edges[1]), (edges[1], edges[2]), (edges[2], 1e9)]
    bins = [_mk((rx_arr >= lo) & (rx_arr < hi)) if np.sum((rx_arr >= lo) & (rx_arr < hi)) >= 5 else tpl_all for lo, hi in bounds]
    return {"low": tpl_low, "all": tpl_all, "bins": bins, "edges": edges, "L": L, "pre": pre}


# ============================================================
# 3. Frequency-Domain Wiener Deconvolution + FB Matrix Pencil (Measured)
# ============================================================

def prep_mp_passband(tpl_64: np.ndarray, L: int = 64, thr_rel: float = 0.25) -> dict:
    G_shift = np.fft.fftshift(np.fft.fft(tpl_64))
    pb_idx = np.where(np.abs(G_shift) >= thr_rel * np.max(np.abs(G_shift)))[0]
    # Keep longest contiguous central block
    k_rel = pb_idx - (L // 2)
    K = len(pb_idx)
    Lh = K // 3
    h_idx = np.arange(K - Lh)[:, None] + np.arange(Lh + 1)[None, :]
    return {"G_pb": G_shift[pb_idx], "pb_idx": pb_idx, "k_rel": k_rel, "K": K, "h_idx": h_idx, "L": L}


def deconv_fb_mp_single(seg_64: np.ndarray, pb: dict, pre: int = 16,
                        reg: float = 0.03, sv_rel: float = 0.12, m_max: int = 4) -> tuple[float, float]:
    """
    Deconvolve a single aligned 64-tap measured CIR segment and extract earliest-path 3-tap-equiv energy.
    Returns (energy_3tap_equiv, dt_first_taps).
    """
    L = pb["L"]
    seg_w = np.zeros(L, dtype=np.complex128)
    seg_w[pre - 4:pre + 28] = seg_64[pre - 4:pre + 28]
    Y_pb = np.fft.fftshift(np.fft.fft(seg_w))[pb["pb_idx"]]
    G_pb = pb["G_pb"]
    H_hat = Y_pb * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg * np.max(np.abs(G_pb) ** 2))
    try:
        Yh = H_hat[pb["h_idx"]]
        Yfb = np.vstack([Yh, np.conj(Yh[::-1, ::-1])])
        _, sv, vh = np.linalg.svd(Yfb, full_matrices=False)
        M = max(1, min(int(np.sum(sv > sv_rel * sv[0])), m_max))
        W = vh[:M, :].T
        z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
        dt = (-np.angle(z) / (2.0 * np.pi)) * L
        keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
        if not np.any(keep):
            raise ValueError("no pole")
        dt_k = np.sort(dt[keep])
        merged = [dt_k[0]]
        for dk in dt_k[1:]:
            if dk - merged[-1] >= 0.35:
                merged.append(dk)
        dt_k = np.array(merged)
        D = G_pb[:, None] * np.exp(-1j * 2.0 * np.pi * pb["k_rel"][:, None] * dt_k[None, :] / L)
        coef, _, _, _ = np.linalg.lstsq(D, Y_pb, rcond=None)
        amp = np.abs(coef)
        sig = np.where((amp >= 0.25 * amp.max()) & (dt_k >= -2.0))[0]
        i0 = sig[0] if len(sig) else int(np.argmin(np.abs(dt_k)))
        return float(amp[i0] ** 2), float(dt_k[i0])
    except Exception:
        return float(np.sum(np.abs(seg_64[pre + 1:pre + 4]) ** 2)), 0.0


def deconv_fb_mp_joint_pair(segA: np.ndarray, segB: np.ndarray, pbA: dict, pbB: dict,
                            pre: int = 16, reg: float = 0.03, sv_rel: float = 0.12, m_max: int = 5) -> tuple[float, float]:
    """
    Joint Dual-Port FB Matrix Pencil on aligned port A & B 64-tap segments sharing multipath excess delays.
    """
    L = pbA["L"]
    wA = np.zeros(L, dtype=np.complex128); wA[pre - 4:pre + 28] = segA[pre - 4:pre + 28]
    wB = np.zeros(L, dtype=np.complex128); wB[pre - 4:pre + 28] = segB[pre - 4:pre + 28]
    YA = np.fft.fftshift(np.fft.fft(wA))[pbA["pb_idx"]]
    YB = np.fft.fftshift(np.fft.fft(wB))[pbB["pb_idx"]]
    GA, GB = pbA["G_pb"], pbB["G_pb"]
    HA = YA * np.conj(GA) / (np.abs(GA) ** 2 + reg * np.max(np.abs(GA) ** 2))
    HB = YB * np.conj(GB) / (np.abs(GB) ** 2 + reg * np.max(np.abs(GB) ** 2))
    # Normalize each port's deconvolved spectrum so stronger port does not drown weaker port in SVD
    HA_n = HA / (np.linalg.norm(HA) + 1e-12)
    HB_n = HB / (np.linalg.norm(HB) + 1e-12)
    try:
        YhA = HA_n[pbA["h_idx"]]
        YhB = HB_n[pbA["h_idx"]]
        Yfb = np.vstack([YhA, YhB, np.conj(YhA[::-1, ::-1]), np.conj(YhB[::-1, ::-1])])
        _, sv, vh = np.linalg.svd(Yfb, full_matrices=False)
        M = max(1, min(int(np.sum(sv > sv_rel * sv[0])), m_max))
        W = vh[:M, :].T
        z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
        dt = (-np.angle(z) / (2.0 * np.pi)) * L
        keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
        if not np.any(keep):
            raise ValueError("no pole")
        dt_k = np.sort(dt[keep])
        merged = [dt_k[0]]
        for dk in dt_k[1:]:
            if dk - merged[-1] >= 0.35:
                merged.append(dk)
        dt_k = np.array(merged)
        DA = GA[:, None] * np.exp(-1j * 2.0 * np.pi * pbA["k_rel"][:, None] * dt_k[None, :] / L)
        DB = GB[:, None] * np.exp(-1j * 2.0 * np.pi * pbB["k_rel"][:, None] * dt_k[None, :] / L)
        cA, _, _, _ = np.linalg.lstsq(DA, YA, rcond=None)
        cB, _, _, _ = np.linalg.lstsq(DB, YB, rcond=None)
        amp_tot = np.hypot(np.abs(cA), np.abs(cB))
        sig = np.where((amp_tot >= 0.22 * amp_tot.max()) & (dt_k >= -2.0))[0]
        i0 = sig[0] if len(sig) else int(np.argmin(np.abs(dt_k)))
        return float(abs(cA[i0]) ** 2), float(abs(cB[i0]) ** 2)
    except Exception:
        return (
            float(np.sum(np.abs(segA[pre + 1:pre + 4]) ** 2)),
            float(np.sum(np.abs(segB[pre + 1:pre + 4]) ** 2)),
        )


def geom_multipath_subtract_single(seg_64: np.ndarray, tpl_64: np.ndarray,
                                   dt_floor: float, dt_wall: float | None = None,
                                   pre: int = 16, ridge: float = 0.05) -> float:
    """
    Deterministic geometry-constrained 2-path (LoS+floor) or 3-path (LoS+floor+wall) Ridge LS.
    tpl_64 is normalized so 3-tap energy == 1.0 -> |coef[0]|^2 is directly 3-tap-equivalent energy.
    """
    win = slice(pre - 2, pre + 14)  # 16 taps
    y = seg_64[win]
    g0 = tpl_64[win]
    cols = [g0, shift_template_64(tpl_64, dt_floor)[win]]
    if dt_wall is not None:
        cols.append(shift_template_64(tpl_64, dt_wall)[win])
    A = np.column_stack(cols)  # [16, P]
    G = A.conj().T @ A
    # Ridge penalty ONLY on multipath components (or mild on all) -> stabilize collinear sub-1ns floor bounce
    diag_reg = ridge * float(np.real(G[0, 0])) * np.eye(G.shape[0])
    diag_reg[0, 0] = 0.0  # do not shrink LoS component
    coef = np.linalg.solve(G + diag_reg, A.conj().T @ y)
    return float(abs(coef[0]) ** 2)


# ============================================================
# 4. R5_sweep Station Fit & LOSO Evaluator
# ============================================================

def harmonic_fit(psi_deg: np.ndarray, s_vals: np.ndarray) -> dict:
    th = np.deg2rad(psi_deg)
    X2 = np.column_stack([np.ones_like(th), np.cos(2 * th), np.sin(2 * th)])
    b2, _, _, _ = np.linalg.lstsq(X2, s_vals, rcond=None)
    rms2 = float(np.sqrt(np.mean((s_vals - X2 @ b2) ** 2)))
    X6 = np.column_stack([
        np.ones_like(th), np.cos(2 * th), np.sin(2 * th),
        np.cos(4 * th), np.sin(4 * th), np.cos(6 * th), np.sin(6 * th),
    ])
    b6, _, _, _ = np.linalg.lstsq(X6, s_vals, rcond=None)
    return {
        "s0": float(b2[0]), "c2": float(b2[1]), "s2": float(b2[2]),
        "eta": float(np.hypot(b2[1], b2[2])),
        "psi0_deg": float(0.5 * np.rad2deg(np.arctan2(b2[2], b2[1]))),
        "rms_2psi": rms2,
        "h4_amp": float(np.hypot(b6[3], b6[4])),
        "h6_amp": float(np.hypot(b6[5], b6[6])),
    }


def evaluate_r5_pose_s(pose_rows: list[dict], pose_s: dict[int, float],
                       txn_s_by_pose: dict[int, np.ndarray] | None = None) -> tuple[dict, list[dict], dict]:
    by_st: dict[str, list[dict]] = {}
    sig_p_list = []
    for r in pose_rows:
        pr = r["pose_row"]
        if not r["eligible_recal"] or pr not in pose_s or not np.isfinite(pose_s[pr]):
            continue
        rec = dict(r)
        rec["s_val"] = pose_s[pr]
        by_st.setdefault(r["station_id"], []).append(rec)
        if txn_s_by_pose and pr in txn_s_by_pose:
            ts = txn_s_by_pose[pr]
            ts = ts[np.isfinite(ts)]
            if len(ts) >= 5:
                sig_p_list.append(float(np.std(ts, ddof=1)))

    st_fits = {}
    for st, recs in sorted(by_st.items()):
        if len(recs) < 12:
            continue
        f = harmonic_fit(
            np.array([z["psi_deg"] for z in recs]),
            np.array([z["s_val"] for z in recs]),
        )
        f["station_id"] = st
        f["dx_m"] = float(np.mean([z["dx_m"] for z in recs]))
        f["n_poses"] = len(recs)
        st_fits[st] = f

    all_sts = sorted(st_fits.values(), key=lambda z: z["dx_m"])
    sweep_model = {"dx": [], "s0": [], "c2": [], "s2": []}
    for z in all_sts:
        if sweep_model["dx"] and abs(z["dx_m"] - sweep_model["dx"][-1]) < 0.05:
            sweep_model["s0"][-1].append(z["s0"]); sweep_model["c2"][-1].append(z["c2"]); sweep_model["s2"][-1].append(z["s2"])
        else:
            sweep_model["dx"].append(z["dx_m"]); sweep_model["s0"].append([z["s0"]]); sweep_model["c2"].append([z["c2"]]); sweep_model["s2"].append([z["s2"]])
    sweep_model = {
        "dx": np.array(sweep_model["dx"], dtype=np.float64),
        "s0": np.array([np.mean(v) for v in sweep_model["s0"]], dtype=np.float64),
        "c2": np.array([np.mean(v) for v in sweep_model["c2"]], dtype=np.float64),
        "s2": np.array([np.mean(v) for v in sweep_model["s2"]], dtype=np.float64),
    }

    zones = {"near": [], "mid": [], "far": []}
    st_table = []
    if len(all_sts) >= 4:
        for st_rec in all_sts:
            st = st_rec["station_id"]
            dx_t = st_rec["dx_m"]
            tr = [z for z in all_sts if abs(z["dx_m"] - dx_t) >= 0.05]
            if len(tr) < 2:
                continue
            dx_u, s0_u, c2_u, s2_u = [], [], [], []
            for z in tr:
                if dx_u and abs(z["dx_m"] - dx_u[-1]) < 0.05:
                    s0_u[-1].append(z["s0"]); c2_u[-1].append(z["c2"]); s2_u[-1].append(z["s2"])
                else:
                    dx_u.append(z["dx_m"]); s0_u.append([z["s0"]]); c2_u.append([z["c2"]]); s2_u.append([z["s2"]])
            dx_a = np.array(dx_u)
            s0i = float(np.interp(dx_t, dx_a, [np.mean(v) for v in s0_u]))
            c2i = float(np.interp(dx_t, dx_a, [np.mean(v) for v in c2_u]))
            s2i = float(np.interp(dx_t, dx_a, [np.mean(v) for v in s2_u]))
            recs = by_st[st]
            th = np.deg2rad(np.array([z["psi_deg"] for z in recs]))
            sv = np.array([z["s_val"] for z in recs])
            err = sv - (s0i + c2i * np.cos(2 * th) + s2i * np.sin(2 * th))
            st_rec["loso_rms"] = float(np.sqrt(np.mean(err ** 2)))
            zn = "near" if abs(dx_t) < 0.8 else ("mid" if abs(dx_t) < 2.0 else "far")
            zones[zn].extend(err.tolist())
            st_table.append(st_rec)

    summary = {
        "n_stations": len(st_fits),
        "n_poses_used": int(sum(len(v) for v in by_st.values())),
        "sigma_p_median": round(float(np.median(sig_p_list)), 5) if sig_p_list else None,
        "eta_median": round(float(np.median([z["eta"] for z in st_fits.values()])), 4) if st_fits else None,
        "h4_median": round(float(np.median([z["h4_amp"] for z in st_fits.values()])), 4) if st_fits else None,
        "h6_median": round(float(np.median([z["h6_amp"] for z in st_fits.values()])), 4) if st_fits else None,
        "fit_rms_median": round(float(np.median([z["rms_2psi"] for z in st_fits.values()])), 4) if st_fits else None,
        "sigma_loso": {
            zn: (round(float(np.sqrt(np.mean(np.square(zv)))), 5) if zv else None)
            for zn, zv in zones.items()
        },
    }
    return summary, st_table, sweep_model


# ============================================================
# 5. Main Measured Analysis: R5_sweep (Parts 1-4) + C2 Driving
# ============================================================

def run_measured_r5_and_c2(cir_dir: Path, diag_dir: Path, abs_tpl: dict, params: dict,
                           out_dir: Path) -> dict:
    L, pre = abs_tpl["L"], abs_tpl["pre"]
    core = slice(pre - 2, pre + 6)  # 8 taps [-2..+5]
    t3 = slice(pre + 1, pre + 4)    # 3 taps [+1..+3]

    # Load R5_sweep
    t0 = time.time()
    x_r5 = load_pair(cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag(diag_dir, "R5_sweep", len(x_r5["frame_id"])))
    pose_rows = []
    with (diag_dir / "R5_pose_PRIMARY.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pose_rows.append({
                "pose_row": int(row["pose_row"]),
                "station_id": row["station_id"],
                "psi_deg": float(row["psi_deg"]),
                "dx_m": float(row["dx_m"]),
                "eligible_recal": row["eligible_recal"] == "True",
                "s_PRIMARY": float(row["s_PRIMARY"]) if row["s_PRIMARY"] != "" else np.nan,
            })
    pose_meta = {r["pose_row"]: r for r in pose_rows}

    p_used = d_r5["primary_used"].astype(bool)
    use_idx = np.where(p_used)[0]
    n_use = len(use_idx)
    c3 = np.concatenate([x_r5["cir"], x_r5["repeat_cir"][:, None, :]], axis=1)
    has_u = x_r5["has_cir"][use_idx]
    fp_u = x_r5["fp_index"][use_idx]
    rxp_u = d_r5["rxpacc"][use_idx].astype(np.float64)
    rx_u = d_r5["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db(rx_u, params)
    rep_u = x_r5["repeat_port"][use_idx].astype(np.int64)
    pr_u = d_r5["primary_pose_row"][use_idx].astype(np.int64)
    dx_u = np.array([pose_meta[int(p)]["dx_m"] if int(p) in pose_meta else np.nan for p in pr_u])
    st_u = [pose_meta[int(p)]["station_id"] if int(p) in pose_meta else "" for p in pr_u]

    # Align all 3 slots into [N_use, 3, 64]
    segs_u = np.zeros((n_use, 3, L), dtype=np.complex128)
    for slot in range(3):
        m = has_u[:, slot] & np.isfinite(fp_u[:, slot]) & (rxp_u[:, slot] > 0)
        segs_u[:, slot, :] = extract_aligned_64_batch(c3[use_idx, slot, :], fp_u[:, slot], m, L=L, pre=pre)

    # CIR-to-reg scale ratio
    e3_u = np.sum(np.abs(segs_u[:, :, t3]) ** 2, axis=2)
    e_reg = (d_r5["f1"][use_idx].astype(np.float64) ** 2 +
             d_r5["f2"][use_idx].astype(np.float64) ** 2 +
             d_r5["f3"][use_idx].astype(np.float64) ** 2)
    sc_m = has_u & (e_reg > 0) & (e3_u > 0)
    scale_r5 = float(np.median(e3_u[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0

    # Group transaction indices by pose_row and by station_id
    pose_to_idx: dict[int, list[int]] = {}
    st_to_idx: dict[str, list[int]] = {}
    for i_loc in range(n_use):
        pr = int(pr_u[i_loc])
        if pr >= 0:
            pose_to_idx.setdefault(pr, []).append(i_loc)
        if st_u[i_loc]:
            st_to_idx.setdefault(st_u[i_loc], []).append(i_loc)

    # ----------------------------------------------------------
    # PART 1: Measure Station-by-Station Pulse Shape Morphing & Coherent Pose Averaging (+15 dB)
    # ----------------------------------------------------------
    # Build per-station normalized pulse templates (Port A & Port B)
    st_dx_map = {r["station_id"]: r["dx_m"] for r in pose_rows}
    st_tpl_A, st_tpl_B = {}, {}
    angle_tpl_rows = []
    tpl_abs_low = abs_tpl["low"]
    pb_bins = [prep_mp_passband(tb, L=L) for tb in abs_tpl["bins"]]
    pb_low = prep_mp_passband(tpl_abs_low, L=L)
    bin_id_u = np.digitize(np.where(np.isfinite(rx_u), rx_u, -95.0), abs_tpl["edges"])

    def _mean_norm_tpl(segs_list: np.ndarray) -> np.ndarray:
        pk = pre + np.argmax(np.abs(segs_list[:, pre:pre + 5]), axis=1)
        ph = np.angle(segs_list[np.arange(len(segs_list)), pk])
        al = segs_list * np.exp(-1j * ph)[:, None]
        nrm = np.linalg.norm(al[:, core], axis=1)
        ok = nrm > 0
        m_tpl = np.mean(al[ok] / nrm[ok, None], axis=0)
        e3 = np.sum(np.abs(m_tpl[t3]) ** 2)
        return m_tpl / math.sqrt(max(e3, 1e-12))

    for st in sorted(st_to_idx.keys(), key=lambda s: st_dx_map.get(s, 0.0)):
        idxs = np.array(st_to_idx[st])
        # Collect A probes (slot 0 + slot 2 if rep==0) and B probes (slot 1 + slot 2 if rep==1)
        sA = np.vstack([segs_u[idxs, 0, :], segs_u[idxs[rep_u[idxs] == 0], 2, :]])
        sB = np.vstack([segs_u[idxs, 1, :], segs_u[idxs[rep_u[idxs] == 1], 2, :]])
        tA = _mean_norm_tpl(sA)
        tB = _mean_norm_tpl(sB)
        st_tpl_A[st] = tA
        st_tpl_B[st] = tB

    # Reference nadir template (station closest to dx=0)
    nadir_st = min(st_tpl_A.keys(), key=lambda s: abs(st_dx_map.get(s, 99.0))) if st_tpl_A else None
    st_shape_diag = []
    for st in sorted(st_tpl_A.keys(), key=lambda s: st_dx_map.get(s, 0.0)):
        dx_s = st_dx_map[st]
        th_deg = math.degrees(math.atan2(abs(dx_s), 1.568))
        tA, tB = st_tpl_A[st], st_tpl_B[st]
        def _c(u, v):
            return float(abs(np.vdot(u[core], v[core])) / (np.linalg.norm(u[core]) * np.linalg.norm(v[core]) + 1e-12))
        st_shape_diag.append({
            "station_id": st,
            "dx_m": round(dx_s, 4),
            "theta_deg": round(th_deg, 1),
            "corr_A_vs_absLow": round(_c(tA, tpl_abs_low), 5),
            "corr_B_vs_absLow": round(_c(tB, tpl_abs_low), 5),
            "corr_A_vs_nadirA": round(_c(tA, st_tpl_A[nadir_st]), 5) if nadir_st else None,
            "corr_A_vs_B": round(_c(tA, tB), 5),
        })
        # Save tap profile [-2..+10] for CSV inspection
        for off in range(-2, 11):
            angle_tpl_rows.append({
                "station_id": st, "dx_m": round(dx_s, 4), "theta_deg": round(th_deg, 1),
                "rel_tap": off,
                "mag_A": round(float(abs(tA[pre + off])), 5),
                "mag_B": round(float(abs(tB[pre + off])), 5),
                "mag_absLow": round(float(abs(tpl_abs_low[pre + off])), 5),
            })

    # ----------------------------------------------------------
    # PART 2: Build Pose-Coherent-Averaged (+15 dB SNR) CIRs for ALL 895 poses!
    # ----------------------------------------------------------
    # For each pose_row and port (A, B), coherently align carrier phase at peak,
    # normalize by rxpacc (keeping true RF amplitude!), average across ~30 txns!
    pose_coh_A, pose_coh_B = {}, {}
    pose_corr_A, pose_corr_B = {}, {}
    pose_bid_A, pose_bid_B = {}, {}
    pose_coh_factor = []  # |mean(al)| / mean(|al|) -> measures phase coherence (1.0 = noiseless)

    for pr, idxs in pose_to_idx.items():
        ia = np.array(idxs)
        # Port A: slot 0 (+ slot 2 where rep==0)
        sA_list = [segs_u[ia, 0, :] / rxp_u[ia, 0:1]]
        cA_list = [corr_u[ia, 0]]
        rA_list = [rx_u[ia, 0]]
        mA2 = rep_u[ia] == 0
        if np.any(mA2):
            sA_list.append(segs_u[ia[mA2], 2, :] / rxp_u[ia[mA2], 2:3])
            cA_list.append(corr_u[ia[mA2], 2])
            rA_list.append(rx_u[ia[mA2], 2])
        sA = np.vstack(sA_list)
        cA = np.concatenate(cA_list)
        rA = np.concatenate(rA_list)

        # Port B: slot 1 (+ slot 2 where rep==1)
        sB_list = [segs_u[ia, 1, :] / rxp_u[ia, 1:2]]
        cB_list = [corr_u[ia, 1]]
        rB_list = [rx_u[ia, 1]]
        mB2 = rep_u[ia] == 1
        if np.any(mB2):
            sB_list.append(segs_u[ia[mB2], 2, :] / rxp_u[ia[mB2], 2:3])
            cB_list.append(corr_u[ia[mB2], 2])
            rB_list.append(rx_u[ia[mB2], 2])
        sB = np.vstack(sB_list)
        cB = np.concatenate(cB_list)
        rB = np.concatenate(rB_list)

        def _coh_avg(S: np.ndarray) -> tuple[np.ndarray, float]:
            # Phase-align each capture at its main peak (in [pre..pre+4]) preserving true amplitude!
            pk = pre + np.argmax(np.abs(S[:, pre:pre + 5]), axis=1)
            ph = np.angle(S[np.arange(len(S)), pk])
            al = S * np.exp(-1j * ph)[:, None]
            avg = np.mean(al, axis=0)
            cf = float(np.linalg.norm(avg[t3]) / (np.mean(np.linalg.norm(al[:, t3], axis=1)) + 1e-12))
            return avg, cf

        avgA, cfA = _coh_avg(sA)
        avgB, cfB = _coh_avg(sB)
        pose_coh_A[pr] = avgA
        pose_coh_B[pr] = avgB
        pose_corr_A[pr] = float(np.nanmean(cA))
        pose_corr_B[pr] = float(np.nanmean(cB))
        pose_bid_A[pr] = int(np.digitize(float(np.nanmedian(rA)), abs_tpl["edges"]))
        pose_bid_B[pr] = int(np.digitize(float(np.nanmedian(rB)), abs_tpl["edges"]))
        pose_coh_factor.extend([cfA, cfB])

    # Evaluate High-SNR (+15 dB Coherent Pose-Averaged) Upper-Bound Extractors on all 895 poses!
    def _e_pair_to_s(eA: float, eB: float, cA: float, cB: float) -> float:
        dA = 10.0 * math.log10(max(eA / scale_r5, 1e-18)) - 113.77 + cA
        dB = 10.0 * math.log10(max(eB / scale_r5, 1e-18)) - 113.77 + cB
        return math.tanh((dA - dB) * math.log(10.0) / 20.0)

    # Precompute LOSO angle-interpolated station templates (strictly excluding |dx - dx_t| < 0.05 m!)
    st_loso_A, st_loso_B = {}, {}
    all_st_names = sorted(st_tpl_A.keys(), key=lambda s: st_dx_map[s])
    for st in all_st_names:
        dx_t = st_dx_map[st]
        neigh = [s for s in all_st_names if abs(st_dx_map[s] - dx_t) >= 0.05]
        if not neigh:
            st_loso_A[st] = tpl_abs_low; st_loso_B[st] = tpl_abs_low; continue
        # Inverse-distance weighted average of 2 nearest non-coincident stations
        neigh.sort(key=lambda s: abs(st_dx_map[s] - dx_t))
        pick = neigh[:2]
        wts = np.array([1.0 / (abs(st_dx_map[s] - dx_t) + 0.05) for s in pick])
        wts /= np.sum(wts)
        tA = sum(w * st_tpl_A[s] for w, s in zip(wts, pick))
        tB = sum(w * st_tpl_B[s] for w, s in zip(wts, pick))
        st_loso_A[st] = tA / math.sqrt(max(float(np.sum(np.abs(tA[t3]) ** 2)), 1e-12))
        st_loso_B[st] = tB / math.sqrt(max(float(np.sum(np.abs(tB[t3]) ** 2)), 1e-12))

    # Run all high-SNR (+15 dB coherent pose-averaged) methods on the 895 poses
    coh_methods = {
        "COH_3tap_rxcal": {},
        "COH_LOSO_AngleTpl_rxcal": {},
        "COH_Geom2p_Floor_r0.02": {},
        "COH_Geom2p_Floor_r0.10": {},
        "COH_Geom3p_FloorWall_r0.05": {},
        "COH_Deconv_MP_indep": {},
        "COH_Deconv_MP_jointAB": {},
        "COH_Deconv_MP_jointAB_LOSOTpl": {},
    }

    pb_loso_A = {st: prep_mp_passband(st_loso_A[st], L=L) for st in all_st_names}
    pb_loso_B = {st: prep_mp_passband(st_loso_B[st], L=L) for st in all_st_names}

    for pr, segA in pose_coh_A.items():
        segB = pose_coh_B[pr]
        cA, cB = pose_corr_A[pr], pose_corr_B[pr]
        bA, bB = pose_bid_A[pr], pose_bid_B[pr]
        st = pose_meta[pr]["station_id"]
        dx_p = pose_meta[pr]["dx_m"]
        dt_fl, dt_wl = corridor_excess_delays_taps(np.array([dx_p]))
        dt_fl, dt_wl = float(dt_fl[0]), float(dt_wl[0])

        # 1. Coherent 3-tap sanity check
        eA_3 = float(np.sum(np.abs(segA[t3]) ** 2))
        eB_3 = float(np.sum(np.abs(segB[t3]) ** 2))
        coh_methods["COH_3tap_rxcal"][pr] = _e_pair_to_s(eA_3, eB_3, cA, cB)

        # 2. LOSO Angle-Template 1-path projection (core [-2..+5])
        tLA, tLB = st_loso_A[st], st_loso_B[st]
        aA = np.vdot(tLA[core], segA[core]) / (np.vdot(tLA[core], tLA[core]) + 1e-12)
        aB = np.vdot(tLB[core], segB[core]) / (np.vdot(tLB[core], tLB[core]) + 1e-12)
        coh_methods["COH_LOSO_AngleTpl_rxcal"][pr] = _e_pair_to_s(abs(aA) ** 2, abs(aB) ** 2, cA, cB)

        # 3. Geometry-Constrained 2-path (LoS + exact floor bounce) & 3-path (LoS + floor + wall)
        tA_bin, tB_bin = abs_tpl["bins"][bA], abs_tpl["bins"][bB]
        for lbl, rg, wl in [
            ("COH_Geom2p_Floor_r0.02", 0.02, None),
            ("COH_Geom2p_Floor_r0.10", 0.10, None),
            ("COH_Geom3p_FloorWall_r0.05", 0.05, dt_wl),
        ]:
            eA_g = geom_multipath_subtract_single(segA, tA_bin, dt_fl, wl, pre=pre, ridge=rg)
            eB_g = geom_multipath_subtract_single(segB, tB_bin, dt_fl, wl, pre=pre, ridge=rg)
            coh_methods[lbl][pr] = _e_pair_to_s(eA_g, eB_g, cA, cB)

        # 4. Frequency-Domain Deconv + FB Matrix Pencil (Per-port & Joint A+B, with absorber & LOSO templates!)
        eA_m, _ = deconv_fb_mp_single(segA, pb_bins[bA], pre=pre, reg=0.02, sv_rel=0.10, m_max=5)
        eB_m, _ = deconv_fb_mp_single(segB, pb_bins[bB], pre=pre, reg=0.02, sv_rel=0.10, m_max=5)
        coh_methods["COH_Deconv_MP_indep"][pr] = _e_pair_to_s(eA_m, eB_m, cA, cB)

        eA_j, eB_j = deconv_fb_mp_joint_pair(segA, segB, pb_bins[bA], pb_bins[bB], pre=pre, reg=0.02, sv_rel=0.10, m_max=5)
        coh_methods["COH_Deconv_MP_jointAB"][pr] = _e_pair_to_s(eA_j, eB_j, cA, cB)

        eA_jl, eB_jl = deconv_fb_mp_joint_pair(segA, segB, pb_loso_A[st], pb_loso_B[st], pre=pre, reg=0.02, sv_rel=0.10, m_max=5)
        coh_methods["COH_Deconv_MP_jointAB_LOSOTpl"][pr] = _e_pair_to_s(eA_jl, eB_jl, cA, cB)

    # ----------------------------------------------------------
    # PART 3: Single-Transaction Vectorized Tests on ALL 26,090 R5 transactions!
    # (1) PRIMARY_rebuilt, (2) TXN_LOSO_AngleTpl, (3) TXN_Geom2p_Floor_r0.05
    # ----------------------------------------------------------
    def dbm_to_r5_s(dbm_mat: np.ndarray, round4: bool = False) -> np.ndarray:
        M = np.round(dbm_mat, 4) if round4 else dbm_mat
        a = np.where(rep_u == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
        b = np.where(rep_u == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
        return np.tanh((a - b) * math.log(10.0) / 20.0)

    dbm_loso_tpl = np.full((n_use, 3), np.nan)
    dbm_geom2p = np.full((n_use, 3), np.nan)
    # Vectorized per-station processing for speed (< 1.5s for 26,090 rows!)
    win_g = slice(pre - 2, pre + 14)
    for st, idxs in st_to_idx.items():
        ia = np.array(idxs)
        tLA, tLB = st_loso_A[st], st_loso_B[st]
        nA2 = float(np.real(np.vdot(tLA[core], tLA[core]))) + 1e-12
        nB2 = float(np.real(np.vdot(tLB[core], tLB[core]))) + 1e-12
        dx_s = st_dx_map[st]
        dt_fl_s = float(corridor_excess_delays_taps(np.array([dx_s]))[0][0])

        # Precompute 2-path floor-subtraction linear filter vector w_g [16] for each of 4 power bins!
        # coef[0] = w_g^H @ y -> completely vectorized across all probes in station!
        wg_bins = []
        for tb in abs_tpl["bins"]:
            A = np.column_stack([tb[win_g], shift_template_64(tb, dt_fl_s)[win_g]])
            G = A.conj().T @ A
            G[1, 1] += 0.05 * float(np.real(G[0, 0]))
            # First row of (G^-1 A^H)
            e0 = np.array([1.0, 0.0])
            w_row = np.linalg.solve(G, e0) @ A.conj().T  # [16]
            wg_bins.append(w_row)
        wg_bins = np.array(wg_bins)  # [4, 16]

        for slot in range(3):
            is_A = np.ones(len(ia), dtype=bool) if slot == 0 else (
                np.zeros(len(ia), dtype=bool) if slot == 1 else (rep_u[ia] == 0)
            )
            Y_c = segs_u[ia, slot, core]  # [M, 8]
            a_A = (Y_c @ np.conj(tLA[core])) / nA2
            a_B = (Y_c @ np.conj(tLB[core])) / nB2
            e_lt = np.where(is_A, np.abs(a_A) ** 2, np.abs(a_B) ** 2)
            dbm_loso_tpl[ia, slot] = 10.0 * np.log10(np.maximum(e_lt / scale_r5, 1e-12) / (rxp_u[ia, slot] ** 2)) - 113.77 + corr_u[ia, slot]

            # Geometry-constrained 2-path floor subtraction
            Y_g = segs_u[ia, slot, win_g]  # [M, 16]
            bid = bin_id_u[ia, slot]
            c0 = np.sum(wg_bins[bid] * Y_g, axis=1)
            dbm_geom2p[ia, slot] = 10.0 * np.log10(np.maximum((np.abs(c0) ** 2) / scale_r5, 1e-12) / (rxp_u[ia, slot] ** 2)) - 113.77 + corr_u[ia, slot]

    txn_methods = {
        "PRIMARY_rebuilt": dbm_to_r5_s(d_r5["fp_primary_dbm"][use_idx].astype(np.float64), round4=True),
        "TXN_LOSO_AngleTpl_rxcal": dbm_to_r5_s(dbm_loso_tpl),
        "TXN_Geom2p_Floor_r0.05": dbm_to_r5_s(dbm_geom2p),
    }

    r5_report = {}
    r5_st_rows = []
    sweep_models = {}

    for mname, s_vec in txn_methods.items():
        pmap, tmap = {}, {}
        for pr, idxs in pose_to_idx.items():
            v = s_vec[idxs]; v = v[np.isfinite(v)]
            if len(v):
                pmap[pr] = float(np.mean(v)); tmap[pr] = v
        summ, tbl, sm = evaluate_r5_pose_s(pose_rows, pmap, tmap)
        r5_report[mname] = summ
        sweep_models[mname] = sm
        for row in tbl:
            r5_st_rows.append({"method": mname, **row})

    for mname, pmap in coh_methods.items():
        summ, tbl, sm = evaluate_r5_pose_s(pose_rows, pmap, None)
        r5_report[mname] = summ
        sweep_models[mname] = sm
        for row in tbl:
            r5_st_rows.append({"method": mname, **row})

    # Fallback PRIMARY sweep model from CSV if sample-only
    if len(sweep_models.get("PRIMARY_rebuilt", {}).get("dx", [])) < 4:
        pm_csv = {r["pose_row"]: r["s_PRIMARY"] for r in pose_rows if np.isfinite(r["s_PRIMARY"])}
        _, _, sweep_models["CSV_s_PRIMARY"] = evaluate_r5_pose_s(pose_rows, pm_csv, None)

    r5_elapsed = round(time.time() - t0, 2)

    # ----------------------------------------------------------
    # PART 4: C2 Driving (ALL 1,407 txns) — Single-Txn Deconv MP, Joint MP, Geom Floor, R5 Angle-Tpl!
    # ----------------------------------------------------------
    t1 = time.time()
    x_c2 = load_pair(cir_dir / "C2.npz")
    d_c2 = align_diag_by_frame_id(x_c2, load_diag(diag_dir, "C2", len(x_c2["frame_id"])))
    x_a = 5.3586
    gp = diag_dir / "geometry.json"
    if gp.exists():
        x_a = float(json.loads(gp.read_text(encoding="utf-8"))["corridor_model"]["C2_pose_manifest"]["analysis_anchor_xy_m"][0])

    u2 = np.where(d_c2["primary_used"].astype(bool))[0]
    n2 = len(u2)
    c3_2 = np.concatenate([x_c2["cir"], x_c2["repeat_cir"][:, None, :]], axis=1)
    has2 = x_c2["has_cir"][u2]
    fp2 = x_c2["fp_index"][u2]
    rxp2 = d_c2["rxpacc"][u2].astype(np.float64)
    rx2 = d_c2["rx_dbm_uncorrected"][u2].astype(np.float64)
    corr2 = rx_corr_db(rx2, params)
    rep2 = x_c2["repeat_port"][u2].astype(np.int64)
    dx2 = x_c2["x_map_m"][u2].astype(np.float64) - x_a
    yaw2 = x_c2["yaw_deg"][u2].astype(np.float64)
    txn2 = x_c2["txn"][u2].astype(np.int64)
    s_prim2 = d_c2["s_PRIMARY"][u2].astype(np.float64)
    bid2 = np.digitize(np.where(np.isfinite(rx2), rx2, -95.0), abs_tpl["edges"])

    segs2 = np.zeros((n2, 3, L), dtype=np.complex128)
    for slot in range(3):
        m = has2[:, slot] & np.isfinite(fp2[:, slot]) & (rxp2[:, slot] > 0)
        segs2[:, slot, :] = extract_aligned_64_batch(c3_2[u2, slot, :], fp2[:, slot], m, L=L, pre=pre)

    e3_2 = np.sum(np.abs(segs2[:, :, t3]) ** 2, axis=2)
    e_reg2 = (d_c2["f1"][u2].astype(np.float64) ** 2 + d_c2["f2"][u2].astype(np.float64) ** 2 + d_c2["f3"][u2].astype(np.float64) ** 2)
    sc2_m = has2 & (e_reg2 > 0) & (e3_2 > 0)
    scale_c2 = float(np.median(e3_2[sc2_m] / e_reg2[sc2_m])) if np.any(sc2_m) else 1.0

    # Prepare nearest-dx R5 angle templates for C2 transfer
    r5_dxs = np.array([st_dx_map[s] for s in all_st_names]) if all_st_names else np.array([0.0])
    dt_fl2, dt_wl2 = corridor_excess_delays_taps(dx2)

    dbm2_ang = np.full((n2, 3), np.nan)
    dbm2_g2 = np.full((n2, 3), np.nan)
    dbm2_g3 = np.full((n2, 3), np.nan)
    dbm2_mp_ind = np.full((n2, 3), np.nan)
    s2_mp_joint = np.full(n2, np.nan)

    def _e2db(e: float, rxp: float, cdb: float) -> float:
        return 10.0 * math.log10(max(e / scale_c2, 1e-12) / (rxp ** 2)) - 113.77 + cdb

    for i in range(n2):
        # Nearest R5 station template by dx
        j_st = int(np.argmin(np.abs(r5_dxs - dx2[i]))) if all_st_names else 0
        tRA = st_tpl_A[all_st_names[j_st]] if all_st_names else tpl_abs_low
        tRB = st_tpl_B[all_st_names[j_st]] if all_st_names else tpl_abs_low
        nRA = float(np.real(np.vdot(tRA[core], tRA[core]))) + 1e-12
        nRB = float(np.real(np.vdot(tRB[core], tRB[core]))) + 1e-12

        for slot in range(3):
            if not has2[i, slot] or rxp2[i, slot] <= 0:
                continue
            sg = segs2[i, slot]
            b = int(bid2[i, slot])
            tb = abs_tpl["bins"][b]
            is_A = (slot == 0) or (slot == 2 and rep2[i] == 0)
            tR = tRA if is_A else tRB
            nR = nRA if is_A else nRB
            a_r = np.vdot(tR[core], sg[core]) / nR
            dbm2_ang[i, slot] = _e2db(abs(a_r) ** 2, rxp2[i, slot], corr2[i, slot])

            e_g2 = geom_multipath_subtract_single(sg, tb, float(dt_fl2[i]), None, pre=pre, ridge=0.05)
            e_g3 = geom_multipath_subtract_single(sg, tb, float(dt_fl2[i]), float(dt_wl2[i]), pre=pre, ridge=0.05)
            dbm2_g2[i, slot] = _e2db(e_g2, rxp2[i, slot], corr2[i, slot])
            dbm2_g3[i, slot] = _e2db(e_g3, rxp2[i, slot], corr2[i, slot])

            e_mp, _ = deconv_fb_mp_single(sg, pb_bins[b], pre=pre, reg=0.03, sv_rel=0.12, m_max=4)
            dbm2_mp_ind[i, slot] = _e2db(e_mp, rxp2[i, slot], corr2[i, slot])

        # Joint A+B Deconv MP on C2 (coherently average repeated port before joint MP!)
        if has2[i, 0] and has2[i, 1]:
            sA_j = segs2[i, 0] / rxp2[i, 0]
            cA_j = corr2[i, 0]
            sB_j = segs2[i, 1] / rxp2[i, 1]
            cB_j = corr2[i, 1]
            if has2[i, 2]:
                sR = segs2[i, 2] / rxp2[i, 2]
                if rep2[i] == 0:
                    ph_rel = np.angle(np.vdot(sA_j[t3], sR[t3]))
                    sA_j = 0.5 * (sA_j + sR * np.exp(-1j * ph_rel))
                    cA_j = 0.5 * (cA_j + corr2[i, 2])
                else:
                    ph_rel = np.angle(np.vdot(sB_j[t3], sR[t3]))
                    sB_j = 0.5 * (sB_j + sR * np.exp(-1j * ph_rel))
                    cB_j = 0.5 * (cB_j + corr2[i, 2])
            eAj, eBj = deconv_fb_mp_joint_pair(sA_j, sB_j, pb_bins[int(bid2[i, 0])], pb_bins[int(bid2[i, 1])],
                                               pre=pre, reg=0.03, sv_rel=0.12, m_max=4)
            dA = 10.0 * math.log10(max(eAj / scale_c2, 1e-18)) - 113.77 + cA_j
            dB = 10.0 * math.log10(max(eBj / scale_c2, 1e-18)) - 113.77 + cB_j
            pA, pB = 10.0 ** (dA / 10.0), 10.0 ** (dB / 10.0)
            s2_mp_joint[i] = (pA - pB) / (pA + pB)

    def dbm2_to_c2_s(mat: np.ndarray) -> np.ndarray:
        mw = np.where(has2 & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
        a = np.where((rep2 == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep2 == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return (a - b) / (a + b)

    c2_s_map = {
        "PRIMARY_rebuilt": s_prim2,
        "C2_R5_AngleTpl_rxcal": dbm2_to_c2_s(dbm2_ang),
        "C2_Geom2p_Floor_r0.05": dbm2_to_c2_s(dbm2_g2),
        "C2_Geom3p_FloorWall_r0.05": dbm2_to_c2_s(dbm2_g3),
        "C2_Deconv_MP_indep": dbm2_to_c2_s(dbm2_mp_ind),
        "C2_Deconv_MP_jointAB": s2_mp_joint,
    }

    sm_prim = sweep_models.get("PRIMARY_rebuilt")
    if sm_prim is None or len(sm_prim.get("dx", [])) < 4:
        sm_prim = sweep_models.get("CSV_s_PRIMARY")

    def _eval_sm(sm: dict, dx: np.ndarray, yaw: np.ndarray) -> np.ndarray:
        s0 = np.interp(dx, sm["dx"], sm["s0"])
        c2 = np.interp(dx, sm["dx"], sm["c2"])
        s2 = np.interp(dx, sm["dx"], sm["s2"])
        th = np.deg2rad(yaw)
        return s0 + c2 * np.cos(2 * th) + s2 * np.sin(2 * th)

    pred_p2 = _eval_sm(sm_prim, dx2, yaw2)
    consec2 = np.diff(txn2) == 1
    adx2 = np.abs(dx2)
    zm2 = {
        "all": np.isfinite(dx2) & np.isfinite(yaw2),
        "near": (adx2 < 0.8) & np.isfinite(yaw2),
        "mid": (adx2 >= 0.8) & (adx2 < 2.0) & np.isfinite(yaw2),
        "far": (adx2 >= 2.0) & np.isfinite(yaw2),
    }

    c2_methods_rep = {}
    for mname, sv in c2_s_map.items():
        # Match to corresponding R5 sweep model if available
        sm_key = {
            "C2_R5_AngleTpl_rxcal": "TXN_LOSO_AngleTpl_rxcal",
            "C2_Geom2p_Floor_r0.05": "TXN_Geom2p_Floor_r0.05",
            "C2_Geom3p_FloorWall_r0.05": "COH_Geom3p_FloorWall_r0.05",
            "C2_Deconv_MP_indep": "COH_Deconv_MP_indep",
            "C2_Deconv_MP_jointAB": "COH_Deconv_MP_jointAB",
        }.get(mname, "PRIMARY_rebuilt")
        sm_m = sweep_models.get(sm_key)
        if sm_m is None or len(sm_m.get("dx", [])) < 4:
            sm_m = sm_prim
        pred_m2 = _eval_sm(sm_m, dx2, yaw2)

        ds = np.diff(sv)[consec2]; ds = ds[np.isfinite(ds)]
        jit_rms = float(np.sqrt(np.mean(ds ** 2)) / math.sqrt(2.0)) if len(ds) > 5 else None
        jit_mad = float(np.median(np.abs(ds - np.median(ds))) * 1.4826 / math.sqrt(2.0)) if len(ds) > 5 else None
        ok = np.isfinite(sv) & np.isfinite(s_prim2)
        corr_p = float(np.corrcoef(sv[ok], s_prim2[ok])[0, 1]) if np.sum(ok) > 2 else None
        c2_methods_rep[mname] = {
            "vs_PRIMARY_corr": round(corr_p, 6) if corr_p is not None else None,
            "vs_PRIMARY_bias": round(float(np.mean(sv[ok] - s_prim2[ok])), 5) if np.any(ok) else None,
            "jitter_rms_over_sqrt2": round(jit_rms, 5) if jit_rms is not None else None,
            "jitter_mad_over_sqrt2": round(jit_mad, 5) if jit_mad is not None else None,
            "res_rms_matched_sweep": {
                zn: (round(float(np.sqrt(np.mean((sv[m] - pred_m2[m]) ** 2))), 5) if np.sum(m & np.isfinite(sv)) > 0 else None)
                for zn, m in zm2.items()
            },
            "res_rms_primary_sweep": {
                zn: (round(float(np.sqrt(np.mean((sv[m] - pred_p2[m]) ** 2))), 5) if np.sum(m & np.isfinite(sv)) > 0 else None)
                for zn, m in zm2.items()
            },
        }

    # Save station CSV & angle templates CSV
    if r5_st_rows:
        cols = ["method", "station_id", "dx_m", "n_poses", "s0", "eta", "psi0_deg", "h4_amp", "h6_amp", "rms_2psi", "loso_rms"]
        with (out_dir / "02_r5_v3_station_summary.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader(); w.writerows(r5_st_rows)
    if angle_tpl_rows:
        cols = ["station_id", "dx_m", "theta_deg", "rel_tap", "mag_A", "mag_B", "mag_absLow"]
        with (out_dir / "03_measured_angle_templates.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader(); w.writerows(angle_tpl_rows)

    return {
        "r5_elapsed_s": r5_elapsed,
        "c2_elapsed_s": round(time.time() - t1, 2),
        "r5_pose_coherence_factor_median": round(float(np.median(pose_coh_factor)), 5) if pose_coh_factor else None,
        "r5_station_pulse_shape_morphing": st_shape_diag,
        "r5_methods": r5_report,
        "c2_methods": c2_methods_rep,
    }


# ============================================================
# 6. Full Simulation FFD-Equalized Matrix Pencil Upper Bound
# ============================================================

def run_sim_ffd_equalized_mp(cir_dir: Path) -> dict:
    out = {}
    for name in ("R2_aB_m45", "R5_aA_m45"):
        p = cir_dir / f"{name}.npz"
        if not p.exists():
            continue
        t0 = time.time()
        x = load_pair(p)
        cir, cir_los, pulse, fp, s_los = x["cir"], x["cir_los"], x["pulse"], x["fp_index"], x["s_los"]
        n_frames, _, n_taps = cir.shape
        pf = np.fft.fft(pulse)
        nz = np.where(np.abs(pf) > 0.05 * np.max(np.abs(pf)))[0]
        K = len(nz); Lh = K // 3
        h_idx = np.arange(K - Lh)[:, None] + np.arange(Lh + 1)[None, :]
        P_sub = pf[nz]
        H_full = np.fft.fft(cir, axis=-1)[:, :, nz] / P_sub[None, None, :]
        H_los = np.fft.fft(cir_los, axis=-1)[:, :, nz] / P_sub[None, None, :]
        p_lb = np.mean(np.abs(H_los) ** 2, axis=-1)
        s_los_band = (p_lb[:, 0] - p_lb[:, 1]) / (p_lb[:, 0] + p_lb[:, 1] + 1e-30)

        s_mp_eq = np.empty(n_frames)
        s_mp_eq_hann = np.empty(n_frames)
        for n in range(n_frames):
            ph0 = np.unwrap(np.angle(H_los[n, 0]))
            ph1 = np.unwrap(np.angle(H_los[n, 1]))
            gd0 = (-np.polyfit(nz, ph0, 1)[0] / (2 * np.pi) * n_taps) % n_taps
            gd1 = (-np.polyfit(nz, ph1, 1)[0] / (2 * np.pi) * n_taps) % n_taps
            t_mean = 0.5 * (gd0 + gd1)
            H_eq = np.empty((2, K), dtype=np.complex128)
            for pi in range(2):
                rms_p = np.sqrt(np.mean(np.abs(H_los[n, pi]) ** 2)) + 1e-30
                S_sh = (H_los[n, pi] / rms_p) * np.exp(1j * 2.0 * np.pi * nz * t_mean / n_taps)
                H_eq[pi] = H_full[n, pi] * np.conj(S_sh) / (np.abs(S_sh) ** 2 + 1e-4)
            Y0, Y1 = H_eq[0, h_idx], H_eq[1, h_idx]
            Y = np.vstack([Y0, Y1, np.conj(Y0[::-1, ::-1]), np.conj(Y1[::-1, ::-1])])
            _, sv, vh = np.linalg.svd(Y, full_matrices=False)
            M = max(1, min(int(np.sum(sv > 0.001 * sv[0])), 30))
            W = vh[:M, :].T
            z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
            tau = (-np.angle(z) / (2 * np.pi) * n_taps) % n_taps
            keep = (np.abs(z) > 0.92) & (np.abs(z) < 1.08) & (tau >= max(0.0, fp[n] - 3.0)) & (tau <= fp[n] + 60.0)
            if not np.any(keep):
                s_mp_eq[n] = s_mp_eq_hann[n] = x["s"][n]
                continue
            tau_k = np.sort(tau[keep])
            merged = [tau_k[0]]
            for tk in tau_k[1:]:
                if tk - merged[-1] >= 0.15:
                    merged.append(tk)
            tau_k = np.array(merged)

            # Unweighted LS
            D = np.exp(-1j * 2.0 * np.pi * nz[:, None] * tau_k[None, :] / n_taps)
            c1, _, _, _ = np.linalg.lstsq(D, H_eq.T, rcond=None)
            a1 = np.sqrt(np.sum(np.abs(c1) ** 2, axis=1))
            sig1 = np.where(a1 >= 0.10 * a1.max())[0]
            i1 = sig1[0] if len(sig1) else int(np.argmax(a1))
            p1 = np.abs(c1[i1]) ** 2
            s_mp_eq[n] = (p1[0] - p1[1]) / (p1[0] + p1[1] + 1e-30)

            # Hann-weighted LS
            Dh = P_sub[:, None] * D
            c2, _, _, _ = np.linalg.lstsq(Dh, (P_sub[None, :] * H_eq).T, rcond=None)
            a2 = np.sqrt(np.sum(np.abs(c2) ** 2, axis=1))
            sig2 = np.where(a2 >= 0.10 * a2.max())[0]
            i2 = sig2[0] if len(sig2) else int(np.argmax(a2))
            p2 = np.abs(c2[i2]) ** 2
            s_mp_eq_hann[n] = (p2[0] - p2[1]) / (p2[0] + p2[1] + 1e-30)

        out[name] = {
            "n_frames": int(n_frames),
            "elapsed_s": round(time.time() - t0, 2),
            "vs_s_los": {
                "baseline_30pct": summarize_errors(np.abs(x["s"] - s_los)),
                "FFD_equalized_MP": summarize_errors(np.abs(s_mp_eq - s_los)),
                "FFD_equalized_MP_hannLS": summarize_errors(np.abs(s_mp_eq_hann - s_los)),
            },
            "vs_s_los_band": {
                "baseline_30pct": summarize_errors(np.abs(x["s"] - s_los_band)),
                "FFD_equalized_MP": summarize_errors(np.abs(s_mp_eq - s_los_band)),
                "FFD_equalized_MP_hannLS": summarize_errors(np.abs(s_mp_eq_hann - s_los_band)),
            },
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder containing full *.npz files")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--out-dir", type=Path, default=Path("./gemini_cir_v3_output"))
    ap.add_argument("--skip-sim", action="store_true", help="Skip simulation FFD-equalized MP")
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    params = load_rx_params(args.diag_dir)
    print("[1/3] Building clean 64-tap absorber_03 power-stratified templates...")
    abs_tpl = build_absorber_64_templates(args.cir_dir, args.diag_dir)

    print("[2/3] Running Measured Upper-Bound (+15 dB Coherent Pose-Avg), LOSO Angle-Tpl, Geom-Floor & Deconv MP on R5_sweep + C2...")
    meas_rep = run_measured_r5_and_c2(args.cir_dir, args.diag_dir, abs_tpl, params, args.out_dir)

    sim_rep = {}
    if not args.skip_sim:
        print("[3/3] Running Full Simulation FFD-equalized Matrix Pencil (R2 / R5)...")
        sim_rep = run_sim_ffd_equalized_mp(args.cir_dir)

    full_rep = {"measured_v3": meas_rep, "simulation_ffd_eq_mp": sim_rep}
    (args.out_dir / "01_measured_upperbound_v3_report.json").write_text(
        json.dumps(full_rep, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done! Upload the output files in {args.out_dir}:")
    for p in sorted(args.out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
