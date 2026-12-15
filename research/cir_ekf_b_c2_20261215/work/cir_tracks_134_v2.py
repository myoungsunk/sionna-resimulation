#!/usr/bin/env python3
"""
CIR Track 1 v2 + Track 3 v2 (Power-Adaptive Templates + Sub-sample Shift) + Track 4 (C2 Driving)
Dependencies: Python 3.9+, NumPy only.

Example:
  python cir_tracks_134_v2.py \
      --cir-dir <folder with full *.npz files> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --out-dir ./gemini_cir_v2_output
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path
import numpy as np


# ============================================================
# 1. Data Loaders & Helpers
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
    candidates = [
        diag_dir / sub / f"{name}_diag.npz",
        diag_dir / "full" / f"{name}_diag.npz",
        diag_dir / "sample" / f"{name}_diag.npz",
        diag_dir / f"{name}_diag.npz",
    ]
    for p in candidates:
        if p.exists():
            with np.load(p, allow_pickle=False) as f:
                d = {k: f[k] for k in f.files}
            if len(d["frame_id"]) == n_rows:
                return d
    return None


def align_diag_by_frame_id(x: dict, d: dict) -> dict:
    xf = x["frame_id"]
    df = d["frame_id"]
    if np.array_equal(xf, df):
        return d
    order = np.argsort(df)
    df_s = df[order]
    pos = np.searchsorted(df_s, xf)
    valid = (pos < len(df_s)) & (df_s[np.minimum(pos, len(df_s) - 1)] == xf)
    if not np.all(valid):
        raise ValueError("diag frame_id does not cover all primary frame_id entries.")
    idx = order[pos]
    return {
        k: (v[idx] if hasattr(v, "shape") and v.ndim >= 1 and v.shape[0] == len(df) else v)
        for k, v in d.items()
    }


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


def load_rx_indexed_params(diag_dir: Path) -> dict:
    p = diag_dir / "calibration" / "rx_indexed_correction.json"
    if p.exists():
        cfg = json.loads(p.read_text(encoding="utf-8"))
        return cfg["params_sr0.05_sf0.05"]
    return {
        "x0r": -79.678, "wr": 7.989, "x0f": -84.693, "wf": 5.927,
        "k": 2.697, "sr": 0.05, "sf": 0.05,
    }


def _fwd_curve(x: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    return x - (1.0 - s) * w * np.logaddexp(0.0, (x - x0) / w)


def _inv_fwd_curve(y: np.ndarray, x0: float, w: float, s: float) -> np.ndarray:
    x = np.array(y, dtype=np.float64, copy=True)
    for _ in range(25):
        z = (x - x0) / w
        sig = 1.0 / (1.0 + np.exp(-np.clip(z, -60.0, 60.0)))
        f = x - (1.0 - s) * w * np.logaddexp(0.0, z) - y
        df = 1.0 - (1.0 - s) * sig
        x -= f / df
    return x


def rx_indexed_corr_db(rx_dbm_uncorr: np.ndarray, params: dict) -> np.ndarray:
    out = np.full(rx_dbm_uncorr.shape, np.nan, dtype=np.float64)
    m = np.isfinite(rx_dbm_uncorr)
    if not np.any(m):
        return out
    x = _inv_fwd_curve(rx_dbm_uncorr[m], params["x0r"], params["wr"], params["sr"])
    u = x - params["k"]
    out[m] = u - _fwd_curve(u, params["x0f"], params["wf"], params["sf"])
    return out


# ============================================================
# 2. Track 1 v2: Simulation Purification Benchmark (Full Frames)
# ============================================================

def sim_pulse_bank(pulse: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    n_taps = len(pulse)
    pf = np.fft.fft(pulse)
    nz = np.where(np.abs(pf) > 1e-10 * np.max(np.abs(pf)))[0]
    phase = np.exp(1j * 2.0 * np.pi * offsets[:, None] * nz[None, :] / n_taps)
    return (phase @ pf[nz]) / n_taps


def sim_fb_matrix_pencil(cir: np.ndarray, pulse: np.ndarray, fp_idx: np.ndarray,
                         sv_thresh: float = 0.001, m_max: int = 30,
                         amp_thresh: float = 0.10, hann_ls: bool = False) -> np.ndarray:
    n_frames, _, n_taps = cir.shape
    pf = np.fft.fft(pulse)
    nz = np.where(np.abs(pf) > 0.05 * np.max(np.abs(pf)))[0]
    K = len(nz)
    L = K // 3
    C_fft = np.fft.fft(cir, axis=-1)[:, :, nz]
    P_sub = pf[nz]
    H_all = C_fft / P_sub[None, None, :]
    h_idx = np.arange(K - L)[:, None] + np.arange(L + 1)[None, :]
    s_out = np.empty(n_frames, dtype=np.float64)

    for n in range(n_frames):
        try:
            Y0 = H_all[n, 0, h_idx]
            Y1 = H_all[n, 1, h_idx]
            Y = np.vstack([Y0, Y1, np.conj(Y0[::-1, ::-1]), np.conj(Y1[::-1, ::-1])])
            _, sv, vh = np.linalg.svd(Y, full_matrices=False)
            M = max(1, min(int(np.sum(sv > sv_thresh * sv[0])), m_max))
            W = vh[:M, :].T
            z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
            mag = np.abs(z)
            tau = (-np.angle(z) / (2.0 * np.pi) * n_taps) % n_taps
            fp = float(fp_idx[n])
            keep = (mag > 0.92) & (mag < 1.08) & (tau >= max(0.0, fp - 3.0)) & (tau <= fp + 60.0)
            if not np.any(keep):
                raise ValueError("No valid poles")
            tau_k = np.sort(tau[keep])
            merged = [tau_k[0]]
            for tk in tau_k[1:]:
                if tk - merged[-1] >= 0.15:
                    merged.append(tk)
            tau_k = np.array(merged)
            if hann_ls:
                D = P_sub[:, None] * np.exp(-1j * 2.0 * np.pi * nz[:, None] * tau_k[None, :] / n_taps)
                coef, _, _, _ = np.linalg.lstsq(D, C_fft[n].T, rcond=None)
            else:
                D = np.exp(-1j * 2.0 * np.pi * nz[:, None] * tau_k[None, :] / n_taps)
                coef, _, _, _ = np.linalg.lstsq(D, H_all[n].T, rcond=None)
            amp = np.sqrt(np.sum(np.abs(coef) ** 2, axis=1))
            sig = np.where(amp >= amp_thresh * np.max(amp))[0]
            first = sig[0] if len(sig) > 0 else int(np.argmax(amp))
            p = np.abs(coef[first]) ** 2
            s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
        except Exception:
            p = np.abs(cir[n, :, fp_idx[n]]) ** 2
            s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
    return s_out


def sim_varpro_fixed(cir: np.ndarray, pulse: np.ndarray, fp_idx: np.ndarray) -> dict:
    """Fixed peak search range [fp+1.5 .. fp+7.5] for 1-path LE, 1-path ML, and 2-path Joint VarPro."""
    n_frames, _, n_taps = cir.shape
    win_rel = np.arange(-2, 27)  # 29 taps
    taus1 = np.linspace(1.5, 7.5, 61)     # 0.1 tap
    taus2 = np.linspace(2.5, 22.0, 196)   # 0.1 tap
    G1 = np.array([sim_pulse_bank(pulse, win_rel - t) for t in taus1])
    G1 /= np.linalg.norm(G1, axis=1, keepdims=True)
    G2 = np.array([sim_pulse_bank(pulse, win_rel - t) for t in taus2])
    G2 /= np.linalg.norm(G2, axis=1, keepdims=True)
    rho_mat = np.conj(G1) @ G2.T

    idx = (fp_idx[:, None] + win_rel[None, :]) % n_taps
    Y = cir[np.arange(n_frames)[:, None, None], np.arange(2)[None, :, None], idx[:, None, :]]

    # (a) 1-path Leading-Edge Weighted on [-2 .. +4]
    m_le = (win_rel >= -2) & (win_rel <= 4)
    w_le = np.sqrt(np.array([0.4, 1.0, 1.0, 1.0, 0.7, 0.4, 0.2]))
    G1_le = G1[:, m_le] * w_le[None, :]
    G1_le /= np.linalg.norm(G1_le, axis=1, keepdims=True)
    Y_le = Y[:, :, m_le] * w_le[None, None, :]
    proj_le = np.einsum("npw,tw->npt", Y_le, np.conj(G1_le))
    best_le = np.argmax(np.sum(np.abs(proj_le) ** 2, axis=1), axis=1)
    a_le = proj_le[np.arange(n_frames), :, best_le]
    p_le = np.abs(a_le) ** 2
    s_1p_le = (p_le[:, 0] - p_le[:, 1]) / (p_le[:, 0] + p_le[:, 1] + 1e-30)

    # (b) 1-path Mainlobe on [-1 .. +9]
    m_ml = (win_rel >= -1) & (win_rel <= 9)
    G1_ml = G1[:, m_ml]
    G1_ml /= np.linalg.norm(G1_ml, axis=1, keepdims=True)
    proj_ml = np.einsum("npw,tw->npt", Y[:, :, m_ml], np.conj(G1_ml))
    best_ml = np.argmax(np.sum(np.abs(proj_ml) ** 2, axis=1), axis=1)
    a_ml = proj_ml[np.arange(n_frames), :, best_ml]
    p_ml = np.abs(a_ml) ** 2
    s_1p_ml = (p_ml[:, 0] - p_ml[:, 1]) / (p_ml[:, 0] + p_ml[:, 1] + 1e-30)

    # (c) 2-path Joint VarPro
    s_2p = np.empty(n_frames, dtype=np.float64)
    for n in range(n_frames):
        yn = Y[n]
        i1 = int(best_le[n])
        p1_all = yn @ np.conj(G1).T
        p2_all = yn @ np.conj(G2).T
        i2 = 0
        for _ in range(3):
            rho = rho_mat[i1]
            denom = np.maximum(1.0 - np.abs(rho) ** 2, 1e-5)
            valid2 = (taus2 - taus1[i1]) >= 0.8
            p1v = p1_all[:, i1][:, None]
            e2 = (np.abs(p1v) ** 2 + np.abs(p2_all) ** 2 - 2.0 * np.real(rho[None, :] * np.conj(p1v) * p2_all)) / denom[None, :]
            sc2 = np.sum(e2, axis=0)
            sc2[~valid2] = -1.0
            i2 = int(np.argmax(sc2))

            rho1 = np.conj(rho_mat[:, i2])
            denom1 = np.maximum(1.0 - np.abs(rho1) ** 2, 1e-5)
            valid1 = (taus2[i2] - taus1) >= 0.8
            p2v = p2_all[:, i2][:, None]
            e1 = (np.abs(p2v) ** 2 + np.abs(p1_all) ** 2 - 2.0 * np.real(rho1[None, :] * np.conj(p2v) * p1_all)) / denom1[None, :]
            sc1 = np.sum(e1, axis=0)
            sc1[~valid1] = -1.0
            i1 = int(np.argmax(sc1))

        A = np.column_stack([G1[i1], G2[i2]])
        coef, _, _, _ = np.linalg.lstsq(A, yn.T, rcond=None)
        e_paths = np.sum(np.abs(coef) ** 2, axis=1)
        a_use = coef[0] if e_paths[0] >= 0.05 * e_paths[1] else coef[1]
        p = np.abs(a_use) ** 2
        s_2p[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)

    return {
        "varpro_1p_leading_edge_fixed": s_1p_le,
        "varpro_1p_mainlobe_fixed": s_1p_ml,
        "varpro_2p_joint_fixed": s_2p,
    }


def run_track1_v2(cir_dir: Path) -> dict:
    results = {}
    for name in ("R2_aB_m45", "R5_aA_m45"):
        path = cir_dir / f"{name}.npz"
        if not path.exists():
            continue
        t0 = time.time()
        x = load_pair(path)
        cir = x["cir"]
        cir_los = x["cir_los"]
        pulse = x["pulse"]
        fp = x["fp_index"]
        s_los = x["s_los"]
        n_frames, _, n_taps = cir.shape

        # Also compute band-averaged physical LoS s (free of 0.25-tap leading-edge artifact)
        pf = np.fft.fft(pulse)
        nz = np.where(np.abs(pf) > 0.05 * np.max(np.abs(pf)))[0]
        H_los = np.fft.fft(cir_los, axis=-1)[:, :, nz] / pf[nz][None, None, :]
        p_los_b = np.mean(np.abs(H_los) ** 2, axis=-1)
        s_los_band = (p_los_b[:, 0] - p_los_b[:, 1]) / (p_los_b[:, 0] + p_los_b[:, 1] + 1e-30)

        m_abs = np.abs(cir)
        strongest = m_abs.max(axis=2).argmax(axis=1)
        branch = m_abs[np.arange(n_frames), strongest]

        def thr_s(thr: float) -> np.ndarray:
            fp_t = np.argmax(branch >= thr * np.max(branch, axis=1)[:, None], axis=1)
            p = m_abs[np.arange(n_frames), :, fp_t] ** 2
            return (p[:, 0] - p[:, 1]) / (p[:, 0] + p[:, 1] + 1e-30)

        def off_s(off: int) -> np.ndarray:
            t_idx = (fp + off) % n_taps
            p = m_abs[np.arange(n_frames), :, t_idx] ** 2
            return (p[:, 0] - p[:, 1]) / (p[:, 0] + p[:, 1] + 1e-30)

        s_dict = {
            "baseline_30pct_tap": x["s"],
            "leading_edge_15pct_tap": thr_s(0.15),
            "leading_edge_10pct_tap": thr_s(0.10),
            "fp_minus_1_tap": off_s(-1),
            "fp_minus_2_tap": off_s(-2),
        }
        s_dict.update(sim_varpro_fixed(cir, pulse, fp))
        s_dict["mp_FB_sv0.001_M30_r0.10"] = sim_fb_matrix_pencil(cir, pulse, fp, 0.001, 30, 0.10, hann_ls=False)
        s_dict["mp_FB_sv0.002_M25_r0.15"] = sim_fb_matrix_pencil(cir, pulse, fp, 0.002, 25, 0.15, hann_ls=False)
        s_dict["mp_FB_sv0.001_M30_hannLS"] = sim_fb_matrix_pencil(cir, pulse, fp, 0.001, 30, 0.10, hann_ls=True)

        results[name] = {
            "n_frames": int(n_frames),
            "elapsed_s": round(time.time() - t0, 2),
            "s_los_vs_s_los_band_diff": summarize_errors(np.abs(s_los - s_los_band)),
            "vs_s_los": {k: summarize_errors(np.abs(v - s_los)) for k, v in s_dict.items()},
            "vs_s_los_band": {k: summarize_errors(np.abs(v - s_los_band)) for k, v in s_dict.items()},
        }
    return results


# ============================================================
# 3. Power-Stratified Empirical Templates (from absorber_03)
# ============================================================

def extract_aligned_window(cir_1d: np.ndarray, fp_idx: float, win_rel: np.ndarray) -> np.ndarray | None:
    n_taps = len(cir_1d)
    f0 = int(math.floor(fp_idx))
    frac = fp_idx - f0
    start = f0 - 16
    L = 64
    if start < 0 or start + L > n_taps:
        return None
    seg = cir_1d[start:start + L].astype(np.complex128)
    freqs = np.fft.fftfreq(L)
    shifted = np.fft.ifft(np.fft.fft(seg) * np.exp(1j * 2.0 * np.pi * freqs * frac))
    return shifted[16 + win_rel]


def build_power_stratified_templates(cir_dir: Path, diag_dir: Path) -> tuple[dict, np.ndarray, dict]:
    win_rel = np.arange(-6, 25)  # 31 taps
    core = (win_rel >= -2) & (win_rel <= 6)
    zero_pos = int(np.where(win_rel == 0)[0][0])
    peak_slice = slice(zero_pos, zero_pos + 5)

    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = load_diag(diag_dir, "absorber_03", len(x_abs["frame_id"]))
    if d_abs is None:
        raise FileNotFoundError("absorber_03_diag.npz required for power-stratified templates.")
    d_abs = align_diag_by_frame_id(x_abs, d_abs)

    # Use all 3 slots (A, B, repeat) to maximize samples per power bin
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has = x_abs["has_cir"]
    fp = x_abs["fp_index"]
    rx = d_abs["rx_dbm_uncorrected"]

    aligned, rx_list = [], []
    for n in range(c3.shape[0]):
        for slot in range(3):
            if not has[n, slot] or not np.isfinite(fp[n, slot]) or not np.isfinite(rx[n, slot]):
                continue
            w = extract_aligned_window(c3[n, slot], float(fp[n, slot]), win_rel)
            if w is None or not np.all(np.isfinite(w)):
                continue
            pk_i = peak_slice.start + int(np.argmax(np.abs(w[peak_slice])))
            w = w * np.exp(-1j * np.angle(w[pk_i]))
            nrm = np.linalg.norm(w[core])
            if nrm <= 0:
                continue
            aligned.append(w / nrm)
            rx_list.append(float(rx[n, slot]))

    A = np.array(aligned, dtype=np.complex128)
    rx_arr = np.array(rx_list, dtype=np.float64)

    def make_tpl(mask: np.ndarray) -> np.ndarray:
        t = np.mean(A[mask], axis=0)
        return t / np.linalg.norm(t[core])

    tpl_all = make_tpl(np.ones(len(A), dtype=bool))
    # Low-power linear template (rx < -89 dBm, fallback to lowest 25% if sample)
    m_low = rx_arr < -89.0
    if np.sum(m_low) < 30:
        m_low = rx_arr <= np.percentile(rx_arr, 25)
    tpl_low = make_tpl(m_low)

    # 4-bin power-adaptive templates: fixed physical edges (-inf, -89.0, -86.5, -84.0, +inf)
    # Fallback to quartiles if sample does not span those bins
    phys_edges = [-89.0, -86.5, -84.0]
    counts_phys = [
        int(np.sum(rx_arr < phys_edges[0])),
        int(np.sum((rx_arr >= phys_edges[0]) & (rx_arr < phys_edges[1]))),
        int(np.sum((rx_arr >= phys_edges[1]) & (rx_arr < phys_edges[2]))),
        int(np.sum(rx_arr >= phys_edges[2])),
    ]
    if min(counts_phys) >= 30:
        edges = phys_edges
        edge_mode = "physical_dBm_edges"
    else:
        edges = [float(v) for v in np.percentile(rx_arr, [25, 50, 75])]
        edge_mode = "quartile_fallback"

    bin_tpls = []
    bin_stats = []
    bin_bounds = [(-1e9, edges[0]), (edges[0], edges[1]), (edges[1], edges[2]), (edges[2], 1e9)]
    for bi, (lo, hi) in enumerate(bin_bounds):
        mb = (rx_arr >= lo) & (rx_arr < hi)
        if np.sum(mb) < 5:
            tb = tpl_all.copy()
        else:
            tb = make_tpl(mb)
        bin_tpls.append(tb)
        bin_stats.append({
            "bin": bi,
            "rx_range_dBm": [None if lo < -1e6 else round(lo, 2), None if hi > 1e6 else round(hi, 2)],
            "n_probes": int(np.sum(mb)),
            "corr_vs_lowpwr": round(float(abs(np.vdot(tb[core], tpl_low[core]))), 5),
            "lobe_p4_ratio": round(float(abs(tb[zero_pos + 4]) / np.max(np.abs(tb[peak_slice]))), 4),
        })

    tpl_bundle = {
        "all": tpl_all,
        "lowpwr": tpl_low,
        "bins": bin_tpls,
        "edges": edges,
    }
    meta = {
        "n_probes_total": int(len(A)),
        "lowpwr_n": int(np.sum(m_low)),
        "edge_mode": edge_mode,
        "edges_dBm": [round(e, 3) for e in edges],
        "bins": bin_stats,
    }
    return meta, win_rel, tpl_bundle


def build_fine_template_bank(tpl: np.ndarray, tpl_rel: np.ndarray,
                             fit_rel: np.ndarray, lag_taps: float = 0.0) -> np.ndarray:
    """Return [64, len(fit_rel)] bank indexed by 1/64-tap fractional offset f in 0..63."""
    L = len(tpl)
    pad = 64
    T_f = np.fft.fft(tpl)
    T_pad = np.zeros(L * pad, dtype=np.complex128)
    half = L // 2
    T_pad[:half] = T_f[:half]
    T_pad[-(L - half):] = T_f[half:]
    tpl_fine = np.fft.ifft(T_pad) * pad

    bank = np.zeros((64, len(fit_rel)), dtype=np.complex128)
    base_off = int(round((fit_rel[0] - tpl_rel[0]) * pad))
    lag_steps = int(round(lag_taps * pad))
    for f in range(64):
        idx = base_off + np.arange(len(fit_rel)) * pad - f - lag_steps
        valid = (idx >= 0) & (idx < len(tpl_fine))
        bank[f, valid] = tpl_fine[idx[valid]]
    return bank


def build_shifted_core_bank(tpl: np.ndarray, tpl_rel: np.ndarray,
                            fit_rel: np.ndarray, core_mask: np.ndarray,
                            shifts_taps: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    For each shift s in shifts_taps, build [64, n_core] unit-norm template AND [64] exact 3-tap energy.
    Returns:
      U: [S, 64, n_core] unit-norm complex templates on core_mask
      t3_e: [S, 64] exact energy of the unit-norm template inside taps [+1, +2, +3]
    """
    t3_mask = (fit_rel >= 1) & (fit_rel <= 3)
    U_list, t3_list = [], []
    for sh in shifts_taps:
        bk = build_fine_template_bank(tpl, tpl_rel, fit_rel, lag_taps=float(sh))
        nrm = np.linalg.norm(bk[:, core_mask], axis=1, keepdims=True)
        bk_u = bk / np.maximum(nrm, 1e-12)
        U_list.append(bk_u[:, core_mask])
        t3_list.append(np.sum(np.abs(bk_u[:, t3_mask]) ** 2, axis=1))
    return np.array(U_list), np.array(t3_list)  # [S, 64, n_core], [S, 64]


