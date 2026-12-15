#!/usr/bin/env python3
"""
CIR Purification v5:
  1) Continuous power-interpolated complex template G(f; P_rx) from absorber_03
  2) LoS-Bounded Residual Matrix Pencil (Step 1: bounded LoS tau1 in [-0.75, +0.40] taps;
     Step 2: residual spectrum Wiener deconv + batched 3D SVD FB-MP for post-LoS multipath tau_m >= tau1 + tau_min;
     Step 3: multipath-only Ridge regularized joint refit; Cluster-Merged MP excluded)
  3) Purifier-specific differential absorber_03 compression calibration (diff_selfcal, anchored to recal.py in3-5 RX curve)
  4) Lossless smooth sigmoid hybrid blending exact PRIMARY (no FFT-shift loss) at high saturation with V5_ResMP_t08_selfcal
  5) Built-in evaluation on: absorber_03 (P0..P8 linearity & D constancy), reflection_02, R5_sweep (26-station M5/M4 LOSO),
     B (Loop) & C2 (Zigzag) Open-Loop S2 residuals/bias, and Fixed C6 EKF (22st_lin + contR + kappa_r=6.98, matched & fixed).

Strict no-leakage invariants:
  - Templates and differential self-calibration curves are fitted SOLELY on bench absorber_03.
  - Station models and zone variances are fitted SOLELY on stationary R5_sweep.
  - B and C2 driving logs are strictly held-out evaluation sets.

Example:
  python cir_purification_v5.py \
      --cir-dir <folder with full absorber_03.npz, R5_sweep.npz, C2.npz, [reflection_02.npz, B.npz]> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --b-cir-dir <optional folder containing B.npz and B_diag.npz> \
      --stage <optional upstream baseline stage folder for exact M5/LOSO and C6 EKF replay> \
      --eq5-archive <optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip> \
      --out-dir ./cir_v5_out
"""
import argparse
import ast
import json
import math
import os
import re
import shutil
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

try:
    from scipy.optimize import least_squares
except ImportError:
    least_squares = None

METHODS = (
    "PRIMARY",
    "V4_Deconv_MP_indep",
    "V5_ContTpl_MP_selfcal",
    "V5_ResMP_t08_primcal",
    "V5_ResMP_t08_selfcal",
    "V5_ResMP_t12_selfcal",
    "V5_Hybrid_Smooth_PRIM_ResMP",
)
MODELS = ("M5", "M4")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]

L_FFT = 64
PRE_TAP = 16
T3_SLICE = slice(PRE_TAP + 1, PRE_TAP + 4)

# LoS-Bounded Residual MP hyperparameters (fixed a priori from physics / bench)
TAU1_MIN = -0.75
TAU1_MAX = +0.40
TAU1_STEPS = 47        # 0.025 tap step
RIDGE_MP = 0.05        # Multipath-only Ridge penalty (zero penalty on LoS)
REG_WIENER = 0.03      # Passband Wiener regularization
SV_REL_RES = 0.18      # Residual SVD rank threshold
M_RES_MAX = 3          # Max multipath poles extracted from residual
HYB_CENTER_DBM = -84.5 # Smooth sigmoid center (clipping transition)
HYB_WIDTH_DB = 1.0     # Smooth sigmoid transition width (dB)

# Fixed C6 EKF evaluation parameters (validated in continuity ablation; zero drive fitting)
BOX_OFFSET = {"B": 49.8, "C2": 41.7}
B_LAP_BOUNDARY = 544.2
KAPPA_S_BASE = 7.309
KAPPA_R_SWEEP = 6.98
DYF = np.array([1.0, 1.68, 1.27])
ZONE_DX_KNOTS = np.array([0.40, 1.40, 2.65])
ZONE_DY_KNOTS = np.array([0.075, 0.25, 0.40])
MERGE_GAP_M = 0.05
BASE_DRIVE_COLS_N = 34


# ============================================================
# 1. Loaders & Exact recal.py Calibration
# ============================================================

def find_file(name: str, dirs: list[Path | None]) -> Path | None:
    for d in dirs:
        if d is None:
            continue
        for p in (d / name, d / "full" / name, d / "sample" / name, d / "inputs" / name):
            if p.is_file():
                return p
    return None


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


def load_diag(name: str, n_rows: int, search_dirs: list[Path | None]) -> dict:
    sub = "sample" if n_rows <= 256 else "full"
    for d in search_dirs:
        if d is None:
            continue
        for p in (
            d / sub / f"{name}_diag.npz",
            d / "full" / f"{name}_diag.npz",
            d / "sample" / f"{name}_diag.npz",
            d / f"{name}_diag.npz",
        ):
            if p.is_file():
                with np.load(p, allow_pickle=False) as f:
                    dd = {k: f[k] for k in f.files}
                if len(dd["frame_id"]) == n_rows:
                    return dd
    raise FileNotFoundError(f"Could not find {name}_diag.npz with {n_rows} rows")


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
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))["params_sr0.05_sf0.05"]
    return {"x0r": -79.678, "wr": 7.989, "x0f": -84.693, "wf": 5.927, "k": 2.697, "sr": 0.05, "sf": 0.05}


