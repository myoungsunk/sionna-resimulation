#!/usr/bin/env python3
"""
R30 Blind Evaluation of Frozen CIR Purification v5 + Frozen C6/C7 EKF (6 Independent Drives)

Strict Blind / Zero-Leakage Protocol:
  1) ZERO parameter changes from v5 (`cir_purification_v5.py`) and C6 EKF (`ekf_v3_model_continuity_test.py`).
  2) Reuses FROZEN bench templates (verified against `01_v5_bench_r5_ekf_report.json` to 1e-6),
     FROZEN `selfcals` loaded directly from `01_v5_bench_r5_ekf_report.json`,
     FROZEN stationary R5 `scale_cir_to_reg` (online-valid; no per-drive median leakage), and
     FROZEN 26-station `station_model_v5.csv` & `zone_table_v5.csv` (merged to 22 unique-x stations for C6/C7).
  3) Supports BOTH pre-converted NPZ (`--r30-npz-dir`) AND direct CRC32-verified `.rfb5` reading
     (`--r30-rfb5-root`, directory or `CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip`), plus optional `--manifest <json>`.
  4) Evaluates all 7 frozen v5 methods across all available R30 drives:
     - Pre-EKF bias vs PRIMARY, jitter, and `ResMP` tau1 saturation diagnostics
     - Open-Loop S2 residuals (st22 & st26, M5 & M4, Near/Mid/Far/All RMS, bias, lag-1 rho, effective correlated variance)
     - Fixed C6 (`matched_rss`) & C7 (`fixed_rss`) EKF (22st_lin + contR + kappa_r=6.98, 20 seeds 10..29)
     - Per-drive & pooled 6-drive blind summary + paired Wilcoxon test vs PRIMARY.

Example (pre-converted NPZ):
  python r30_blind_v5_eval.py \
      --cir-dir <folder with absorber_03.npz> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --v5-dir <folder with 01_v5_bench_r5_ekf_report.json, station_model_v5.csv, zone_table_v5.csv> \
      --r30-npz-dir <folder with r30_*.npz and r30_*_diag.npz> \
      --stage <upstream baseline stage folder> \
      --out-dir ./r30_blind_v5_out

Example (direct RFB5 ZIP or extracted R30_drive folder):
  python r30_blind_v5_eval.py \
      --cir-dir <folder with absorber_03.npz> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --v5-dir <folder with v5 frozen outputs> \
      --r30-rfb5-root <path to CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip or R30_drive folder> \
      --stage <upstream baseline stage folder> \
      --out-dir ./r30_blind_v5_out
"""
import argparse
import json
import math
import os
import re
import shutil
import struct
import sys
import time
import zipfile
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

try:
    from scipy.stats import wilcoxon as scipy_wilcoxon
except ImportError:
    scipy_wilcoxon = None

# ============================================================
# 0. Frozen v5 & C6 Constants (DO NOT MODIFY FOR BLIND TEST)
# ============================================================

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

TAU1_MIN = -0.75
TAU1_MAX = +0.40
TAU1_STEPS = 47
RIDGE_MP = 0.05
REG_WIENER = 0.03
SV_REL_RES = 0.18
M_RES_MAX = 3
HYB_CENTER_DBM = -84.5
HYB_WIDTH_DB = 1.0

KAPPA_S_BASE = 7.309
KAPPA_R_SWEEP = 6.98
DYF = np.array([1.0, 1.68, 1.27])
ZONE_DX_KNOTS = np.array([0.40, 1.40, 2.65])
ZONE_DY_KNOTS = np.array([0.075, 0.25, 0.40])
MERGE_GAP_M = 0.05
BASE_DRIVE_COLS_N = 34

WIRE = struct.Struct("<IBBHIIII")
MAGIC = b"RFB5"
CIR_N_TAPS = 992
CIR_BYTES = CIR_N_TAPS * 4  # 3968 bytes (992 * int16 I, Q)

DEFAULT_R30_RUNS = (
    "r30_b_loop3",
    "r30_b_seam055",
    "r30_c2a",
    "r30_c2orig",
    "r30_c2s",
    "r30_c2t",
)


# ============================================================
# 1. Exact recal.py & Frozen v5 Template / Extractor Math
# ============================================================

def load_rx_params(diag_dir: Path) -> dict:
    p = diag_dir / "calibration" / "rx_indexed_correction.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))["params_sr0.05_sf0.05"]
    return {"x0r": -79.678, "wr": 7.989, "x0f": -84.693, "wf": 5.927, "k": 2.697, "sr": 0.05, "sf": 0.05}


