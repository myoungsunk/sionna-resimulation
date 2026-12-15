#!/usr/bin/env python3
"""
CIR v4 Final Showdown — Step 1 & 2: Single-Txn Extraction + 26-Station R5 Model Fit + C2 Export
Supports all 6 methods with batched 3D SVD, exact 26-station LOSO (M4 & M5), and causal range/RX switches.

Dependencies: Python 3.9+, NumPy, Pandas (SciPy optional for M5 fallback if --eq5-archive omitted).

Example:
  python cir_v4_extract_and_fit.py \
      --cir-dir <folder with full absorber_03.npz, R5_sweep.npz, C2.npz> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --r5-range-csv <path to R5_range_direct_PRIMARY.csv> \
      --c2-base-csv <path to rf_txn_C2.csv or rf_txn_C2_recal.csv> \
      --out-dir ./cir_v4_out \
      [--stage <path to baseline stage>] \
      [--eq5-archive <path to AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip>]
"""
import argparse
import ast
import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

try:
    from scipy.optimize import least_squares
except ImportError:
    least_squares = None

C_LIGHT = 299792458.0
TS_MEAS = 1.0016025641025641e-9
H_ANCHOR = 1.800
H_TAG = 0.232
DH = H_ANCHOR - H_TAG  # 1.568 m

METHODS = (
    "PRIMARY",
    "CIR_3tap",
    "Deconv_MP_indep",
    "Deconv_MP_cons",
    "Hybrid_RX_3tap_MP",
    "Hybrid_Zone_Geom_MP",
)
ZONES = ("near", "mid", "far")
RX_CLIP_SWITCH_DBM = -83.5  # Causal probe-level saturation threshold (no position info)
THETA_NEAR_DEG = 27.0       # Causal range-derived Near threshold (matches |dx|<0.8 m)
BASE_C2_COLS_N = 34


# ============================================================
# 1. Loaders & Calibration (exact recal.py formula)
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
    return x


def load_diag(diag_dir: Path, name: str, n_rows: int) -> dict:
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
    raise FileNotFoundError(f"Could not find {name}_diag.npz with {n_rows} rows in {diag_dir}")


def align_diag_by_frame_id(x: dict, d: dict) -> dict:
    xf, df = x["frame_id"], d["frame_id"]
    if np.array_equal(xf, df):
        return d
    order = np.argsort(df)
    df_s = df[order]
    pos = np.searchsorted(df_s, xf)
    valid = (pos < len(df_s)) & (df_s[np.minimum(pos, len(df_s) - 1)] == xf)
    if not np.all(valid):
        raise ValueError("diag frame_id does not cover all primary frame_id entries")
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


def _fwd(x: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    return x - (1.0 - s) * w * np.logaddexp(0.0, (x - x0) / w)


def rx_corr_db_recal(rx_unc: np.ndarray, params: dict) -> np.ndarray:
    """Exact match to calibration/recal.py fp_recal (INPUT_GRID linear interp)."""
    grid = np.linspace(-140.0, 20.0, 16001)
    fwd_r = _fwd(grid, params["x0r"], params["wr"], params["sr"])
    out = np.full(rx_unc.shape, np.nan, dtype=np.float64)
    m = np.isfinite(rx_unc)
    if not np.any(m):
        return out
    x = np.interp(rx_unc[m], fwd_r, grid)
    u = x - params["k"]
    out[m] = u - _fwd(u, params["x0f"], params["wf"], params["sf"])
    return out


# ============================================================
# 2. Vectorized Fractional Alignment & Templates
# ============================================================

def extract_aligned_64_batch(cir_arr: np.ndarray, fp_arr: np.ndarray, valid_mask: np.ndarray,
                             L: int = 64, pre: int = 16) -> np.ndarray:
    M = cir_arr.shape[0]
    out = np.zeros((M, L), dtype=np.complex128)
    idx_m = np.where(valid_mask)[0]
    if len(idx_m) == 0:
        return out
    fp_v = fp_arr[idx_m]
    f0 = np.floor(fp_v).astype(np.int64)
    frac = fp_v - f0
    ok = (f0 - pre >= 0) & (f0 - pre + L <= cir_arr.shape[1])
    idx_m, f0, frac = idx_m[ok], f0[ok], frac[ok]
    if len(idx_m) == 0:
        return out
    taps = (f0 - pre)[:, None] + np.arange(L)[None, :]
    segs = cir_arr[idx_m[:, None], taps].astype(np.complex128)
    freqs = np.fft.fftfreq(L)
    phase = np.exp(1j * 2.0 * np.pi * frac[:, None] * freqs[None, :])
    out[idx_m] = np.fft.ifft(np.fft.fft(segs, axis=1) * phase, axis=1)
    return out


def build_absorber_64_templates(cir_dir: Path, diag_dir: Path, L: int = 64, pre: int = 16) -> dict:
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag(diag_dir, "absorber_03", len(x_abs["frame_id"])))
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp, rx = x_abs["has_cir"], x_abs["fp_index"], d_abs["rx_dbm_uncorrected"]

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
        tw = np.zeros(L, dtype=np.complex128)
        tw[pre - 4:pre + 14] = t[pre - 4:pre + 14]
        e3 = np.sum(np.abs(tw[pre + 1:pre + 4]) ** 2)
        return tw / math.sqrt(max(e3, 1e-12))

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
    bins = [_mk((rx_arr >= lo) & (rx_arr < hi)) if np.sum((rx_arr >= lo) & (rx_arr < hi)) >= 5 else tpl_all
            for lo, hi in bounds]
    return {"bins": bins, "edges": edges, "L": L, "pre": pre}