def _fwd(x: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    return x - (1.0 - s) * w * np.logaddexp(0.0, (x - x0) / w)


def rx_corr_db_recal(rx_unc: np.ndarray, params: dict) -> np.ndarray:
    """Exact match to recal.py fp_recal (INPUT_GRID linear interpolation)."""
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
# 2. Vectorized Fractional Alignment & Continuous Template Model
# ============================================================

def extract_aligned_64_batch(cir_arr: np.ndarray, fp_arr: np.ndarray, valid_mask: np.ndarray,
                             L: int = L_FFT, pre: int = PRE_TAP) -> np.ndarray:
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


def build_continuous_absorber_templates(x_abs: dict, d_abs: dict,
                                        L: int = L_FFT, pre: int = PRE_TAP) -> dict:
    """
    Build both discrete 4-bin templates (for v4 parity) and continuous power-interpolated
    complex template G_pb(f; P_rx) from absorber_03.
    """
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp, rx = x_abs["has_cir"], x_abs["fp_index"], d_abs["rx_dbm_uncorrected"]
    core = slice(pre - 2, pre + 7)

    segs_all, rx_all = [], []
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
        e3 = np.sum(np.abs(tw[T3_SLICE]) ** 2)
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

    tpl_bins, rx_centers = [], []
    for lo, hi in bounds:
        mb = (rx_arr >= lo) & (rx_arr < hi)
        if np.sum(mb) >= 5:
            tpl_bins.append(_mk(mb))
            rx_centers.append(float(np.median(rx_arr[mb])))
        else:
            tpl_bins.append(tpl_all.copy())
            rx_centers.append(float(np.median(rx_arr)))

    tpl_bins = np.array(tpl_bins, dtype=np.complex128)  # [4, 64]
    rx_centers = np.array(rx_centers, dtype=np.float64)

    # Ensure strictly increasing rx_centers for smooth interpolation
    order = np.argsort(rx_centers)
    rx_centers = rx_centers[order]
    tpl_bins = tpl_bins[order]

    # Common contiguous passband where mean |G| >= 0.25 * max
    G_bins_full = np.fft.fftshift(np.fft.fft(tpl_bins, axis=1), axes=1)  # [4, 64]
    pb_idx = np.where(np.mean(np.abs(G_bins_full), axis=0) >= 0.25 * np.max(np.mean(np.abs(G_bins_full), axis=0)))[0]
    k_rel = pb_idx - (L // 2)
    K = len(pb_idx)
    Lh = K // 3
    h_idx = np.arange(K - Lh)[:, None] + np.arange(Lh + 1)[None, :]

    # Per-bin passbands for exact v4 parity
    pb_v4 = []
    for tb in tpl_bins:
        Gs = np.fft.fftshift(np.fft.fft(tb))
        pbi = np.where(np.abs(Gs) >= 0.25 * np.max(np.abs(Gs)))[0]
        kr = pbi - (L // 2)
        Kv = len(pbi)
        Lhv = Kv // 3
        hi = np.arange(Kv - Lhv)[:, None] + np.arange(Lhv + 1)[None, :]
        pb_v4.append({"G_pb": Gs[pbi], "pb_idx": pbi, "k_rel": kr, "h_idx": hi, "L": L})

    return {
        "L": L, "pre": pre,
        "edges": edges,
        "rx_centers": rx_centers,
        "tpl_bins": tpl_bins,
        "G_bins_pb": G_bins_full[:, pb_idx],  # [4, K]
        "pb_idx": pb_idx,
        "k_rel": k_rel,
        "h_idx": h_idx,
        "pb_v4": pb_v4,
    }


def interp_continuous_G_pb(rx_vals: np.ndarray, tpl_model: dict) -> np.ndarray:
    """
    Continuous complex template G_pb(f; P_rx) linearly interpolated along P_rx
    and normalized to exact unit time-domain 3-tap energy.
    """
    rc = tpl_model["rx_centers"]
    r = np.clip(np.where(np.isfinite(rx_vals), rx_vals, rc[0]), rc[0], rc[-1])
    idx = np.clip(np.searchsorted(rc, r, side="right") - 1, 0, len(rc) - 2)
    den = np.maximum(rc[idx + 1] - rc[idx], 1e-6)
    alpha = (r - rc[idx]) / den
    G_i = (1.0 - alpha[:, None]) * tpl_model["G_bins_pb"][idx] + alpha[:, None] * tpl_model["G_bins_pb"][idx + 1]
    t_i = (1.0 - alpha[:, None]) * tpl_model["tpl_bins"][idx, T3_SLICE] + alpha[:, None] * tpl_model["tpl_bins"][idx + 1, T3_SLICE]
    e3_nrm = np.sqrt(np.sum(np.abs(t_i) ** 2, axis=1))
    return G_i / np.maximum(e3_nrm[:, None], 1e-12)


# ============================================================
# 3. Core Extractors: v4 Benchmark, Continuous-Tpl MP, and LoS-Bounded Residual MP
# ============================================================

def batched_v4_deconv_mp(segs: np.ndarray, rx_vals: np.ndarray, tpl_model: dict,
                         valid_mask: np.ndarray, use_continuous_tpl: bool = False,
                         reg: float = REG_WIENER, sv_rel: float = 0.12, m_max: int = 4,
                         batch_size: int = 2048) -> np.ndarray:
    """
    Unconstrained Wiener Deconvolution + Batched 3D SVD FB Matrix Pencil.
    use_continuous_tpl=False reproduces exact v4 Deconv_MP_indep; True uses continuous G(f; P_rx).
    """
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    out_e = np.full(M_tot, np.nan, dtype=np.float64)

    if not use_continuous_tpl:
        bin_ids = np.digitize(np.where(np.isfinite(rx_vals), rx_vals, -95.0), tpl_model["edges"])
        for b, pb in enumerate(tpl_model["pb_v4"]):
            idx_b = np.where(valid_mask & (bin_ids == b))[0]
            if len(idx_b) == 0:
                continue
            G_pb, pb_idx, k_rel, h_idx = pb["G_pb"], pb["pb_idx"], pb["k_rel"], pb["h_idx"]
            wiener_f = np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg * np.max(np.abs(G_pb) ** 2))
            for s0 in range(0, len(idx_b), batch_size):
                chunk = idx_b[s0:s0 + batch_size]
                B = len(chunk)
                seg_c = segs[chunk]
                seg_w = np.zeros((B, L), dtype=np.complex128)
                seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
                Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
                H_hat = Y_pb * wiener_f[None, :]
                Yh = H_hat[:, h_idx]
                Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
                _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
                M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_max)
                e_fb = np.sum(np.abs(seg_c[:, T3_SLICE]) ** 2, axis=1)
                for bi in range(B):
                    try:
                        Mk = int(M_arr[bi])
                        W = vh_b[bi, :Mk, :].T
                        z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                        dt = (-np.angle(z) / (2.0 * np.pi)) * L
                        keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
                        if not np.any(keep):
                            out_e[chunk[bi]] = e_fb[bi]; continue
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
                        out_e[chunk[bi]] = e_fb[bi]
        return out_e

    # Continuous power-interpolated template path
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]
    idx_v = np.where(valid_mask)[0]
    for s0 in range(0, len(idx_v), batch_size):
        chunk = idx_v[s0:s0 + batch_size]
        B = len(chunk)
        seg_c = segs[chunk]
        seg_w = np.zeros((B, L), dtype=np.complex128)
        seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
        Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
        G_pb = interp_continuous_G_pb(rx_vals[chunk], tpl_model)
        g_max2 = np.max(np.abs(G_pb) ** 2, axis=1, keepdims=True)
        H_hat = Y_pb * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg * g_max2)
        Yh = H_hat[:, h_idx]
        Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
        _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
        M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_max)
        e_fb = np.sum(np.abs(seg_c[:, T3_SLICE]) ** 2, axis=1)
        for bi in range(B):
            try:
                Mk = int(M_arr[bi])
                W = vh_b[bi, :Mk, :].T
                z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                dt = (-np.angle(z) / (2.0 * np.pi)) * L
                keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
                if not np.any(keep):
                    out_e[chunk[bi]] = e_fb[bi]; continue
                dt_k = np.sort(dt[keep])
                merged = [dt_k[0]]
                for dk in dt_k[1:]:
                    if dk - merged[-1] >= 0.35:
                        merged.append(dk)
                dt_k = np.array(merged)
                D = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_k[None, :] / L)
                coef, _, _, _ = np.linalg.lstsq(D, Y_pb[bi], rcond=None)
                amp = np.abs(coef)
                sig = np.where((amp >= 0.25 * amp.max()) & (dt_k >= -2.0))[0]
                i0 = sig[0] if len(sig) else int(np.argmin(np.abs(dt_k)))
                out_e[chunk[bi]] = float(amp[i0] ** 2)
            except Exception:
                out_e[chunk[bi]] = e_fb[bi]
    return out_e


def batched_los_bounded_residual_mp(segs: np.ndarray, rx_vals: np.ndarray, tpl_model: dict,
                                    valid_mask: np.ndarray, tau_mins: tuple[float, ...] = (0.8, 1.2),
                                    ridge_mp: float = RIDGE_MP, reg_w: float = REG_WIENER,
                                    sv_rel: float = SV_REL_RES, m_res_max: int = M_RES_MAX,
                                    batch_size: int = 2048) -> tuple[dict[float, np.ndarray], dict]:
    """
    LoS-Bounded Residual MP sharing Step 1 (bounded LoS pinning) and Step 2 (residual SVD + eigvals)
    across all requested `tau_mins` for ~2x speedup.
      - Step 1: tau1 = argmax_{tau in [TAU1_MIN, TAU1_MAX]} |<G_pb * e(tau), Y_pb>|
      - Step 2: Y_res = Y_pb - a1_0 * G_pb * e(tau1) -> Wiener deconv -> batched FB-MP poles
      - Step 3: For each tau_min, keep causal post-LoS poles dt >= tau1 + tau_min and solve
                multipath-only Ridge LS (zero penalty on LoS).
    """
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]

    out_map = {tm: np.full(M_tot, np.nan, dtype=np.float64) for tm in tau_mins}
    tau1_all = np.full(M_tot, np.nan, dtype=np.float64)
    nmp_all = {tm: np.zeros(M_tot, dtype=np.int32) for tm in tau_mins}

    tau1_grid = np.linspace(TAU1_MIN, TAU1_MAX, TAU1_STEPS)
    E_tau1 = np.exp(-1j * 2.0 * np.pi * tau1_grid[:, None] * k_rel[None, :] / L)  # [47, K]

    idx_v = np.where(valid_mask)[0]
    for s0 in range(0, len(idx_v), batch_size):
        chunk = idx_v[s0:s0 + batch_size]
        B = len(chunk)
        seg_c = segs[chunk]
        seg_w = np.zeros((B, L), dtype=np.complex128)
        seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
        Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
        G_pb = interp_continuous_G_pb(rx_vals[chunk], tpl_model)

        # Step 1: Bounded LoS delay pinning
        GY = np.conj(G_pb) * Y_pb
        proj = GY @ np.conj(E_tau1).T  # [B, 47]
        best_g = np.argmax(np.abs(proj), axis=1)
        tau1 = tau1_grid[best_g]
        g_norm2 = np.sum(np.abs(G_pb) ** 2, axis=1) + 1e-12
        a1_0 = proj[np.arange(B), best_g] / g_norm2
        e1_0 = np.abs(a1_0) ** 2

        # Step 2: Residual spectrum Wiener deconvolution + Batched 3D SVD FB-MP
        D1 = G_pb * E_tau1[best_g]
        Y_res = Y_pb - a1_0[:, None] * D1
        res_ratio = np.sum(np.abs(Y_res) ** 2, axis=1) / (np.sum(np.abs(Y_pb) ** 2, axis=1) + 1e-12)

        g_max2 = np.max(np.abs(G_pb) ** 2, axis=1, keepdims=True)
        H_res = Y_res * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg_w * g_max2)
        Yh = H_res[:, h_idx]
        Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
        _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
        M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_res_max)

        # Step 3: Shared eigvals -> per-tau_min Ridge refit
        for bi in range(B):
            gi = chunk[bi]
            t1 = float(tau1[bi])
            tau1_all[gi] = t1
            if res_ratio[bi] < 0.02:
                for tm in tau_mins:
                    out_map[tm][gi] = float(e1_0[bi])
                continue
            try:
                Mk = int(M_arr[bi])
                W = vh_b[bi, :Mk, :].T
                z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                dt = (-np.angle(z) / (2.0 * np.pi)) * L
                base_keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt <= 24.0)
            except Exception:
                for tm in tau_mins:
                    out_map[tm][gi] = float(e1_0[bi])
                continue

            for tm in tau_mins:
                keep = base_keep & (dt >= t1 + tm)
                if not np.any(keep):
                    out_map[tm][gi] = float(e1_0[bi])
                    continue
                dt_mp = np.sort(dt[keep])
                merged = [dt_mp[0]]
                for dk in dt_mp[1:]:
                    if dk - merged[-1] >= 0.45:
                        merged.append(dk)
                dt_mp = np.array(merged[:m_res_max])
                nmp_all[tm][gi] = len(dt_mp)
                try:
                    D_mp = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_mp[None, :] / L)
                    D = np.column_stack([D1[bi], D_mp])
                    Gram = D.conj().T @ D
                    g00 = float(np.real(Gram[0, 0]))
                    for j in range(1, Gram.shape[0]):
                        Gram[j, j] += ridge_mp * g00
                    coef = np.linalg.solve(Gram, D.conj().T @ Y_pb[bi])
                    out_map[tm][gi] = float(abs(coef[0]) ** 2)
                except Exception:
                    out_map[tm][gi] = float(e1_0[bi])

    valid_t1 = tau1_all[valid_mask]
    diag_stats = {
        "tau1_p10_50_90": [round(float(v), 3) for v in np.percentile(valid_t1, [10, 50, 90])] if valid_t1.size else None,
        "mean_n_mp": {f"t{tm}": round(float(np.mean(nmp_all[tm][valid_mask])), 3) for tm in tau_mins},
    }
    return out_map, diag_stats