def _fwd(x: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    return x - (1.0 - s) * w * np.logaddexp(0.0, (x - x0) / w)


def rx_corr_db_recal(rx_unc: np.ndarray, params: dict) -> np.ndarray:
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


def apply_differential_selfcal(rx_vals: np.ndarray, selfcal: dict) -> np.ndarray:
    kx = np.asarray(selfcal["rx_knots"], dtype=np.float64)
    ky = np.asarray(selfcal["delta_db"], dtype=np.float64)
    out = np.zeros_like(rx_vals, dtype=np.float64)
    m = np.isfinite(rx_vals)
    if np.any(m):
        out[m] = np.interp(rx_vals[m], kx, ky)
    return out


def load_pair(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as f:
        x = {k: f[k] for k in f.files if k != "iq"}
        if "iq" in f.files:
            a = f["iq"]
            assert a.dtype == np.int16 and a.shape[1:] == (3, CIR_N_TAPS, 2)
            c = np.empty(a.shape[:-1], dtype=np.complex64)
            c.real = a[..., 0]
            c.imag = a[..., 1]
            c[~x["has_cir"]] = complex(float("nan"), float("nan"))
            x["cir"] = c[:, :2, :]
            x["repeat_cir"] = c[:, 2, :]
    return x


def load_diag(name: str, n_rows: int, search_dirs: list[Path | None]) -> dict:
    sub = "sample" if n_rows <= 256 else "full"
    candidates = []
    for d in search_dirs:
        if d is None:
            continue
        for stem in (name, f"{name}_rf"):
            for p in (
                d / sub / f"{stem}_diag.npz",
                d / "full" / f"{stem}_diag.npz",
                d / "sample" / f"{stem}_diag.npz",
                d / f"{stem}_diag.npz",
            ):
                candidates.append(p)
    for p in candidates:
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


def build_frozen_absorber_templates(x_abs: dict, d_abs: dict, v5_report: dict | None) -> dict:
    """Rebuild exact v5 absorber_03 continuous templates and assert parity with frozen v5 report."""
    L, pre = L_FFT, PRE_TAP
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

    tpl_bins = np.array(tpl_bins, dtype=np.complex128)
    rx_centers = np.array(rx_centers, dtype=np.float64)
    order = np.argsort(rx_centers)
    rx_centers = rx_centers[order]
    tpl_bins = tpl_bins[order]

    G_bins_full = np.fft.fftshift(np.fft.fft(tpl_bins, axis=1), axes=1)
    pb_idx = np.where(np.mean(np.abs(G_bins_full), axis=0) >= 0.25 * np.max(np.mean(np.abs(G_bins_full), axis=0)))[0]
    k_rel = pb_idx - (L // 2)
    K = len(pb_idx)
    Lh = K // 3
    h_idx = np.arange(K - Lh)[:, None] + np.arange(Lh + 1)[None, :]

    pb_v4 = []
    for tb in tpl_bins:
        Gs = np.fft.fftshift(np.fft.fft(tb))
        pbi = np.where(np.abs(Gs) >= 0.25 * np.max(np.abs(Gs)))[0]
        kr = pbi - (L // 2)
        Kv = len(pbi)
        Lhv = Kv // 3
        hi = np.arange(Kv - Lhv)[:, None] + np.arange(Lhv + 1)[None, :]
        pb_v4.append({"G_pb": Gs[pbi], "pb_idx": pbi, "k_rel": kr, "h_idx": hi, "L": L})

    # Strict parity assertion against frozen v5 report if full absorber_03 was used
    if v5_report and "template" in v5_report and len(A) > 1000:
        ref_rc = np.asarray(v5_report["template"]["rx_centers_dbm"], dtype=float)
        ref_pb = np.asarray(v5_report["template"]["passband_indices"], dtype=int)
        np.testing.assert_allclose(rx_centers, ref_rc, rtol=0, atol=1e-6,
                                   err_msg="Rebuilt absorber_03 rx_centers differ from frozen v5 report")
        np.testing.assert_array_equal(pb_idx, ref_pb,
                                      err_msg="Rebuilt absorber_03 passband differs from frozen v5 report")

    return {
        "L": L, "pre": pre, "edges": edges, "rx_centers": rx_centers,
        "tpl_bins": tpl_bins, "G_bins_pb": G_bins_full[:, pb_idx],
        "pb_idx": pb_idx, "k_rel": k_rel, "h_idx": h_idx, "pb_v4": pb_v4,
    }


def interp_continuous_G_pb(rx_vals: np.ndarray, tpl_model: dict) -> np.ndarray:
    rc = tpl_model["rx_centers"]
    r = np.clip(np.where(np.isfinite(rx_vals), rx_vals, rc[0]), rc[0], rc[-1])
    idx = np.clip(np.searchsorted(rc, r, side="right") - 1, 0, len(rc) - 2)
    alpha = (r - rc[idx]) / np.maximum(rc[idx + 1] - rc[idx], 1e-6)
    G_i = (1.0 - alpha[:, None]) * tpl_model["G_bins_pb"][idx] + alpha[:, None] * tpl_model["G_bins_pb"][idx + 1]
    t_i = (1.0 - alpha[:, None]) * tpl_model["tpl_bins"][idx, T3_SLICE] + alpha[:, None] * tpl_model["tpl_bins"][idx + 1, T3_SLICE]
    e3_nrm = np.sqrt(np.sum(np.abs(t_i) ** 2, axis=1))
    return G_i / np.maximum(e3_nrm[:, None], 1e-12)


def batched_v4_deconv_mp(segs: np.ndarray, rx_vals: np.ndarray, tpl_model: dict,
                         valid_mask: np.ndarray, use_continuous_tpl: bool = False,
                         reg: float = REG_WIENER, sv_rel: float = 0.12, m_max: int = 4,
                         batch_size: int = 2048) -> np.ndarray:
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
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]

    out_map = {tm: np.full(M_tot, np.nan, dtype=np.float64) for tm in tau_mins}
    tau1_all = np.full(M_tot, np.nan, dtype=np.float64)
    nmp_all = {tm: np.zeros(M_tot, dtype=np.int32) for tm in tau_mins}

    tau1_grid = np.linspace(TAU1_MIN, TAU1_MAX, TAU1_STEPS)
    E_tau1 = np.exp(-1j * 2.0 * np.pi * tau1_grid[:, None] * k_rel[None, :] / L)

    idx_v = np.where(valid_mask)[0]
    for s0 in range(0, len(idx_v), batch_size):
        chunk = idx_v[s0:s0 + batch_size]
        B = len(chunk)
        seg_c = segs[chunk]
        seg_w = np.zeros((B, L), dtype=np.complex128)
        seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
        Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
        G_pb = interp_continuous_G_pb(rx_vals[chunk], tpl_model)

        GY = np.conj(G_pb) * Y_pb
        proj = GY @ np.conj(E_tau1).T
        best_g = np.argmax(np.abs(proj), axis=1)
        tau1 = tau1_grid[best_g]
        g_norm2 = np.sum(np.abs(G_pb) ** 2, axis=1) + 1e-12
        a1_0 = proj[np.arange(B), best_g] / g_norm2
        e1_0 = np.abs(a1_0) ** 2

        D1 = G_pb * E_tau1[best_g]
        Y_res = Y_pb - a1_0[:, None] * D1
        res_ratio = np.sum(np.abs(Y_res) ** 2, axis=1) / (np.sum(np.abs(Y_pb) ** 2, axis=1) + 1e-12)

        g_max2 = np.max(np.abs(G_pb) ** 2, axis=1, keepdims=True)
        H_res = Y_res * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg_w * g_max2)
        Yh = H_res[:, h_idx]
        Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
        _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
        M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_res_max)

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
        "tau1_sat_hi_pct": round(float(np.mean(valid_t1 >= TAU1_MAX - 1e-6) * 100.0), 2) if valid_t1.size else None,
        "tau1_sat_lo_pct": round(float(np.mean(valid_t1 <= TAU1_MIN + 1e-6) * 100.0), 2) if valid_t1.size else None,
        "mean_n_mp": {f"t{tm}": round(float(np.mean(nmp_all[tm][valid_mask])), 3) for tm in tau_mins},
    }
    return out_map, diag_stats


# ============================================================
# 2. Direct RFB5 Stream Reader (CRC32-Verified) & NPZ Adapter
# ============================================================

def _iter_rfb5_events_with_raw(data: bytes):
    """Yield (event_dict, raw_bytes) for CRC-verified tag RESULT frames."""
    offset = 0
    n_len = len(data)
    while (offset := data.find(MAGIC, offset)) >= 0 and offset + WIRE.size <= n_len:
        _, version, _, header_len, _, json_len, raw_len, crc = WIRE.unpack_from(data, offset)
        body = offset + WIRE.size
        end = body + json_len + raw_len
        if (version != 1 or header_len != WIRE.size or json_len > 200_000
                or raw_len > 1_000_000 or end > n_len):
            offset += 1
            continue
        if zlib.crc32(data[body:end], zlib.crc32(data[offset:offset + 20])) != crc:
            offset += 1
            continue
        if json_len:
            event = json.loads(data[body:body + json_len])
            if event.get("event") == "RESULT" and event.get("role") == "tag":
                yield event, data[body + json_len:end]
        offset = end