def extract_all_cir_dbm(x: dict, d: dict, use_idx: np.ndarray,
                        tpl_rel: np.ndarray, tpl_bundle: dict,
                        params: dict) -> tuple[dict[str, np.ndarray], float]:
    """
    Compute uncorrected + rxcal dBm [N_use, 3] for all Track 3/4 extractors on use_idx.
    """
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has = x["has_cir"]
    fp = x["fp_index"]
    rxpacc = d["rxpacc"].astype(np.float64)
    rx_uncorr = d["rx_dbm_uncorrected"].astype(np.float64)

    # Calibrate CIR-to-register energy scale on use_idx
    e_reg_all = d["f1"][use_idx].astype(np.float64) ** 2 + d["f2"][use_idx].astype(np.float64) ** 2 + d["f3"][use_idx].astype(np.float64) ** 2
    fp_u = fp[use_idx]
    f0_u = np.floor(fp_u).astype(np.int64)
    frac_u = np.clip(np.round((fp_u - f0_u) * 64.0).astype(np.int64), 0, 63)
    rxp_u = rxpacc[use_idx]
    rx_u = rx_uncorr[use_idx]
    n_use = len(use_idx)

    fit_rel = np.arange(-2, 15)  # 17 taps
    core_mask = (fit_rel >= -2) & (fit_rel <= 5)  # 8 taps
    tight_mask = (fit_rel >= -1) & (fit_rel <= 3)  # 5 taps (excludes +4 sidelobe)
    t3_mask = (fit_rel >= 1) & (fit_rel <= 3)

    valid_probe = has[use_idx] & np.isfinite(fp_u) & (rxp_u > 0) & (f0_u >= 2) & (f0_u + 15 < 992)
    Y_all = np.zeros((n_use, 3, len(fit_rel)), dtype=np.complex128)
    for slot in range(3):
        m = valid_probe[:, slot]
        if np.any(m):
            rows_m = use_idx[m]
            idx_t = f0_u[m, slot][:, None] + fit_rel[None, :]
            Y_all[m, slot, :] = c3[rows_m[:, None], slot, idx_t].astype(np.complex128)

    # Exact CIR-to-reg scale ratio
    e3_all = np.sum(np.abs(Y_all[:, :, t3_mask]) ** 2, axis=2)
    sc_mask = valid_probe & (e_reg_all > 0) & (e3_all > 0)
    scale_cir_to_reg = float(np.median(e3_all[sc_mask] / e_reg_all[sc_mask])) if np.any(sc_mask) else 1.0

    corr_db_use = rx_indexed_corr_db(rx_u, params)

    # Shift grid: +/- 0.50 tap at 1/16 tap step (17 shifts; index 8 is 0.0)
    shifts = np.linspace(-0.5, 0.5, 17)
    zero_sh = 8
    assert abs(shifts[zero_sh]) < 1e-12

    # Build shifted banks for low-power template and 4 power-adaptive bin templates
    U_low, t3_low = build_shifted_core_bank(tpl_bundle["lowpwr"], tpl_rel, fit_rel, core_mask, shifts)
    U_bins, t3_bins = [], []
    U_tight_bins, t3_tight_bins = [], []
    for tb in tpl_bundle["bins"]:
        ub, t3b = build_shifted_core_bank(tb, tpl_rel, fit_rel, core_mask, shifts)
        U_bins.append(ub)
        t3_bins.append(t3b)
        ut, t3t = build_shifted_core_bank(tb, tpl_rel, fit_rel, tight_mask, np.array([0.0]))
        U_tight_bins.append(ut[0])
        t3_tight_bins.append(t3t[0])
    U_bins = np.array(U_bins)              # [4, S, 64, n_core]
    t3_bins = np.array(t3_bins)            # [4, S, 64]
    U_tight_bins = np.array(U_tight_bins)  # [4, 64, 5]
    t3_tight_bins = np.array(t3_tight_bins)  # [4, 64]

    # Power-bin assignment per probe (0..3)
    edges = tpl_bundle["edges"]
    bin_id = np.digitize(np.where(np.isfinite(rx_u), rx_u, -95.0), edges)  # 0, 1, 2, 3

    # Also prepare 2-path joint-lag banks for each power bin on full 17-tap window
    cand_lags = np.array([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.5, 10.5])
    B1_2p_bins, t3_2p_bins, B2_2p_bins, rho_2p_bins = [], [], [], []
    for tb in tpl_bundle["bins"]:
        b1 = build_fine_template_bank(tb, tpl_rel, fit_rel, lag_taps=0.0)
        n1 = np.linalg.norm(b1, axis=1, keepdims=True)
        b1_u = b1 / np.maximum(n1, 1e-12)
        t3_1 = np.sum(np.abs(b1_u[:, t3_mask]) ** 2, axis=1)
        b2_l, rho_l = [], []
        for lag in cand_lags:
            b2 = build_fine_template_bank(tb, tpl_rel, fit_rel, lag_taps=float(lag))
            b2 /= np.maximum(np.linalg.norm(b2, axis=1, keepdims=True), 1e-12)
            b2_l.append(b2)
            rho_l.append(np.sum(np.conj(b1_u) * b2, axis=1))
        B1_2p_bins.append(b1_u)
        t3_2p_bins.append(t3_1)
        B2_2p_bins.append(np.array(b2_l))
        rho_2p_bins.append(np.array(rho_l))
    B1_2p_bins = np.array(B1_2p_bins)  # [4, 64, 17]
    t3_2p_bins = np.array(t3_2p_bins)  # [4, 64]
    B2_2p_bins = np.array(B2_2p_bins)  # [4, L, 64, 17]
    rho_2p_bins = np.array(rho_2p_bins)  # [4, L, 64]

    def e_to_dbm(e_arr: np.ndarray, rxp: np.ndarray) -> np.ndarray:
        return 10.0 * np.log10(np.maximum(e_arr / scale_cir_to_reg, 1e-12) / (rxp ** 2)) - 113.77

    dbm_3tap = np.full((n_use, 3), np.nan)
    dbm_low_fix = np.full((n_use, 3), np.nan)
    dbm_low_sh = np.full((n_use, 3), np.nan)
    dbm_adapt_fix = np.full((n_use, 3), np.nan)
    dbm_adapt_sh = np.full((n_use, 3), np.nan)
    dbm_adapt_5tap = np.full((n_use, 3), np.nan)
    dbm_adapt_2p_j = np.full((n_use, 3), np.nan)

    e_2p_cand = np.zeros((len(cand_lags), n_use, 3), dtype=np.float64)
    a1_2p_cand = np.zeros((len(cand_lags), n_use, 3), dtype=np.complex128)
    p1_2p_all = np.zeros((n_use, 3), dtype=np.complex128)
    t3_2p_sel = np.ones((n_use, 3), dtype=np.float64)

    for slot in range(3):
        m = valid_probe[:, slot]
        if not np.any(m):
            continue
        Y = Y_all[m, slot, :]             # [M, 17]
        Yc = Y[:, core_mask]              # [M, 8]
        fr = frac_u[m, slot]
        rxp = rxp_u[m, slot]
        bid = bin_id[m, slot]
        M_cnt = Y.shape[0]
        ar = np.arange(M_cnt)

        # (1) Direct 3-tap
        dbm_3tap[m, slot] = e_to_dbm(e3_all[m, slot], rxp)

        # (2) Low-power template fixed (shift=0)
        a_lf = np.sum(np.conj(U_low[zero_sh, fr]) * Yc, axis=1)
        dbm_low_fix[m, slot] = e_to_dbm((np.abs(a_lf) ** 2) * t3_low[zero_sh, fr], rxp)

        # (3) Low-power template with +/-0.5 tap sub-sample shift search
        # proj_s: [M, S]
        U_l_fr = U_low[:, fr, :]  # [S, M, 8]
        proj_l = np.einsum("smk,mk->ms", np.conj(U_l_fr), Yc)
        best_s = np.argmax(np.abs(proj_l), axis=1)
        a_ls = proj_l[ar, best_s]
        dbm_low_sh[m, slot] = e_to_dbm((np.abs(a_ls) ** 2) * t3_low[best_s, fr], rxp)

        # (4) Power-adaptive 4-bin template fixed (shift=0)
        U_af = U_bins[bid, zero_sh, fr, :]  # [M, 8]
        a_af = np.sum(np.conj(U_af) * Yc, axis=1)
        dbm_adapt_fix[m, slot] = e_to_dbm((np.abs(a_af) ** 2) * t3_bins[bid, zero_sh, fr], rxp)

        # (5) Power-adaptive 4-bin template with +/-0.5 tap shift search
        U_as = U_bins[bid, :, fr, :]  # [M, S, 8]
        proj_a = np.einsum("msk,mk->ms", np.conj(U_as), Yc)
        best_sa = np.argmax(np.abs(proj_a), axis=1)
        a_as = proj_a[ar, best_sa]
        dbm_adapt_sh[m, slot] = e_to_dbm((np.abs(a_as) ** 2) * t3_bins[bid, best_sa, fr], rxp)

        # (5b) Power-adaptive tight 5-tap mainlobe [-1..+3] (excludes +4 sidelobe)
        Yt = Y[:, tight_mask]  # [M, 5]
        a_at = np.sum(np.conj(U_tight_bins[bid, fr, :]) * Yt, axis=1)
        dbm_adapt_5tap[m, slot] = e_to_dbm((np.abs(a_at) ** 2) * t3_tight_bins[bid, fr], rxp)

        # (6) Power-adaptive 2-path candidate projections
        u1_2p = B1_2p_bins[bid, fr, :]  # [M, 17]
        p1 = np.sum(np.conj(u1_2p) * Y, axis=1)
        p1_2p_all[m, slot] = p1
        t3_2p_sel[m, slot] = t3_2p_bins[bid, fr]
        y_e = np.sum(np.abs(Y) ** 2, axis=1) + 1e-12
        for li in range(len(cand_lags)):
            u2 = B2_2p_bins[bid, li, fr, :]
            rho = rho_2p_bins[bid, li, fr]
            denom = np.maximum(1.0 - np.abs(rho) ** 2, 1e-6)
            p2 = np.sum(np.conj(u2) * Y, axis=1)
            a1_c = (p1 - rho * p2) / denom
            e_exp = (np.abs(p1) ** 2 + np.abs(p2) ** 2 - 2.0 * np.real(rho * np.conj(p1) * p2)) / denom
            e_2p_cand[li, m, slot] = (e_exp - np.abs(p1) ** 2) / y_e
            a1_2p_cand[li, m, slot] = a1_c

    # Joint-lag 2-path across triplet
    joint_imp = np.sum(e_2p_cand, axis=2)  # [L, N_use]
    best_lj = np.argmax(joint_imp, axis=0)
    best_imp_j = joint_imp[best_lj, np.arange(n_use)]
    for slot in range(3):
        m = valid_probe[:, slot]
        if not np.any(m):
            continue
        rxp = rxp_u[m, slot]
        a1_j = np.where(best_imp_j[m] > 0.15, a1_2p_cand[best_lj[m], m, slot], p1_2p_all[m, slot])
        dbm_adapt_2p_j[m, slot] = e_to_dbm((np.abs(a1_j) ** 2) * t3_2p_sel[m, slot], rxp)

    return {
        "CIR_3tap_rxcal": dbm_3tap + corr_db_use,
        "CIR_lowpwr_tpl_fixed_rxcal": dbm_low_fix + corr_db_use,
        "CIR_lowpwr_tpl_shift_rxcal": dbm_low_sh + corr_db_use,
        "CIR_pwradapt_tpl_fixed_rxcal": dbm_adapt_fix + corr_db_use,
        "CIR_pwradapt_tpl_shift_rxcal": dbm_adapt_sh + corr_db_use,
        "CIR_pwradapt_5tap_rxcal": dbm_adapt_5tap + corr_db_use,
        "CIR_pwradapt_2p_joint_rxcal": dbm_adapt_2p_j + corr_db_use,
    }, scale_cir_to_reg