# ============================================================
# 4. Purifier-Specific Differential Bench Self-Calibration (absorber_03)
# ============================================================

def fit_differential_selfcal(rx_abs: np.ndarray, fp_reg_unc: np.ndarray, fp_pur_unc: np.ndarray,
                             valid_mask: np.ndarray, n_knots: int = 8) -> dict:
    """
    Fit smooth differential compression offset delta_m(P_rx) = median(fp_pur_unc - fp_reg_unc | P_rx)
    solely on clean bench absorber_03 captures.
    Subtracting delta_m(P_rx) after adding recal.py PRIMARY correction anchors the purifier to the
    in3-5 calibrated scale at EVERY RX level while eliminating power-dependent purifier gain drift.
    """
    m = valid_mask & np.isfinite(rx_abs) & np.isfinite(fp_reg_unc) & np.isfinite(fp_pur_unc)
    r = rx_abs[m]
    diff = fp_pur_unc[m] - fp_reg_unc[m]
    if r.size < 20:
        return {"rx_knots": [-95.0, -80.0], "delta_db": [0.0, 0.0], "n_fit": int(r.size)}
    qs = np.linspace(0.0, 100.0, n_knots + 1)
    edges = np.percentile(r, qs)
    knots_x, knots_y = [], []
    for i in range(n_knots):
        lo, hi = edges[i], edges[i + 1]
        mb = (r >= lo) & (r <= hi if i == n_knots - 1 else r < hi)
        if np.sum(mb) >= 5:
            knots_x.append(float(np.median(r[mb])))
            knots_y.append(float(np.median(diff[mb])))
    order = np.argsort(knots_x)
    kx = np.array(knots_x)[order]
    ky = np.array(knots_y)[order]
    # Remove duplicate x knots if sample has tiny RX range
    uniq_x, uniq_y = [float(kx[0])], [[float(ky[0])]]
    for x_i, y_i in zip(kx[1:], ky[1:]):
        if x_i - uniq_x[-1] < 0.05:
            uniq_y[-1].append(float(y_i))
        else:
            uniq_x.append(float(x_i))
            uniq_y.append([float(y_i)])
    ky_final = [float(np.mean(v)) for v in uniq_y]
    return {
        "rx_knots": [round(v, 4) for v in uniq_x],
        "delta_db": [round(v, 5) for v in ky_final],
        "n_fit": int(r.size),
        "span_db": round(float(max(ky_final) - min(ky_final)), 4),
    }


def apply_differential_selfcal(rx_vals: np.ndarray, selfcal: dict) -> np.ndarray:
    kx = np.asarray(selfcal["rx_knots"], dtype=np.float64)
    ky = np.asarray(selfcal["delta_db"], dtype=np.float64)
    out = np.zeros_like(rx_vals, dtype=np.float64)
    m = np.isfinite(rx_vals)
    if np.any(m):
        out[m] = np.interp(rx_vals[m], kx, ky)
    return out