def _extract_iq_from_raw(rx: dict, raw_bytes: bytes, seq_idx: int) -> np.ndarray | None:
    """Locate 3968-byte little-endian int16 I/Q block for a probe and strictly verify CRC32 if present."""
    if not raw_bytes or len(raw_bytes) < CIR_BYTES:
        return None
    expected_crc = rx.get("cir_crc")
    if expected_crc is not None:
        expected_crc = int(expected_crc) & 0xFFFFFFFF

    # Candidate byte offsets in priority order: explicit offset, cir_slot*3968, sequential index*3968, full scan
    cand_offsets = []
    for k in ("cir_offset", "raw_offset", "iq_offset"):
        if rx.get(k) is not None:
            cand_offsets.append(int(rx[k]))
    if rx.get("cir_slot") is not None:
        cand_offsets.append(int(rx["cir_slot"]) * CIR_BYTES)
    cand_offsets.append(seq_idx * CIR_BYTES)
    for k in range(len(raw_bytes) // CIR_BYTES):
        off = k * CIR_BYTES
        if off not in cand_offsets:
            cand_offsets.append(off)

    for off in cand_offsets:
        if 0 <= off and off + CIR_BYTES <= len(raw_bytes):
            chunk = raw_bytes[off:off + CIR_BYTES]
            if expected_crc is None or (zlib.crc32(chunk) & 0xFFFFFFFF) == expected_crc:
                arr = np.frombuffer(chunk, dtype="<i2").reshape(CIR_N_TAPS, 2)
                return arr.copy()
    return None


def _read_rfb5_bytes(source_root: Path, rel_paths: list[str]) -> list[tuple[str, bytes]]:
    """Read multi-piece .rfb5 files from either a directory or a .zip archive."""
    out = []
    if source_root.is_file() and source_root.suffix.lower() == ".zip":
        with zipfile.ZipFile(source_root) as zf:
            names = zf.namelist()
            for rp in rel_paths:
                matches = [n for n in names if n.replace("\\", "/").endswith(rp)]
                if not matches:
                    raise FileNotFoundError(f"{rp} not found inside {source_root}")
                out.append((matches[0], zf.read(matches[0])))
    else:
        for rp in rel_paths:
            p = source_root / rp
            if not p.is_file():
                # Fallback search by suffix
                hits = list(source_root.rglob(Path(rp).name))
                hits = [h for h in hits if h.as_posix().endswith(rp)]
                if not hits:
                    raise FileNotFoundError(f"Could not find {rp} under {source_root}")
                p = hits[0]
            out.append((str(p), p.read_bytes()))
    return out


def load_drive_from_rfb5(run_id: str, rfb5_blobs: list[tuple[str, bytes]], params: dict) -> tuple[dict, dict]:
    """
    Parse multi-piece tag_raw.rfb5 streams into exact (x, d) arrays matching B.npz / C2.npz schema.
    Later pieces supersede duplicate txn IDs (identical to drive_recal.py).
    """
    events_by_txn: dict[int, tuple[dict, bytes]] = {}
    for _, blob in rfb5_blobs:
        for ev, raw in _iter_rfb5_events_with_raw(blob):
            events_by_txn[int(ev["txn"])] = (ev, raw)

    txns_sorted = sorted(events_by_txn.keys())
    N = len(txns_sorted)
    if N == 0:
        raise ValueError(f"{run_id}: zero tag RESULT events decoded from RFB5")

    cir_c = np.full((N, 2, CIR_N_TAPS), complex(float("nan"), float("nan")), dtype=np.complex64)
    rep_c = np.full((N, CIR_N_TAPS), complex(float("nan"), float("nan")), dtype=np.complex64)
    has_cir = np.zeros((N, 3), dtype=bool)
    fp_index = np.full((N, 3), np.nan, dtype=np.float64)
    rxpacc = np.zeros((N, 3), dtype=np.int64)
    f1 = np.zeros((N, 3), dtype=np.int32)
    f2 = np.zeros((N, 3), dtype=np.int32)
    f3 = np.zeros((N, 3), dtype=np.int32)
    fp_unc = np.full((N, 3), np.nan, dtype=np.float64)
    rx_unc = np.full((N, 3), np.nan, dtype=np.float64)
    repeat_port = np.full(N, -1, dtype=np.int64)
    txn_arr = np.zeros(N, dtype=np.int64)
    begin_us = np.zeros(N, dtype=np.int64)
    primary_used = np.zeros(N, dtype=bool)
    s_primary = np.full(N, np.nan, dtype=np.float64)

    crc_verified_probes = 0
    for i, txn in enumerate(txns_sorted):
        ev, raw = events_by_txn[txn]
        txn_arr[i] = txn
        begin_us[i] = int(ev.get("begin_us", -1))

        # Collect received A/B probes matching drive_recal.py (type[:1] in {'A', 'B'})
        ports_rx = {"A": [], "B": []}
        seq_cir = 0
        for rx in ev.get("rx", []):
            ptype = str(rx.get("type", ""))[:1]
            if ptype in ("A", "B") and rx.get("received"):
                iq = _extract_iq_from_raw(rx, raw, seq_cir)
                if iq is not None:
                    seq_cir += 1
                    crc_verified_probes += 1
                ports_rx[ptype].append((rx, iq))

        if not (ports_rx["A"] and ports_rx["B"]):
            continue

        slots = [ports_rx["A"][0], ports_rx["B"][0]]
        if len(ports_rx["A"]) >= 2:
            slots.append(ports_rx["A"][1])
            repeat_port[i] = 0
        elif len(ports_rx["B"]) >= 2:
            slots.append(ports_rx["B"][1])
            repeat_port[i] = 1
        else:
            slots.append((None, None))

        for si, (rx, iq) in enumerate(slots):
            if rx is None:
                continue
            if rx.get("fp_index") is not None:
                fp_index[i, si] = float(rx["fp_index"])
            if rx.get("rxpacc") is not None:
                rxpacc[i, si] = int(rx["rxpacc"])
            for fk, arr_f in ((("f1", "fp_ampl1"), f1), (("f2", "fp_ampl2"), f2), (("f3", "fp_ampl3"), f3)):
                for key_f in fk:
                    if rx.get(key_f) is not None:
                        arr_f[i, si] = int(rx[key_f])
                        break
            if rx.get("fp_dbm_uncorrected") is not None:
                fp_unc[i, si] = float(rx["fp_dbm_uncorrected"])
            elif f1[i, si] > 0 and rxpacc[i, si] > 0:
                fp_unc[i, si] = 10.0 * math.log10((f1[i, si]**2 + f2[i, si]**2 + f3[i, si]**2) / (rxpacc[i, si]**2)) - 113.77
            if rx.get("rx_dbm_uncorrected") is not None:
                rx_unc[i, si] = float(rx["rx_dbm_uncorrected"])
            elif rx.get("cir_pwr") is not None and float(rx["cir_pwr"]) > 0 and rxpacc[i, si] > 0:
                rx_unc[i, si] = 10.0 * math.log10((float(rx["cir_pwr"]) * 131072.0) / (rxpacc[i, si]**2)) - 113.77
            if iq is not None:
                has_cir[i, si] = True
                c_val = iq[:, 0].astype(np.float32) + 1j * iq[:, 1].astype(np.float32)
                if si < 2:
                    cir_c[i, si, :] = c_val
                else:
                    rep_c[i, :] = c_val

        # Exact drive_recal.py PRIMARY eligibility & value
        is_ok = (ev.get("ok") is True)
        # Require finite fp_unc & rx_unc on all received A/B probes
        req_slots = [0, 1] + ([2] if repeat_port[i] in (0, 1) else [])
        if is_ok and all(np.isfinite(fp_unc[i, s]) and np.isfinite(rx_unc[i, s]) and has_cir[i, s] for s in req_slots):
            primary_used[i] = True

    fp_prim = fp_unc + rx_corr_db_recal(rx_unc, params)
    mw = np.where(has_cir & np.isfinite(fp_prim), np.power(10.0, fp_prim / 10.0), np.nan)
    a_mw = np.where((repeat_port == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
    b_mw = np.where((repeat_port == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
    s_primary = np.where(primary_used, np.round((a_mw - b_mw) / (a_mw + b_mw), 5), np.nan)

    if crc_verified_probes == 0:
        raise ValueError(f"{run_id}: decoded 0 CRC-verified CIR probes from RFB5! Check raw_bytes layout.")

    x = {
        "frame_id": np.arange(N, dtype=np.int64),
        "txn": txn_arr,
        "begin_us": begin_us,
        "cir": cir_c,
        "repeat_cir": rep_c,
        "has_cir": has_cir,
        "fp_index": fp_index,
        "repeat_port": repeat_port,
    }
    d = {
        "frame_id": np.arange(N, dtype=np.int64),
        "rxpacc": rxpacc,
        "f1": f1, "f2": f2, "f3": f3,
        "fp_dbm_uncorrected": fp_unc,
        "rx_dbm_uncorrected": rx_unc,
        "fp_primary_dbm": fp_prim,
        "primary_used": primary_used,
        "s_PRIMARY": s_primary,
    }
    return x, d


def discover_r30_rfb5_pieces(rfb5_root: Path) -> dict[str, list[str]]:
    """Auto-discover all R30 tag_raw.rfb5 piece lists in chronological order."""
    if rfb5_root.is_file() and rfb5_root.suffix.lower() == ".zip":
        with zipfile.ZipFile(rfb5_root) as zf:
            all_names = [n.replace("\\", "/") for n in zf.namelist() if n.endswith("tag_raw.rfb5")]
    else:
        all_names = [p.relative_to(rfb5_root).as_posix() for p in rfb5_root.rglob("tag_raw.rfb5")]

    grouped: dict[str, list[str]] = {}
    for p in all_names:
        segs = [s for s in p.split("/") if s.lower().startswith("r30_") and s.lower() != "r30_drive"]
        if not segs:
            continue
        run_id = re.sub(r"_rf$", "", segs[0].lower())
        grouped.setdefault(run_id, []).append(p)

    # Sort pieces so route_001/.../attempt_01 comes first, then piece_0002, piece_0003, ...
    def _piece_key(path_s: str):
        mp = re.search(r"piece_(\d+)", path_s)
        return (1, int(mp.group(1)), path_s) if mp else (0, 0, path_s)

    return {k: sorted(v, key=_piece_key) for k, v in sorted(grouped.items())}


# ============================================================
# 3. Frozen 7-Method Extraction (Online Frozen Scale)
# ============================================================

def extract_7_methods_frozen(x: dict, d: dict, use_idx: np.ndarray, tpl_model: dict,
                             selfcals: dict, params: dict, frozen_scale: float | None) -> tuple[dict[str, np.ndarray], dict]:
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

    # Diagnostic per-run scale check (always reported), but use FROZEN R5 scale for strict causality!
    e_reg = (d["f1"][use_idx].astype(float) ** 2 +
             d["f2"][use_idx].astype(float) ** 2 +
             d["f3"][use_idx].astype(float) ** 2)
    e3_int = np.zeros((n_use, 3), dtype=np.float64)
    for slot in range(3):
        m = valid_p[:, slot]
        if np.any(m):
            rows_m = use_idx[m]
            f0 = np.floor(fp_u[m, slot]).astype(np.int64)
            ok = (f0 + 3 < CIR_N_TAPS) & (f0 >= 0)
            idx_loc = np.where(m)[0][ok]
            rows_ok = rows_m[ok]
            taps = (f0[ok] + 1)[:, None] + np.arange(3)[None, :]
            e3_int[idx_loc, slot] = np.sum(np.abs(c3[rows_ok[:, None], slot, taps].astype(np.complex128)) ** 2, axis=1)
    sc_m = valid_p & (e_reg > 0) & (e3_int > 0)
    emp_scale = float(np.median(e3_int[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0
    scale_use = float(frozen_scale) if (frozen_scale is not None and np.isfinite(frozen_scale)) else emp_scale

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_use, 1e-12) / (rxp_u[m] ** 2)) - 113.77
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

    dbm_primary = d["fp_primary_dbm"][use_idx].astype(np.float64)
    dbm_v4 = _e_to_unc(e_v4) + corr_u
    dbm_cont_sc = _e_to_unc(e_cont) + corr_u - apply_differential_selfcal(rx_u, selfcals["V5_ContTpl_MP_selfcal"])
    dbm_r08_pc = _e_to_unc(res_map[0.8].reshape(n_use, 3)) + corr_u
    dbm_r08_sc = dbm_r08_pc - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t08_selfcal"])
    dbm_r12_sc = _e_to_unc(res_map[1.2].reshape(n_use, 3)) + corr_u - apply_differential_selfcal(rx_u, selfcals["V5_ResMP_t12_selfcal"])

    w_hyb = 1.0 / (1.0 + np.exp(-np.clip((rx_u - HYB_CENTER_DBM) / HYB_WIDTH_DB, -40.0, 40.0)))
    dbm_hyb = w_hyb * dbm_primary + (1.0 - w_hyb) * dbm_r08_sc

    stats = {
        "n_txns": int(n_use),
        "n_probes_valid": int(valid_p.sum()),
        "scale_used_frozen": round(scale_use, 6),
        "scale_empirical_diag": round(emp_scale, 6),
        "t_v4_s": round(t_v4, 2),
        "t_cont_s": round(t_cont, 2),
        "t_resmp_both_s": round(t_res, 2),
        "mean_hyb_primary_weight": round(float(np.nanmean(w_hyb[valid_p])), 4),
        "rx_gt_m835_frac": round(float(np.mean(rx_u[valid_p] > -83.5)), 4),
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
# 4. Frozen C6/C7 EKF Replay & Pooled 6-Drive Blind Evaluation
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

    old_ret = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh)'
    new_ret = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,NE)'
    if src_mod.count(old_ret) != 1:
        raise ValueError("Unexpected run_ekf5f return signature")
    src_mod = src_mod.replace(old_ret, new_ret, 1)

    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(src_mod, "<r30 blind C6 run_ekf5f>", "exec"), ns)
    return ns["run_ekf5f"]


def match_stage_run_id(run_id: str, starts_df: pd.DataFrame, manifest_entry: dict | None = None) -> str | None:
    if manifest_entry and manifest_entry.get("stage_run"):
        cand = str(manifest_entry["stage_run"])
        if cand in starts_df.index:
            return cand
        raise ValueError(f"Manifest stage_run '{cand}' not found in common_rs.STARTS: {list(starts_df.index)}")

    idx_list = [str(k) for k in starts_df.index]
    norm = run_id.lower().replace("_rf", "")
    # 1. Exact case-insensitive match
    for k in idx_list:
        if k.lower() == norm or k.lower() == run_id.lower():
            return k
    # 2. Match against plan_name or suffix token (e.g. 'b_loop3', 'c2a', 'c2orig', 'c2s', 'c2t', 'b_seam055')
    short_tok = norm.replace("r30_", "")
    for k in idx_list:
        kl = k.lower()
        if kl == short_tok or short_tok in kl or kl in short_tok:
            return k
    if "plan_name" in starts_df.columns:
        for k, row in starts_df.iterrows():
            pn = str(row["plan_name"]).lower()
            if short_tok in pn or norm in pn:
                return str(k)
    return None


def find_base_txn_csv(run_id: str, stage_run: str | None, stage: Path | None,
                      extra_csv_dir: Path | None, manifest_entry: dict | None) -> Path | None:
    if manifest_entry and manifest_entry.get("base_csv"):
        p = Path(manifest_entry["base_csv"])
        if p.is_file():
            return p
    search_roots = []
    if extra_csv_dir:
        search_roots.append(extra_csv_dir)
    if stage:
        search_roots += [stage / "short_inputs" / "ekf_export", stage / "short_inputs", stage / "inputs" / "ekf_export"]

    stems = [run_id, run_id.replace("r30_", "")]
    if stage_run:
        stems = [stage_run] + stems
    for root in search_roots:
        if not root.is_dir():
            continue
        for st in stems:
            for pat in (f"rf_txn_{st}.csv", f"rf_txn_{st}_recal.csv", f"{st}.csv"):
                p = root / pat
                if p.is_file():
                    return p
        # Recursive fallback
        for st in stems:
            hits = list(root.rglob(f"rf_txn_{st}.csv"))
            if hits:
                return hits[0]
    return None


def evaluate_blind_verdict(seed_df: pd.DataFrame, summ_df: pd.DataFrame, basis: str = "R2") -> dict:
    """Compute per-drive & pooled 6-drive blind metrics under C6_matched and C7_fixed (M5)."""
    out = {}
    for reg in ("C6_matched", "C7_fixed"):
        sub_s = summ_df[(summ_df["regime"] == reg) & (summ_df["model"] == "M5") & (summ_df["basis"] == basis)]
        sub_p = seed_df[(seed_df["regime"] == reg) & (seed_df["model"] == "M5") & (seed_df["basis"] == basis)]
        runs = sorted(sub_s["run"].unique().tolist())
        if not runs:
            continue
        p_summ = sub_s[sub_s["method"] == "PRIMARY"].set_index("run")
        p_seed = sub_p[sub_p["method"] == "PRIMARY"].set_index(["run", "seed"])

        m_res = {}
        for m in METHODS:
            ms = sub_s[sub_s["method"] == m].set_index("run")
            mp = sub_p[sub_p["method"] == m].set_index(["run", "seed"])
            per_run = {}
            dh_pcts, dxy_pcts = [], []
            n_h_imp = n_xy_imp = n_both_imp = 0
            for r in runs:
                h_p, xy_p = float(p_summ.loc[r, "head_rmse_med_deg"]), float(p_summ.loc[r, "xy_rmse_med_cm"])
                h_m, xy_m = float(ms.loc[r, "head_rmse_med_deg"]), float(ms.loc[r, "xy_rmse_med_cm"])
                hp = (h_p - h_m) / h_p * 100.0
                xp = (xy_p - xy_m) / xy_p * 100.0
                dh_pcts.append(hp); dxy_pcts.append(xp)
                if h_m < h_p: n_h_imp += 1
                if xy_m < xy_p: n_xy_imp += 1
                if h_m < h_p and xy_m < xy_p: n_both_imp += 1
                per_run[r] = {
                    "head_med": round(h_m, 3), "dh_pct": round(hp, 2),
                    "xy_med": round(xy_m, 2), "dxy_pct": round(xp, 2),
                    "nees3": round(float(ms.loc[r, "nees3_med"]), 2),
                    "n_gt6": int(ms.loc[r, "n_seeds_last60_gt6"]),
                }

            # Pooled paired Wilcoxon across all (run, seed) pairs (N = 20 * n_runs)
            common_idx = p_seed.index.intersection(mp.index)
            dh_all = (mp.loc[common_idx, "head_rmse_deg"] - p_seed.loc[common_idx, "head_rmse_deg"]).to_numpy(float)
            dxy_all = (mp.loc[common_idx, "xy_rmse_cm"] - p_seed.loc[common_idx, "xy_rmse_cm"]).to_numpy(float)
            p_h = float(scipy_wilcoxon(dh_all).pvalue) if (scipy_wilcoxon and m != "PRIMARY" and np.any(dh_all != 0)) else None
            p_xy = float(scipy_wilcoxon(dxy_all).pvalue) if (scipy_wilcoxon and m != "PRIMARY" and np.any(dxy_all != 0)) else None

            m_res[m] = {
                "n_runs": len(runs),
                "runs_head_improved": n_h_imp,
                "runs_xy_improved": n_xy_imp,
                "runs_both_improved": n_both_imp,
                "mean_head_gain_pct": round(float(np.mean(dh_pcts)), 2),
                "median_head_gain_pct": round(float(np.median(dh_pcts)), 2),
                "worst_run_head_gain_pct": round(float(np.min(dh_pcts)), 2),
                "mean_xy_gain_pct": round(float(np.mean(dxy_pcts)), 2),
                "worst_run_xy_gain_pct": round(float(np.min(dxy_pcts)), 2),
                "pooled_seed_head_wins": f"{int(np.sum(dh_all < 0))}/{len(dh_all)}",
                "pooled_wilcoxon_p_head": round(p_h, 6) if p_h is not None else None,
                "pooled_seed_xy_wins": f"{int(np.sum(dxy_all < 0))}/{len(dxy_all)}",
                "pooled_wilcoxon_p_xy": round(p_xy, 6) if p_xy is not None else None,
                "per_run": per_run,
            }
        out[reg] = m_res
    return out


# ============================================================
# 5. Main Entry Point
# ============================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder containing absorber_03.npz (exact v5 bench file)")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--v5-dir", type=Path, required=True, help="Frozen v5 output folder (01_v5_bench_r5_ekf_report.json, station_model_v5.csv, zone_table_v5.csv)")
    ap.add_argument("--r30-npz-dir", type=Path, default=None, help="Mode A: folder with pre-converted r30_*.npz & *_diag.npz")
    ap.add_argument("--r30-rfb5-root", type=Path, default=None, help="Mode B: R30_drive folder or CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip")
    ap.add_argument("--r30-csv-dir", type=Path, default=None, help="Optional folder containing baseline rf_txn_<run>.csv files")
    ap.add_argument("--manifest", type=Path, default=None, help="Optional JSON mapping per run: stage_run, npz, diag_npz, rfb5, base_csv")
    ap.add_argument("--stage", type=Path, default=None, help="Upstream baseline stage directory (for S2 residuals & C6/C7 EKF)")
    ap.add_argument("--runs", nargs="+", default=None, help="Optional subset of run IDs to evaluate (default: all 6 R30 runs)")
    ap.add_argument("--use-per-run-scale", action="store_true", help="Use per-run empirical scale instead of frozen R5 scale (not recommended for blind test)")
    ap.add_argument("--skip-ekf", action="store_true", help="Only extract R30 rf_txn_*_v5.csv and pre-EKF stats; skip EKF replay")
    ap.add_argument("--out-dir", type=Path, default=Path("./r30_blind_v5_out"))
    args = ap.parse_args()

    t_start = time.time()
    cir_dir = args.cir_dir.resolve()
    diag_dir = args.diag_dir.resolve()
    v5_dir = args.v5_dir.resolve()
    stage = args.stage.resolve() if args.stage else None
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load frozen v5 report, selfcals, station_model_v5.csv, zone_table_v5.csv
    print("[1/4] Loading FROZEN v5 templates, selfcals, and 26-station R5 models (ZERO refitting)...")
    v5_rep_path = v5_dir / "01_v5_bench_r5_ekf_report.json"
    v5_rep = json.loads(v5_rep_path.read_text(encoding="utf-8"))
    selfcals = v5_rep["bench_absorber_and_reflection"]["selfcals"]
    frozen_r5_scale = None if args.use_per_run_scale else float(v5_rep["r5_extraction"]["scale_cir_to_reg"])
    model_df = pd.read_csv(v5_dir / "station_model_v5.csv")
    zone_df = pd.read_csv(v5_dir / "zone_table_v5.csv")
    params = load_rx_params(diag_dir)

    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag("absorber_03", len(x_abs["frame_id"]), [diag_dir]))
    tpl_model = build_frozen_absorber_templates(x_abs, d_abs, v5_rep)
    print(f"      Frozen template parity PASS | frozen R5 scale = {frozen_r5_scale}")

    # 2. Discover R30 runs (manifest > rfb5 > npz)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else {}
    rfb5_map = discover_r30_rfb5_pieces(args.r30_rfb5_root.resolve()) if args.r30_rfb5_root else {}

    if args.runs:
        target_runs = list(args.runs)
    elif manifest:
        target_runs = list(manifest.keys())
    elif rfb5_map:
        target_runs = list(rfb5_map.keys())
    elif args.r30_npz_dir:
        found = sorted(p.stem.replace("_rf", "") for p in args.r30_npz_dir.resolve().glob("*.npz")
                       if not p.stem.endswith("_diag"))
        target_runs = found if found else list(DEFAULT_R30_RUNS)
    else:
        raise ValueError("Provide --r30-npz-dir, --r30-rfb5-root, or --manifest")

    print(f"[2/4] Target R30 blind runs ({len(target_runs)}): {target_runs}")

    # Optional: peek common_rs.STARTS up front so we can auto-locate baseline rf_txn CSVs inside stage
    stage_starts = None
    with TemporaryDirectory(prefix="r30_blind_ekf_", dir=(stage.parent if stage else out_dir)) as tmp_dir:
        rs = None
        cont_ekf = None
        policies = None
        if stage is not None and not args.skip_ekf:
            work = Path(tmp_dir)
            code = stage / "code"
            for pkl in (stage / "work").glob("*.pkl"):
                shutil.copyfile(pkl, work / pkl.name)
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
            rs = common_rs
            stage_starts = rs.STARTS
            cont_ekf = build_cont_ekf(rs)
            print(f"      Loaded upstream stage; available STARTS runs: {list(stage_starts.index)}")

            # Build frozen 26-station & 22-station policies directly from frozen station_model_v5.csv & zone_table_v5.csv
            coeff = model_df.set_index(["calibration", "station"])
            zone = zone_df.set_index(["calibration", "model", "zone"])
            policies = {}
            for m in METHODS:
                st26 = rs.ST.copy(deep=True)
                st26[COEFFICIENTS] = coeff.loc[m].loc[st26.station, COEFFICIENTS].to_numpy(float)
                st22 = merge_26_to_22_stations(st26)
                for model in MODELS:
                    zsub = zone.loc[(m, model)].loc[list(ZONES)]
                    rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
                    policies[m, model] = {
                        "geom26": rs.Model4(st26, model, "elev"),
                        "geom22": rs.Model4(st22, model, "elev"),
                        "rss": rss,
                    }

        # 3. Extract all 7 frozen methods on each R30 drive + run S2 & Fixed C6/C7 EKF
        drive_reports = {}
        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        c0_controls = {}

        for run_id in target_runs:
            mentry = manifest.get(run_id, {})
            stage_run = match_stage_run_id(run_id, stage_starts, mentry) if stage_starts is not None else None
            print(f"\n[3/4] Processing R30 drive '{run_id}' (stage_run={stage_run})...")

            # Load (x, d) from NPZ or RFB5
            x_run, d_run = None, None
            input_source = None
            if mentry.get("npz"):
                npz_p = Path(mentry["npz"])
                x_run = load_pair(npz_p)
                if mentry.get("diag_npz"):
                    with np.load(Path(mentry["diag_npz"]), allow_pickle=False) as f:
                        d_run = {k: f[k] for k in f.files}
                else:
                    d_run = load_diag(npz_p.stem, len(x_run["frame_id"]), [npz_p.parent, diag_dir])
                d_run = align_diag_by_frame_id(x_run, d_run)
                input_source = f"npz:{npz_p.name}"
            elif args.r30_npz_dir is not None:
                npz_dir = args.r30_npz_dir.resolve()
                npz_cands = [npz_dir / f"{run_id}.npz", npz_dir / f"{run_id}_rf.npz"]
                if stage_run:
                    npz_cands += [npz_dir / f"{stage_run}.npz"]
                npz_p = next((p for p in npz_cands if p.is_file()), None)
                if npz_p is not None:
                    x_run = load_pair(npz_p)
                    d_run = align_diag_by_frame_id(x_run, load_diag(run_id, len(x_run["frame_id"]), [npz_dir, diag_dir]))
                    input_source = f"npz:{npz_p.name}"

            if x_run is None and (mentry.get("rfb5") or run_id in rfb5_map):
                rel_list = mentry.get("rfb5") or rfb5_map[run_id]
                root_p = Path(mentry["rfb5_root"]) if mentry.get("rfb5_root") else args.r30_rfb5_root.resolve()
                blobs = _read_rfb5_bytes(root_p, rel_list)
                x_run, d_run = load_drive_from_rfb5(run_id, blobs, params)
                input_source = f"rfb5:{len(blobs)}_pieces"

            if x_run is None:
                print(f"      [WARN] Skipping '{run_id}': no NPZ or RFB5 input found.")
                continue

            use_idx = np.where(d_run["primary_used"].astype(bool))[0]
            has_u = x_run["has_cir"][use_idx]
            rep_u = x_run["repeat_port"][use_idx].astype(np.int64)
            txn_u = x_run["txn"][use_idx].astype(np.int64)
            beg_u = x_run["begin_us"][use_idx].astype(np.int64)
            s_prim_ref = d_run["s_PRIMARY"][use_idx].astype(np.float64)

            dbm_map, ext_stats = extract_7_methods_frozen(x_run, d_run, use_idx, tpl_model, selfcals, params, frozen_r5_scale)

            def _drive_agg(mat: np.ndarray) -> np.ndarray:
                mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
                a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
                b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
                return np.round((a - b) / (a + b), 5)

            s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
            prim_repro_err = float(np.nanmax(np.abs(s_vecs["PRIMARY"] - s_prim_ref)))
            print(f"      Extracted {len(use_idx)} txns ({input_source}) | PRIMARY repro max |ds|={prim_repro_err:.2e} | "
                  f"ResMP tau1_sat_hi={ext_stats['res_mp_diag']['tau1_sat_hi_pct']}%")

            # Pre-EKF bias & jitter diagnostics
            consec = np.diff(txn_u) == 1
            pre_diag = {}
            for m in METHODS:
                sv = s_vecs[m]
                ok = np.isfinite(sv) & np.isfinite(s_prim_ref)
                ds = np.diff(sv)[consec]; ds = ds[np.isfinite(ds)]
                pre_diag[m] = {
                    "vs_PRIMARY_corr": round(float(np.corrcoef(sv[ok], s_prim_ref[ok])[0, 1]), 6) if ok.sum() > 2 else None,
                    "vs_PRIMARY_bias": round(float(np.mean(sv[ok] - s_prim_ref[ok])), 5) if ok.any() else None,
                    "jitter_rms_over_sqrt2": round(float(np.sqrt(np.mean(ds ** 2)) / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
                    "jitter_mad_over_sqrt2": round(float(np.median(np.abs(ds - np.median(ds))) * 1.4826 / math.sqrt(2.0)), 5) if len(ds) > 5 else None,
                }

            # Join to baseline rf_txn CSV if found (strictly by txn, begin_us)
            base_csv = find_base_txn_csv(run_id, stage_run, stage, args.r30_csv_dir.resolve() if args.r30_csv_dir else None, mentry)
            n_joined = 0
            out_csv_path = out_dir / f"rf_txn_{run_id}_v5.csv"
            if base_csv is not None:
                base_df = pd.read_csv(base_csv)
                n_keep = min(BASE_DRIVE_COLS_N, len(base_df.columns))
                out_df = base_df.iloc[:, :n_keep].copy()
                key_to_row = {(int(r.txn), int(r.begin_us)): idx for idx, r in enumerate(out_df.itertuples(index=False)) if pd.notna(r.begin_us)}
                common_v = np.ones(len(use_idx), dtype=bool)
                for m in METHODS:
                    common_v &= np.isfinite(s_vecs[m]) & (np.abs(s_vecs[m]) <= 1.0)
                out_df["s_CURRENT"] = np.nan
                for m in METHODS:
                    out_df[f"s_{m}"] = np.nan
                out_df["s_common_valid"] = False
                for i_loc in range(len(use_idx)):
                    bi = key_to_row.get((int(txn_u[i_loc]), int(beg_u[i_loc])), -1)
                    if bi < 0 or not common_v[i_loc]:
                        continue
                    if "ok" in out_df.columns and str(out_df.at[bi, "ok"]).lower() != "true":
                        continue
                    if "s" in out_df.columns and pd.notna(out_df.at[bi, "s"]):
                        out_df.at[bi, "s_CURRENT"] = float(out_df.at[bi, "s"])
                    for m in METHODS:
                        out_df.at[bi, f"s_{m}"] = float(s_vecs[m][i_loc])
                    out_df.at[bi, "s_common_valid"] = True
                n_joined = int(out_df["s_common_valid"].sum())
                out_df.to_csv(out_csv_path, index=False)
            else:
                # Standalone transaction export when baseline CSV is absent
                stand = pd.DataFrame({"txn": txn_u, "begin_us": beg_u, **{f"s_{m}": s_vecs[m] for m in METHODS}})
                stand["s_common_valid"] = np.all([np.isfinite(s_vecs[m]) for m in METHODS], axis=0)
                n_joined = int(stand["s_common_valid"].sum())
                stand.to_csv(out_csv_path, index=False)

            drive_reports[run_id] = {
                "input_source": input_source,
                "stage_run": stage_run,
                "base_csv": str(base_csv) if base_csv else None,
                "extraction": {**ext_stats, "primary_txn_repro_max_err": prim_repro_err, "common_valid_rows": n_joined},
                "pre_ekf_diagnostics": pre_diag,
            }

            # 4. Run S2 Residuals + Fixed C6/C7 EKF if stage_run matched in common_rs
            if rs is not None and stage_run is not None:
                rs.use_run(stage_run)
                u, truth, base_x = rs.load_run(stage_run)

                # Align extracted s_vecs strictly by txn (and begin_us if present on base_x)
                v5_df = pd.read_csv(out_csv_path)
                v5_ok = v5_df.loc[v5_df["ok"].eq(True)].copy() if "ok" in v5_df.columns else v5_df.copy()
                if len(v5_ok) == len(base_x) and np.array_equal(v5_ok["txn"].to_numpy(), base_x["txn"].to_numpy()):
                    obs_mat = v5_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
                else:
                    # Fallback strict join on txn preserving base_x row order
                    v5_idx = v5_ok.drop_duplicates("txn").set_index("txn")
                    obs_mat = v5_idx.reindex(base_x["txn"].to_numpy())[[f"s_{m}" for m in METHODS]].to_numpy(float)

                # S2 Open-Loop drive residuals
                xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
                z_arr = rs.zidx(xx - rs.AXd)
                for i_m, m in enumerate(METHODS):
                    for model in MODELS:
                        for g_lbl, g_key in (("st22", "geom22"), ("st26", "geom26")):
                            res = obs_mat[:, i_m] - policies[m, model][g_key].hs(xx, psi)[0]
                            v_m = np.isfinite(res)
                            for j, zlbl in enumerate((*ZONES, "all")):
                                sel = v_m & (z_arr == j) if zlbl != "all" else v_m
                                paired = sel[1:] & sel[:-1]
                                rho = float(np.corrcoef(res[:-1][paired], res[1:][paired])[0, 1]) if paired.sum() > 2 else np.nan
                                rms_z = float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else np.nan
                                kap_d = (1.0 + rho) / (1.0 - rho) if (np.isfinite(rho) and rho < 0.999) else np.nan
                                s2_rows.append({
                                    "run": run_id, "stage_run": stage_run, "grid": g_lbl, "model": model,
                                    "method": m, "zone": zlbl, "n_txn": int(sel.sum()),
                                    "rms": rms_z,
                                    "mean_res": float(np.mean(res[sel])) if sel.any() else np.nan,
                                    "lag1_corr": rho,
                                    "eff_corr_var": (rms_z ** 2) * kap_d if (np.isfinite(rms_z) and np.isfinite(kap_d)) else np.nan,
                                })

                # Evaluation bases from upstream common_rs.bases(stage_run, base_x, truth)
                end_t = min(float(base_x.t.max()), float(truth.t.max()))
                raw_bases = list(rs.bases(stage_run, base_x, truth))
                eval_bases = [(bname, float(bt0), end_t) for bname, bt0 in raw_bases if float(bt0) < end_t - 10.0]
                if not eval_bases:
                    eval_bases = [("full", float(max(base_x.t.min(), truth.t.min())), end_t)]

                # C0 baseline control on PRIMARY (R2 or first basis)
                b0_name, b0_t0, b0_t1 = eval_bases[0]
                p_pol = policies["PRIMARY", "M5"]
                per_c0, _, _, (_, h0, xy0, ne0) = cont_ekf(
                    U=u, X=base_x.assign(s=obs_mat[:, 0]), Tr=truth, model=p_pol["geom26"],
                    arm="H2", t0=b0_t0, t1=b0_t1, rss=p_pol["rss"], rrr=rs.RR["elev"],
                    dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=False,
                )
                c0_controls[run_id] = {
                    "basis": b0_name,
                    "C0_PRIMARY_head_med_deg": round(float(np.median(per_c0.head_rmse)), 4),
                    "C0_PRIMARY_xy_med_cm": round(float(100.0 * np.median(per_c0.xy_rmse)), 2),
                    "C0_PRIMARY_nees3": round(float(np.median(np.mean(ne0, axis=0))), 2),
                }

                # Run Fixed C6 (matched_rss) & C7 (fixed_rss) EKF across all 7 methods x M5/M4
                rrr_c6 = KAPPA_R_SWEEP * rs.RR["elev"]
                for bname, t0_b, t1_b in eval_bases:
                    for model in MODELS:
                        rss_prim = policies["PRIMARY", model]["rss"]
                        for mi, m in enumerate(METHODS):
                            obs_df = base_x.assign(s=obs_mat[:, mi])
                            pol = policies[m, model]
                            for regime, rss_use in (("C6_matched", pol["rss"]), ("C7_fixed", rss_prim)):
                                per, _, _, (tt, h, xy, ne) = cont_ekf(
                                    U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2",
                                    t0=t0_b, t1=t1_b, rss=rss_use, rrr=rrr_c6, dyf=DYF,
                                    variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=True,
                                )
                                l60 = (tt - tt[0]) > (tt[-1] - tt[0] - 60.0)
                                h_rmse = np.sqrt(np.mean(h ** 2, axis=0))
                                l60_rmse = np.sqrt(np.mean(h[l60] ** 2, axis=0))
                                xy_cm = 100.0 * np.sqrt(np.mean(xy ** 2, axis=0))
                                ne_m = np.mean(ne, axis=0)
                                q25h, medh, q75h = np.percentile(h_rmse, [25, 50, 75])
                                ekf_summ_rows.append({
                                    "run": run_id, "stage_run": stage_run, "basis": bname,
                                    "regime": regime, "model": model, "method": m,
                                    "duration_s": float(t1_b - t0_b), "n_eval_txn": int(len(tt)),
                                    "head_rmse_med_deg": float(medh),
                                    "head_rmse_iqr_deg": float(q75h - q25h),
                                    "head_rmse_max_deg": float(np.max(h_rmse)),
                                    "head_max_abs_med_deg": float(np.median(np.max(np.abs(h), axis=0))),
                                    "last60_rmse_med_deg": float(np.median(l60_rmse)),
                                    "n_seeds_last60_gt6": int(np.sum(l60_rmse > 6.0)),
                                    "xy_rmse_med_cm": float(np.median(xy_cm)),
                                    "xy_rmse_max_cm": float(np.max(xy_cm)),
                                    "nees3_med": float(np.median(ne_m)),
                                })
                                if model == "M5":
                                    for si, sd in enumerate(per.seed.to_numpy(int)):
                                        ekf_seed_rows.append({
                                            "run": run_id, "stage_run": stage_run, "basis": bname,
                                            "regime": regime, "model": model, "method": m, "seed": int(sd),
                                            "head_rmse_deg": float(h_rmse[si]),
                                            "last60_rmse_deg": float(l60_rmse[si]),
                                            "xy_rmse_cm": float(xy_cm[si]),
                                            "nees3": float(ne_m[si]),
                                        })

    # 5. Save outputs & blind verdict
    print("\n[4/4] Saving R30 blind evaluation outputs...")
    s2_df = pd.DataFrame(s2_rows)
    summ_df = pd.DataFrame(ekf_summ_rows)
    seed_df = pd.DataFrame(ekf_seed_rows)

    if len(s2_df):
        s2_df.to_csv(out_dir / "02_r30_drive_residuals_S2.csv", index=False)
    if len(summ_df):
        summ_df.to_csv(out_dir / "03_r30_ekf_C6_summary.csv", index=False)
    if len(seed_df):
        seed_df.to_csv(out_dir / "04_r30_ekf_C6_per_seed.csv", index=False)

    blind_verdict = {}
    if len(summ_df) and len(seed_df):
        primary_basis = "R2" if "R2" in set(summ_df["basis"]) else str(summ_df["basis"].iloc[0])
        blind_verdict = evaluate_blind_verdict(seed_df, summ_df, basis=primary_basis)

    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "protocol": "BLIND_FROZEN_V5_C6_NO_REFIT",
        "frozen_v5_source": str(v5_dir),
        "frozen_r5_scale": frozen_r5_scale,
        "runs_processed": list(drive_reports.keys()),
        "c0_baseline_controls": c0_controls,
        "drives": drive_reports,
        "blind_verdict_M5": blind_verdict,
    }
    (out_dir / "01_r30_blind_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Upload these files in {out_dir} to Gemini:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()

