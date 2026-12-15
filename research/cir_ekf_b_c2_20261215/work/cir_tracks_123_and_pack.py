#!/usr/bin/env python3
"""
CIR Track 1-3 Unified Benchmark + Compact Gemini Upload Pack Exporter
Dependencies: Python 3.9+, NumPy only.

Example:
  python cir_tracks_123_and_pack.py \
      --cir-dir ./CIR_quickstart_128 \
      --diag-dir ./CIR_diagnostics \
      --out-dir ./gemini_cir_output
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
    return {k: (v[idx] if hasattr(v, "shape") and v.ndim >= 1 and v.shape[0] == len(df) else v)
            for k, v in d.items()}


def summarize_errors(err: np.ndarray) -> dict:
    e = np.asarray(err, dtype=np.float64)
    e = e[np.isfinite(e)]
    if e.size == 0:
        return {"n": 0}
    return {
        "n": int(e.size),
        "mae": float(np.mean(e)),
        "rmse": float(np.sqrt(np.mean(e ** 2))),
        "median": float(np.median(e)),
        "p90": float(np.percentile(e, 90)),
        "p95": float(np.percentile(e, 95)),
        "max": float(np.max(e)),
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
# 2. Track 1: Simulation Purification Benchmark
# ============================================================

def sim_pulse_bank(pulse: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """Exact bandlimited evaluation of pulse(offset) for arbitrary real offsets."""
    n_taps = len(pulse)
    pf = np.fft.fft(pulse)
    nz = np.where(np.abs(pf) > 1e-10 * np.max(np.abs(pf)))[0]
    p_sub = pf[nz]
    # shape: [len(offsets), len(nz)]
    phase = np.exp(1j * 2.0 * np.pi * offsets[:, None] * nz[None, :] / n_taps)
    return (phase @ p_sub) / n_taps


def sim_1path_varpro(cir: np.ndarray, pulse: np.ndarray, fp_idx: np.ndarray,
                     win_rel: np.ndarray, weights: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Joint dual-port 1-path Variable Projection with leading-edge weights."""
    n_frames, _, n_taps = cir.shape
    w_sqrt = np.sqrt(weights)
    # Precompute coarse and fine relative shift templates around fp_idx
    taus_coarse = np.linspace(-2.5, 2.0, 91)  # 0.05 tap step
    # For each tau, evaluate g(win_rel - tau)
    G_c = np.empty((len(taus_coarse), len(win_rel)), dtype=np.complex128)
    for i, tau in enumerate(taus_coarse):
        g = sim_pulse_bank(pulse, win_rel - tau) * w_sqrt
        G_c[i] = g / np.linalg.norm(g)

    s_out = np.empty(n_frames, dtype=np.float64)
    tau_out = np.empty(n_frames, dtype=np.float64)
    # Extract windows [N, 2, W]
    idx = (fp_idx[:, None] + win_rel[None, :]) % n_taps
    Y = cir[np.arange(n_frames)[:, None, None], np.arange(2)[None, :, None], idx] * w_sqrt[None, None, :]

    # Coarse vectorized projection: proj[N, 2, T_c] = Y @ G_c^H
    proj = np.einsum("npw,tw->npt", Y, np.conj(G_c))
    score = np.sum(np.abs(proj) ** 2, axis=1)  # [N, T_c]
    best_c = np.argmax(score, axis=1)
    tau0 = taus_coarse[best_c]

    # Fine refinement around tau0 (+/- 0.08 tap, 33 steps -> 0.005 tap = 2.5 ps)
    dt_fine = np.linspace(-0.08, 0.08, 33)
    for n in range(n_frames):
        tf = tau0[n] + dt_fine
        best_sc = -1.0
        best_a = None
        best_t = tau0[n]
        yn = Y[n]  # [2, W]
        for t in tf:
            g = sim_pulse_bank(pulse, win_rel - t) * w_sqrt
            gn = g / np.linalg.norm(g)
            a = yn @ np.conj(gn)  # [2]
            sc = float(np.sum(np.abs(a) ** 2))
            if sc > best_sc:
                best_sc = sc
                best_a = a
                best_t = t
        p = np.abs(best_a) ** 2
        s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
        tau_out[n] = fp_idx[n] + best_t
    return s_out, tau_out