def prep_mp_passband(tpl_64: np.ndarray, L: int = 64, thr_rel: float = 0.25) -> dict:
    G_shift = np.fft.fftshift(np.fft.fft(tpl_64))
    pb_idx = np.where(np.abs(G_shift) >= thr_rel * np.max(np.abs(G_shift)))[0]
    k_rel = pb_idx - (L // 2)
    K = len(pb_idx)
    Lh = K // 3
    h_idx = np.arange(K - Lh)[:, None] + np.arange(Lh + 1)[None, :]
    return {"G_pb": G_shift[pb_idx], "pb_idx": pb_idx, "k_rel": k_rel, "K": K, "h_idx": h_idx, "L": L}


# ============================================================
# 3. Fast Batched Deconv + FB Matrix Pencil & Causal Geom2p_Floor
# ============================================================

def batched_deconv_fb_mp(segs: np.ndarray, bin_ids: np.ndarray, pb_bins: list[dict],
                         valid_mask: np.ndarray, pre: int = 16,
                         reg: float = 0.03, sv_rel: float = 0.12, m_max: int = 4,
                         batch_size: int = 2048) -> np.ndarray:
    """
    Fast batched Wiener Deconvolution + Forward-Backward Matrix Pencil over arbitrary [M, 64] probes.
    Processes by power bin in chunks of `batch_size` using NumPy batched 3D SVD.
    Returns energy_3tap_equiv [M].
    """
    M_tot, L = segs.shape
    out_e = np.full(M_tot, np.nan, dtype=np.float64)
    t3 = slice(pre + 1, pre + 4)

    for b in range(len(pb_bins)):
        idx_b = np.where(valid_mask & (bin_ids == b))[0]
        if len(idx_b) == 0:
            continue
        pb = pb_bins[b]
        G_pb = pb["G_pb"]
        pb_idx = pb["pb_idx"]
        k_rel = pb["k_rel"]
        h_idx = pb["h_idx"]
        g_den = np.abs(G_pb) ** 2 + reg * np.max(np.abs(G_pb) ** 2)
        wiener_f = np.conj(G_pb) / g_den  # [K]

        for s0 in range(0, len(idx_b), batch_size):
            chunk = idx_b[s0:s0 + batch_size]
            B = len(chunk)
            seg_c = segs[chunk]  # [B, 64]
            seg_w = np.zeros((B, L), dtype=np.complex128)
            seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
            Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]  # [B, K]
            H_hat = Y_pb * wiener_f[None, :]  # [B, K]

            # Build batched Forward-Backward Hankel [B, 2*(K-Lh), Lh+1]
            Yh = H_hat[:, h_idx]  # [B, R, C]
            Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
            _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
            M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_max)

            e_fallback = np.sum(np.abs(seg_c[:, t3]) ** 2, axis=1)
            for bi in range(B):
                try:
                    Mk = int(M_arr[bi])
                    W = vh_b[bi, :Mk, :].T  # [C, Mk]
                    z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                    dt = (-np.angle(z) / (2.0 * np.pi)) * L
                    keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
                    if not np.any(keep):
                        out_e[chunk[bi]] = e_fallback[bi]
                        continue
                    dt_k = np.sort(dt[keep])
                    merged = [dt_k[0]]
                    for dk in dt_k[1:]:
                        if dk - merged[-1] >= 0.35:
                            merged.append(dk)
                    dt_k = np.array(merged)
                    D = G_pb[:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_k[None, :] / L)
                    coef, _, _, _ = np.linalg.lstsq(D, Y_pb[bi], rcond=None)
                    amp = np.abs(coef)
                    sig = np.where((amp >= 0.25 * amp.max()) & (dt_k >= -2.0))[0]
                    i0 = sig[0] if len(sig) else int(np.argmin(np.abs(dt_k)))
                    out_e[chunk[bi]] = float(amp[i0] ** 2)
                except Exception:
                    out_e[chunk[bi]] = e_fallback[bi]
    return out_e


def build_causal_geom2p_lut(abs_tpl: dict, ridge: float = 0.05) -> dict:
    """
    Precompute linear filter row w_g[bin, lag_idx, 16] over causal floor excess delays
    dt_floor in [0.40 .. 1.65] taps (0.01 tap step -> 126 entries) for fast vectorized execution.
    """
    L, pre = abs_tpl["L"], abs_tpl["pre"]
    win_g = slice(pre - 2, pre + 14)  # 16 taps
    lags = np.linspace(0.40, 1.65, 126)
    freqs = np.fft.fftfreq(L)
    wg = np.zeros((len(abs_tpl["bins"]), len(lags), 16), dtype=np.complex128)
    for bi, tb in enumerate(abs_tpl["bins"]):
        g0 = tb[win_g]
        tb_f = np.fft.fft(tb)
        for li, lg in enumerate(lags):
            g1 = np.fft.ifft(tb_f * np.exp(-1j * 2.0 * np.pi * freqs * lg))[win_g]
            A = np.column_stack([g0, g1])
            G = A.conj().T @ A
            G[1, 1] += ridge * float(np.real(G[0, 0]))
            wg[bi, li] = np.linalg.solve(G, np.array([1.0, 0.0])) @ A.conj().T
    return {"lags": lags, "wg": wg, "win_g": win_g}