def eval_bench_absorber_and_reflection(x_abs: dict, d_abs: dict, diag_dir: Path,
                                       tpl_model: dict, params: dict,
                                       x_ref: dict | None = None, d_ref: dict | None = None) -> tuple[dict, dict, float]:
    """
    Run all extractors on absorber_03 to:
      1) Fit purifier-specific differential self-calibration curves (diff_selfcal).
      2) Verify P0..P8 linearity and Port A-B difference constancy D(P).
      3) Optionally check reflection_02 multipath suppression vs absorber_03.
    """
    n_abs = len(x_abs["frame_id"])
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp = x_abs["has_cir"], x_abs["fp_index"]
    rxp = d_abs["rxpacc"].astype(np.float64)
    rx_u = d_abs["rx_dbm_uncorrected"].astype(np.float64)
    fp_reg_u = d_abs["fp_dbm_uncorrected"].astype(np.float64)
    corr_prim = rx_corr_db_recal(rx_u, params)
    valid_p = has & np.isfinite(fp) & (rxp > 0) & np.isfinite(rx_u)

    segs = np.zeros((n_abs, 3, L_FFT), dtype=np.complex128)
    for slot in range(3):
        segs[:, slot, :] = extract_aligned_64_batch(c3[:, slot, :], fp[:, slot], valid_p[:, slot])

    # Common absorber CIR-to-reg scale (for raw dBm display only; differential selfcal absorbs any constant!)
    e_reg = d_abs["f1"].astype(float) ** 2 + d_abs["f2"].astype(float) ** 2 + d_abs["f3"].astype(float) ** 2
    e3_int = np.zeros((n_abs, 3), dtype=np.float64)
    for slot in range(3):
        m = valid_p[:, slot]
        f0 = np.floor(fp[m, slot]).astype(np.int64)
        idx_r = np.where(m)[0]
        taps = (f0 + 1)[:, None] + np.arange(3)[None, :]
        e3_int[m, slot] = np.sum(np.abs(c3[idx_r[:, None], slot, taps].astype(np.complex128)) ** 2, axis=1)
    sc_m = valid_p & (e_reg > 0) & (e3_int > 0)
    scale_abs = float(np.median(e3_int[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_abs, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_abs, 1e-12) / (rxp[m] ** 2)) - 113.77
        return out

    flat_segs = segs.reshape(-1, L_FFT)
    flat_rx = rx_u.reshape(-1)
    flat_val = valid_p.reshape(-1)

    e_v4 = batched_v4_deconv_mp(flat_segs, flat_rx, tpl_model, flat_val, use_continuous_tpl=False).reshape(n_abs, 3)
    e_cont = batched_v4_deconv_mp(flat_segs, flat_rx, tpl_model, flat_val, use_continuous_tpl=True).reshape(n_abs, 3)
    res_map, res_diag_abs = batched_los_bounded_residual_mp(flat_segs, flat_rx, tpl_model, flat_val, tau_mins=(0.8, 1.2))
    e_r08 = res_map[0.8].reshape(n_abs, 3)
    e_r12 = res_map[1.2].reshape(n_abs, 3)

    unc_cont = _e_to_unc(e_cont)
    unc_r08 = _e_to_unc(e_r08)
    unc_r12 = _e_to_unc(e_r12)

    # Fit differential bench self-calibration curves ONLY on absorber_03
    selfcals = {
        "V5_ContTpl_MP_selfcal": fit_differential_selfcal(rx_u, fp_reg_u, unc_cont, valid_p),
        "V5_ResMP_t08_selfcal":  fit_differential_selfcal(rx_u, fp_reg_u, unc_r08, valid_p),
        "V5_ResMP_t12_selfcal":  fit_differential_selfcal(rx_u, fp_reg_u, unc_r12, valid_p),
    }

    # Build calibrated absorber_03 dBm per method for P0..P8 bench check
    dbm_prim = fp_reg_u + corr_prim
    dbm_r08_sc = unc_r08 + corr_prim - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t08_selfcal"])
    w_hyb = 1.0 / (1.0 + np.exp(-np.clip((rx_u - HYB_CENTER_DBM) / HYB_WIDTH_DB, -40.0, 40.0)))
    abs_dbm_map = {
        "PRIMARY": dbm_prim,
        "V4_Deconv_MP_indep": _e_to_unc(e_v4) + corr_prim,
        "V5_ContTpl_MP_selfcal": unc_cont + corr_prim - apply_differential_selfcal(rx_u, selfcals["V5_ContTpl_MP_selfcal"]),
        "V5_ResMP_t08_primcal": unc_r08 + corr_prim,
        "V5_ResMP_t08_selfcal": dbm_r08_sc,
        "V5_ResMP_t12_selfcal": unc_r12 + corr_prim - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t12_selfcal"]),
        "V5_Hybrid_Smooth_PRIM_ResMP": w_hyb * dbm_prim + (1.0 - w_hyb) * dbm_r08_sc,
    }

    # Check P0..P8 linearity & D(P) constancy using bench_sessions.csv
    bench_report = {"scale_abs": round(scale_abs, 6), "absorber_res_mp_diag": res_diag_abs, "selfcals": selfcals}
    bs_path = diag_dir / "bench_sessions.csv"
    if bs_path.is_file():
        bs = pd.read_csv(bs_path)
        src_to_P = bs[bs["dataset"] == "absorber_03"].set_index("source_id")["tx_level"].to_dict()
        P_row = np.array([src_to_P.get(int(s), -1) for s in x_abs["source_id"]])
        ctrl = x_abs["ctrl"]
        lin_check = {}
        for mname, dmat in abs_dbm_map.items():
            recs = []
            for slot in range(3):
                m = valid_p[:, slot] & (P_row >= 0) & np.isfinite(dmat[:, slot])
                recs.append(pd.DataFrame({"P": P_row[m], "port": np.where(ctrl[m, slot] == 1, "A", "B"), "val": dmat[m, slot]}))
            df_m = pd.concat(recs).groupby(["P", "port"])["val"].median().unstack("port")
            if {"A", "B"}.issubset(df_m.columns) and len(df_m) >= 3:
                Pn = df_m.index.to_numpy(float)
                D = (df_m["A"] - df_m["B"]).to_numpy(float)
                # Linearity residual against slope -2 dB/step
                resA = df_m["A"].to_numpy(float) - (np.mean(df_m["A"].to_numpy(float) + 2.0 * Pn) - 2.0 * Pn)
                resB = df_m["B"].to_numpy(float) - (np.mean(df_m["B"].to_numpy(float) + 2.0 * Pn) - 2.0 * Pn)
                lin_check[mname] = {
                    "n_P_steps": int(len(df_m)),
                    "D_AB_mean_db": round(float(np.mean(D)), 3),
                    "D_AB_std_db": round(float(np.std(D)), 4),
                    "D_AB_range_db": round(float(np.max(D) - np.min(D)), 4),
                    "tx2db_linearity_rms_db": round(float(np.sqrt(np.mean(np.r_[resA, resB] ** 2))), 4),
                }
        bench_report["absorber_P0_P8_linearity"] = lin_check

    # Optional reflection_02 check
    if x_ref is not None and d_ref is not None:
        n_r = len(x_ref["frame_id"])
        u_r = np.where(x_ref["valid_pair"])[0]
        ref_dbm, ref_stats = extract_7_methods_dbm(x_ref, d_ref, u_r, tpl_model, selfcals, params, is_bench=True)
        rep_r = x_ref["repeat_port"][u_r]
        has_r = x_ref["has_cir"][u_r]
        ref_cmp = {}
        for mname in METHODS:
            mat = ref_dbm[mname]
            mw = np.where(has_r & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
            a = np.where((rep_r == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
            b = np.where((rep_r == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
            s_r = (a - b) / (a + b)
            s_r = s_r[np.isfinite(s_r)]
            ref_cmp[mname] = {"s_median": round(float(np.median(s_r)), 4), "s_std": round(float(np.std(s_r)), 4)}
        bench_report["reflection_02_check"] = {"stats": ref_stats, "methods": ref_cmp}

    return selfcals, bench_report, scale_abs


def extract_7_methods_dbm(x: dict, d: dict, use_idx: np.ndarray, tpl_model: dict,
                          selfcals: dict, params: dict, is_bench: bool = False) -> tuple[dict[str, np.ndarray], dict]:
    """
    Extract calibrated per-probe dBm [N_use, 3] for all 7 v5 methods.
    """
    n_use = len(use_idx)
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has_u = x["has_cir"][use_idx]
    fp_u = x["fp_index"][use_idx]
    rxp_u = d["rxpacc"][use_idx].astype(np.float64)
    rx_u = d["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db_recal(rx_u, params)
    valid_p = has_u & np.isfinite(fp_u) & (rxp_u > 0)

    segs_u = np.zeros((n_use, 3, L_FFT), dtype=np.complex128)
    for slot in range(3):
        segs_u[:, slot, :] = extract_aligned_64_batch(c3[use_idx, slot, :], fp_u[:, slot], valid_p[:, slot])

    # Unshifted integer 3-tap scale vs DW1000 f1-f3 (eliminates FFT-shift scale bias!)
    e_reg = (d["f1"][use_idx].astype(float) ** 2 +
             d["f2"][use_idx].astype(float) ** 2 +
             d["f3"][use_idx].astype(float) ** 2)
    e3_int = np.zeros((n_use, 3), dtype=np.float64)
    for slot in range(3):
        m = valid_p[:, slot]
        if np.any(m):
            rows_m = use_idx[m]
            f0 = np.floor(fp_u[m, slot]).astype(np.int64)
            ok = (f0 + 3 < 992) & (f0 >= 0)
            idx_loc = np.where(m)[0][ok]
            rows_ok = rows_m[ok]
            taps = (f0[ok] + 1)[:, None] + np.arange(3)[None, :]
            e3_int[idx_loc, slot] = np.sum(np.abs(c3[rows_ok[:, None], slot, taps].astype(np.complex128)) ** 2, axis=1)
    sc_m = valid_p & (e_reg > 0) & (e3_int > 0)
    scale_cir = float(np.median(e3_int[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_cir, 1e-12) / (rxp_u[m] ** 2)) - 113.77
        return out

    flat_segs = segs_u.reshape(-1, L_FFT)
    flat_rx = rx_u.reshape(-1)
    flat_val = valid_p.reshape(-1)

    t0 = time.time()
    e_v4 = batched_v4_deconv_mp(flat_segs, flat_rx, tpl_model, flat_val, use_continuous_tpl=False).reshape(n_use, 3)
    t_v4 = time.time() - t0

    t0 = time.time()
    e_cont = batched_v4_deconv_mp(flat_segs, flat_rx, tpl_model, flat_val, use_continuous_tpl=True).reshape(n_use, 3)
    t_cont = time.time() - t0

    t0 = time.time()
    res_map, res_diag = batched_los_bounded_residual_mp(flat_segs, flat_rx, tpl_model, flat_val, tau_mins=(0.8, 1.2))
    t_res = time.time() - t0

    e_r08 = res_map[0.8].reshape(n_use, 3)
    e_r12 = res_map[1.2].reshape(n_use, 3)

    if (not is_bench) and ("fp_primary_dbm" in d):
        dbm_primary = d["fp_primary_dbm"][use_idx].astype(np.float64)
    else:
        dbm_primary = d["fp_dbm_uncorrected"][use_idx].astype(np.float64) + corr_u

    dbm_v4 = _e_to_unc(e_v4) + corr_u
    dbm_cont_sc = _e_to_unc(e_cont) + corr_u - apply_differential_selfcal(rx_u, selfcals["V5_ContTpl_MP_selfcal"])
    dbm_r08_pc = _e_to_unc(e_r08) + corr_u
    dbm_r08_sc = dbm_r08_pc - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t08_selfcal"])
    dbm_r12_sc = _e_to_unc(e_r12) + corr_u - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t12_selfcal"])

    # Lossless smooth sigmoid blend: exact PRIMARY at high saturation, V5_ResMP_t08_selfcal below
    w_hyb = 1.0 / (1.0 + np.exp(-np.clip((rx_u - HYB_CENTER_DBM) / HYB_WIDTH_DB, -40.0, 40.0)))
    dbm_hyb = w_hyb * dbm_primary + (1.0 - w_hyb) * dbm_r08_sc

    stats = {
        "n_txns": int(n_use),
        "n_probes_valid": int(valid_p.sum()),
        "scale_cir_to_reg": round(scale_cir, 6),
        "t_v4_s": round(t_v4, 2),
        "t_cont_s": round(t_cont, 2),
        "t_resmp_both_s": round(t_res, 2),
        "mean_hyb_primary_weight": round(float(np.nanmean(w_hyb[valid_p])), 4),
        "res_mp_diag": res_diag,
    }
    return {
        "PRIMARY": dbm_primary,
        "V4_Deconv_MP_indep": dbm_v4,
        "V5_ContTpl_MP_selfcal": dbm_cont_sc,
        "V5_ResMP_t08_primcal": dbm_r08_pc,
        "V5_ResMP_t08_selfcal": dbm_r08_sc,
        "V5_ResMP_t12_selfcal": dbm_r12_sc,
        "V5_Hybrid_Smooth_PRIM_ResMP": dbm_hyb,
    }, stats


# ============================================================
# 5. 26-Station M4/M5 Fitting & LOSO (Exact Upstream Parity)
# ============================================================

def free_fit(psi_rad: np.ndarray, s_vals: np.ndarray) -> tuple[np.ndarray, float]:
    X = np.column_stack([np.ones(len(psi_rad)), np.cos(2.0 * psi_rad), np.sin(2.0 * psi_rad)])
    coef = np.linalg.lstsq(X, s_vals, rcond=None)[0]
    return coef, float(np.arctan2(coef[2], coef[1]) / 2.0)


def load_eq5_fitter(eq5_archive: Path | None):
    if eq5_archive is not None and eq5_archive.is_file() and least_squares is not None:
        with ZipFile(eq5_archive) as zf:
            src = zf.read("04_eq5_analysis/code/station_sweep_eq5.py").replace(b"\r\n", b"\n")
        body = [node for node in ast.parse(src).body
                if isinstance(node, ast.FunctionDef) and node.name in ("model", "eq5", "port_fit")]
        ns = dict(np=np, least_squares=least_squares, RHO_MAX=0.999)
        exec(compile(ast.Module(body=body, type_ignores=[]), "station_sweep_eq5.py", "exec"), ns)
        return ns["port_fit"], ns["eq5"], "upstream_archive_exact"

    RHO_MAX = 0.999
    def _m(q, psi_deg):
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
    def _pf(psi_deg, s_vals, psi0_init_deg):
        if least_squares is None:
            coef, ph = free_fit(np.deg2rad(psi_deg), s_vals)
            eta = min(float(math.hypot(coef[1], coef[2])), RHO_MAX)
            g = float(coef[0]) / max(1.0 - 0.5 * eta * eta, 0.1)
            class _R: pass
            r = _R(); r.x = np.array([np.clip(g, -0.5, 0.5), eta, eta, math.degrees(ph), 0.0])
            return r
        x0 = np.array([0.0, 0.85, 0.85, psi0_init_deg, 0.0])
        lb = np.array([-0.8, 0.05, 0.05, psi0_init_deg - 45.0, -0.5])
        ub = np.array([+0.8, RHO_MAX, RHO_MAX, psi0_init_deg + 45.0, +0.5])
        return least_squares(lambda q: _m(q, psi_deg) - s_vals, x0, bounds=(lb, ub))
    return _pf, _eq5, "self_contained_fallback"


def fit_26_stations_and_loso(pose_df: pd.DataFrame, method_pose_s: dict, method_pose_std: dict,
                             method_txn_by_pose: dict, stage: Path | None, eq5_archive: Path | None):
    port_fit, eq5, eq5_src = load_eq5_fitter(eq5_archive)
    use_up = False
    if stage is not None and (stage / "code" / "model.py").is_file():
        os.environ.update(EQ5_DATA=str(stage / "eq5"), WORK=str(stage / "work"), BC2_ROOT=str(stage / "inputs"))
        if str(stage / "code") not in sys.path:
            sys.path.insert(0, str(stage / "code"))
        from model import AXd, Model as UpModel, ST as UP_ST, loso as up_loso, zidx as up_zidx
        base_st = UP_ST.copy(deep=True)
        _, ref_r_m4, _ = up_loso("M4")
        _, ref_r_m5, _ = up_loso("M5")
        ref_r_map = {"M4": ref_r_m4, "M5": ref_r_m5}
        use_up = True
    else:
        st_rows = []
        for st_name, g in pose_df.groupby("station", sort=False):
            st_rows.append({
                "station": st_name, "dx": float(g["dx_m"].mean()),
                "dy": float(g["y_m"].mean()) if "y_m" in g.columns else 0.0,
                "c0": 0.0, "a": 0.0, "b": 0.0, "e0": 0.0, "ea": 0.0, "eb": 0.0, "r_med": 0.0, "rbias": 0.0,
            })
        base_st = pd.DataFrame(st_rows).sort_values("dx").reset_index(drop=True)
        ref_r_map = {"M4": [0.127, 0.165, 0.211], "M5": [0.127, 0.165, 0.211]}

    pts_df = pose_df.copy()
    for m in METHODS:
        pts_df[f"s_{m}"] = pts_df["pose_row"].map(method_pose_s[m])
        pts_df[f"packet_std_{m}"] = pts_df["pose_row"].map(method_pose_std[m])
    matched = pts_df[pts_df["eligible_recal"] == True].copy()

    def _pred_loso(st_tbl, drop_i, kind, dx_v, psi_r):
        sub = st_tbl.drop(drop_i).reset_index(drop=True)
        if use_up:
            return UpModel(sub, kind).hs(dx_v + AXd, psi_r)[0]
        sub = sub.sort_values("dx")
        cols = ("c0", "a", "b") if kind == "M4" else ("e0", "ea", "eb")
        return (np.interp(dx_v, sub["dx"], sub[cols[0]]) +
                np.interp(dx_v, sub["dx"], sub[cols[1]]) * np.cos(2 * psi_r) +
                np.interp(dx_v, sub["dx"], sub[cols[2]]) * np.sin(2 * psi_r))

    def _zid(dx_val):
        return int(up_zidx(dx_val)) if use_up else (0 if abs(dx_val) < 0.8 else (1 if abs(dx_val) < 2.0 else 2))

    model_recs, zone_recs, st_diag_recs = [], [], []
    r5_summary = {"eq5_source": eq5_src, "used_upstream_model": use_up, "n_stations": len(base_st), "methods": {}}

    for m in METHODS:
        cur_st = base_st.copy(deep=True)
        st_eta, st_h4, st_h6, st_rms = [], [], [], []
        for i, row in cur_st.iterrows():
            grp = matched[matched["station"] == row["station"]]
            deg = grp["psi_deg"].to_numpy(float)
            val = grp[f"s_{m}"].to_numpy(float)
            ok = np.isfinite(deg) & np.isfinite(val)
            deg, val = deg[ok], val[ok]
            if len(deg) < 5:
                raise ValueError("missing station")
            rad = np.deg2rad(deg)
            coef, ph = free_fit(rad, val)
            fit = port_fit(deg, val, math.degrees(ph))
            s0, eta, psi0_deg = eq5(fit.x)
            s0, eta = round(float(s0), 4), round(float(eta), 4)
            psi0_rad = math.radians(round(float(psi0_deg), 3))
            cur_st.loc[i, ["c0", "a", "b", "e0", "ea", "eb"]] = [
                coef[0], coef[1], coef[2], s0, eta * math.cos(2.0 * psi0_rad), eta * math.sin(2.0 * psi0_rad)
            ]
            X2 = np.column_stack([np.ones(len(rad)), np.cos(2 * rad), np.sin(2 * rad)])
            rms2 = float(np.sqrt(np.mean((val - X2 @ coef) ** 2)))
            eta2 = float(math.hypot(coef[1], coef[2]))
            st_rms.append(rms2); st_eta.append(eta2)
            h4, h6 = np.nan, np.nan
            if len(rad) >= 12:
                X6 = np.column_stack([np.ones(len(rad)), np.cos(2*rad), np.sin(2*rad),
                                      np.cos(4*rad), np.sin(4*rad), np.cos(6*rad), np.sin(6*rad)])
                b6 = np.linalg.lstsq(X6, val, rcond=None)[0]
                h4, h6 = float(math.hypot(b6[3], b6[4])), float(math.hypot(b6[5], b6[6]))
                st_h4.append(h4); st_h6.append(h6)
            st_diag_recs.append({
                "method": m, "station": row["station"], "dx": float(row["dx"]),
                "s0": float(coef[0]), "eta": eta2, "rms_2psi": rms2, "h4": h4, "h6": h6,
            })

        model_recs.extend(cur_st.assign(calibration=m).to_dict(orient="records"))
        sigma_p = float(matched[f"packet_std_{m}"].median())
        m_info = {
            "sigma_p_median": round(sigma_p, 6),
            "eta_median": round(float(np.median(st_eta)), 5) if st_eta else None,
            "h4_median": round(float(np.median(st_h4)), 5) if st_h4 else None,
            "h6_median": round(float(np.median(st_h6)), 5) if st_h6 else None,
            "fit_rms_median": round(float(np.median(st_rms)), 5) if st_rms else None,
            "loso": {},
        }
        for kind in ("M5", "M4"):
            res_list, c1_a, c1_b = [], [], []
            for i, row in cur_st.iterrows():
                grp = matched[matched["station"] == row["station"]]
                if len(grp) == 0:
                    continue
                dx_g = grp["dx_m"].to_numpy(float)
                psi_g = np.deg2rad(grp["psi_deg"].to_numpy(float))
                val_g = grp[f"s_{m}"].to_numpy(float)
                pred_g = _pred_loso(cur_st, i, kind, dx_g, psi_g)
                zid = _zid(float(row["dx"]))
                for pr_i, v_i, p_i in zip(grp["pose_row"].to_numpy(int), val_g, pred_g):
                    if np.isfinite(v_i) and np.isfinite(p_i):
                        res_list.append((zid, float(v_i - p_i)))
                        ts = method_txn_by_pose[m].get(pr_i)
                        if ts is not None and len(ts) >= 5:
                            rt = ts - p_i
                            c1_a.append(rt[:-1]); c1_b.append(rt[1:])
            c1_v = float(np.corrcoef(np.concatenate(c1_a), np.concatenate(c1_b))[0, 1]) if c1_a else np.nan
            kap = (1.0 + c1_v) / (1.0 - c1_v) if (np.isfinite(c1_v) and c1_v < 0.999) else np.nan
            res_df = pd.DataFrame(res_list, columns=["zone_id", "error"])
            z_dict = {}
            for zid, zname in enumerate(ZONES):
                ez = res_df.loc[res_df["zone_id"] == zid, "error"].to_numpy(float)
                rmse = float(np.sqrt(np.mean(ez ** 2))) if len(ez) else np.nan
                rr = float(ref_r_map[kind][zid])
                zone_recs.append({
                    "model": kind, "zone": zname, "loso_s_rms": rmse, "loso_r_rms": rr,
                    "R_ss": rmse ** 2 + sigma_p ** 2 if np.isfinite(rmse) else np.nan,
                    "R_rr": rr ** 2, "calibration": m, "sigma_p": sigma_p, "sigma_p_empirical": sigma_p,
                    "n_poses": int(len(ez)), "c1_lag1_loso": c1_v, "kappa_s_sweep": kap,
                })
                z_dict[zname] = round(rmse, 6) if np.isfinite(rmse) else None
            m_info["loso"][kind] = {**z_dict, "c1_lag1": round(c1_v, 5) if np.isfinite(c1_v) else None,
                                    "kappa_s_sweep": round(kap, 4) if np.isfinite(kap) else None}
        r5_summary["methods"][m] = m_info

    return pts_df, pd.DataFrame(model_recs), pd.DataFrame(zone_recs), pd.DataFrame(st_diag_recs), r5_summary


# ============================================================
# 6. Fixed C6 EKF Replay (22st_lin + contR + kappa_r=6.98) & S2 Residuals
# ============================================================

def merge_26_to_22_stations(st26: pd.DataFrame) -> pd.DataFrame:
    df = st26.sort_values("dx").reset_index(drop=True)
    clusters: list[list[int]] = []
    for i in range(len(df)):
        if clusters and (float(df.at[i, "dx"]) - float(df.at[clusters[-1][-1], "dx"])) < MERGE_GAP_M:
            clusters[-1].append(i)
        else:
            clusters.append([i])
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    other_cols = [c for c in df.columns if c not in num_cols]
    rows = []
    for cl in clusters:
        sub = df.iloc[cl]
        rec = {c: float(sub[c].mean()) for c in num_cols}
        for c in other_cols:
            rec[c] = "+".join(str(v) for v in sub[c].tolist()) if (c == "station" and len(cl) > 1) else sub[c].iloc[0]
        rows.append(rec)
    st22 = pd.DataFrame(rows)[df.columns].sort_values("dx").reset_index(drop=True)
    if len(st22) != 22:
        raise ValueError(f"Expected 22 merged stations, got {len(st22)}")
    return st22


def build_cont_ekf(rs):
    src = rs.src
    m_def = re.search(r"def\s+run_ekf5f\s*\(", src)
    depth, close_idx = 0, -1
    for i in range(m_def.end() - 1, len(src)):
        if src[i] == "(": depth += 1
        elif src[i] == ")":
            depth -= 1
            if depth == 0: close_idx = i; break
    src_mod = src[:close_idx] + ", cont_r=False" + src[close_idx:]

    rs_pat = re.compile(r"([ \t]*)(def\s+rs\s*\(\s*xx\s*,\s*yy\s*\)\s*:[^\n]+\n)")
    m_rs = rs_pat.search(src_mod)
    ind = m_rs.group(1)
    dx_k, dy_k = ZONE_DX_KNOTS.tolist(), ZONE_DY_KNOTS.tolist()
    new_rs = (
        f"{ind}def rs(xx,yy):\n"
        f"{ind}    if cont_r:\n"
        f"{ind}        return np.interp(np.abs(xx-AXd), {dx_k}, rss) * np.interp(np.abs(yy-AYd), {dy_k}, dyf)\n"
        f"{ind}    return rss[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)\n"
        f"{ind}def _rrr_eval(xx):\n"
        f"{ind}    if cont_r: return np.interp(np.abs(xx-AXd), {dx_k}, rrr)\n"
        f"{ind}    return rrr[zidx(xx-AXd)]\n"
    )
    src_mod = src_mod[:m_rs.start()] + new_rs + src_mod[m_rs.end():]
    src_mod = re.sub(r"rrr\s*\[\s*zidx\(\s*St\[:\s*,\s*0\]\s*-\s*AXd\s*\)\s*\]", "_rrr_eval(St[:,0])", src_mod)

    assert src_mod.count("_rrr_eval(St[:,0])") == 1
    old_ret = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh)'
    new_ret = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,NE)'
    if src_mod.count(old_ret) != 1:
        raise ValueError("Unexpected run_ekf5f return line")
    src_mod = src_mod.replace(old_ret, new_ret, 1)

    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(src_mod, "<v5 C6 run_ekf5f>", "exec"), ns)
    return ns["run_ekf5f"]


def run_s2_and_c6_ekf(stage: Path, out_dir: Path, runs_available: list[str],
                      model_df: pd.DataFrame, zone_df: pd.DataFrame) -> dict:
    with TemporaryDirectory(prefix="cir_v5_ekf_", dir=out_dir) as tmp_dir:
        work = Path(tmp_dir)
        code = stage / "code"
        for name in ("sweep_txn.pkl", "mapicp_B.pkl", "mapicp_C2.pkl"):
            src = stage / "work" / name
            if src.is_file():
                shutil.copyfile(src, work / name)
        (work / "out").mkdir(exist_ok=True)
        os.environ.update(
            BC2_ROOT=str(stage / "inputs"), BC2_WORK=str(work), WORK=str(work),
            SR_ROOT=str(stage / "short_inputs"), SR_WORK=str(work), EQ5_DATA=str(stage / "eq5"),
        )
        os.environ.pop("TRUTH_DELTA", None)
        sys.path[:0] = [str(code), str(code / "rs")]
        import common_rs
        from ekf_v2 import GATE, SEEDS
        assert GATE == 10.83 and list(SEEDS) == list(range(10, 30))

        cont_ekf = build_cont_ekf(common_rs)
        coeff = model_df.set_index(["calibration", "station"])
        zone = zone_df.set_index(["calibration", "model", "zone"])

        policies = {}
        for m in METHODS:
            st26 = common_rs.ST.copy(deep=True)
            st26[COEFFICIENTS] = coeff.loc[m].loc[st26.station, COEFFICIENTS].to_numpy(float)
            st22 = merge_26_to_22_stations(st26)
            for model in MODELS:
                zsub = zone.loc[(m, model)].loc[list(ZONES)]
                rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
                policies[m, model] = {
                    "geom26": common_rs.Model4(st26, model, "elev"),
                    "geom22": common_rs.Model4(st22, model, "elev"),
                    "rss": rss,
                }

        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        parity = {}

        for run in runs_available:
            common_rs.use_run(run)
            u, truth, base_x = common_rs.load_run(run)
            v5 = pd.read_csv(out_dir / f"rf_txn_{run}_v5.csv")
            v5_ok = v5.loc[v5.ok.eq(True)].copy()
            np.testing.assert_array_equal(v5_ok.txn.to_numpy(), base_x.txn.to_numpy())
            obs_mat = v5_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
            valid = np.isfinite(obs_mat)
            np.testing.assert_array_equal(valid, np.repeat(valid[:, :1], len(METHODS), axis=1))

            # S2 Open-Loop drive residuals (26-station & 22-station M5)
            xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            z_arr = common_rs.zidx(xx - common_rs.AXd)
            for i, m in enumerate(METHODS):
                for model in MODELS:
                    for g_lbl, g_key in (("st26", "geom26"), ("st22", "geom22")):
                        res = obs_mat[:, i] - policies[m, model][g_key].hs(xx, psi)[0]
                        v_m = np.isfinite(res)
                        for j, zlbl in enumerate((*ZONES, "all")):
                            sel = v_m & (z_arr == j) if zlbl != "all" else v_m
                            paired = sel[1:] & sel[:-1]
                            rho = float(np.corrcoef(res[:-1][paired], res[1:][paired])[0, 1]) if paired.sum() > 2 else np.nan
                            s2_rows.append({
                                "run": run, "grid": g_lbl, "model": model, "method": m, "zone": zlbl,
                                "n_txn": int(sel.sum()),
                                "rms": float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else np.nan,
                                "mean_res": float(np.mean(res[sel])) if sel.any() else np.nan,
                                "lag1_corr": rho,
                            })

            # Bases (R2 and box)
            row_st = common_rs.STARTS.loc[run]
            end = min(base_x.t.max(), truth.t.max())
            r2_t0 = dict(common_rs.bases(run, base_x, truth))["R2"]
            box_t0 = float(row_st.p01_mono) + BOX_OFFSET[run]
            lap_b = float(row_st.p01_mono) + B_LAP_BOUNDARY if run == "B" else None

            # C0 parity check on PRIMARY R2 H2 M5
            p_pol = policies["PRIMARY", "M5"]
            obs_p = base_x.assign(s=obs_mat[:, 0])
            per_c0, _, _, _ = cont_ekf(
                U=u, X=obs_p, Tr=truth, model=p_pol["geom26"], arm="H2", t0=r2_t0, t1=end,
                rss=p_pol["rss"], rrr=common_rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                zupt=True, s_far_off=False, cont_r=False,
            )
            parity[run] = {
                "C0_PRIMARY_R2_H2_M5_head_med_deg": round(float(np.median(per_c0.head_rmse)), 6),
                "C0_PRIMARY_R2_H2_M5_xy_med_cm": round(float(100.0 * np.median(per_c0.xy_rmse)), 4),
            }

            # Fixed C6 EKF (22st_lin + contR + kappa_r=6.98) for matched_rss & fixed_rss
            np.testing.assert_allclose([np.median(per_c0.head_rmse),100*np.median(per_c0.xy_rmse)],
                {"B":[5.851413251730188,18.86046746700724],"C2":[2.157214,14.5768]}[run],rtol=0,atol=0.00005)
            rrr_c6 = KAPPA_R_SWEEP * common_rs.RR["elev"]
            for basis, t0_b, lap in (("R2", r2_t0, None), ("box", box_t0, lap_b)):
                if os.environ.get("V5_BASIS",basis)!=basis: continue
                segs = [("full", t0_b, end, False)]
                if lap is not None:
                    segs += [("lap1", t0_b, lap, True), ("lap2_partial", lap, end, False)]
                for model in MODELS:
                    rss_prim = policies["PRIMARY", model]["rss"]
                    for mi, m in enumerate(METHODS):
                        print(run,basis,model,m,flush=True)
                        if os.getenv("MANAGED_PROCESS_STOP_FILE") and Path(os.environ["MANAGED_PROCESS_STOP_FILE"]).exists(): raise SystemExit(2)
                        obs_df = base_x.assign(s=obs_mat[:, mi])
                        pol = policies[m, model]
                        for regime, rss_use in (("C6_matched", pol["rss"]), ("C7_fixed", rss_prim)):
                            per, _, _, (tt, h, xy, ne) = cont_ekf(
                                U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2", t0=t0_b, t1=end,
                                rss=rss_use, rrr=rrr_c6, dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                                zupt=True, s_far_off=False, cont_r=True,
                            )
                            np.testing.assert_array_equal(per.seed.to_numpy(), np.arange(10,30))
                            assert all(np.isfinite(t).all() for t in [tt,h,xy,ne])
                            assert np.all(np.diff(tt)>0)
                            for seg, lo, hi, excl in segs:
                                w_m = (tt >= lo) & ((tt < hi) if excl else (tt <= hi))
                                hw, xyw, new, tw = h[w_m], xy[w_m], ne[w_m], tt[w_m]
                                l60 = (tw - tw[0]) > (tw[-1] - tw[0] - 60.0)
                                h_rmse = np.sqrt(np.mean(hw ** 2, axis=0))
                                l60_rmse = np.sqrt(np.mean(hw[l60] ** 2, axis=0))
                                xy_cm = 100.0 * np.sqrt(np.mean(xyw ** 2, axis=0))
                                ne_m = np.mean(new, axis=0)
                                q25h, medh, q75h = np.percentile(h_rmse, [25, 50, 75])
                                ekf_summ_rows.append({
                                    "run": run, "basis": basis, "segment": seg, "regime": regime,
                                    "model": model, "method": m, "n_eval_txn": int(len(tw)),
                                    "head_rmse_med_deg": float(medh),
                                    "head_rmse_iqr_deg": float(q75h - q25h),
                                    "head_rmse_max_deg": float(np.max(h_rmse)),
                                    "head_max_abs_med_deg": float(np.median(np.max(np.abs(hw), axis=0))),
                                    "last60_rmse_med_deg": float(np.median(l60_rmse)),
                                    "n_seeds_last60_gt6": int(np.sum(l60_rmse > 6.0)),
                                    "xy_rmse_med_cm": float(np.median(xy_cm)),
                                    "xy_rmse_max_cm": float(np.max(xy_cm)),
                                    "nees3_med": float(np.median(ne_m)),
                                })
                                if seg == "full":
                                    np.testing.assert_allclose(per.head_rmse,h_rmse,atol=1e-12,rtol=0)
                                    np.testing.assert_allclose(100*per.xy_rmse,xy_cm,atol=1e-12,rtol=0)
                                    for si, sd in enumerate(per.seed.to_numpy(int)):
                                        ekf_seed_rows.append({
                                            "run": run, "basis": basis, "regime": regime, "model": model,
                                            "method": m, "seed": int(sd),
                                            "head_rmse_deg": float(h_rmse[si]),
                                            "last60_rmse_deg": float(l60_rmse[si]),
                                            "xy_rmse_cm": float(xy_cm[si]),
                                            "nees3": float(ne_m[si]),
                                        })

        s2_df = pd.DataFrame(s2_rows)
        summ_df = pd.DataFrame(ekf_summ_rows)
        seed_df = pd.DataFrame(ekf_seed_rows)
        s2_df.to_csv(out_dir / "03_v5_drive_residuals_S2.csv", index=False)
        summ_df.to_csv(out_dir / "04_v5_ekf_C6_summary.csv", index=False)
        seed_df.to_csv(out_dir/"seed_check_all_models.csv",index=False)
        seed_df[seed_df.model=="M5"].to_csv(out_dir / "05_v5_ekf_C6_per_seed.csv", index=False)

        overview = {"parity": parity, "C6_matched_M5": {}, "C7_fixed_M5": {}}
        for reg, okey in (("C6_matched", "C6_matched_M5"), ("C7_fixed", "C7_fixed_M5")):
            overview[okey] = {}
            for run in runs_available:
                overview[okey][run] = {}
                for basis in ("R2", "box"):
                    sub = summ_df[(summ_df["run"] == run) & (summ_df["basis"] == basis) &
                                  (summ_df["segment"] == "full") & (summ_df["model"] == "M5") & (summ_df["regime"] == reg)]
                    overview[okey][run][basis] = {
                        r.method: {
                            "head_med": round(r.head_rmse_med_deg, 3),
                            "head_max": round(r.head_rmse_max_deg, 3),
                            "last60_med": round(r.last60_rmse_med_deg, 3),
                            "n_gt6": int(r.n_seeds_last60_gt6),
                            "xy_med": round(r.xy_rmse_med_cm, 2),
                            "nees3": round(r.nees3_med, 2),
                        }
                        for r in sub.itertuples()
                    }
        return overview


# ============================================================
# 7. Main Pipeline
# ============================================================

def process_drive_dataset(run: str, npz_path: Path, diag_dirs: list[Path | None],
                          base_csv_path: Path, tpl_model: dict, selfcals: dict,
                          params: dict, out_dir: Path) -> dict:
    x = load_pair(npz_path)
    d = align_diag_by_frame_id(x, load_diag(run, len(x["frame_id"]), diag_dirs))
    use_idx = np.where(d["primary_used"].astype(bool))[0]
    has_u = x["has_cir"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    txn_u = x["txn"][use_idx].astype(np.int64)
    beg_u = x["begin_us"][use_idx].astype(np.int64)
    s_prim_ref = d["s_PRIMARY"][use_idx].astype(np.float64)

    dbm_map, ext_stats = extract_7_methods_dbm(x, d, use_idx, tpl_model, selfcals, params, is_bench=False)

    # Exact drive aggregation (unrounded dBm -> mW -> port mean -> round 5)
    def _drive_agg(mat: np.ndarray) -> np.ndarray:
        mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
        a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return np.round((a - b) / (a + b), 5)

    s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
    prim_max_err = float(np.nanmax(np.abs(s_vecs["PRIMARY"] - s_prim_ref)))

    # Strict join by (txn, begin_us) preserving all baseline columns & row order
    base_df = pd.read_csv(base_csv_path).iloc[:, :BASE_DRIVE_COLS_N].copy()
    key_to_row = {(int(r.txn), int(r.begin_us)): idx for idx, r in enumerate(base_df.itertuples(index=False)) if pd.notna(r.begin_us)}
    common_valid_u = np.ones(len(use_idx), dtype=bool)
    for m in METHODS:
        common_valid_u &= np.isfinite(s_vecs[m]) & (np.abs(s_vecs[m]) <= 1.0)

    out_df = base_df.copy()
    out_df["s_CURRENT"] = np.nan
    for m in METHODS:
        out_df[f"s_{m}"] = np.nan
    out_df["s_common_valid"] = False

    for i_loc in range(len(use_idx)):
        bi = key_to_row.get((int(txn_u[i_loc]), int(beg_u[i_loc])), -1)
        if bi < 0 or not common_valid_u[i_loc]:
            continue
        if str(out_df.at[bi, "ok"]).lower() != "true":
            continue
        out_df.at[bi, "s_CURRENT"] = float(out_df.at[bi, "s"]) if pd.notna(out_df.at[bi, "s"]) else np.nan
        for m in METHODS:
            out_df.at[bi, f"s_{m}"] = float(s_vecs[m][i_loc])
        out_df.at[bi, "s_common_valid"] = True

    import csv
    assert len(use_idx) == int(out_df["s_common_valid"].sum()) == {"B":2695,"C2":1407}[run]
    assert prim_max_err < 2e-6
    # Keep original transaction timestamps and floats intact.
    dst = out_dir / f"rf_txn_{run}_v5.csv"
    with base_csv_path.open(encoding="utf-8-sig",newline="") as fb, dst.open("w",encoding="utf8",newline="") as fw:
        inp=csv.reader(fb); writer=csv.writer(fw,lineterminator="\n")
        assert next(inp)[:BASE_DRIVE_COLS_N]==base_df.columns.tolist()
        writer.writerow(out_df.columns)
        for orig, extra in zip(inp, out_df.iloc[:,BASE_DRIVE_COLS_N:].itertuples(index=False,name=None),strict=True):
            writer.writerow(orig[:BASE_DRIVE_COLS_N]+["" if pd.isna(v) else v for v in extra])
    pd.testing.assert_frame_equal(base_df,pd.read_csv(dst).iloc[:,:BASE_DRIVE_COLS_N],check_exact=True)

    # Pre-EKF bias & jitter diagnostics
    consec = np.diff(txn_u) == 1
    diag_m = {}
    for m in METHODS:
        sv = s_vecs[m]
        ok = np.isfinite(sv) & np.isfinite(s_prim_ref)
        ds = np.diff(sv)[consec]; ds = ds[np.isfinite(ds)]
        diag_m[m] = {
            "vs_PRIMARY_corr": round(float(np.corrcoef(sv[ok], s_prim_ref[ok])[0, 1]), 6) if ok.sum() > 2 else None,
            "vs_PRIMARY_bias": round(float(np.mean(sv[ok] - s_prim_ref[ok])), 5) if ok.any() else None,
            "jitter_rms_over_sqrt2": round(float(np.sqrt(np.mean(ds ** 2)) / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
            "jitter_mad_over_sqrt2": round(float(np.median(np.abs(ds - np.median(ds))) * 1.4826 / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
        }

    return {
        "extraction": {**ext_stats, "primary_txn_repro_max_err": prim_max_err,
                       "csv_rows": int(len(out_df)), "common_valid_rows": int(out_df["s_common_valid"].sum())},
        "pre_ekf_diagnostics": diag_m,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder with absorber_03.npz, R5_sweep.npz, C2.npz, [reflection_02.npz, B.npz]")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--b-cir-dir", type=Path, default=None, help="Optional folder containing B.npz and B_diag.npz")
    ap.add_argument("--stage", type=Path, default=None, help="Optional upstream stage for exact M5/LOSO and C6 EKF replay")
    ap.add_argument("--eq5-archive", type=Path, default=None, help="Optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip")
    ap.add_argument("--b-base-csv", type=Path, default=None, help="Optional override for rf_txn_B.csv")
    ap.add_argument("--c2-base-csv", type=Path, default=None, help="Optional override for rf_txn_C2.csv")
    ap.add_argument("--skip-ekf", action="store_true", help="Skip Step 5 C6 EKF replay even if --stage is given")
    ap.add_argument("--out-dir", type=Path, default=Path("./cir_v5_out"))
    args = ap.parse_args()

    cir_dir = args.cir_dir.resolve()
    diag_dir = args.diag_dir.resolve()
    b_cir_dir = args.b_cir_dir.resolve() if args.b_cir_dir else None
    stage = args.stage.resolve() if args.stage else None
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.time()
    params = load_rx_params(diag_dir)
    search_dirs = [cir_dir, b_cir_dir, diag_dir]

    # 1. Bench absorber_03 continuous templates + differential self-calibration
    print("[1/5] Building continuous power-interpolated templates & fitting differential self-cal on absorber_03...")
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag("absorber_03", len(x_abs["frame_id"]), [diag_dir]))
    tpl_model = build_continuous_absorber_templates(x_abs, d_abs)

    ref_p = find_file("reflection_02.npz", [cir_dir])
    x_ref, d_ref = (None, None)
    if ref_p is not None:
        x_ref = load_pair(ref_p)
        d_ref = align_diag_by_frame_id(x_ref, load_diag("reflection_02", len(x_ref["frame_id"]), [diag_dir]))

    selfcals, bench_report, _ = eval_bench_absorber_and_reflection(x_abs, d_abs, diag_dir, tpl_model, params, x_ref, d_ref)
    for k, sc in selfcals.items():
        print(f"      Self-cal {k}: span={sc['span_db']} dB, n_fit={sc['n_fit']}")

    # 2. R5_sweep extraction + 26-station M5/M4 model fitting & LOSO
    print("[2/5] Extracting 7 methods on R5_sweep & fitting 26-station M5/M4 LOSO...")
    x_r5 = load_pair(cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag("R5_sweep", len(x_r5["frame_id"]), [diag_dir]))
    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    rep_r5 = x_r5["repeat_port"][use_r5].astype(np.int64)
    pr_r5 = d_r5["primary_pose_row"][use_r5].astype(np.int64)

    r5_dbm_map, r5_ext_stats = extract_7_methods_dbm(x_r5, d_r5, use_r5, tpl_model, selfcals, params, is_bench=False)

    def _r5_agg(mat: np.ndarray) -> np.ndarray:
        M = np.round(mat, 4)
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
        sv = _r5_agg(r5_dbm_map[m])
        for pr_i, idxs in pose_to_idx.items():
            v = sv[idxs]; v = v[np.isfinite(v)]
            if len(v) >= 15:
                method_pose_s[m][pr_i] = float(np.mean(v))
                method_pose_std[m][pr_i] = float(np.std(v, ddof=1))
                method_txn_by_pose[m][pr_i] = v

    pose_df = pd.read_csv(diag_dir / "R5_pose_PRIMARY.csv")
    prim_ref = pose_df.set_index("pose_row")["s_PRIMARY"].to_dict()
    r5_repro = [abs(v - prim_ref[k]) for k, v in method_pose_s["PRIMARY"].items() if k in prim_ref and np.isfinite(prim_ref[k])]
    r5_prim_max_err = float(max(r5_repro)) if r5_repro else None
    print(f"      R5 PRIMARY pose repro max |ds| = {r5_prim_max_err}")

    assert len(use_r5)==26090 and len(r5_repro)==895 and r5_prim_max_err<2e-6
    assert all(len(method_pose_s[m])==895 for m in METHODS)
    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_26_stations_and_loso(
        pose_df, method_pose_s, method_pose_std, method_txn_by_pose, stage, args.eq5_archive
    )
    assert r5_summary["eq5_source"]=="upstream_archive_exact" and r5_summary["used_upstream_model"]
    assert len(st_diag_df)==len(METHODS)*26 and len(zone_df)==len(METHODS)*6
    pts_df.to_csv(out_dir / "station_sweep_points_v5.csv", index=False)
    model_df.to_csv(out_dir / "station_model_v5.csv", index=False)
    zone_df.to_csv(out_dir / "zone_table_v5.csv", index=False)
    st_diag_df.to_csv(out_dir / "02_v5_r5_station_summary.csv", index=False)

    # 3. Extract driving datasets (C2 and B if available)
    drive_reports = {}
    runs_available = []
    for run, override_csv in (("B", args.b_base_csv), ("C2", args.c2_base_csv)):
        npz_p = find_file(f"{run}.npz", search_dirs)
        if npz_p is None:
            continue
        base_csv = override_csv.resolve() if override_csv else (
            (stage / "inputs" / "ekf_export" / f"rf_txn_{run}.csv") if stage else None
        )
        if base_csv is None or not base_csv.is_file():
            print(f"[WARN] Skipping {run}: found {npz_p.name} but missing baseline rf_txn_{run}.csv (provide --stage or --{run.lower()}-base-csv)")
            continue
        print(f"[3/5] Extracting 7 methods on {run} ({npz_p})...")
        drive_reports[run] = process_drive_dataset(run, npz_p, [diag_dir, b_cir_dir, cir_dir], base_csv, tpl_model, selfcals, params, out_dir)
        print(f"      {run} PRIMARY txn repro max |ds| = {drive_reports[run]['extraction']['primary_txn_repro_max_err']}")
        runs_available.append(run)

    # 4. Run S2 residuals + Fixed C6 EKF (22st_lin + contR + kappa_r=6.98) if --stage provided
    ekf_overview = {}
    if stage is not None and (not args.skip_ekf) and runs_available:
        print(f"[4/5] Running S2 residuals & Fixed C6/C7 EKF (22st_lin + contR + kr=6.98) on {runs_available}...")
        ekf_overview = run_s2_and_c6_ekf(stage, out_dir, runs_available, model_df, zone_df)
    else:
        print("[4/5] Skipping C6 EKF replay (--stage omitted or --skip-ekf set).")

    print("[5/5] Writing unified report JSON...")
    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "methods": list(METHODS),
        "template": {"rx_centers_dbm":tpl_model["rx_centers"].tolist(),"passband_indices":tpl_model["pb_idx"].tolist(),"edges_dbm":list(tpl_model["edges"])},
        "hyperparameters": {
            "tau1_bounds_taps": [TAU1_MIN, TAU1_MAX],
            "tau_mins_taps": [0.8, 1.2],
            "ridge_mp": RIDGE_MP,
            "reg_wiener": REG_WIENER,
            "sv_rel_res": SV_REL_RES,
            "m_res_max": M_RES_MAX,
            "hyb_sigmoid_center_dBm": HYB_CENTER_DBM,
            "hyb_sigmoid_width_dB": HYB_WIDTH_DB,
        },
        "bench_absorber_and_reflection": bench_report,
        "r5_extraction": {**r5_ext_stats, "primary_pose_repro_max_err": r5_prim_max_err},
        "r5_26station_models": r5_summary,
        "drives": drive_reports,
        "ekf_C6_overview": ekf_overview,
    }
    (out_dir / "01_v5_bench_r5_ekf_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Upload these files in {out_dir} to Gemini:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