# ============================================================
# 4. Track 3 v2: R5_sweep Full Evaluation
# ============================================================

def harmonic_fit_station(psi_deg: np.ndarray, s_vals: np.ndarray) -> dict:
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


def evaluate_r5_method(pose_rows: list[dict], pose_s_map: dict[int, float],
                       txn_s_by_pose: dict[int, np.ndarray]) -> tuple[dict, list[dict], dict]:
    by_station: dict[str, list[dict]] = {}
    sigma_p_list, c1_a, c1_b, c1_dm_a, c1_dm_b = [], [], [], [], []
    for r in pose_rows:
        pr = r["pose_row"]
        if not r["eligible_recal"] or pr not in pose_s_map or not np.isfinite(pose_s_map[pr]):
            continue
        rec = dict(r)
        rec["s_val"] = pose_s_map[pr]
        by_station.setdefault(r["station_id"], []).append(rec)
        if pr in txn_s_by_pose:
            ts = txn_s_by_pose[pr]
            ts = ts[np.isfinite(ts)]
            if len(ts) >= 5:
                sigma_p_list.append(float(np.std(ts, ddof=1)))
                dm = ts - np.mean(ts)
                c1_dm_a.append(dm[:-1]); c1_dm_b.append(dm[1:])

    st_fits = {}
    for st, recs in sorted(by_station.items()):
        if len(recs) < 12:
            continue
        psi = np.array([z["psi_deg"] for z in recs], dtype=np.float64)
        sv = np.array([z["s_val"] for z in recs], dtype=np.float64)
        f = harmonic_fit_station(psi, sv)
        f["station_id"] = st
        f["dx_m"] = float(np.mean([z["dx_m"] for z in recs]))
        f["n_poses"] = len(recs)
        st_fits[st] = f

    zones = {"near": [], "mid": [], "far": []}
    station_table = []
    all_sts = sorted(st_fits.values(), key=lambda z: z["dx_m"])

    # Also build full-sweep lookup model (deduplicated dx) for Track 4 C2 evaluation!
    sweep_model = {"dx": [], "s0": [], "c2": [], "s2": []}
    for z in all_sts:
        if sweep_model["dx"] and abs(z["dx_m"] - sweep_model["dx"][-1]) < 0.05:
            sweep_model["s0"][-1].append(z["s0"])
            sweep_model["c2"][-1].append(z["c2"])
            sweep_model["s2"][-1].append(z["s2"])
        else:
            sweep_model["dx"].append(z["dx_m"])
            sweep_model["s0"].append([z["s0"]])
            sweep_model["c2"].append([z["c2"]])
            sweep_model["s2"].append([z["s2"]])
    sweep_model = {
        "dx": np.array(sweep_model["dx"], dtype=np.float64),
        "s0": np.array([np.mean(v) for v in sweep_model["s0"]], dtype=np.float64),
        "c2": np.array([np.mean(v) for v in sweep_model["c2"]], dtype=np.float64),
        "s2": np.array([np.mean(v) for v in sweep_model["s2"]], dtype=np.float64),
    }

    if len(all_sts) >= 4:
        for st_rec in all_sts:
            st = st_rec["station_id"]
            dx_t = st_rec["dx_m"]
            train = [z for z in all_sts if abs(z["dx_m"] - dx_t) >= 0.05]
            if len(train) < 2:
                continue
            dx_u, s0_u, c2_u, s2_u = [], [], [], []
            for z in train:
                if dx_u and abs(z["dx_m"] - dx_u[-1]) < 0.05:
                    s0_u[-1].append(z["s0"]); c2_u[-1].append(z["c2"]); s2_u[-1].append(z["s2"])
                else:
                    dx_u.append(z["dx_m"]); s0_u.append([z["s0"]]); c2_u.append([z["c2"]]); s2_u.append([z["s2"]])
            dx_arr = np.array(dx_u)
            s0_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in s0_u]))
            c2_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in c2_u]))
            s2_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in s2_u]))

            recs = by_station[st]
            th = np.deg2rad(np.array([z["psi_deg"] for z in recs], dtype=np.float64))
            sv = np.array([z["s_val"] for z in recs], dtype=np.float64)
            pred = s0_i + c2_i * np.cos(2 * th) + s2_i * np.sin(2 * th)
            err = sv - pred
            st_rec["loso_rms"] = float(np.sqrt(np.mean(err ** 2)))
            adx = abs(dx_t)
            zname = "near" if adx < 0.8 else ("mid" if adx < 2.0 else "far")
            zones[zname].extend(err.tolist())
            for rec_i, pv in zip(recs, pred):
                pr = rec_i["pose_row"]
                if pr in txn_s_by_pose:
                    ts = txn_s_by_pose[pr]
                    ts = ts[np.isfinite(ts)]
                    if len(ts) >= 5:
                        rt = ts - pv
                        c1_a.append(rt[:-1]); c1_b.append(rt[1:])
            station_table.append(st_rec)

    def _cc(la, lb):
        if not la:
            return None
        a = np.concatenate(la); b = np.concatenate(lb)
        return round(float(np.corrcoef(a, b)[0, 1]), 4) if len(a) > 2 else None

    summary = {
        "n_stations": len(st_fits),
        "n_poses_used": int(sum(len(v) for v in by_station.values())),
        "sigma_p_median": round(float(np.median(sigma_p_list)), 5) if sigma_p_list else None,
        "sigma_p_rms": round(float(np.sqrt(np.mean(np.square(sigma_p_list)))), 5) if sigma_p_list else None,
        "c1_lag1_loso": _cc(c1_a, c1_b),
        "c1_lag1_demeaned": _cc(c1_dm_a, c1_dm_b),
        "eta_median": round(float(np.median([z["eta"] for z in st_fits.values()])), 4) if st_fits else None,
        "h4_median": round(float(np.median([z["h4_amp"] for z in st_fits.values()])), 4) if st_fits else None,
        "h4_max": round(float(np.max([z["h4_amp"] for z in st_fits.values()])), 4) if st_fits else None,
        "h6_median": round(float(np.median([z["h6_amp"] for z in st_fits.values()])), 4) if st_fits else None,
        "station_fit_rms_median": round(float(np.median([z["rms_2psi"] for z in st_fits.values()])), 4) if st_fits else None,
        "sigma_loso": {
            zn: (round(float(np.sqrt(np.mean(np.square(zv)))), 5) if zv else None)
            for zn, zv in zones.items()
        },
    }
    return summary, station_table, sweep_model