def fit_causal_range_model(r5_range_csv: Path, pose_df: pd.DataFrame) -> dict:
    """
    Fit range bias r_raw - d_geom = b0 + b1*sin(theta) solely on stationary R5 sweep
    (valid 0.5 < r < 15 m, all valid legs so both A and B txns share one unbiased causal inversion).
    """
    df_r = pd.read_csv(r5_range_csv)
    pose_dx = pose_df.set_index("pose_row")["dx_m"].to_dict()
    dx = df_r["pose_row"].map(pose_dx).to_numpy(float)
    r_raw = df_r["range_direct_m"].to_numpy(float)
    d_geom = np.sqrt(dx ** 2 + DH ** 2)
    valid = np.isfinite(r_raw) & np.isfinite(dx) & (r_raw > 0.5) & (r_raw < 15.0)
    sin_th = np.abs(dx[valid]) / d_geom[valid]
    b0, b1 = np.linalg.lstsq(np.column_stack([np.ones(int(valid.sum())), sin_th]),
                             r_raw[valid] - d_geom[valid], rcond=None)[0]
    d_grid = np.linspace(DH, 12.0, 20001)
    r_grid = d_grid + b0 + b1 * np.sqrt(np.maximum(d_grid ** 2 - DH ** 2, 0.0)) / d_grid
    d_at_27 = DH / math.cos(math.radians(THETA_NEAR_DEG))
    r_thresh_near = float(np.interp(d_at_27, d_grid, r_grid))
    return {
        "b0_m": float(b0),
        "b1_m": float(b1),
        "r_thresh_near_m": r_thresh_near,
        "d_grid": d_grid,
        "r_grid": r_grid,
        "n_fit": int(valid.sum()),
    }