def sim_2path_joint_varpro(cir: np.ndarray, pulse: np.ndarray, fp_idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Joint dual-port 2-path VarPro (earliest significant path)."""
    n_frames, _, n_taps = cir.shape
    win_rel = np.arange(-4, 21)  # 25 taps (~12.5 ns)
    # Candidate grid for tau1 and tau2 (relative to fp_idx)
    taus1 = np.linspace(-2.5, 2.0, 46)   # 0.1 tap
    taus2 = np.linspace(0.5, 16.0, 156)  # 0.1 tap
    G1 = np.array([sim_pulse_bank(pulse, win_rel - t) for t in taus1])
    G1 /= np.linalg.norm(G1, axis=1, keepdims=True)
    G2 = np.array([sim_pulse_bank(pulse, win_rel - t) for t in taus2])
    G2 /= np.linalg.norm(G2, axis=1, keepdims=True)

    idx = (fp_idx[:, None] + win_rel[None, :]) % n_taps
    Y = cir[np.arange(n_frames)[:, None, None], np.arange(2)[None, :, None], idx]

    s_out = np.empty(n_frames, dtype=np.float64)
    tau1_out = np.empty(n_frames, dtype=np.float64)
    # Precompute inner products <G1[i], G2[j]>
    rho_mat = np.conj(G1) @ G2.T  # [T1, T2]

    # Initial tau1 from leading-edge 1-path
    le_mask = (win_rel >= -2) & (win_rel <= 2)
    G1_le = G1[:, le_mask]
    G1_le = G1_le / np.linalg.norm(G1_le, axis=1, keepdims=True)

    for n in range(n_frames):
        yn = Y[n]  # [2, W]
        # Step 1: initial tau1 on leading edge
        p1_le = yn[:, le_mask] @ np.conj(G1_le).T  # [2, T1]
        i1 = int(np.argmax(np.sum(np.abs(p1_le) ** 2, axis=0)))

        p1_all = yn @ np.conj(G1).T  # [2, T1]
        p2_all = yn @ np.conj(G2).T  # [2, T2]

        # Alternating coordinate refinement (3 iterations)
        i2 = 0
        for _ in range(3):
            # Optimize i2 given i1 (require separation >= 0.4 tap)
            rho = rho_mat[i1]  # [T2]
            denom = np.maximum(1.0 - np.abs(rho) ** 2, 1e-6)
            valid2 = (taus2 - taus1[i1]) >= 0.4
            p1v = p1_all[:, i1][:, None]  # [2, 1]
            # Explained energy for 2-path
            e2 = (
                np.abs(p1v) ** 2 + np.abs(p2_all) ** 2
                - 2.0 * np.real(rho[None, :] * np.conj(p1v) * p2_all)
            ) / denom[None, :]
            sc2 = np.sum(e2, axis=0)
            sc2[~valid2] = -1.0
            i2 = int(np.argmax(sc2))

            # Optimize i1 given i2
            rho1 = np.conj(rho_mat[:, i2])  # <G2[i2], G1[i1]>
            denom1 = np.maximum(1.0 - np.abs(rho1) ** 2, 1e-6)
            valid1 = (taus2[i2] - taus1) >= 0.4
            p2v = p2_all[:, i2][:, None]
            e1 = (
                np.abs(p2v) ** 2 + np.abs(p1_all) ** 2
                - 2.0 * np.real(rho1[None, :] * np.conj(p2v) * p1_all)
            ) / denom1[None, :]
            sc1 = np.sum(e1, axis=0)
            sc1[~valid1] = -1.0
            i1 = int(np.argmax(sc1))

        # Final 2-path LS solve
        A = np.column_stack([G1[i1], G2[i2]])  # [W, 2]
        coef, _, _, _ = np.linalg.lstsq(A, yn.T, rcond=None)  # [2 paths, 2 ports]
        e_paths = np.sum(np.abs(coef) ** 2, axis=1)
        # If path 1 is valid (>= 5% of path 2 energy), take earliest (path 1)
        a_use = coef[0] if e_paths[0] >= 0.05 * e_paths[1] else coef[1]
        p = np.abs(a_use) ** 2
        s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
        tau1_out[n] = fp_idx[n] + (taus1[i1] if e_paths[0] >= 0.05 * e_paths[1] else taus2[i2])
    return s_out, tau1_out


def sim_joint_matrix_pencil(cir: np.ndarray, pulse: np.ndarray, fp_idx: np.ndarray,
                            sv_thresh: float = 0.015, m_max: int = 12,
                            amp_ratio_thresh: float = 0.20) -> tuple[np.ndarray, np.ndarray]:
    """Frequency-domain Joint Dual-Port Matrix Pencil super-resolution."""
    n_frames, _, n_taps = cir.shape
    pf = np.fft.fft(pulse)
    # Interior tones where Hann window is well above zero (avoid edge amplification)
    nz = np.where(np.abs(pf) > 0.05 * np.max(np.abs(pf)))[0]
    assert np.all(np.diff(nz) == 1), "Expected contiguous interior frequency bins."
    K = len(nz)
    L = K // 3
    C_fft = np.fft.fft(cir, axis=-1)[:, :, nz]  # [N, 2, K]
    P_sub = pf[nz]
    H_all = C_fft / P_sub[None, None, :]

    s_out = np.empty(n_frames, dtype=np.float64)
    tau_out = np.empty(n_frames, dtype=np.float64)

    rows = np.arange(K - L)[:, None]
    cols = np.arange(L + 1)[None, :]
    h_idx = rows + cols

    for n in range(n_frames):
        try:
            Y0 = H_all[n, 0, h_idx]
            Y1 = H_all[n, 1, h_idx]
            Y = np.vstack([Y0, Y1])  # [2*(K-L), L+1]
            _, sv, vh = np.linalg.svd(Y, full_matrices=False)
            M = int(np.sum(sv > sv_thresh * sv[0]))
            M = max(1, min(M, m_max))
            # Plain transpose (NOT conjugate transpose) so eigenvalues are z_m = exp(-j 2pi tau_m / N)
            W = vh[:M, :].T  # [L+1, M]
            z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
            mag = np.abs(z)
            tau = (-np.angle(z) / (2.0 * np.pi) * n_taps) % n_taps

            fp = float(fp_idx[n])
            keep = (mag > 0.85) & (mag < 1.15) & (tau >= max(0.0, fp - 6.0)) & (tau <= fp + 60.0)
            if not np.any(keep):
                raise ValueError("No valid poles")
            tau_k = np.sort(tau[keep])
            # Merge near-duplicate poles (< 0.08 tap)
            merged = [tau_k[0]]
            for tk in tau_k[1:]:
                if tk - merged[-1] >= 0.08:
                    merged.append(tk)
            tau_k = np.array(merged)

            # Unit-circle frequency-domain weighted LS (= exact time-domain L2)
            D = P_sub[:, None] * np.exp(-1j * 2.0 * np.pi * nz[:, None] * tau_k[None, :] / n_taps)
            coef, _, _, _ = np.linalg.lstsq(D, C_fft[n].T, rcond=None)  # [M_k, 2]
            amp_tot = np.sqrt(np.sum(np.abs(coef) ** 2, axis=1))
            sig = np.where(amp_tot >= amp_ratio_thresh * np.max(amp_tot))[0]
            first = sig[0] if len(sig) > 0 else int(np.argmax(amp_tot))
            p = np.abs(coef[first]) ** 2
            s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
            tau_out[n] = tau_k[first]
        except Exception:
            # Fallback to baseline tap
            p = np.abs(cir[n, :, fp_idx[n]]) ** 2
            s_out[n] = (p[0] - p[1]) / (p[0] + p[1] + 1e-30)
            tau_out[n] = float(fp_idx[n])
    return s_out, tau_out


def run_track1(cir_dir: Path, waveform_rows: list) -> dict:
    results = {}
    for name in ("R2_aB_m45", "R5_aA_m45"):
        path = cir_dir / f"{name}.npz"
        if not path.exists():
            continue
        t0 = time.time()
        x = load_pair(path)
        cir = x["cir"]
        pulse = x["pulse"]
        fp = x["fp_index"]
        s_los = x["s_los"]

        # 1. Baseline
        err_base = np.abs(x["s"] - s_los)

        # 2. 1-Path Leading-Edge Weighted Joint VarPro
        win_le = np.arange(-2, 3)  # [-2, -1, 0, +1, +2]
        w_le = np.array([0.5, 1.0, 1.0, 0.7, 0.3])
        s_1p_le, tau_1p_le = sim_1path_varpro(cir, pulse, fp, win_le, w_le)
        err_1p_le = np.abs(s_1p_le - s_los)

        # 3. 1-Path Full-Mainlobe Joint VarPro (for comparison)
        win_full = np.arange(-3, 6)
        w_full = np.ones_like(win_full, dtype=np.float64)
        s_1p_full, _ = sim_1path_varpro(cir, pulse, fp, win_full, w_full)
        err_1p_full = np.abs(s_1p_full - s_los)

        # 4. 2-Path Joint VarPro
        s_2p, tau_2p = sim_2path_joint_varpro(cir, pulse, fp)
        err_2p = np.abs(s_2p - s_los)

        # 5. Frequency-Domain Joint Matrix Pencil (two thresholds)
        s_mp1, tau_mp1 = sim_joint_matrix_pencil(cir, pulse, fp, sv_thresh=0.015, amp_ratio_thresh=0.20)
        err_mp1 = np.abs(s_mp1 - s_los)
        s_mp2, tau_mp2 = sim_joint_matrix_pencil(cir, pulse, fp, sv_thresh=0.005, amp_ratio_thresh=0.15)
        err_mp2 = np.abs(s_mp2 - s_los)

        # Check tap-shift fraction
        fp_shift_frac = float(np.mean(fp != x["fp_index_los"]))

        results[name] = {
            "n_frames": int(len(fp)),
            "elapsed_s": round(time.time() - t0, 2),
            "fp_index_mismatch_rate": fp_shift_frac,
            "methods": {
                "baseline_30pct_tap": summarize_errors(err_base),
                "varpro_1path_mainlobe": summarize_errors(err_1p_full),
                "varpro_1path_leading_edge": summarize_errors(err_1p_le),
                "varpro_2path_joint": summarize_errors(err_2p),
                "matrix_pencil_sv0.015_r0.20": summarize_errors(err_mp1),
                "matrix_pencil_sv0.005_r0.15": summarize_errors(err_mp2),
            },
        }

        # Export representative/worst simulation CIR windows for Gemini inspection
        order_err = np.argsort(err_base)
        pick = sorted(set([
            int(order_err[len(order_err) // 2]),     # median error
            int(order_err[-1]),                      # worst baseline
            int(order_err[-2]) if len(order_err) > 1 else 0,
            int(np.argmax(err_mp1)),                 # worst MP
        ]))
        rel = np.arange(-4, 21)
        for fi in pick:
            f0 = int(fp[fi])
            for port_i, pname in enumerate(("P0_p45", "P1_m45")):
                for r in rel:
                    tap = (f0 + int(r)) % cir.shape[2]
                    val = cir[fi, port_i, tap]
                    val_los = x["cir_los"][fi, port_i, tap]
                    waveform_rows.append({
                        "dataset": name,
                        "group": f"frame_{int(x['frame_id'][fi])}_errBase{err_base[fi]:.3f}_errMP{err_mp1[fi]:.3f}",
                        "port": pname,
                        "rel_tap": int(r),
                        "re": round(float(val.real), 6),
                        "im": round(float(val.imag), 6),
                        "mag": round(float(abs(val)), 6),
                        "ref_mag": round(float(abs(val_los)), 6),
                    })
    return results


# ============================================================
# 3. Track 2: Measured Pulse, Compression & Reflection Diagnostics
# ============================================================

def extract_aligned_window(cir_1d: np.ndarray, fp_idx: float, win_rel: np.ndarray) -> np.ndarray | None:
    """Shift a 64-tap local segment so that fp_idx sits exactly at rel_tap = 0."""
    n_taps = len(cir_1d)
    f0 = int(math.floor(fp_idx))
    frac = fp_idx - f0
    start = f0 - 16
    L = 64
    if start < 0 or start + L > n_taps:
        return None
    seg = cir_1d[start:start + L].astype(np.complex128)
    # Exact FFT fractional shift by -frac (moves sample at index 16+frac to index 16)
    freqs = np.fft.fftfreq(L)
    shifted = np.fft.ifft(np.fft.fft(seg) * np.exp(1j * 2.0 * np.pi * freqs * frac))
    out_idx = 16 + win_rel
    return shifted[out_idx]


def build_empirical_template(cir_arr: np.ndarray, fp_arr: np.ndarray,
                             has_cir: np.ndarray, win_rel: np.ndarray,
                             rx_dbm: np.ndarray | None = None) -> dict:
    """Build normalized complex pulse template from absorber_03 and check power dependence."""
    aligned = []
    rx_vals = []
    ports = []
    n_frames = cir_arr.shape[0]
    zero_pos = int(np.where(win_rel == 0)[0][0])
    peak_slice = slice(zero_pos, zero_pos + 5)  # peak lies in [0, +4] relative to fp_index

    for n in range(n_frames):
        for p in range(2):
            if not has_cir[n, p] or not np.isfinite(fp_arr[n, p]):
                continue
            w = extract_aligned_window(cir_arr[n, p], float(fp_arr[n, p]), win_rel)
            if w is None or not np.all(np.isfinite(w)):
                continue
            # Phase-align at local peak & unit-L2 normalize on [-2, +6]
            pk_i = peak_slice.start + int(np.argmax(np.abs(w[peak_slice])))
            ph = np.angle(w[pk_i])
            w = w * np.exp(-1j * ph)
            core = (win_rel >= -2) & (win_rel <= 6)
            nrm = np.linalg.norm(w[core])
            if nrm <= 0:
                continue
            w = w / nrm
            aligned.append(w)
            ports.append(p)
            rx_vals.append(float(rx_dbm[n, p]) if rx_dbm is not None else np.nan)

    A = np.array(aligned, dtype=np.complex128)  # [M, W]
    ports = np.array(ports)
    rx_vals = np.array(rx_vals)

    tpl_all = np.mean(A, axis=0)
    core = (win_rel >= -2) & (win_rel <= 6)
    tpl_all = tpl_all / np.linalg.norm(tpl_all[core])

    tpl_A = np.mean(A[ports == 0], axis=0)
    tpl_A /= np.linalg.norm(tpl_A[core])
    tpl_B = np.mean(A[ports == 1], axis=0)
    tpl_B /= np.linalg.norm(tpl_B[core])
    ab_corr = float(np.abs(np.vdot(tpl_A[core], tpl_B[core])))

    # Power-stratified pulse distortion check
    power_bins = {}
    if np.any(np.isfinite(rx_vals)):
        qs = np.nanpercentile(rx_vals, [0, 25, 50, 75, 100])
        for qi in range(4):
            lo, hi = qs[qi], qs[qi + 1]
            m = (rx_vals >= lo) & (rx_vals <= hi if qi == 3 else rx_vals < hi)
            if np.sum(m) >= 10:
                t_q = np.mean(A[m], axis=0)
                t_q /= np.linalg.norm(t_q[core])
                c_all = float(np.abs(np.vdot(t_q[core], tpl_all[core])))
                power_bins[f"Q{qi+1}_{lo:.1f}_to_{hi:.1f}dBm"] = {
                    "n": int(np.sum(m)),
                    "core_corr_vs_mean": round(c_all, 6),
                    "lobe_p3_ratio": round(float(abs(t_q[zero_pos + 3]) / np.max(np.abs(t_q[peak_slice]))), 4),
                    "lobe_p4_ratio": round(float(abs(t_q[zero_pos + 4]) / np.max(np.abs(t_q[peak_slice]))), 4),
                }

    # Residual RMS of individual captures against mean template
    proj = np.sum(A[:, core] * np.conj(tpl_all[None, core]), axis=1)
    res = A[:, core] - proj[:, None] * tpl_all[None, core]
    rel_res_rms = float(np.sqrt(np.mean(np.sum(np.abs(res) ** 2, axis=1))))

    return {
        "tpl_all": tpl_all,
        "tpl_A": tpl_A,
        "tpl_B": tpl_B,
        "n_used": int(len(A)),
        "port_A_vs_B_core_corr": round(ab_corr, 6),
        "single_capture_core_res_rms": round(rel_res_rms, 5),
        "power_bin_shape_check": power_bins,
    }


def check_f123_vs_cir(x: dict, d: dict) -> dict:
    """Verify exact index offset and scale between DW1000 f1,f2,f3 and raw CIR taps."""
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)  # [N, 3, 992]
    has = x["has_cir"]
    fp = x["fp_index"]
    e_reg = d["f1"].astype(np.float64) ** 2 + d["f2"].astype(np.float64) ** 2 + d["f3"].astype(np.float64) ** 2
    out = {}
    for label, use_ceil in (("floor_p1_p2_p3", False), ("ceil_p0_p1_p2", True)):
        regs, cirs = [], []
        for n in range(c3.shape[0]):
            for slot in range(3):
                if not has[n, slot] or not np.isfinite(fp[n, slot]) or e_reg[n, slot] <= 0:
                    continue
                k0 = int(math.ceil(fp[n, slot])) if use_ceil else int(math.floor(fp[n, slot])) + 1
                if 0 <= k0 and k0 + 2 < 992:
                    ec = float(np.sum(np.abs(c3[n, slot, k0:k0 + 3].astype(np.complex128)) ** 2))
                    regs.append(e_reg[n, slot])
                    cirs.append(ec)
        regs = np.array(regs)
        cirs = np.array(cirs)
        corr = float(np.corrcoef(np.sqrt(regs), np.sqrt(cirs))[0, 1]) if len(regs) > 2 else np.nan
        ratio = float(np.median(cirs / regs)) if len(regs) > 0 else np.nan
        out[label] = {"n": int(len(regs)), "amp_corr": round(corr, 6), "median_E_cir_over_E_reg": round(ratio, 6)}
    return out


def run_track2(cir_dir: Path, diag_dir: Path, waveform_rows: list) -> tuple[dict, np.ndarray, np.ndarray]:
    win_rel = np.arange(-6, 25)  # 31 taps: [-6 .. +24]
    report = {}
    abs_path = cir_dir / "absorber_03.npz"
    ref_path = cir_dir / "reflection_02.npz"
    if not abs_path.exists():
        raise FileNotFoundError(f"Missing {abs_path}")

    x_abs = load_pair(abs_path)
    d_abs = load_diag(diag_dir, "absorber_03", len(x_abs["frame_id"]))
    if d_abs is not None:
        d_abs = align_diag_by_frame_id(x_abs, d_abs)
        report["f123_vs_cir_absorber"] = check_f123_vs_cir(x_abs, d_abs)
        rx_abs = d_abs["rx_dbm_uncorrected"][:, :2]
    else:
        rx_abs = None

    tpl_info = build_empirical_template(x_abs["cir"], x_abs["fp_index"][:, :2], x_abs["has_cir"][:, :2], win_rel, rx_abs)
    tpl = tpl_info["tpl_all"]
    report["absorber_template"] = {k: v for k, v in tpl_info.items() if not k.startswith("tpl_")}

    # Export absorber mean template to waveform CSV
    for r, val_a, val_b, val_all in zip(win_rel, tpl_info["tpl_A"], tpl_info["tpl_B"], tpl):
        waveform_rows.append({
            "dataset": "absorber_03", "group": "mean_template", "port": "ALL",
            "rel_tap": int(r), "re": round(float(val_all.real), 6),
            "im": round(float(val_all.imag), 6), "mag": round(float(abs(val_all)), 6),
            "ref_mag": round(float(abs(val_a) - abs(val_b)), 6),
        })

    # Compare reflection_02 against absorber template
    if ref_path.exists():
        x_ref = load_pair(ref_path)
        d_ref = load_diag(diag_dir, "reflection_02", len(x_ref["frame_id"]))
        if d_ref is not None:
            d_ref = align_diag_by_frame_id(x_ref, d_ref)
            rx_ref = d_ref["rx_dbm_uncorrected"][:, :2]
        else:
            rx_ref = None
        ref_info = build_empirical_template(x_ref["cir"], x_ref["fp_index"][:, :2], x_ref["has_cir"][:, :2], win_rel, rx_ref)
        core = (win_rel >= -2) & (win_rel <= 6)
        # Residual of reflection mean template after subtracting absorber template
        alpha_A = np.vdot(tpl[core], ref_info["tpl_A"][core])
        alpha_B = np.vdot(tpl[core], ref_info["tpl_B"][core])
        res_A = ref_info["tpl_A"] - alpha_A * tpl
        res_B = ref_info["tpl_B"] - alpha_B * tpl
        post = win_rel >= 1
        pk_lag_A = int(win_rel[post][np.argmax(np.abs(res_A[post]))])
        pk_lag_B = int(win_rel[post][np.argmax(np.abs(res_B[post]))])
        report["reflection_vs_absorber"] = {
            "n_used": ref_info["n_used"],
            "core_corr_refA_vs_abs": round(float(abs(alpha_A)), 6),
            "core_corr_refB_vs_abs": round(float(abs(alpha_B)), 6),
            "peak_residual_lag_tap_A": pk_lag_A,
            "peak_residual_mag_A": round(float(np.max(np.abs(res_A[post]))), 4),
            "peak_residual_lag_tap_B": pk_lag_B,
            "peak_residual_mag_B": round(float(np.max(np.abs(res_B[post]))), 4),
            "abs_s_median_std": [round(float(np.nanmedian(x_abs["s"])), 4), round(float(np.nanstd(x_abs["s"])), 4)],
            "ref_s_median_std": [round(float(np.nanmedian(x_ref["s"])), 4), round(float(np.nanstd(x_ref["s"])), 4)],
        }
        for r, ra, rb in zip(win_rel, res_A, res_B):
            waveform_rows.append({
                "dataset": "reflection_02", "group": "mean_minus_absorber_tpl", "port": "A_vs_B",
                "rel_tap": int(r), "re": round(float(abs(ra)), 6),
                "im": round(float(abs(rb)), 6), "mag": round(float(np.hypot(abs(ra), abs(rb))), 6),
                "ref_mag": round(float(abs(tpl[int(r - win_rel[0])])), 6),
            })

    return report, win_rel, tpl


# ============================================================
# 4. Track 3: R5_sweep Purification + PRIMARY + LOSO Evaluation
# ============================================================

def build_64_template_bank(tpl: np.ndarray, tpl_rel: np.ndarray,
                           fit_rel: np.ndarray, lag_taps: float = 0.0) -> np.ndarray:
    """
    Build [64, len(fit_rel)] shifted templates for exact 1/64-tap fractional offsets.
    For frac = f/64, sample at integer offset m relative to floor(fp) has true offset (m - frac - lag_taps).
    """
    # Upsample tpl via FFT zero-padding (factor 64 -> exact 1/64 tap grid!)
    L = len(tpl)
    pad = 64
    T_f = np.fft.fft(tpl)
    T_pad = np.zeros(L * pad, dtype=np.complex128)
    half = L // 2
    T_pad[:half] = T_f[:half]
    T_pad[- (L - half):] = T_f[half:]
    tpl_fine = np.fft.ifft(T_pad) * pad  # step = 1/64 tap, index 0 corresponds to tpl_rel[0]

    bank = np.zeros((64, len(fit_rel)), dtype=np.complex128)
    base_off = int(round((fit_rel[0] - tpl_rel[0]) * pad))
    lag_steps = int(round(lag_taps * pad))
    for f in range(64):
        idx = base_off + np.arange(len(fit_rel)) * pad - f - lag_steps
        valid = (idx >= 0) & (idx < len(tpl_fine))
        bank[f, valid] = tpl_fine[idx[valid]]
    return bank


def harmonic_fit_station(psi_deg: np.ndarray, s_vals: np.ndarray) -> dict:
    th = np.deg2rad(psi_deg)
    # 2-psi model: s0 + c2 cos(2th) + s2 sin(2th)
    X2 = np.column_stack([np.ones_like(th), np.cos(2 * th), np.sin(2 * th)])
    b2, _, _, _ = np.linalg.lstsq(X2, s_vals, rcond=None)
    pred2 = X2 @ b2
    rms2 = float(np.sqrt(np.mean((s_vals - pred2) ** 2)))
    eta = float(np.hypot(b2[1], b2[2]))
    psi0_deg = float(0.5 * np.rad2deg(np.arctan2(b2[2], b2[1])))

    # Up to 6-psi harmonics for distortion check
    X6 = np.column_stack([
        np.ones_like(th),
        np.cos(2 * th), np.sin(2 * th),
        np.cos(4 * th), np.sin(4 * th),
        np.cos(6 * th), np.sin(6 * th),
    ])
    b6, _, _, _ = np.linalg.lstsq(X6, s_vals, rcond=None)
    h4 = float(np.hypot(b6[3], b6[4]))
    h6 = float(np.hypot(b6[5], b6[6]))
    return {
        "s0": float(b2[0]), "eta": eta, "psi0_deg": psi0_deg,
        "c2": float(b2[1]), "s2": float(b2[2]),
        "rms_2psi": rms2, "h4_amp": h4, "h6_amp": h6,
    }


def evaluate_r5_pose_method(pose_rows: list[dict], pose_s_map: dict[int, float],
                            txn_s_by_pose: dict[int, np.ndarray]) -> tuple[dict, list[dict]]:
    """Compute sigma_p, c1, per-station harmonics, and 3-zone LOSO RMS."""
    # Group eligible poses by station_id
    by_station: dict[str, list[dict]] = {}
    sigma_p_list, c1_pairs_a, c1_pairs_b = [], [], []
    c1_dm_a, c1_dm_b = [], []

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
                c1_dm_a.append(dm[:-1])
                c1_dm_b.append(dm[1:])

    # Per-station fits
    st_fits = {}
    for st, recs in sorted(by_station.items()):
        if len(recs) < 12:
            continue
        psi = np.array([z["psi_deg"] for z in recs], dtype=np.float64)
        sv = np.array([z["s_val"] for z in recs], dtype=np.float64)
        dx = float(np.mean([z["dx_m"] for z in recs]))
        f = harmonic_fit_station(psi, sv)
        f["station_id"] = st
        f["dx_m"] = dx
        f["n_poses"] = len(recs)
        st_fits[st] = f

    # 3-zone LOSO (exclude all stations within 0.05 m of held-out dx to avoid repeated-station leak)
    zones = {"near": [], "mid": [], "far": []}
    station_table = []
    all_sts = sorted(st_fits.values(), key=lambda z: z["dx_m"])

    if len(all_sts) >= 4:
        for st_rec in all_sts:
            st = st_rec["station_id"]
            dx_t = st_rec["dx_m"]
            train = [z for z in all_sts if abs(z["dx_m"] - dx_t) >= 0.05]
            if len(train) < 2:
                continue
            # Average any repeated positions in train
            dx_u, s0_u, c2_u, s2_u = [], [], [], []
            for z in train:
                if dx_u and abs(z["dx_m"] - dx_u[-1]) < 0.05:
                    s0_u[-1].append(z["s0"])
                    c2_u[-1].append(z["c2"])
                    s2_u[-1].append(z["s2"])
                else:
                    dx_u.append(z["dx_m"])
                    s0_u.append([z["s0"]])
                    c2_u.append([z["c2"]])
                    s2_u.append([z["s2"]])
            dx_arr = np.array(dx_u)
            s0_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in s0_u]))
            c2_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in c2_u]))
            s2_i = float(np.interp(dx_t, dx_arr, [np.mean(v) for v in s2_u]))

            recs = by_station[st]
            psi = np.array([z["psi_deg"] for z in recs], dtype=np.float64)
            sv = np.array([z["s_val"] for z in recs], dtype=np.float64)
            th = np.deg2rad(psi)
            pred = s0_i + c2_i * np.cos(2 * th) + s2_i * np.sin(2 * th)
            err = sv - pred
            st_loso = float(np.sqrt(np.mean(err ** 2)))
            st_rec["loso_rms"] = st_loso

            adx = abs(dx_t)
            zname = "near" if adx < 0.8 else ("mid" if adx < 2.0 else "far")
            zones[zname].extend(err.tolist())

            # Collect lag-1 correlation of transaction residuals against LOSO prediction
            for rec_i, p_val in zip(recs, pred):
                pr = rec_i["pose_row"]
                if pr in txn_s_by_pose:
                    ts = txn_s_by_pose[pr]
                    ts = ts[np.isfinite(ts)]
                    if len(ts) >= 5:
                        res_t = ts - p_val
                        c1_pairs_a.append(res_t[:-1])
                        c1_pairs_b.append(res_t[1:])
            station_table.append(st_rec)

    def _corr_concat(la, lb):
        if not la:
            return np.nan
        a = np.concatenate(la)
        b = np.concatenate(lb)
        return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 else np.nan

    c1_val = _corr_concat(c1_pairs_a, c1_pairs_b)
    c1_dm_val = _corr_concat(c1_dm_a, c1_dm_b)

    summary = {
        "n_stations": len(st_fits),
        "n_poses_used": int(sum(len(v) for v in by_station.values())),
        "sigma_p_median": round(float(np.median(sigma_p_list)), 5) if sigma_p_list else None,
        "sigma_p_rms": round(float(np.sqrt(np.mean(np.square(sigma_p_list)))), 5) if sigma_p_list else None,
        "c1_lag1_loso": round(c1_val, 4) if np.isfinite(c1_val) else None,
        "c1_lag1_demeaned": round(c1_dm_val, 4) if np.isfinite(c1_dm_val) else None,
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
    return summary, station_table


def run_track3(cir_dir: Path, diag_dir: Path, tpl_rel: np.ndarray, tpl: np.ndarray,
               waveform_rows: list) -> tuple[dict, list[dict]]:
    r5_path = cir_dir / "R5_sweep.npz"
    pose_csv = diag_dir / "R5_pose_PRIMARY.csv"
    if not r5_path.exists():
        return {"error": f"Missing {r5_path}"}, []

    t0 = time.time()
    x = load_pair(r5_path)
    n_rows = len(x["frame_id"])
    d = load_diag(diag_dir, "R5_sweep", n_rows)
    if d is None:
        return {"error": "Missing R5_sweep_diag.npz"}, []
    d = align_diag_by_frame_id(x, d)

    # Load R5_pose_PRIMARY.csv
    pose_rows = []
    if pose_csv.exists():
        with pose_csv.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                pose_rows.append({
                    "pose_row": int(row["pose_row"]),
                    "station_id": row["station_id"],
                    "psi_deg": float(row["psi_deg"]),
                    "dx_m": float(row["dx_m"]),
                    "eligible_recal": row["eligible_recal"] == "True",
                    "s_CURRENT": float(row["s_CURRENT"]) if row["s_CURRENT"] != "" else np.nan,
                    "s_PRIMARY": float(row["s_PRIMARY"]) if row["s_PRIMARY"] != "" else np.nan,
                })

    # Stack [N, 3, 992]
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has = x["has_cir"]
    fp = x["fp_index"]
    rxpacc = d["rxpacc"].astype(np.float64)
    rx_uncorr = d["rx_dbm_uncorrected"].astype(np.float64)
    fp_prim = d["fp_primary_dbm"].astype(np.float64)
    p_used = d["primary_used"].astype(bool)
    p_row = d["primary_pose_row"].astype(np.int64)
    rep_port = x["repeat_port"].astype(np.int64)

    # Check f1-f3 vs CIR scale on R5
    f123_check = check_f123_vs_cir(x, d)
    scale_cir_to_reg = f123_check["floor_p1_p2_p3"]["median_E_cir_over_E_reg"]
    if not np.isfinite(scale_cir_to_reg) or scale_cir_to_reg <= 0:
        scale_cir_to_reg = 1.0

    # Prepare 64-entry template banks on fit window [-2, +14] (17 taps)
    fit_rel = np.arange(-2, 15)
    core_mask = (fit_rel >= -2) & (fit_rel <= 5)   # 8 taps for 1-path fit
    le_weights = np.array([0.4, 1.0, 1.0, 1.0, 0.7, 0.35, 0.15, 0.05])  # weights on [-2..+5]
    le_sqrt = np.sqrt(le_weights)

    bank_full = build_64_template_bank(tpl, tpl_rel, fit_rel, lag_taps=0.0)  # [64, 17]
    # Normalize bank_full on core_mask and record mean 3-tap energy of unit-core template
    core_norms = np.linalg.norm(bank_full[:, core_mask], axis=1, keepdims=True)
    bank_unit = bank_full / np.maximum(core_norms, 1e-12)
    t3_mask = (fit_rel >= 1) & (fit_rel <= 3)
    mean_t3_energy = float(np.mean(np.sum(np.abs(bank_unit[:, t3_mask]) ** 2, axis=1)))

    bank_core = bank_unit[:, core_mask]  # [64, 8], unit norm
    bank_le = bank_core * le_sqrt[None, :]
    bank_le_nrm = np.linalg.norm(bank_le, axis=1, keepdims=True)
    bank_le_u = bank_le / np.maximum(bank_le_nrm, 1e-12)
    # Effective energy conversion for LE template (same continuous scale as bank_core)
    # If y = a * bank_core[f], then <bank_le_u[f], y * le_sqrt> = a * bank_le_nrm[f]

    # Secondary-path candidate banks for 2-path subtraction (lags 1.5 to 11.0 taps)
    cand_lags = np.array([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.5, 10.5])
    win2_mask = (fit_rel >= -2) & (fit_rel <= 14)  # all 17 taps
    B1_2p = bank_unit[:, win2_mask]
    b1_nrm = np.linalg.norm(B1_2p, axis=1, keepdims=True)
    B1_2p_u = B1_2p / np.maximum(b1_nrm, 1e-12)  # [64, 17]

    B2_banks = []
    rho_banks = []
    for lag in cand_lags:
        b2 = build_64_template_bank(tpl, tpl_rel, fit_rel, lag_taps=float(lag))[:, win2_mask]
        b2 /= np.maximum(np.linalg.norm(b2, axis=1, keepdims=True), 1e-12)
        B2_banks.append(b2)
        rho_banks.append(np.sum(np.conj(B1_2p_u) * b2, axis=1))  # [64]
    B2_banks = np.array(B2_banks)    # [L, 64, 17]
    rho_banks = np.array(rho_banks)  # [L, 64]

    # Process only rows where primary_used is True (fast & exact comparison)
    use_idx = np.where(p_used)[0]
    n_use = len(use_idx)
    params = load_rx_indexed_params(diag_dir)
    corr_db_use = rx_indexed_corr_db(rx_uncorr[use_idx], params)  # [N_use, 3]

    # Allocate uncorrected dBm arrays [N_use, 3]
    dbm_3tap = np.full((n_use, 3), np.nan)
    dbm_1p = np.full((n_use, 3), np.nan)
    dbm_le = np.full((n_use, 3), np.nan)
    dbm_2p_indep = np.full((n_use, 3), np.nan)
    dbm_2p_joint = np.full((n_use, 3), np.nan)

    # Vectorized extraction on use_idx
    fp_u = fp[use_idx]
    f0_u = np.floor(fp_u).astype(np.int64)
    frac_u = np.clip(np.round((fp_u - f0_u) * 64.0).astype(np.int64), 0, 63)
    rxp_u = rxpacc[use_idx]

    # Extract Y_all [N_use, 3, 17]
    Y_all = np.zeros((n_use, 3, len(fit_rel)), dtype=np.complex128)
    valid_probe = has[use_idx] & np.isfinite(fp_u) & (rxp_u > 0) & (f0_u >= 2) & (f0_u + 15 < 992)
    for slot in range(3):
        m = valid_probe[:, slot]
        if not np.any(m):
            continue
        rows_m = use_idx[m]
        idx_t = f0_u[m, slot][:, None] + fit_rel[None, :]
        Y_all[m, slot, :] = c3[rows_m[:, None], slot, idx_t].astype(np.complex128)

    # Compute 3-tap, 1-path, LE, and 2-path energies vectorized
    # Shape helpers
    e_2p_cand = np.zeros((len(cand_lags), n_use, 3), dtype=np.float64)
    a1_2p_cand = np.zeros((len(cand_lags), n_use, 3), dtype=np.complex128)
    p1_2p_all = np.zeros((n_use, 3), dtype=np.complex128)

    for slot in range(3):
        m = valid_probe[:, slot]
        if not np.any(m):
            continue
        Y = Y_all[m, slot, :]  # [M, 17]
        fr = frac_u[m, slot]
        rxp = rxp_u[m, slot]

        # (a) Direct 3-tap from CIR
        e3 = np.sum(np.abs(Y[:, t3_mask]) ** 2, axis=1) / scale_cir_to_reg
        dbm_3tap[m, slot] = 10.0 * np.log10(np.maximum(e3, 1e-12) / (rxp ** 2)) - 113.77

        # (b) 1-path template fit on core [-2..+5]
        u1 = bank_core[fr]  # [M, 8]
        a1 = np.sum(np.conj(u1) * Y[:, core_mask], axis=1)
        e1 = (np.abs(a1) ** 2) * mean_t3_energy / scale_cir_to_reg
        dbm_1p[m, slot] = 10.0 * np.log10(np.maximum(e1, 1e-12) / (rxp ** 2)) - 113.77

        # (c) Leading-edge weighted 1-path fit
        ule = bank_le_u[fr]
        nrm_le = bank_le_nrm[fr, 0]
        ale = np.sum(np.conj(ule) * (Y[:, core_mask] * le_sqrt[None, :]), axis=1) / np.maximum(nrm_le, 1e-12)
        ele = (np.abs(ale) ** 2) * mean_t3_energy / scale_cir_to_reg
        dbm_le[m, slot] = 10.0 * np.log10(np.maximum(ele, 1e-12) / (rxp ** 2)) - 113.77

        # (d) 2-path candidate projections
        u1_2p = B1_2p_u[fr]  # [M, 17]
        p1 = np.sum(np.conj(u1_2p) * Y, axis=1)
        p1_2p_all[m, slot] = p1
        y_energy = np.sum(np.abs(Y) ** 2, axis=1) + 1e-12

        for li in range(len(cand_lags)):
            u2 = B2_banks[li, fr]
            rho = rho_banks[li, fr]
            denom = np.maximum(1.0 - np.abs(rho) ** 2, 1e-6)
            p2 = np.sum(np.conj(u2) * Y, axis=1)
            a1_c = (p1 - rho * p2) / denom
            e_exp = (np.abs(p1) ** 2 + np.abs(p2) ** 2 - 2.0 * np.real(rho * np.conj(p1) * p2)) / denom
            # Normalized residual improvement
            e_2p_cand[li, m, slot] = (e_exp - np.abs(p1) ** 2) / y_energy
            a1_2p_cand[li, m, slot] = a1_c / b1_nrm[fr, 0]

        # Independent best lag per probe (apply 2-path only if improvement > 5% of window energy)
        best_l = np.argmax(e_2p_cand[:, m, slot], axis=0)
        best_imp = e_2p_cand[best_l, m, slot]
        a1_sel = np.where(best_imp > 0.05, a1_2p_cand[best_l, m, slot], p1 / b1_nrm[fr, 0])
        e2_ind = (np.abs(a1_sel) ** 2) * mean_t3_energy / scale_cir_to_reg
        dbm_2p_indep[m, slot] = 10.0 * np.log10(np.maximum(e2_ind, 1e-12) / (rxp ** 2)) - 113.77

    # Joint-lag 2-path across the triplet (A, B, repeat share same relative multipath lag!)
    joint_imp = np.sum(e_2p_cand, axis=2)  # [L, N_use]
    best_l_joint = np.argmax(joint_imp, axis=0)  # [N_use]
    best_imp_joint = joint_imp[best_l_joint, np.arange(n_use)]
    for slot in range(3):
        m = valid_probe[:, slot]
        if not np.any(m):
            continue
        fr = frac_u[m, slot]
        rxp = rxp_u[m, slot]
        a1_j = np.where(
            best_imp_joint[m] > 0.15,
            a1_2p_cand[best_l_joint[m], m, slot],
            p1_2p_all[m, slot] / b1_nrm[fr, 0],
        )
        e2_j = (np.abs(a1_j) ** 2) * mean_t3_energy / scale_cir_to_reg
        dbm_2p_joint[m, slot] = 10.0 * np.log10(np.maximum(e2_j, 1e-12) / (rxp ** 2)) - 113.77

    # Helper to compute per-txn s matching R5_aggregation (dBm port average -> tanh)
    rep_u = rep_port[use_idx]
    pr_u = p_row[use_idx]

    def dbm_to_txn_s(dbm_mat: np.ndarray, round4: bool = False) -> np.ndarray:
        M = np.round(dbm_mat, 4) if round4 else dbm_mat
        a = np.where(rep_u == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
        b = np.where(rep_u == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
        return np.tanh((a - b) * math.log(10.0) / 20.0)

    method_txn_s = {
        "PRIMARY_rebuilt": dbm_to_txn_s(fp_prim[use_idx], round4=True),
        "CIR_3tap_rxcal": dbm_to_txn_s(dbm_3tap + corr_db_use),
        "CIR_1path_tpl_raw": dbm_to_txn_s(dbm_1p),
        "CIR_1path_tpl_rxcal": dbm_to_txn_s(dbm_1p + corr_db_use),
        "CIR_leading_edge_rxcal": dbm_to_txn_s(dbm_le + corr_db_use),
        "CIR_2path_indep_rxcal": dbm_to_txn_s(dbm_2p_indep + corr_db_use),
        "CIR_2path_jointlag_rxcal": dbm_to_txn_s(dbm_2p_joint + corr_db_use),
    }

    # Verify PRIMARY reproduction accuracy against R5_pose_PRIMARY.csv
    methods_report = {}
    station_rows_all = []

    # First evaluate CSV-archived CURRENT & PRIMARY
    if pose_rows:
        for csv_col in ("s_CURRENT", "s_PRIMARY"):
            pmap = {r["pose_row"]: r[csv_col] for r in pose_rows if np.isfinite(r[csv_col])}
            summ, st_tbl = evaluate_r5_pose_method(pose_rows, pmap, {})
            methods_report[f"CSV_{csv_col}"] = summ
            for row in st_tbl:
                station_rows_all.append({"method": f"CSV_{csv_col}", **row})

    # Group transaction indices by pose_row
    pose_to_idx: dict[int, list[int]] = {}
    for i_local, pr in enumerate(pr_u):
        if pr >= 0:
            pose_to_idx.setdefault(int(pr), []).append(i_local)

    primary_repro_errs = []
    prim_csv_map = {r["pose_row"]: r["s_PRIMARY"] for r in pose_rows}

    for mname, s_vec in method_txn_s.items():
        pmap = {}
        tmap = {}
        for pr, idxs in pose_to_idx.items():
            vals = s_vec[idxs]
            vals = vals[np.isfinite(vals)]
            if len(vals) > 0:
                pmap[pr] = float(np.mean(vals))
                tmap[pr] = vals
                if mname == "PRIMARY_rebuilt" and pr in prim_csv_map and np.isfinite(prim_csv_map[pr]):
                    primary_repro_errs.append(abs(pmap[pr] - prim_csv_map[pr]))
        summ, st_tbl = evaluate_r5_pose_method(pose_rows, pmap, tmap)
        methods_report[mname] = summ
        for row in st_tbl:
            station_rows_all.append({"method": mname, **row})

    # Export a few representative R5 CIR windows (near/mid/far) for Gemini inspection
    if n_use > 0:
        sample_picks = np.linspace(0, n_use - 1, min(6, n_use), dtype=int)
        for li in sample_picks:
            for slot, sname in enumerate(("A", "B")):
                if not valid_probe[li, slot]:
                    continue
                for r_i, r_off in enumerate(fit_rel):
                    val = Y_all[li, slot, r_i]
                    waveform_rows.append({
                        "dataset": "R5_sweep",
                        "group": f"frame_{int(x['frame_id'][use_idx[li]])}_pose{int(pr_u[li])}",
                        "port": sname,
                        "rel_tap": int(r_off),
                        "re": round(float(val.real), 3),
                        "im": round(float(val.imag), 3),
                        "mag": round(float(abs(val)), 3),
                        "ref_mag": round(float(fp_u[li, slot] - f0_u[li, slot]), 5),
                    })

    report = {
        "n_rows_total": int(n_rows),
        "n_primary_used": int(n_use),
        "elapsed_s": round(time.time() - t0, 2),
        "is_sample_only": bool(n_rows <= 256),
        "f123_vs_cir_R5": f123_check,
        "primary_pose_repro_max_abs_err": float(np.max(primary_repro_errs)) if primary_repro_errs else None,
        "methods": methods_report,
    }
    return report, station_rows_all


# ============================================================
# 5. Bundle Small Metadata / Calibration Files for Gemini
# ============================================================

def export_meta_bundle(diag_dir: Path, out_path: Path):
    targets = [
        "calibration/recal.py",
        "calibration/fit_bench_curves.py",
        "calibration/rx_indexed_correction.json",
        "calibration/bench_curve_fits.csv",
        "calibration/bench_medians.csv",
        "geometry.json",
        "diagnostic_checks.json",
        "references.json",
        "bench_sessions.csv",
    ]
    chunks = []
    for rel in targets:
        p = diag_dir / rel
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="replace")
            if len(txt) > 25000:
                txt = txt[:25000] + "\n... [TRUNCATED]\n"
            chunks.append(f"===== {rel} =====\n{txt}\n")
    out_path.write_text("\n".join(chunks), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder containing *.npz CIR files")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--out-dir", type=Path, default=Path("./gemini_cir_output"))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    waveform_rows = []
    print("[1/4] Packing metadata & calibration files...")
    export_meta_bundle(args.diag_dir, args.out_dir / "01_meta_and_cal_bundle.txt")

    print("[2/4] Running Track 1 (Simulation Purification Benchmark)...")
    t1 = run_track1(args.cir_dir, waveform_rows)

    print("[3/4] Running Track 2 (Measured Pulse, Compression & Reflection Diagnostics)...")
    t2, tpl_rel, tpl = run_track2(args.cir_dir, args.diag_dir, waveform_rows)

    print("[4/4] Running Track 3 (R5_sweep Purification + PRIMARY + LOSO)...")
    t3, st_rows = run_track3(args.cir_dir, args.diag_dir, tpl_rel, tpl, waveform_rows)

    full_report = {"track1_simulation": t1, "track2_bench_diagnostics": t2, "track3_r5_sweep": t3}
    (args.out_dir / "02_tracks_123_report.json").write_text(
        json.dumps(full_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if st_rows:
        cols = ["method", "station_id", "dx_m", "n_poses", "s0", "eta", "psi0_deg", "h4_amp", "h6_amp", "rms_2psi", "loso_rms"]
        with (args.out_dir / "03_r5_station_summary.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(st_rows)

    if waveform_rows:
        cols = ["dataset", "group", "port", "rel_tap", "re", "im", "mag", "ref_mag"]
        with (args.out_dir / "04_cir_waveforms_pack.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(waveform_rows)

    print(f"Done! Upload the 4 files in {args.out_dir} to Gemini:")
    for p in sorted(args.out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