def run_track3_v2(cir_dir: Path, diag_dir: Path, tpl_rel: np.ndarray,
                  tpl_bundle: dict, params: dict) -> tuple[dict, list[dict], dict]:
    t0 = time.time()
    x = load_pair(cir_dir / "R5_sweep.npz")
    n_rows = len(x["frame_id"])
    d = align_diag_by_frame_id(x, load_diag(diag_dir, "R5_sweep", n_rows))

    pose_rows = []
    pose_csv = diag_dir / "R5_pose_PRIMARY.csv"
    if pose_csv.exists():
        with pose_csv.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pose_rows.append({
                    "pose_row": int(row["pose_row"]),
                    "station_id": row["station_id"],
                    "psi_deg": float(row["psi_deg"]),
                    "dx_m": float(row["dx_m"]),
                    "eligible_recal": row["eligible_recal"] == "True",
                    "s_PRIMARY": float(row["s_PRIMARY"]) if row["s_PRIMARY"] != "" else np.nan,
                })

    p_used = d["primary_used"].astype(bool)
    use_idx = np.where(p_used)[0]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    pr_u = d["primary_pose_row"][use_idx].astype(np.int64)

    dbm_methods, scale_r5 = extract_all_cir_dbm(x, d, use_idx, tpl_rel, tpl_bundle, params)

    def dbm_to_r5_txn_s(dbm_mat: np.ndarray, round4: bool = False) -> np.ndarray:
        M = np.round(dbm_mat, 4) if round4 else dbm_mat
        a = np.where(rep_u == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
        b = np.where(rep_u == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
        return np.tanh((a - b) * math.log(10.0) / 20.0)

    txn_s_map = {"PRIMARY_rebuilt": dbm_to_r5_txn_s(d["fp_primary_dbm"][use_idx].astype(np.float64), round4=True)}
    for mname, mat in dbm_methods.items():
        txn_s_map[mname] = dbm_to_r5_txn_s(mat, round4=False)

    pose_to_idx: dict[int, list[int]] = {}
    for i_loc, pr in enumerate(pr_u):
        if pr >= 0:
            pose_to_idx.setdefault(int(pr), []).append(i_loc)

    methods_report = {}
    station_rows_all = []
    sweep_models = {}
    for mname, s_vec in txn_s_map.items():
        pmap, tmap = {}, {}
        for pr, idxs in pose_to_idx.items():
            vals = s_vec[idxs]
            vals = vals[np.isfinite(vals)]
            if len(vals) > 0:
                pmap[pr] = float(np.mean(vals))
                tmap[pr] = vals
        summ, st_tbl, sm = evaluate_r5_method(pose_rows, pmap, tmap)
        methods_report[mname] = summ
        sweep_models[mname] = sm
        for row in st_tbl:
            station_rows_all.append({"method": mname, **row})

    # If sample only (no 22 stations), still build PRIMARY sweep model from R5_pose_PRIMARY.csv for Track 4
    if pose_rows and len(sweep_models.get("PRIMARY_rebuilt", {}).get("dx", [])) < 4:
        pmap_csv = {r["pose_row"]: r["s_PRIMARY"] for r in pose_rows if np.isfinite(r["s_PRIMARY"])}
        _, _, sm_csv = evaluate_r5_method(pose_rows, pmap_csv, {})
        sweep_models["CSV_s_PRIMARY"] = sm_csv

    report = {
        "n_rows_total": int(n_rows),
        "n_primary_used": int(len(use_idx)),
        "elapsed_s": round(time.time() - t0, 2),
        "scale_cir_to_reg": round(scale_r5, 6),
        "methods": methods_report,
    }
    return report, station_rows_all, sweep_models


# ============================================================
# 5. Track 4: C2 Driving Dataset Evaluation + Export
# ============================================================

def eval_sweep_pred(sm: dict, dx: np.ndarray, yaw_deg: np.ndarray) -> np.ndarray:
    if sm is None or len(sm.get("dx", [])) < 2:
        return np.full_like(dx, np.nan)
    s0 = np.interp(dx, sm["dx"], sm["s0"])
    c2 = np.interp(dx, sm["dx"], sm["c2"])
    s2 = np.interp(dx, sm["dx"], sm["s2"])
    th = np.deg2rad(yaw_deg)
    return s0 + c2 * np.cos(2 * th) + s2 * np.sin(2 * th)


def run_track4_c2(cir_dir: Path, diag_dir: Path, tpl_rel: np.ndarray,
                  tpl_bundle: dict, params: dict, sweep_models: dict,
                  out_csv_path: Path) -> dict:
    c2_path = cir_dir / "C2.npz"
    if not c2_path.exists():
        return {"error": f"Missing {c2_path}"}
    t0 = time.time()
    x = load_pair(c2_path)
    n_rows = len(x["frame_id"])
    d = align_diag_by_frame_id(x, load_diag(diag_dir, "C2", n_rows))

    # Anchor x_a from geometry.json (analysis_anchor_xy_m[0] = 5.3586)
    x_a = 5.3586
    geom_p = diag_dir / "geometry.json"
    if geom_p.exists():
        g = json.loads(geom_p.read_text(encoding="utf-8"))
        x_a = float(g["corridor_model"]["C2_pose_manifest"]["analysis_anchor_xy_m"][0])

    p_used = d["primary_used"].astype(bool)
    use_idx = np.where(p_used)[0]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    has_u = x["has_cir"][use_idx]
    s_prim_ref = d["s_PRIMARY"][use_idx].astype(np.float64)
    dx_u = x["x_map_m"][use_idx].astype(np.float64) - x_a
    yaw_u = x["yaw_deg"][use_idx].astype(np.float64)
    txn_u = x["txn"][use_idx].astype(np.int64)
    fid_u = x["frame_id"][use_idx].astype(np.int64)

    dbm_methods, scale_c2 = extract_all_cir_dbm(x, d, use_idx, tpl_rel, tpl_bundle, params)

    # C2 aggregation: unrounded corrected dBm -> mW -> port average -> (A-B)/(A+B)
    def dbm_to_c2_s(dbm_mat: np.ndarray, round5: bool = False) -> np.ndarray:
        mw = np.where(has_u & np.isfinite(dbm_mat), np.power(10.0, dbm_mat / 10.0), np.nan)
        a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        s_v = (a - b) / (a + b)
        return np.round(s_v, 5) if round5 else s_v

    s_map = {"PRIMARY_rebuilt": dbm_to_c2_s(d["fp_primary_dbm"][use_idx].astype(np.float64), round5=True)}
    for mname, mat in dbm_methods.items():
        s_map[mname] = dbm_to_c2_s(mat, round5=False)

    prim_repro_err = float(np.nanmax(np.abs(s_map["PRIMARY_rebuilt"] - s_prim_ref)))
    consec = np.diff(txn_u) == 1
    adx = np.abs(dx_u)
    z_masks = {
        "all": np.isfinite(dx_u) & np.isfinite(yaw_u),
        "near": (adx < 0.8) & np.isfinite(yaw_u),
        "mid": (adx >= 0.8) & (adx < 2.0) & np.isfinite(yaw_u),
        "far": (adx >= 2.0) & np.isfinite(yaw_u),
    }

    # Reference PRIMARY sweep model (either from full R5 or CSV_s_PRIMARY fallback)
    sm_prim = sweep_models.get("PRIMARY_rebuilt")
    if sm_prim is None or len(sm_prim.get("dx", [])) < 4:
        sm_prim = sweep_models.get("CSV_s_PRIMARY")

    methods_out = {}
    for mname, sv in s_map.items():
        diff_p = sv - s_prim_ref
        valid_d = np.isfinite(diff_p)
        # Consecutive transaction jitter proxy: std(diff(s)) / sqrt(2) and MAD-based robust sigma
        ds = np.diff(sv)[consec]
        ds = ds[np.isfinite(ds)]
        jitter_rms = float(np.sqrt(np.mean(ds ** 2)) / math.sqrt(2.0)) if len(ds) > 5 else None
        jitter_mad = float(np.median(np.abs(ds - np.median(ds))) * 1.4826 / math.sqrt(2.0)) if len(ds) > 5 else None

        # Evaluate residual vs matched R5 sweep model (and vs PRIMARY sweep model)
        sm_match = sweep_models.get(mname)
        if sm_match is None or len(sm_match.get("dx", [])) < 4:
            sm_match = sm_prim
        pred_match = eval_sweep_pred(sm_match, dx_u, yaw_u)
        pred_prim = eval_sweep_pred(sm_prim, dx_u, yaw_u)

        zone_rms_match = {}
        zone_rms_prim = {}
        for zn, zm in z_masks.items():
            em = sv[zm] - pred_match[zm]
            em = em[np.isfinite(em)]
            zone_rms_match[zn] = round(float(np.sqrt(np.mean(em ** 2))), 5) if len(em) > 0 else None
            ep = sv[zm] - pred_prim[zm]
            ep = ep[np.isfinite(ep)]
            zone_rms_prim[zn] = round(float(np.sqrt(np.mean(ep ** 2))), 5) if len(ep) > 0 else None

        corr_p = float(np.corrcoef(sv[valid_d], s_prim_ref[valid_d])[0, 1]) if np.sum(valid_d) > 2 else None
        methods_out[mname] = {
            "n_valid": int(np.sum(np.isfinite(sv))),
            "vs_PRIMARY_bias": round(float(np.mean(diff_p[valid_d])), 5) if np.any(valid_d) else None,
            "vs_PRIMARY_mae": round(float(np.mean(np.abs(diff_p[valid_d]))), 5) if np.any(valid_d) else None,
            "vs_PRIMARY_corr": round(corr_p, 6) if corr_p is not None else None,
            "consec_jitter_rms_over_sqrt2": round(jitter_rms, 5) if jitter_rms is not None else None,
            "consec_jitter_mad_over_sqrt2": round(jitter_mad, 5) if jitter_mad is not None else None,
            "model_res_rms_matched_sweep": zone_rms_match,
            "model_res_rms_primary_sweep": zone_rms_prim,
        }

    # Export C2 per-transaction CSV ready for EKF drop-in testing
    cols = ["frame_id", "txn", "dx_m", "yaw_deg", "s_PRIMARY_ref"] + list(s_map.keys())
    with out_csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i in range(len(use_idx)):
            row = [int(fid_u[i]), int(txn_u[i]), round(float(dx_u[i]), 5), round(float(yaw_u[i]), 4), round(float(s_prim_ref[i]), 6)]
            for k in s_map.keys():
                v = s_map[k][i]
                row.append(round(float(v), 6) if np.isfinite(v) else "")
            w.writerow(row)

    return {
        "n_rows_total": int(n_rows),
        "n_primary_used": int(len(use_idx)),
        "elapsed_s": round(time.time() - t0, 2),
        "scale_cir_to_reg": round(scale_c2, 6),
        "primary_repro_max_abs_err": prim_repro_err,
        "zone_counts": {zn: int(np.sum(zm)) for zn, zm in z_masks.items()},
        "methods": methods_out,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder containing full *.npz CIR files")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--out-dir", type=Path, default=Path("./gemini_cir_v2_output"))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    params = load_rx_indexed_params(args.diag_dir)

    print("[1/4] Running Track 1 v2 (Full Simulation Benchmark)...")
    t1 = run_track1_v2(args.cir_dir)

    print("[2/4] Building Power-Stratified Templates from absorber_03...")
    tpl_meta, tpl_rel, tpl_bundle = build_power_stratified_templates(args.cir_dir, args.diag_dir)

    print("[3/4] Running Track 3 v2 (R5_sweep Adaptive Templates + Sub-sample Shift)...")
    t3, st_rows, sweep_models = run_track3_v2(args.cir_dir, args.diag_dir, tpl_rel, tpl_bundle, params)

    print("[4/4] Running Track 4 (C2 Driving Dataset Evaluation + Export)...")
    t4 = run_track4_c2(args.cir_dir, args.diag_dir, tpl_rel, tpl_bundle, params, sweep_models,
                       args.out_dir / "03_c2_txn_methods.csv")

    report = {
        "track1_v2_simulation": t1,
        "track2_v2_power_templates": tpl_meta,
        "track3_v2_r5_sweep": t3,
        "track4_c2_driving": t4,
    }
    (args.out_dir / "01_tracks_134_v2_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if st_rows:
        cols = ["method", "station_id", "dx_m", "n_poses", "s0", "eta", "psi0_deg", "h4_amp", "h6_amp", "rms_2psi", "loso_rms"]
        with (args.out_dir / "02_r5_v2_station_summary.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(st_rows)

    print(f"Done! Output files in {args.out_dir}:")
    for p in sorted(args.out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