def causal_range_to_geom(r_raw: np.ndarray, rng_model: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    100% causal runtime mapping from raw range_direct_m -> (is_near_causal, dt_floor_taps, theta_hat_deg).
    Invalid/missing range (not in (0.5, 15)) -> is_near_causal=False (safe fallback to Deconv_MP_indep).
    """
    r = np.asarray(r_raw, dtype=np.float64)
    valid = np.isfinite(r) & (r > 0.5) & (r < 15.0)
    d_hat = np.full_like(r, np.nan)
    d_hat[valid] = np.interp(r[valid], rng_model["r_grid"], rng_model["d_grid"])
    theta_hat = np.degrees(np.arccos(np.clip(DH / np.where(valid, d_hat, DH), 0.0, 1.0)))
    is_near = valid & (theta_hat < THETA_NEAR_DEG)
    # Exact 3D floor excess delay: d_floor^2 = d_LoS^2 + 4 * H_ANCHOR * H_TAG
    dt_floor = ((np.sqrt(np.where(valid, d_hat, DH) ** 2 + 4.0 * H_ANCHOR * H_TAG) - np.where(valid, d_hat, DH)) / C_LIGHT) / TS_MEAS
    return is_near, dt_floor, theta_hat


def extract_6_methods_dbm(x: dict, d: dict, use_idx: np.ndarray,
                          r_raw_txn: np.ndarray, abs_tpl: dict, pb_bins: list[dict],
                          geom_lut: dict, rng_model: dict, params: dict) -> tuple[dict[str, np.ndarray], dict]:
    """
    Extract corrected per-probe dBm [N_use, 3] for all 6 methods on `use_idx`.
    """
    L, pre = abs_tpl["L"], abs_tpl["pre"]
    t3 = slice(pre + 1, pre + 4)
    n_use = len(use_idx)
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has_u = x["has_cir"][use_idx]
    fp_u = x["fp_index"][use_idx]
    rxp_u = d["rxpacc"][use_idx].astype(np.float64)
    rx_u = d["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db_recal(rx_u, params)
    bid_u = np.digitize(np.where(np.isfinite(rx_u), rx_u, -95.0), abs_tpl["edges"])

    # Align all 3 slots [N_use, 3, 64]
    segs_u = np.zeros((n_use, 3, L), dtype=np.complex128)
    valid_p = has_u & np.isfinite(fp_u) & (rxp_u > 0)
    for slot in range(3):
        segs_u[:, slot, :] = extract_aligned_64_batch(c3[use_idx, slot, :], fp_u[:, slot], valid_p[:, slot], L=L, pre=pre)

    # CIR-to-reg scale ratio
    e3_u = np.sum(np.abs(segs_u[:, :, t3]) ** 2, axis=2)
    e_reg = (d["f1"][use_idx].astype(np.float64) ** 2 +
             d["f2"][use_idx].astype(np.float64) ** 2 +
             d["f3"][use_idx].astype(np.float64) ** 2)
    sc_m = valid_p & (e_reg > 0) & (e3_u > 0)
    scale_cir = float(np.median(e3_u[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0

    def _e_to_dbm(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat) & np.isfinite(corr_u)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_cir, 1e-12) / (rxp_u[m] ** 2)) - 113.77 + corr_u[m]
        return out

    # Flatten [N_use * 3, 64] for fast batched SVD
    flat_segs = segs_u.reshape(-1, L)
    flat_bid = bid_u.reshape(-1)
    flat_val = valid_p.reshape(-1)

    t0 = time.time()
    e_mp_indep = batched_deconv_fb_mp(flat_segs, flat_bid, pb_bins, flat_val,
                                      pre=pre, reg=0.03, sv_rel=0.12, m_max=4).reshape(n_use, 3)
    t_mp1 = time.time() - t0

    t0 = time.time()
    e_mp_cons = batched_deconv_fb_mp(flat_segs, flat_bid, pb_bins, flat_val,
                                     pre=pre, reg=0.05, sv_rel=0.15, m_max=3).reshape(n_use, 3)
    t_mp2 = time.time() - t0

    # Causal Geom2p_Floor energy on all probes (vectorized via LUT)
    is_near_causal, dt_fl_causal, _ = causal_range_to_geom(r_raw_txn, rng_model)
    lags = geom_lut["lags"]
    lag_idx = np.clip(np.round((dt_fl_causal - lags[0]) / (lags[1] - lags[0])).astype(np.int64), 0, len(lags) - 1)
    wg = geom_lut["wg"]  # [4, 126, 16]
    win_g = geom_lut["win_g"]
    e_geom2p = np.full((n_use, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        m = valid_p[:, slot]
        if np.any(m):
            c0 = np.sum(wg[bid_u[m, slot], lag_idx[m], :] * segs_u[m, slot, win_g], axis=1)
            e_geom2p[m, slot] = np.abs(c0) ** 2

    dbm_primary = d["fp_primary_dbm"][use_idx].astype(np.float64)
    dbm_3tap = _e_to_dbm(e3_u)
    dbm_mp_indep = _e_to_dbm(e_mp_indep)
    dbm_mp_cons = _e_to_dbm(e_mp_cons)
    dbm_geom2p = _e_to_dbm(e_geom2p)

    # Causal Hybrid 1: probe-level RX switch (> -83.5 dBm -> CIR_3tap, else Deconv_MP_indep)
    rx_clip_mask = np.isfinite(rx_u) & (rx_u > RX_CLIP_SWITCH_DBM)
    dbm_hyb_rx = np.where(rx_clip_mask, dbm_3tap, dbm_mp_indep)

    # Causal Hybrid 2: txn-level causal range switch (theta_hat < 27 deg -> Geom2p_Floor, else Deconv_MP_indep)
    near_mat = np.broadcast_to(is_near_causal[:, None], (n_use, 3))
    dbm_hyb_geom = np.where(near_mat, dbm_geom2p, dbm_mp_indep)

    stats = {
        "n_txns": int(n_use),
        "n_probes_valid": int(valid_p.sum()),
        "scale_cir_to_reg": round(scale_cir, 6),
        "mp_indep_s": round(t_mp1, 2),
        "mp_cons_s": round(t_mp2, 2),
        "hyb_rx_3tap_frac": round(float(rx_clip_mask[valid_p].mean()), 4),
        "hyb_geom_near_frac": round(float(is_near_causal.mean()), 4),
    }
    return {
        "PRIMARY": dbm_primary,
        "CIR_3tap": dbm_3tap,
        "Deconv_MP_indep": dbm_mp_indep,
        "Deconv_MP_cons": dbm_mp_cons,
        "Hybrid_RX_3tap_MP": dbm_hyb_rx,
        "Hybrid_Zone_Geom_MP": dbm_hyb_geom,
    }, stats


# ============================================================
# 4. Exact 26-Station M4/M5 Fitting & LOSO (matching station_recal.py)
# ============================================================

def free_fit(psi_rad: np.ndarray, s_vals: np.ndarray) -> tuple[np.ndarray, float]:
    X = np.column_stack([np.ones(len(psi_rad)), np.cos(2.0 * psi_rad), np.sin(2.0 * psi_rad)])
    coef = np.linalg.lstsq(X, s_vals, rcond=None)[0]
    phase = float(np.arctan2(coef[2], coef[1]) / 2.0)
    return coef, phase


def load_eq5_fitter(eq5_archive: Path | None):
    """Load exact upstream port_fit & eq5 from archive if available; else exact self-contained fallback."""
    if eq5_archive is not None and eq5_archive.is_file() and least_squares is not None:
        with ZipFile(eq5_archive) as zf:
            src = zf.read("04_eq5_analysis/code/station_sweep_eq5.py").replace(b"\r\n", b"\n")
        body = [node for node in ast.parse(src).body
                if isinstance(node, ast.FunctionDef) and node.name in ("model", "eq5", "port_fit")]
        ns = dict(np=np, least_squares=least_squares, RHO_MAX=0.999)
        exec(compile(ast.Module(body=body, type_ignores=[]), "station_sweep_eq5.py", "exec"), ns)
        return ns["port_fit"], ns["eq5"], "upstream_archive_exact"

    # Self-contained exact Eq. (1)-(2) bounded physical port fit + Eq. (5) mapping
    RHO_MAX = 0.999

    def _model_exact(q, psi_deg):
        g, rp, rm, psi_a, d_diff = q
        th = np.deg2rad(psi_deg - psi_a)
        Qp = (1.0 + g) * (1.0 + rp * np.cos(2.0 * (th + 0.5 * d_diff)))
        Qm = (1.0 - g) * (1.0 - rm * np.cos(2.0 * (th - 0.5 * d_diff)))
        return (Qp - Qm) / (Qp + Qm)

    def _eq5(q):
        g, rp, rm, psi_a, _ = q
        eta = 0.5 * (rp + rm)
        s0 = g * (1.0 - 0.5 * eta * eta) - 0.25 * eta * (rp - rm)
        return float(s0), float(eta), float(psi_a)

    def _port_fit(psi_deg, s_vals, psi0_init_deg):
        if least_squares is None:
            # Pure linear fallback if scipy absent
            coef, ph = free_fit(np.deg2rad(psi_deg), s_vals)
            eta = min(float(math.hypot(coef[1], coef[2])), RHO_MAX)
            s0 = float(coef[0])
            g = s0 / max(1.0 - 0.5 * eta * eta, 0.1)
            class _Res: pass
            r = _Res(); r.x = np.array([np.clip(g, -0.5, 0.5), eta, eta, math.degrees(ph), 0.0])
            return r
        x0 = np.array([0.0, 0.85, 0.85, psi0_init_deg, 0.0])
        lb = np.array([-0.8, 0.05, 0.05, psi0_init_deg - 45.0, -0.5])
        ub = np.array([+0.8, RHO_MAX, RHO_MAX, psi0_init_deg + 45.0, +0.5])
        return least_squares(lambda q: _model_exact(q, psi_deg) - s_vals, x0, bounds=(lb, ub))

    return _port_fit, _eq5, "self_contained_fallback"


def fit_26_stations_and_loso(pose_df: pd.DataFrame, method_pose_s: dict[str, dict[int, float]],
                             method_pose_std: dict[str, dict[int, float]],
                             method_txn_by_pose: dict[str, dict[int, np.ndarray]],
                             stage: Path | None, eq5_archive: Path | None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """
    Build exact 26-station model table (station_model_v4.csv), zone table (zone_table_v4.csv),
    and station_sweep_points_v4.csv matching run_recal_ekf.py and station_recal.py.
    """
    port_fit, eq5, eq5_source = load_eq5_fitter(eq5_archive)

    # Load baseline ST & Model from upstream stage if provided
    use_upstream_model = False
    if stage is not None and (stage / "code" / "model.py").is_file():
        os.environ.update(EQ5_DATA=str(stage / "eq5"), WORK=str(stage / "work"), BC2_ROOT=str(stage / "inputs"))
        if str(stage / "code") not in sys.path:
            sys.path.insert(0, str(stage / "code"))
        from model import AXd, Model as UpModel, ST as UP_ST, loso as up_loso, zidx as up_zidx
        base_st = UP_ST.copy(deep=True)
        _, ref_range_m4, _ = up_loso("M4")
        _, ref_range_m5, _ = up_loso("M5")
        ref_range_map = {"M4": ref_range_m4, "M5": ref_range_m5}
        use_upstream_model = True
    else:
        # Build 26-station skeleton directly from R5_pose_PRIMARY.csv
        st_rows = []
        for st_name, g in pose_df.groupby("station", sort=False):
            st_rows.append({
                "station": st_name,
                "dx": float(g["dx_m"].mean()),
                "dy": float(g["y_m"].mean()) if "y_m" in g.columns else 0.0,
                "c0": 0.0, "a": 0.0, "b": 0.0, "e0": 0.0, "ea": 0.0, "eb": 0.0,
                "r_med": 0.0, "rbias": 0.0,
            })
        base_st = pd.DataFrame(st_rows).sort_values("dx").reset_index(drop=True)
        ref_range_map = {"M4": [0.127, 0.165, 0.211], "M5": [0.127, 0.165, 0.211]}

    # Build station_sweep_points_v4.csv (all 899 poses)
    pts_df = pose_df.copy()
    for m in METHODS:
        pts_df[f"s_{m}"] = pts_df["pose_row"].map(method_pose_s[m])
        pts_df[f"packet_std_{m}"] = pts_df["pose_row"].map(method_pose_std[m])

    matched = pts_df[pts_df["eligible_recal"] == True].copy()

    def _predict_loso(st_table: pd.DataFrame, drop_i: int, kind: str, dx_vals: np.ndarray, psi_rad: np.ndarray) -> np.ndarray:
        sub = st_table.drop(drop_i).reset_index(drop=True)
        if use_upstream_model:
            return UpModel(sub, kind).hs(dx_vals + AXd, psi_rad)[0]
        sub = sub.sort_values("dx")
        cols = ("c0", "a", "b") if kind == "M4" else ("e0", "ea", "eb")
        c0i = np.interp(dx_vals, sub["dx"].to_numpy(float), sub[cols[0]].to_numpy(float))
        ai = np.interp(dx_vals, sub["dx"].to_numpy(float), sub[cols[1]].to_numpy(float))
        bi = np.interp(dx_vals, sub["dx"].to_numpy(float), sub[cols[2]].to_numpy(float))
        return c0i + ai * np.cos(2.0 * psi_rad) + bi * np.sin(2.0 * psi_rad)

    def _zone_id(dx_val: float) -> int:
        if use_upstream_model:
            return int(up_zidx(dx_val))
        return 0 if abs(dx_val) < 0.8 else (1 if abs(dx_val) < 2.0 else 2)

    model_records = []
    zone_records = []
    r5_summary = {"eq5_source": eq5_source, "used_upstream_model": use_upstream_model, "n_stations": len(base_st), "methods": {}}

    for m in METHODS:
        cur_st = base_st.copy(deep=True)
        st_eta, st_h4, st_h6, st_fit_rms = [], [], [], []
        for i, row in cur_st.iterrows():
            grp = matched[matched["station"] == row["station"]]
            deg = grp["psi_deg"].to_numpy(float)
            val = grp[f"s_{m}"].to_numpy(float)
            ok = np.isfinite(deg) & np.isfinite(val)
            deg, val = deg[ok], val[ok]
            if len(deg) < 5:
                continue
            rad = np.deg2rad(deg)
            coef, ph = free_fit(rad, val)
            fit = port_fit(deg, val, math.degrees(ph))
            s0, eta, psi0_deg = eq5(fit.x)
            s0 = round(float(s0), 4)
            eta = round(float(eta), 4)
            psi0_rad = math.radians(round(float(psi0_deg), 3))
            cur_st.loc[i, ["c0", "a", "b", "e0", "ea", "eb"]] = [
                coef[0], coef[1], coef[2], s0, eta * math.cos(2.0 * psi0_rad), eta * math.sin(2.0 * psi0_rad)
            ]
            # Harmonic diagnostics
            X2 = np.column_stack([np.ones(len(rad)), np.cos(2 * rad), np.sin(2 * rad)])
            st_fit_rms.append(float(np.sqrt(np.mean((val - X2 @ coef) ** 2))))
            st_eta.append(float(math.hypot(coef[1], coef[2])))
            if len(rad) >= 12:
                X6 = np.column_stack([np.ones(len(rad)), np.cos(2*rad), np.sin(2*rad),
                                      np.cos(4*rad), np.sin(4*rad), np.cos(6*rad), np.sin(6*rad)])
                b6 = np.linalg.lstsq(X6, val, rcond=None)[0]
                st_h4.append(float(math.hypot(b6[3], b6[4])))
                st_h6.append(float(math.hypot(b6[5], b6[6])))

        model_records.extend(cur_st.assign(calibration=m).to_dict(orient="records"))
        sigma_p = float(matched[f"packet_std_{m}"].median())

        m_info = {
            "sigma_p_median": round(sigma_p, 6),
            "eta_median": round(float(np.median(st_eta)), 5) if st_eta else None,
            "h4_median": round(float(np.median(st_h4)), 5) if st_h4 else None,
            "h6_median": round(float(np.median(st_h6)), 5) if st_h6 else None,
            "fit_rms_median": round(float(np.median(st_fit_rms)), 5) if st_fit_rms else None,
            "loso": {},
        }

        for kind in ("M5", "M4"):
            res_list = []
            c1_a, c1_b = [], []
            for i, row in cur_st.iterrows():
                grp = matched[matched["station"] == row["station"]]
                if len(grp) == 0:
                    continue
                dx_g = grp["dx_m"].to_numpy(float)
                psi_g = np.deg2rad(grp["psi_deg"].to_numpy(float))
                val_g = grp[f"s_{m}"].to_numpy(float)
                pred_g = _predict_loso(cur_st, i, kind, dx_g, psi_g)
                zid = _zone_id(float(row["dx"]))
                for pr_i, v_i, p_i in zip(grp["pose_row"].to_numpy(int), val_g, pred_g):
                    if np.isfinite(v_i) and np.isfinite(p_i):
                        res_list.append((zid, float(v_i - p_i)))
                        ts = method_txn_by_pose[m].get(pr_i)
                        if ts is not None and len(ts) >= 5:
                            rt = ts - p_i
                            c1_a.append(rt[:-1])
                            c1_b.append(rt[1:])

            c1_val = float(np.corrcoef(np.concatenate(c1_a), np.concatenate(c1_b))[0, 1]) if c1_a else np.nan
            kappa_sw = (1.0 + c1_val) / (1.0 - c1_val) if (np.isfinite(c1_val) and c1_val < 0.999) else np.nan
            res_df = pd.DataFrame(res_list, columns=["zone_id", "error"])
            z_dict = {}
            for zid, zname in enumerate(ZONES):
                err_z = res_df.loc[res_df["zone_id"] == zid, "error"].to_numpy(float)
                rmse = float(np.sqrt(np.mean(err_z ** 2))) if len(err_z) else np.nan
                rng_r = float(ref_range_map[kind][zid])
                zone_records.append({
                    "model": kind,
                    "zone": zname,
                    "loso_s_rms": rmse,
                    "loso_r_rms": rng_r,
                    "R_ss": rmse ** 2 + sigma_p ** 2 if np.isfinite(rmse) else np.nan,
                    "R_rr": rng_r ** 2,
                    "calibration": m,
                    "sigma_p": sigma_p,
                    "sigma_p_empirical": sigma_p,
                    "n_poses": int(len(err_z)),
                    "c1_lag1_loso": c1_val,
                    "kappa_s_sweep": kappa_sw,
                })
                z_dict[zname] = round(rmse, 6) if np.isfinite(rmse) else None
            m_info["loso"][kind] = {
                **z_dict,
                "c1_lag1": round(c1_val, 5) if np.isfinite(c1_val) else None,
                "kappa_s_sweep": round(kappa_sw, 4) if np.isfinite(kappa_sw) else None,
            }
        r5_summary["methods"][m] = m_info

    return pts_df, pd.DataFrame(model_records), pd.DataFrame(zone_records), r5_summary


# ============================================================
# 5. Main Pipeline (R5 26,090 txns -> C2 1,407 txns joined by txn, begin_us)
# ============================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cir-dir", type=Path, required=True)
    ap.add_argument("--diag-dir", type=Path, required=True)
    ap.add_argument("--r5-range-csv", type=Path, required=True)
    ap.add_argument("--c2-base-csv", type=Path, required=True, help="rf_txn_C2.csv (34 cols) or rf_txn_C2_recal.csv")
    ap.add_argument("--out-dir", type=Path, default=Path("./cir_v4_out"))
    ap.add_argument("--stage", type=Path, default=None, help="Optional upstream stage for exact model.py ST/LOSO")
    ap.add_argument("--eq5-archive", type=Path, default=None, help="Optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip")
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.time()
    params = load_rx_params(args.diag_dir)

    print("[1/5] Building absorber_03 64-tap power-stratified templates & LUTs...")
    abs_tpl = build_absorber_64_templates(args.cir_dir, args.diag_dir)
    pb_bins = [prep_mp_passband(tb, L=abs_tpl["L"]) for tb in abs_tpl["bins"]]
    geom_lut = build_causal_geom2p_lut(abs_tpl, ridge=0.05)

    print("[2/5] Fitting causal range bias model solely on R5_range_direct_PRIMARY.csv...")
    pose_df = pd.read_csv(args.diag_dir / "R5_pose_PRIMARY.csv")
    rng_model = fit_causal_range_model(args.r5_range_csv, pose_df)
    print(f"      b0={rng_model['b0_m']:.4f} m, b1={rng_model['b1_m']:.4f} m, Near r_thresh={rng_model['r_thresh_near_m']:.4f} m")

    print("[3/5] Running 6 single-txn methods on R5_sweep...")
    x_r5 = load_pair(args.cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag(args.diag_dir, "R5_sweep", len(x_r5["frame_id"])))
    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    fid_r5 = x_r5["frame_id"][use_r5].astype(np.int64)
    rep_r5 = x_r5["repeat_port"][use_r5].astype(np.int64)
    pr_r5 = d_r5["primary_pose_row"][use_r5].astype(np.int64)

    # Align R5_range_direct_PRIMARY.csv strictly by frame_id
    df_r5_rng = pd.read_csv(args.r5_range_csv).set_index("frame_id")
    r5_raw_range = df_r5_rng.reindex(fid_r5)["range_direct_m"].to_numpy(float)

    r5_dbm_map, r5_ext_stats = extract_6_methods_dbm(
        x_r5, d_r5, use_r5, r5_raw_range, abs_tpl, pb_bins, geom_lut, rng_model, params
    )

    # Exact R5 aggregation (matching station_recal.py: round(dbm,4) -> port mean -> tanh)
    def _r5_agg(dbm_mat: np.ndarray) -> np.ndarray:
        M = np.round(dbm_mat, 4)
        a = np.where(rep_r5 == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
        b = np.where(rep_r5 == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
        return np.tanh((a - b) * math.log(10.0) / 20.0)

    pose_to_idx: dict[int, list[int]] = {}
    for i_loc, pr_i in enumerate(pr_r5):
        if pr_i >= 0:
            pose_to_idx.setdefault(int(pr_i), []).append(i_loc)

    method_pose_s = {m: {} for m in METHODS}
    method_pose_std = {m: {} for m in METHODS}
    method_txn_by_pose = {m: {} for m in METHODS}

    for m in METHODS:
        s_vec = _r5_agg(r5_dbm_map[m])
        for pr_i, idxs in pose_to_idx.items():
            v = s_vec[idxs]
            v = v[np.isfinite(v)]
            if len(v) >= 15:
                method_pose_s[m][pr_i] = float(np.mean(v))
                method_pose_std[m][pr_i] = float(np.std(v, ddof=1))
                method_txn_by_pose[m][pr_i] = v

    # Verify exact PRIMARY pose reproduction vs R5_pose_PRIMARY.csv
    prim_ref = pose_df.set_index("pose_row")["s_PRIMARY"].to_dict()
    repro_diffs = [abs(v - prim_ref[k]) for k, v in method_pose_s["PRIMARY"].items() if k in prim_ref and np.isfinite(prim_ref[k])]
    r5_prim_max_err = float(max(repro_diffs)) if repro_diffs else None
    print(f"      R5 PRIMARY pose reproduction max |ds| = {r5_prim_max_err}")

    print("[4/5] Fitting 26-station M4/M5 models & exact LOSO...")
    pts_df, model_df, zone_df, r5_summary = fit_26_stations_and_loso(
        pose_df, method_pose_s, method_pose_std, method_txn_by_pose, args.stage, args.eq5_archive
    )
    pts_df.to_csv(args.out_dir / "station_sweep_points_v4.csv", index=False)
    model_df.to_csv(args.out_dir / "station_model_v4.csv", index=False)
    zone_df.to_csv(args.out_dir / "zone_table_v4.csv", index=False)

    print("[5/5] Running 6 single-txn methods on C2 & joining strictly by (txn, begin_us)...")
    c2_base_full = pd.read_csv(args.c2_base_csv)
    c2_base = c2_base_full.iloc[:, :BASE_C2_COLS_N].copy()
    x_c2 = load_pair(args.cir_dir / "C2.npz")
    d_c2 = align_diag_by_frame_id(x_c2, load_diag(args.diag_dir, "C2", len(x_c2["frame_id"])))
    use_c2 = np.where(d_c2["primary_used"].astype(bool))[0]
    has_c2 = x_c2["has_cir"][use_c2]
    rep_c2 = x_c2["repeat_port"][use_c2].astype(np.int64)
    txn_c2 = x_c2["txn"][use_c2].astype(np.int64)
    beg_c2 = x_c2["begin_us"][use_c2].astype(np.int64)
    s_prim_c2_ref = d_c2["s_PRIMARY"][use_c2].astype(np.float64)

    # Map C2 range_direct_m strictly by (txn, begin_us) from baseline CSV
    base_key_to_row = {(int(r.txn), int(r.begin_us)): idx for idx, r in enumerate(c2_base.itertuples(index=False)) if pd.notna(r.begin_us)}
    c2_raw_range = np.full(len(use_c2), np.nan, dtype=np.float64)
    matched_base_rows = np.full(len(use_c2), -1, dtype=np.int64)
    for i_loc in range(len(use_c2)):
        bi = base_key_to_row.get((int(txn_c2[i_loc]), int(beg_c2[i_loc])), -1)
        matched_base_rows[i_loc] = bi
        if bi >= 0:
            v = c2_base.at[bi, "range_direct_m"]
            if pd.notna(v):
                c2_raw_range[i_loc] = float(v)

    c2_dbm_map, c2_ext_stats = extract_6_methods_dbm(
        x_c2, d_c2, use_c2, c2_raw_range, abs_tpl, pb_bins, geom_lut, rng_model, params
    )

    # Exact C2 aggregation (matching drive_recal.py: unrounded dBm -> mW -> port mean -> round 5)
    def _c2_agg(dbm_mat: np.ndarray) -> np.ndarray:
        mw = np.where(has_c2 & np.isfinite(dbm_mat), np.power(10.0, dbm_mat / 10.0), np.nan)
        a = np.where((rep_c2 == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_c2 == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return np.round((a - b) / (a + b), 5)

    c2_s_vecs = {m: _c2_agg(c2_dbm_map[m]) for m in METHODS}
    c2_prim_max_err = float(np.nanmax(np.abs(c2_s_vecs["PRIMARY"] - s_prim_c2_ref)))
    print(f"      C2 PRIMARY txn reproduction max |ds| = {c2_prim_max_err}")

    # Enforce identical finite validity mask across all 6 methods (matching PRIMARY)
    common_valid_u = np.ones(len(use_c2), dtype=bool)
    for m in METHODS:
        common_valid_u &= np.isfinite(c2_s_vecs[m]) & (np.abs(c2_s_vecs[m]) <= 1.0)
    common_valid_u &= (matched_base_rows >= 0)

    # Append s_CURRENT (original s on valid rows) + s_<method> + s_common_valid to exact 1,524-row C2 CSV
    out_c2 = c2_base.copy()
    out_c2["s_CURRENT"] = np.nan
    for m in METHODS:
        out_c2[f"s_{m}"] = np.nan
    out_c2["s_common_valid"] = False

    for i_loc in range(len(use_c2)):
        bi = int(matched_base_rows[i_loc])
        if bi < 0 or not common_valid_u[i_loc]:
            continue
        ok_val = out_c2.at[bi, "ok"]
        if str(ok_val).lower() != "true":
            continue
        out_c2.at[bi, "s_CURRENT"] = float(out_c2.at[bi, "s"]) if pd.notna(out_c2.at[bi, "s"]) else np.nan
        for m in METHODS:
            out_c2.at[bi, f"s_{m}"] = float(c2_s_vecs[m][i_loc])
        out_c2.at[bi, "s_common_valid"] = True

    out_c2.to_csv(args.out_dir / "rf_txn_C2_v4.csv", index=False)

    # Pre-EKF C2 diagnostic summary (jitter & matched M5/M4 sweep residual)
    x_a = 5.3586
    gp = args.diag_dir / "geometry.json"
    if gp.exists():
        x_a = float(json.loads(gp.read_text(encoding="utf-8"))["corridor_model"]["C2_pose_manifest"]["analysis_anchor_xy_m"][0])
    dx2 = x_c2["x_map_m"][use_c2].astype(float) - x_a
    yaw2 = x_c2["yaw_deg"][use_c2].astype(float)
    consec2 = np.diff(txn_c2) == 1
    adx2 = np.abs(dx2)
    zm2 = {"all": np.isfinite(dx2) & np.isfinite(yaw2),
           "near": (adx2 < 0.8) & np.isfinite(yaw2),
           "mid": (adx2 >= 0.8) & (adx2 < 2.0) & np.isfinite(yaw2),
           "far": (adx2 >= 2.0) & np.isfinite(yaw2)}

    c2_diag = {}
    for m in METHODS:
        sv = c2_s_vecs[m]
        ds = np.diff(sv)[consec2]; ds = ds[np.isfinite(ds)]
        sub_st = model_df[model_df["calibration"] == m].sort_values("dx")
        # Average duplicate dx stations cleanly for quick preview
        th = np.deg2rad(yaw2)
        res_preview = {}
        for kind, cols in (("M5", ("e0", "ea", "eb")), ("M4", ("c0", "a", "b"))):
            if len(sub_st) >= 2:
                g_dx = sub_st.groupby("dx", as_index=False)[list(cols)].mean().sort_values("dx")
                p0 = np.interp(dx2, g_dx["dx"], g_dx[cols[0]])
                pa = np.interp(dx2, g_dx["dx"], g_dx[cols[1]])
                pb = np.interp(dx2, g_dx["dx"], g_dx[cols[2]])
                pred = p0 + pa * np.cos(2 * th) + pb * np.sin(2 * th)
                res_preview[kind] = {
                    zn: (round(float(np.sqrt(np.mean((sv[zm] - pred[zm]) ** 2))), 5) if np.any(zm & np.isfinite(sv)) else None)
                    for zn, zm in zm2.items()
                }
        ok = np.isfinite(sv) & np.isfinite(s_prim_c2_ref)
        c2_diag[m] = {
            "n_valid_joined": int(out_c2["s_common_valid"].sum()),
            "vs_PRIMARY_corr": round(float(np.corrcoef(sv[ok], s_prim_c2_ref[ok])[0, 1]), 6) if ok.sum() > 2 else None,
            "vs_PRIMARY_bias": round(float(np.mean(sv[ok] - s_prim_c2_ref[ok])), 5) if ok.any() else None,
            "jitter_rms_over_sqrt2": round(float(np.sqrt(np.mean(ds ** 2)) / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
            "jitter_mad_over_sqrt2": round(float(np.median(np.abs(ds - np.median(ds))) * 1.4826 / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
            "res_rms_preview": res_preview,
        }

    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "causal_range_model": {k: v for k, v in rng_model.items() if not isinstance(v, np.ndarray)},
        "r5_extraction": {**r5_ext_stats, "primary_pose_repro_max_err": r5_prim_max_err},
        "r5_26station_models": r5_summary,
        "c2_extraction": {**c2_ext_stats, "primary_txn_repro_max_err": c2_prim_max_err,
                          "c2_csv_rows": int(len(out_c2)), "c2_common_valid_rows": int(out_c2["s_common_valid"].sum())},
        "c2_pre_ekf_diagnostics": c2_diag,
    }
    (args.out_dir / "01_v4_extract_and_loso_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Outputs in {args.out_dir}:")
    for p in sorted(args.out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
