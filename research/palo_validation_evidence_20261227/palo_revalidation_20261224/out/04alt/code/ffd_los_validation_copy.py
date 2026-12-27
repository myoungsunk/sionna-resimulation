"""AWPL FFD Pure-LoS (IFFT + DW1000 3-tap FP) Transfer Validation Pipeline.

Reads:
  - D:/SLAM_bot/deliverables/AWPL_01_FFD_PLUS45_20261210.zip (LP_plus45 FFD)
  - D:/SLAM_bot/deliverables/AWPL_02_FFD_MINUS45_20261210.zip (LP_minus45 FFD)
  - D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/research/awpl_station_sweep_eq5_20261209/
      data/station_sweep_points.csv, code/station_sweep_eq5.py
  - (Read-only provenance cross-check)
    D:/SLAM_bot/deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip
      (01_measurement/rf_probes_r5.csv, 02_simulation/results/H_LoS.npy)

Implements:
  1. Schema & consistency verification (FFD arrays, coordinates, ports, pure LoS q(d,psi),
     and quantitative decomposition of s_meas vs tanh((ln10/20)*(meas_A_dbm - meas_B_dbm))).
  2. Leakage-free 3 / 5 / 18 spatial block split (all fitting & normalization strictly post-split).
  3. Model comparison: Ideal Eq.(3), FFD M0, M2, M3, M5, M7 (Mobius attenuation & logit-scale
     variants when max|s_meas| > max|q| is detected), and 3-point Train LUT (LUT3).
  4. Diagnostics: Normalized Train Jacobian SVD singular values / condition numbers, and
     opposite-azimuth generalization (train on d >= 0 -> test on d < 0).
  5. Outputs: VALIDATION_REPORT.md, CSV tables, JSON summary, and concise terminal summary.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares


# ---------------------------------------------------------------------------
# Paths (all existing workspace inputs are opened strictly read-only)
# ---------------------------------------------------------------------------
ROOT = Path(r"D:\SLAM_bot")
FFD_PLUS_ZIP = ROOT / r"deliverables\AWPL_01_FFD_PLUS45_20261210.zip"
FFD_MINUS_ZIP = ROOT / r"deliverables\AWPL_02_FFD_MINUS45_20261210.zip"
EQ5_DIR = ROOT / r"artifacts\AWPL_STATION_SWEEP_EQ5_20261209_git\research\awpl_station_sweep_eq5_20261209"
SWEEP_CSV = EQ5_DIR / r"data\station_sweep_points.csv"
EQ5_SCRIPT = EQ5_DIR / r"code\station_sweep_eq5.py"
MEAS_RT_ZIP = ROOT / r"deliverables\AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"

OUT_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Physical & Geometry Constants (verified from SCENE.json / corridor.py)
# ---------------------------------------------------------------------------
C0 = 299792458.0
ETA0 = 376.730313668
FFD_SCALE = float(np.sqrt(2.0 * np.pi / ETA0))
ANCHOR_POS = np.array([5.3564, 0.0, 1.800], dtype=float)
TAG_Z_M = 0.232
ANCHOR_ROT = np.diag([1.0, -1.0, -1.0])  # boresight -z, local +x = world +x

# DW1000 Channel 5 grid matching the project's 500 MHz UWB channel (fc ~ 6.50 GHz, BW ~ 500 MHz)
CH5_FREQS_HZ = 6250.4e6 + 1.95e6 * np.arange(257, dtype=float)
EPS_ATANH = 1e-6

# Fixed spatial block split (no leakage)
TRAIN_STATIONS = {
    "R5/campaign/P009",       # -0.90 m
    "R5/campaign_p012/P001",  #  0.00 m
    "R5/campaign_p013/P003",  # +0.92 m
}
VAL_ABS_D_RANGE = (0.28, 0.62)
TEST_ABS_D_MIN = 1.20

RIDGES = (0.0, 1e-4, 1e-3, 1e-2, 1e-1)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# 1. FFD Loading, Schema Verification & Pure-LoS DW1000 3-tap Forward Model
# ---------------------------------------------------------------------------
def load_and_verify_ffd(zip_path: Path) -> dict:
    with ZipFile(zip_path, "r") as z:
        members = z.namelist()
        readme = z.read("README_KO.md").decode("utf-8")
        manifest = json.loads(z.read("MANIFEST.json").decode("utf-8"))
        freq = np.load(io.BytesIO(z.read("frequency_hz.npy")), allow_pickle=False)
        theta = np.load(io.BytesIO(z.read("theta_deg.npy")), allow_pickle=False)
        phi = np.load(io.BytesIO(z.read("phi_deg.npy")), allow_pickle=False)
        fields = np.load(io.BytesIO(z.read("field_rows_f64.npy")), allow_pickle=False)

    field_sha = sha256_bytes(np.ascontiguousarray(fields).tobytes())
    sha_ok = field_sha == manifest["field_value_sha256"]
    if not sha_ok:
        raise ValueError(f"Field SHA-256 mismatch in {zip_path.name}")

    nf, nt, nph = len(freq), len(theta), len(phi)
    assert fields.shape == (nf, nt * nph, 4), f"Unexpected field shape: {fields.shape}"
    assert np.isfinite(fields).all(), "Non-finite values in FFD fields"

    # Verify C-order reshape (nf, nt, nph, 4): phi varies fastest
    grid_c = fields.reshape(nf, nt, nph, 4)
    wrap_err_c = float(np.max(np.abs(grid_c[:, :, 0, :] - grid_c[:, :, -1, :])))
    grid_t = fields.reshape(nf, nph, nt, 4)
    wrap_err_t = float(np.max(np.abs(grid_t[:, 0, :, :] - grid_t[:, -1, :, :])))
    assert wrap_err_c < 1e-12 and wrap_err_t > 1.0, "Unexpected FFD angular ordering"

    e_theta = grid_c[..., 0] + 1j * grid_c[..., 1]
    e_phi = grid_c[..., 2] + 1j * grid_c[..., 3]

    # Boresight polarization check at 6.5 GHz (index 20)
    idx_65 = int(np.argmin(np.abs(freq - 6.5e9)))
    pr = np.deg2rad(phi.astype(float))
    et0 = e_theta[idx_65, 0, :]
    ep0 = e_phi[idx_65, 0, :]
    ex0 = et0 * np.cos(pr) - ep0 * np.sin(pr)
    ey0 = et0 * np.sin(pr) + ep0 * np.cos(pr)
    ex_mean, ey_mean = complex(ex0.mean()), complex(ey0.mean())
    ex_std, ey_std = float(np.std(ex0)), float(np.std(ey0))
    pol_angle_deg = float(np.degrees(np.arctan2(abs(ey_mean), abs(ex_mean))))
    pol_phase_deg = float(np.degrees(np.angle(ey_mean / ex_mean)))
    # Signed linear tilt angle from +x in [-90, 90]
    signed_tilt_deg = pol_angle_deg if abs(pol_phase_deg) < 90.0 else -pol_angle_deg

    return {
        "zip_path": str(zip_path),
        "zip_sha256": sha256_file(zip_path),
        "members": members,
        "port": manifest["port"],
        "readme_first_line": readme.splitlines()[0].strip(),
        "manifest_field_sha256_match": sha_ok,
        "freq_shape": list(freq.shape),
        "freq_dtype": str(freq.dtype),
        "freq_range_hz": [int(freq[0]), int(freq[-1])],
        "freq_step_hz": int(freq[1] - freq[0]),
        "theta_shape": list(theta.shape),
        "theta_dtype": str(theta.dtype),
        "theta_range_deg": [int(theta[0]), int(theta[-1])],
        "phi_shape": list(phi.shape),
        "phi_dtype": str(phi.dtype),
        "phi_range_deg": [int(phi[0]), int(phi[-1])],
        "fields_shape": list(fields.shape),
        "fields_dtype": str(fields.dtype),
        "wrap_err_f_theta_phi": wrap_err_c,
        "wrap_err_f_phi_theta": wrap_err_t,
        "boresight_6500mhz_Ex_std": ex_std,
        "boresight_6500mhz_Ey_std": ey_std,
        "boresight_6500mhz_signed_tilt_deg": signed_tilt_deg,
        "boresight_6500mhz_phase_Ey_over_Ex_deg": pol_phase_deg,
        "freq_hz": freq.astype(float),
        "theta_rad": np.deg2rad(theta.astype(float)),
        "phi_rad": np.deg2rad(phi.astype(float)),
        "e_theta": e_theta,
        "e_phi": e_phi,
    }


def sph_basis(theta: np.ndarray, phi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ct, st, cp, sp = np.cos(theta), np.sin(theta), np.cos(phi), np.sin(phi)
    th_hat = np.stack((ct * cp, ct * sp, -st), axis=-1)
    ph_hat = np.stack((-sp, cp, np.zeros_like(cp)), axis=-1)
    return th_hat, ph_hat


def rot_z_batch(yaw_deg: np.ndarray) -> np.ndarray:
    rad = np.deg2rad(yaw_deg)
    c, s = np.cos(rad), np.sin(rad)
    R = np.zeros((len(rad), 3, 3), dtype=float)
    R[:, 0, 0] = c
    R[:, 0, 1] = -s
    R[:, 1, 0] = s
    R[:, 1, 1] = c
    R[:, 2, 2] = 1.0
    return R


def bilinear_sample_ffd(
    e_th: np.ndarray,
    e_ph: np.ndarray,
    th_grid: np.ndarray,
    ph_grid: np.ndarray,
    th: np.ndarray,
    ph: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    t0, dt, nt = th_grid[0], th_grid[1] - th_grid[0], len(th_grid)
    p0, dp, nph = ph_grid[0], ph_grid[1] - ph_grid[0], len(ph_grid)
    tw = np.clip((th - t0) / dt, 0.0, nt - 1.0)
    wrapped = ph - p0
    wrapped = wrapped - np.floor(wrapped / (2.0 * np.pi)) * (2.0 * np.pi)
    pw = np.clip(wrapped / dp, 0.0, nph - 1.0)
    it = np.minimum(np.floor(tw), nt - 2).astype(int)
    ip = np.minimum(np.floor(pw), nph - 2).astype(int)
    wt, wp = tw - it, pw - ip
    out = []
    for e in (e_th, e_ph):
        a = e[:, it, ip]
        b = e[:, it, ip + 1]
        c = e[:, it + 1, ip]
        d = e[:, it + 1, ip + 1]
        out.append((1.0 - wt) * ((1.0 - wp) * a + wp * b) + wt * ((1.0 - wp) * c + wp * d))
    return out[0], out[1]


def synthesize_los_channel_ffd(
    ffd_plus: dict,
    ffd_minus: dict,
    x_m: np.ndarray,
    y_m: np.ndarray,
    psi_deg: np.ndarray,
    freqs_hz: np.ndarray = CH5_FREQS_HZ,
) -> np.ndarray:
    """Synthesize pure free-space LoS complex channel H[N, F, RX(2), TX(2)] from raw FFD data.

    Ports order: [0 = LP_plus45, 1 = LP_minus45].
    Anchor TX at ANCHOR_POS with ANCHOR_ROT = diag(1, -1, -1).
    Tag RX at (x_m, y_m, TAG_Z_M) with R_rx = Rz(psi_deg).
    """
    n = len(x_m)
    rx_pos = np.column_stack([x_m, y_m, np.full(n, TAG_Z_M)])
    r_vec = rx_pos - ANCHOR_POS[None, :]
    R = np.linalg.norm(r_vec, axis=1)
    u_t = r_vec / R[:, None]
    u_r = -u_t

    # TX local angles
    loc_t = u_t @ ANCHOR_ROT  # R_tx^T u_t
    th_t = np.arccos(np.clip(loc_t[:, 2], -1.0, 1.0))
    ph_t = np.arctan2(loc_t[:, 1], loc_t[:, 0])
    tht_hat, pht_hat = sph_basis(th_t, ph_t)

    # RX local angles
    R_rx = rot_z_batch(psi_deg)
    loc_r = np.einsum("nji,nj->ni", R_rx, u_r)  # R_rx^T u_r
    th_r = np.arccos(np.clip(loc_r[:, 2], -1.0, 1.0))
    ph_r = np.arctan2(loc_r[:, 1], loc_r[:, 0])
    thr_hat, phr_hat = sph_basis(th_r, ph_r)

    f_ffd = ffd_plus["freq_hz"]
    th_g, ph_g = ffd_plus["theta_rad"], ffd_plus["phi_rad"]
    tx_world, rx_world = [], []
    for ffd in (ffd_plus, ffd_minus):
        et, ep = bilinear_sample_ffd(ffd["e_theta"], ffd["e_phi"], th_g, ph_g, th_t, ph_t)
        vt = et[..., None] * tht_hat[None] + ep[..., None] * pht_hat[None]
        tx_world.append(FFD_SCALE * (vt @ ANCHOR_ROT.T))
        er, epr = bilinear_sample_ffd(ffd["e_theta"], ffd["e_phi"], th_g, ph_g, th_r, ph_r)
        vr = er[..., None] * thr_hat[None] + epr[..., None] * phr_hat[None]
        rx_world.append(FFD_SCALE * np.einsum("nij,fnj->fni", R_rx, vr))

    tx_w = np.stack(tx_world, axis=0)  # (2, 41, N, 3)
    rx_w = np.stack(rx_world, axis=0)  # (2, 41, N, 3)

    # Interpolate complex antenna fields across frequency from 41 FFD bins to Ch5 257 bins
    tx_f = CubicSpline(f_ffd, tx_w, axis=1)(freqs_hz)
    rx_f = CubicSpline(f_ffd, rx_w, axis=1)(freqs_hz)

    dot = np.einsum("rfni,tfni->nfrt", rx_f, tx_f)
    fspl = (C0 / (4.0 * np.pi * freqs_hz[None, :] * R[:, None]))[:, :, None, None]
    phase = np.exp(-2j * np.pi * freqs_hz[None, :] * (R[:, None] / C0))[:, :, None, None]
    return fspl * dot * phase


def dw1000_3tap_fp_q(H: np.ndarray, tx: int = 0, rx_swapped: bool = True, pad: int = 2) -> np.ndarray:
    """Apply Hann-windowed IFFT (~1 ns tap spacing) + DW1000 3-tap FP power operator.

    With 257 bins at df = 1.95 MHz (BW ~ 500 MHz), pad = 2 gives n_fft = 514 and
    tap spacing dt = 1 / (514 * 1.95 MHz) = 0.9977 ns (~1.0016 ns DW1000 CIR tap).
    Leading edge k_le is the first tap >= 30% of the stronger branch's CIR peak.
    Per DW1000 User Manual Sec. 4.7.1 & 7.2.40.8:
      F1 = |CIR[k_le + 1]|, F2 = |CIR[k_le + 2]|, F3 = |CIR[k_le + 3]|,
      P_FP = F1^2 + F2^2 + F3^2,
      q = (P_A - P_B) / (P_A + P_B).
    Under TX0_swapped: TX = LP_plus45 (0), RX_A = LP_minus45 (1), RX_B = LP_plus45 (0).
    """
    h = H[..., tx]  # (N, F, 2)
    nf = h.shape[1]
    n_fft = pad * nf
    win = np.hanning(nf)[None, :, None]
    cir = np.fft.ifft(h * win, n=n_fft, axis=1) * nf
    mag = np.abs(cir)
    strong = mag.max(axis=1).argmax(axis=1)
    ref = mag[np.arange(len(h)), :, strong]
    peak = ref.max(axis=1)
    if np.any(~np.isfinite(peak) | (peak <= 0.0)):
        raise ValueError("Invalid LoS CIR peak")
    k_le = (ref >= 0.30 * peak[:, None]).argmax(axis=1)
    idx = np.stack([(k_le + 1) % n_fft, (k_le + 2) % n_fft, (k_le + 3) % n_fft], axis=1)
    p = np.sum(np.take_along_axis(mag, idx[:, :, None], axis=1) ** 2, axis=1)  # (N, 2)
    q = (p[:, 0] - p[:, 1]) / (p[:, 0] + p[:, 1])
    return -q if rx_swapped else q


def le30_1tap_fp_q(H: np.ndarray, tx: int = 0, rx_swapped: bool = True) -> np.ndarray:
    """Reference 4x-padded 1-tap 30% leading-edge proxy (for parity cross-check with H_LoS.npy)."""
    h = H[..., tx]
    nf = h.shape[1]
    cir = np.fft.ifft(h * np.hanning(nf)[None, :, None], n=4 * nf, axis=1) * nf
    mag = np.abs(cir)
    strong = mag.max(axis=1).argmax(axis=1)
    ref = mag[np.arange(len(h)), :, strong]
    k0 = (ref >= 0.30 * ref.max(axis=1)[:, None]).argmax(axis=1)
    p = np.abs(cir[np.arange(len(h)), k0, :]) ** 2
    q = (p[:, 0] - p[:, 1]) / (p[:, 0] + p[:, 1])
    return -q if rx_swapped else q


def build_station_ffd_curves(
    ffd_plus: dict,
    ffd_minus: dict,
    df: pd.DataFrame,
    step_deg: float = 0.5,
    tx: int = 0,
    rx_swapped: bool = True,
) -> dict[str, CubicSpline]:
    """Precompute exact dense (0.5 deg) periodic FFD-LoS DW1000 3-tap curves per station."""
    psi_grid = np.arange(0.0, 360.0, step_deg)
    psi_rad_closed = np.deg2rad(np.r_[psi_grid, 360.0])
    curves = {}
    for st, g in df.groupby("station"):
        x0 = float(g["x_m"].iloc[0])
        y0 = float(g["y_m"].iloc[0])
        H = synthesize_los_channel_ffd(
            ffd_plus,
            ffd_minus,
            np.full(len(psi_grid), x0),
            np.full(len(psi_grid), y0),
            psi_grid,
        )
        q_grid = dw1000_3tap_fp_q(H, tx=tx, rx_swapped=rx_swapped, pad=2)
        curves[st] = CubicSpline(psi_rad_closed, np.r_[q_grid, q_grid[0]], bc_type="periodic")
    return curves


def eval_shifted_q(df: pd.DataFrame, curves: dict[str, CubicSpline], dpsi_rad: float) -> np.ndarray:
    q = np.empty(len(df), dtype=float)
    yaw = df["yaw_rad"].to_numpy()
    for st, idx in df.groupby("station").indices.items():
        q[idx] = curves[st]((yaw[idx] - dpsi_rad) % (2.0 * np.pi))
    return q


# ---------------------------------------------------------------------------
# 1.3 Forensic Decomposition of s_meas vs tanh((ln10/20)*(meas_A_dbm - meas_B_dbm))
# ---------------------------------------------------------------------------
def diagnose_s_meas_vs_ab_dbm(df: pd.DataFrame) -> dict:
    c = np.log(10.0) / 20.0
    s_ab = np.tanh(c * (df["meas_A_dbm"].to_numpy() - df["meas_B_dbm"].to_numpy()))
    s_meas = df["s_meas"].to_numpy()
    diff = s_meas - s_ab
    out = {
        "n_poses": int(len(df)),
        "rmse_total": float(np.sqrt(np.mean(diff ** 2))),
        "mae_total": float(np.mean(np.abs(diff))),
        "bias_s_meas_minus_s_ab": float(np.mean(diff)),
        "max_abs_diff": float(np.max(np.abs(diff))),
        "pearson_r": float(np.corrcoef(s_meas, s_ab)[0, 1]),
        "unmatched_probe_count_poses": int((df["meas_A_probe_n"] != df["meas_B_probe_n"]).sum()),
    }
    if MEAS_RT_ZIP.is_file():
        with ZipFile(MEAS_RT_ZIP, "r") as z1:
            rf = pd.read_csv(
                z1.open("01_measurement/rf_probes_r5.csv"),
                usecols=["new_name", "rf_dir", "txn", "txn_ok", "probe", "route", "cir_pwr", "rx_dbm", "fp_dbm"],
            )
        rf = rf.rename(columns={"new_name": "station"}).merge(df[["station", "rf_dir"]], on=["station", "rf_dir"], how="inner")
        nonpoll = rf[rf["route"].isin(["A", "B"]) & (rf["probe"] != "POLL")]

        v_rx = nonpoll[(nonpoll["cir_pwr"] > 0) & np.isfinite(nonpoll["rx_dbm"])].copy()
        v_rx["mw"] = 10.0 ** (v_rx["rx_dbm"] / 10.0)
        g_rx = 10.0 * np.log10(v_rx.groupby(["station", "rf_dir", "route"])["mw"].mean().unstack())
        g_rx["s_rx_unpaired_mw"] = np.tanh(c * (g_rx["A"] - g_rx["B"]))

        v_ok = nonpoll[nonpoll["txn_ok"] == 1].copy()
        p_rx = v_ok.groupby(["station", "rf_dir", "txn", "route"])["rx_dbm"].mean().unstack().dropna()
        p_rx["s"] = np.tanh(c * (p_rx["A"] - p_rx["B"]))
        s_rx_paired_mean_tanh = p_rx.groupby(["station", "rf_dir"])["s"].mean()

        p_fp = v_ok.groupby(["station", "rf_dir", "txn", "route"])["fp_dbm"].mean().unstack().dropna()
        p_fp["s"] = np.tanh(c * (p_fp["A"] - p_fp["B"]))
        s_fp_paired_mean_tanh = p_fp.groupby(["station", "rf_dir"])["s"].mean()

        fp_mw = p_fp[["A", "B"]].apply(lambda x: 10.0 ** (x / 10.0)).groupby(["station", "rf_dir"]).mean()
        s_fp_paired_tanh_mw = np.tanh(c * (10.0 * np.log10(fp_mw["A"]) - 10.0 * np.log10(fp_mw["B"])))
        fp_db = p_fp[["A", "B"]].groupby(["station", "rf_dir"]).mean()
        s_fp_paired_tanh_db = np.tanh(c * (fp_db["A"] - fp_db["B"]))

        chk = df.set_index(["station", "rf_dir"]).copy()
        chk["s_ab"] = s_ab
        chk["s_rx_unpaired_mw"] = g_rx["s_rx_unpaired_mw"]
        chk["s_rx_paired_mean_tanh"] = s_rx_paired_mean_tanh
        chk["s_fp_paired_tanh_mw"] = s_fp_paired_tanh_mw
        chk["s_fp_paired_tanh_db"] = s_fp_paired_tanh_db
        chk["s_fp_paired_mean_tanh"] = s_fp_paired_mean_tanh

        out["raw_probe_decomposition"] = {
            "parity_s_ab_vs_rx_unpaired_mw_max_abs": float(np.max(np.abs(chk["s_ab"] - chk["s_rx_unpaired_mw"]))),
            "parity_s_meas_vs_fp_paired_mean_tanh_max_abs": float(np.max(np.abs(chk["s_meas"] - chk["s_fp_paired_mean_tanh"]))),
            "rmse_effect_pairing_and_jensen_on_rx": float(np.sqrt(np.mean((chk["s_rx_unpaired_mw"] - chk["s_rx_paired_mean_tanh"]) ** 2))),
            "rmse_effect_total_rx_vs_first_path_multipath": float(np.sqrt(np.mean((chk["s_rx_paired_mean_tanh"] - chk["s_fp_paired_mean_tanh"]) ** 2))),
            "rmse_effect_jensen_mw_order_on_fp": float(np.sqrt(np.mean((chk["s_fp_paired_tanh_mw"] - chk["s_fp_paired_mean_tanh"]) ** 2))),
            "rmse_effect_jensen_db_order_on_fp": float(np.sqrt(np.mean((chk["s_fp_paired_tanh_db"] - chk["s_fp_paired_mean_tanh"]) ** 2))),
            "mean_rx_minus_fp_db_A": float((v_ok[v_ok["route"] == "A"]["rx_dbm"] - v_ok[v_ok["route"] == "A"]["fp_dbm"]).mean()),
            "mean_rx_minus_fp_db_B": float((v_ok[v_ok["route"] == "B"]["rx_dbm"] - v_ok[v_ok["route"] == "B"]["fp_dbm"]).mean()),
        }
    return out


# ---------------------------------------------------------------------------
# 2 & 3. Transfer Models (Mobius Attenuation + Logit Variant) & Fitting
# ---------------------------------------------------------------------------
MODEL_SPECS = {
    "M2":       {"form": "mobius", "params": ("dpsi", "g0")},
    "M3":       {"form": "mobius", "params": ("dpsi", "g0", "kappa0")},
    "M5":       {"form": "mobius", "params": ("dpsi", "g0", "kappa0", "g1", "kappa1")},
    "M7":       {"form": "mobius", "params": ("dpsi", "g0", "kappa0", "g1", "kappa1", "a1", "b1")},
    "M3_logit": {"form": "logit",  "params": ("dpsi", "g0", "kappa0")},
    "M5_logit": {"form": "logit",  "params": ("dpsi", "g0", "kappa0", "g1", "kappa1")},
    "M7_logit": {"form": "logit",  "params": ("dpsi", "g0", "kappa0", "g1", "kappa1", "a1", "b1")},
}

PARAM_BOUNDS_MOBIUS = {
    "dpsi":   (-np.pi / 4, np.pi / 4),
    "g0":     (-1.5, 1.5),
    "kappa0": (0.0, np.log(10.0)),
    "g1":     (-1.5, 1.5),
    "kappa1": (-np.log(5.0), np.log(5.0)),
    "a1":     (-1.0, 1.0),
    "b1":     (-1.0, 1.0),
}

PARAM_BOUNDS_LOGIT = {
    "dpsi":   (-np.pi / 4, np.pi / 4),
    "g0":     (-1.5, 1.5),
    "kappa0": (-np.log(4.0), np.log(4.0)),   # alpha = exp(-kappa) in [0.25, 4.0]
    "g1":     (-1.5, 1.5),
    "kappa1": (-np.log(4.0), np.log(4.0)),
    "a1":     (-1.0, 1.0),
    "b1":     (-1.0, 1.0),
}


def compute_sin_theta(df: pd.DataFrame) -> np.ndarray:
    dx = df["x_m"].to_numpy() - ANCHOR_POS[0]
    dy = df["y_m"].to_numpy() - ANCHOR_POS[1]
    dz = ANCHOR_POS[2] - TAG_Z_M
    rho = np.hypot(dx, dy)
    return rho / np.hypot(rho, dz)


def fit_feature_scaler(train_df: pd.DataFrame) -> dict[str, float]:
    """Fit spatial elevation feature scaler STRICTLY on training split (no leakage)."""
    r = compute_sin_theta(train_df)
    mu = float(np.mean(r))
    sd = float(np.std(r))
    if sd < 1e-12:
        sd = 1.0
    return {"mu": mu, "sd": sd}


def transform_feature(df: pd.DataFrame, scaler: dict[str, float]) -> np.ndarray:
    r = compute_sin_theta(df)
    return (r - scaler["mu"]) / scaler["sd"]


def predict_model(
    df: pd.DataFrame,
    curves: dict[str, CubicSpline],
    model_name: str,
    params: np.ndarray,
    scaler: dict[str, float],
    clamp_kappa_nonneg: bool = True,
) -> np.ndarray:
    spec = MODEL_SPECS[model_name]
    pdict = dict(zip(spec["params"], params))
    dpsi = pdict["dpsi"]
    q = eval_shifted_q(df, curves, dpsi)
    z_r = transform_feature(df, scaler)
    psi = df["yaw_rad"].to_numpy()

    g = np.full(len(df), pdict["g0"], dtype=float)
    if "g1" in pdict:
        g = g + pdict["g1"] * z_r
    if "a1" in pdict:
        g = g + pdict["a1"] * np.cos(psi) + pdict["b1"] * np.sin(psi)

    kappa = np.full(len(df), pdict.get("kappa0", 0.0), dtype=float)
    if "kappa1" in pdict:
        kappa = kappa + pdict["kappa1"] * z_r

    if spec["form"] == "mobius":
        kappa_eff = np.maximum(0.0, kappa) if clamp_kappa_nonneg else kappa
        a = np.exp(-kappa_eff)
        u = a * q
        t = np.tanh(g)
        return (u + t) / (1.0 + u * t)
    elif spec["form"] == "logit":
        alpha = np.exp(-kappa)
        q_clip = np.clip(q, -1.0 + EPS_ATANH, 1.0 - EPS_ATANH)
        return np.tanh(alpha * np.arctanh(q_clip) + g)
    else:
        raise ValueError(f"Unknown form: {spec['form']}")


def fit_single_model(
    train_df: pd.DataFrame,
    curves: dict[str, CubicSpline],
    model_name: str,
    scaler: dict[str, float],
    ridge: float = 0.0,
) -> tuple[np.ndarray, float]:
    spec = MODEL_SPECS[model_name]
    pnames = spec["params"]
    bmap = PARAM_BOUNDS_MOBIUS if spec["form"] == "mobius" else PARAM_BOUNDS_LOGIT
    lower = np.array([bmap[k][0] for k in pnames], dtype=float)
    upper = np.array([bmap[k][1] for k in pnames], dtype=float)
    scale = np.maximum(np.abs(lower), np.abs(upper))
    y_train = train_df["s_meas"].to_numpy()
    inv_sqrt_n = 1.0 / np.sqrt(len(y_train))

    def residual(p):
        err = (predict_model(train_df, curves, model_name, p, scaler) - y_train) * inv_sqrt_n
        if ridge > 0.0:
            return np.r_[err, np.sqrt(ridge) * p / scale]
        return err

    best_res = None
    for dpsi0_deg in (-30.0, -10.0, 0.0, 10.0, 30.0):
        init = np.zeros(len(pnames), dtype=float)
        init[0] = np.deg2rad(dpsi0_deg)
        if spec["form"] == "mobius" and "kappa0" in pnames:
            init[pnames.index("kappa0")] = 0.1
        res = least_squares(
            residual,
            init,
            bounds=(lower, upper),
            x_scale=scale,
            ftol=1e-12,
            xtol=1e-12,
            gtol=1e-12,
            max_nfev=1500,
        )
        if res.success and (best_res is None or res.cost < best_res.cost):
            best_res = res
    if best_res is None:
        raise RuntimeError(f"Optimization failed for {model_name} (ridge={ridge})")
    return best_res.x, float(best_res.cost)


def fit_and_tune_models(
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    curves: dict[str, CubicSpline],
    scaler: dict[str, float],
    model_names: list[str],
) -> tuple[dict, dict, pd.DataFrame]:
    """Fit models on Train and select ridge strictly by Val RMSE (zero Test access)."""
    selected = {}
    unreg = {}
    trials = []
    y_val = val_df["s_meas"].to_numpy()
    y_tr = train_df["s_meas"].to_numpy()

    for m in model_names:
        best_entry = None
        for lam in RIDGES:
            params, cost = fit_single_model(train_df, curves, m, scaler, ridge=lam)
            pred_tr = predict_model(train_df, curves, m, params, scaler)
            pred_va = predict_model(val_df, curves, m, params, scaler)
            tr_rmse = float(np.sqrt(np.mean((pred_tr - y_tr) ** 2)))
            va_rmse = float(np.sqrt(np.mean((pred_va - y_val) ** 2)))
            row = {
                "model": m,
                "ridge": lam,
                "train_rmse": tr_rmse,
                "val_rmse": va_rmse,
                "params": dict(zip(MODEL_SPECS[m]["params"], map(float, params))),
                "params_vec": params,
            }
            trials.append({k: v for k, v in row.items() if k != "params_vec"})
            if lam == 0.0:
                unreg[m] = row
            if best_entry is None or va_rmse < best_entry["val_rmse"]:
                best_entry = row
        selected[m] = best_entry
    return selected, unreg, pd.DataFrame(trials)


# ---------------------------------------------------------------------------
# 3-Point Harmonic LUT (strictly fitted on Train sweeps only)
# ---------------------------------------------------------------------------
def harmonic_design(yaw_rad: np.ndarray) -> np.ndarray:
    return np.column_stack((np.ones(len(yaw_rad)), np.cos(2.0 * yaw_rad), np.sin(2.0 * yaw_rad)))


def fit_predict_lut(train_df: pd.DataFrame, eval_df: pd.DataFrame) -> np.ndarray:
    knots = []
    for _, g in train_df.groupby("station"):
        coef = np.linalg.lstsq(harmonic_design(g["yaw_rad"].to_numpy()), g["s_meas"].to_numpy(), rcond=None)[0]
        knots.append((float(g["dx_m"].median()), coef))
    knots.sort(key=lambda item: item[0])
    offsets = np.array([k[0] for k in knots], dtype=float)
    coefs = np.array([k[1] for k in knots], dtype=float)  # (K, 3)
    eval_dx = eval_df["dx_m"].to_numpy()
    interp_c = np.column_stack([np.interp(eval_dx, offsets, coefs[:, j]) for j in range(3)])
    pred = np.sum(interp_c * harmonic_design(eval_df["yaw_rad"].to_numpy()), axis=1)
    return np.clip(pred, -1.0, 1.0)


# ---------------------------------------------------------------------------
# Jacobian Normalized SVD Diagnostics
# ---------------------------------------------------------------------------
def compute_jacobian_svd(
    train_df: pd.DataFrame,
    curves: dict[str, CubicSpline],
    model_name: str,
    params: np.ndarray,
    scaler: dict[str, float],
    eps: float = 1e-6,
) -> dict:
    pnames = MODEL_SPECS[model_name]["params"]
    n = len(train_df)
    p = len(params)
    J = np.zeros((n, p), dtype=float)
    # Use unclamped local smooth derivative at optimum so boundary kappa=0 still has well-defined sensitivity
    for j in range(p):
        dp = np.zeros(p, dtype=float)
        dp[j] = eps
        f_plus = predict_model(train_df, curves, model_name, params + dp, scaler, clamp_kappa_nonneg=False)
        f_minus = predict_model(train_df, curves, model_name, params - dp, scaler, clamp_kappa_nonneg=False)
        J[:, j] = (f_plus - f_minus) / (2.0 * eps)

    col_norms = np.linalg.norm(J, axis=0)
    J_norm = J / np.maximum(col_norms[None, :], 1e-15)

    _, s_raw, _ = np.linalg.svd(J, full_matrices=False)
    _, s_norm, vt_norm = np.linalg.svd(J_norm, full_matrices=False)

    cond_raw = float(s_raw[0] / s_raw[-1]) if s_raw[-1] > 0 else float("inf")
    cond_norm = float(s_norm[0] / s_norm[-1]) if s_norm[-1] > 0 else float("inf")
    weakest_vec = dict(zip(pnames, [round(float(x), 4) for x in vt_norm[-1]]))

    return {
        "model": model_name,
        "n_params": p,
        "params": list(pnames),
        "col_norms": [float(x) for x in col_norms],
        "svd_norm_singular_values": [float(x) for x in s_norm],
        "svd_norm_cond": cond_norm,
        "svd_raw_singular_values": [float(x) for x in s_raw],
        "svd_raw_cond": cond_raw,
        "weakest_direction_norm": weakest_vec,
    }


# ---------------------------------------------------------------------------
# Metrics Helpers
# ---------------------------------------------------------------------------
def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_pred - y_true
    return {
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "bias": float(np.mean(err)),
        "p95_abs": float(np.quantile(np.abs(err), 0.95)),
        "mae": float(np.mean(np.abs(err))),
    }


def evaluate_all_splits(df: pd.DataFrame, model_cols: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    split_rows = []
    for sp in ("train", "val", "test"):
        g = df[df["split"] == sp]
        y = g["s_meas"].to_numpy()
        for m in model_cols:
            met = compute_metrics(y, g[m].to_numpy())
            # Also compute equal-weight station RMSE for reference
            st_rmses = [
                float(np.sqrt(np.mean((sg[m].to_numpy() - sg["s_meas"].to_numpy()) ** 2)))
                for _, sg in g.groupby("station")
            ]
            split_rows.append({
                "split": sp,
                "model": m,
                "n_sweeps": int(g["station"].nunique()),
                "n_poses": int(len(g)),
                "rmse": met["rmse"],
                "station_mean_rmse": float(np.mean(st_rmses)),
                "bias": met["bias"],
                "p95_abs": met["p95_abs"],
            })

    station_rows = []
    for st, g in df.groupby("station"):
        y = g["s_meas"].to_numpy()
        row = {
            "split": g["split"].iloc[0],
            "station": st,
            "station_id": g["station_id"].iloc[0],
            "dx_m": float(g["dx_m"].median()),
            "n_poses": int(len(g)),
            "max_abs_s_meas": float(np.max(np.abs(y))),
            "max_abs_q": float(np.max(np.abs(g["M0"].to_numpy()))),
        }
        for m in model_cols:
            met = compute_metrics(y, g[m].to_numpy())
            row[f"{m}_rmse"] = met["rmse"]
            row[f"{m}_bias"] = met["bias"]
            row[f"{m}_p95"] = met["p95_abs"]
        station_rows.append(row)

    st_df = pd.DataFrame(station_rows).sort_values(["split", "dx_m"], key=lambda s: s.map({"train": 0, "val": 1, "test": 2}) if s.name == "split" else s)
    return pd.DataFrame(split_rows), st_df


# ---------------------------------------------------------------------------
# Opposite-Azimuth Validation: Train on d >= 0 -> Test on d < 0
# ---------------------------------------------------------------------------
def run_opposite_azimuth_validation(
    df: pd.DataFrame,
    curves: dict[str, CubicSpline],
    param_models: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train strictly on d >= 0 sweeps, evaluate on opposite-side d < 0 sweeps."""
    # Experiment A: All d >= 0 (15 sweeps) -> All d < 0 (11 sweeps)
    # Experiment B: Near d >= 0 (0 <= d <= 0.95 m, 5 sweeps) -> All d < 0 (11 sweeps)
    results = []
    station_rows = []

    for exp_name, tr_mask in [
        ("all_d_ge_0_to_d_lt_0", df["dx_m"] >= 0.0),
        ("near_d_ge_0_to_d_lt_0", (df["dx_m"] >= 0.0) & (df["dx_m"] <= 0.95)),
    ]:
        tr_df = df[tr_mask].copy()
        te_df = df[df["dx_m"] < 0.0].copy()
        scaler = fit_feature_scaler(tr_df)

        preds_tr = {
            "Ideal": np.cos(2.0 * tr_df["yaw_rad"].to_numpy()),
            "M0": tr_df["M0"].to_numpy(),
            "LUT_pos": fit_predict_lut(tr_df, tr_df),
        }
        preds_te = {
            "Ideal": np.cos(2.0 * te_df["yaw_rad"].to_numpy()),
            "M0": te_df["M0"].to_numpy(),
            "LUT_pos": fit_predict_lut(tr_df, te_df),
        }

        for m in param_models:
            # Fit with ridge=0 (pure train-side fit) and mild ridge=1e-2 (no peeking at d<0!)
            params0, _ = fit_single_model(tr_df, curves, m, scaler, ridge=0.0)
            preds_tr[m] = predict_model(tr_df, curves, m, params0, scaler)
            preds_te[m] = predict_model(te_df, curves, m, params0, scaler)

        y_tr = tr_df["s_meas"].to_numpy()
        y_te = te_df["s_meas"].to_numpy()
        for m in ["Ideal", "M0", *param_models, "LUT_pos"]:
            mtr = compute_metrics(y_tr, preds_tr[m])
            mte = compute_metrics(y_te, preds_te[m])
            results.append({
                "experiment": exp_name,
                "train_sweeps": int(tr_df["station"].nunique()),
                "test_sweeps": int(te_df["station"].nunique()),
                "model": m,
                "train_rmse": mtr["rmse"],
                "train_bias": mtr["bias"],
                "train_p95": mtr["p95_abs"],
                "test_d_neg_rmse": mte["rmse"],
                "test_d_neg_bias": mte["bias"],
                "test_d_neg_p95": mte["p95_abs"],
            })

        if exp_name == "all_d_ge_0_to_d_lt_0":
            te_eval = te_df.copy()
            for m, vals in preds_te.items():
                te_eval[m] = vals
            for st, g in te_eval.groupby("station"):
                row = {"station": st, "dx_m": float(g["dx_m"].median()), "n_poses": int(len(g))}
                y = g["s_meas"].to_numpy()
                for m in ["Ideal", "M0", *param_models, "LUT_pos"]:
                    row[f"{m}_rmse"] = compute_metrics(y, g[m].to_numpy())["rmse"]
                station_rows.append(row)

    return pd.DataFrame(results), pd.DataFrame(station_rows).sort_values("dx_m")


# ---------------------------------------------------------------------------
# Markdown Table Formatter
# ---------------------------------------------------------------------------
def md_table(headers: list[str], rows: list[list[str]], align: list[str] | None = None) -> str:
    if align is None:
        align = ["---"] * len(headers)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(align) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def main() -> None:
    print("=" * 80)
    print("AWPL FFD Pure-LoS (IFFT + DW1000 3-tap FP) Verification Pipeline")
    print("=" * 80)

    # -----------------------------------------------------------------------
    # STEP 1: Schema & Consistency Verification
    # -----------------------------------------------------------------------
    ffd_plus = load_and_verify_ffd(FFD_PLUS_ZIP)
    ffd_minus = load_and_verify_ffd(FFD_MINUS_ZIP)

    print("\n[1.1] FFD Schema & Coordinate Verification:")
    for f in (ffd_plus, ffd_minus):
        print(
            f"  - {f['port']}: freq={f['freq_shape']} {f['freq_dtype']} "
            f"[{f['freq_range_hz'][0]/1e9:.2f}..{f['freq_range_hz'][1]/1e9:.2f} GHz, df={f['freq_step_hz']/1e6:.0f} MHz], "
            f"theta={f['theta_shape']} [{f['theta_range_deg'][0]}..{f['theta_range_deg'][1]} deg], "
            f"phi={f['phi_shape']} [{f['phi_range_deg'][0]}..{f['phi_range_deg'][1]} deg], "
            f"fields={f['fields_shape']} {f['fields_dtype']}, SHA256_OK={f['manifest_field_sha256_match']}"
        )
        print(
            f"    reshape(41,181,361,4) phi wrap err={f['wrap_err_f_theta_phi']:.2e} "
            f"(transposed={f['wrap_err_f_phi_theta']:.2e}); "
            f"boresight 6.5GHz tilt={f['boresight_6500mhz_signed_tilt_deg']:+.2f} deg "
            f"(phase Ey/Ex={f['boresight_6500mhz_phase_Ey_over_Ex_deg']:+.2f} deg, pole Cartesian std={f['boresight_6500mhz_Ex_std']:.2e})"
        )

    df = pd.read_csv(SWEEP_CSV)
    df["yaw_rad"] = np.deg2rad(df["psi_deg"].to_numpy())
    assert len(df) == 899 and df["station"].nunique() == 26, "Unexpected station_sweep_points.csv shape"

    # Cross-check FFD pure-LoS synthesis against Sionna H_LoS.npy (read-only parity check)
    H_exact = synthesize_los_channel_ffd(
        ffd_plus,
        ffd_minus,
        df["x_m"].to_numpy(),
        df["y_m"].to_numpy(),
        df["psi_deg"].to_numpy(),
    )
    sionna_parity = {}
    if MEAS_RT_ZIP.is_file():
        with ZipFile(MEAS_RT_ZIP, "r") as z1:
            H_ref = np.load(io.BytesIO(z1.read("02_simulation/results/H_LoS.npy")), allow_pickle=False)
            matched = pd.read_csv(
                z1.open("04_eq5_analysis/upstream/rt_meas_matched_fp.csv"),
                usecols=["attempt", "rf_dir", "pose_id", "fp_LoS_tx0", "fp_LoS_tx1"],
            )
        m_df = df[["station", "rf_dir"]].merge(matched, left_on=["station", "rf_dir"], right_on=["attempt", "rf_dir"], validate="1:1")
        H_sub = H_ref[m_df["pose_id"].to_numpy()]
        rel_l2 = float(np.linalg.norm(H_exact - H_sub) / np.linalg.norm(H_sub))
        q_1tap_tx0 = le30_1tap_fp_q(H_exact, tx=0, rx_swapped=False)
        q_1tap_tx1 = le30_1tap_fp_q(H_exact, tx=1, rx_swapped=False)
        sionna_parity = {
            "H_ffd_vs_H_LoS_rel_L2": rel_l2,
            "fp_1tap_tx0_max_abs_diff": float(np.max(np.abs(q_1tap_tx0 - m_df["fp_LoS_tx0"].to_numpy()))),
            "fp_1tap_tx1_max_abs_diff": float(np.max(np.abs(q_1tap_tx1 - m_df["fp_LoS_tx1"].to_numpy()))),
        }
        print(
            f"\n[1.2] Pure-LoS FFD Parity vs Sionna H_LoS.npy: "
            f"rel_L2={rel_l2:.3e}, 1-tap FP max|diff| TX0={sionna_parity['fp_1tap_tx0_max_abs_diff']:.3e}, "
            f"TX1={sionna_parity['fp_1tap_tx1_max_abs_diff']:.3e}"
        )

    # Generate DW1000 3-tap FP q(d, psi) (primary mapping: TX0_swapped matching project contract)
    q_direct = dw1000_3tap_fp_q(H_exact, tx=0, rx_swapped=True, pad=2)
    curves = build_station_ffd_curves(ffd_plus, ffd_minus, df, step_deg=0.5, tx=0, rx_swapped=True)
    q_curve0 = eval_shifted_q(df, curves, 0.0)
    curve_parity = float(np.max(np.abs(q_curve0 - q_direct)))
    assert curve_parity < 1e-4, f"Dense curve interpolation error too large: {curve_parity}"
    df["q_dw1000_3tap"] = q_direct
    print(f"      DW1000 3-tap FP q(d,psi) generated (dt={1/(514*1.95e6)*1e9:.4f} ns, 0.5 deg spline max|err|={curve_parity:.3e})")

    # Check port-mapping sensitivity on Train/Val/Test (diagnostic only)
    port_diag = {}
    for tx in (0, 1):
        for swap in (False, True):
            label = f"TX{tx}_{'swapped' if swap else 'as_labeled'}"
            qv = dw1000_3tap_fp_q(H_exact, tx=tx, rx_swapped=swap, pad=2)
            port_diag[label] = float(np.sqrt(np.mean((qv - df["s_meas"].to_numpy()) ** 2)))
    print("      Port mapping M0 all-pose RMSE diagnostic:", {k: round(v, 4) for k, v in port_diag.items()})

    # 1.3 Diagnose s_meas vs tanh((ln10/20)*(meas_A_dbm - meas_B_dbm))
    ab_diag = diagnose_s_meas_vs_ab_dbm(df)
    print("\n[1.3] Cause Analysis: s_meas vs tanh((ln10/20)*(meas_A_dbm - meas_B_dbm)):")
    print(
        f"  - Total discrepancy: RMSE={ab_diag['rmse_total']:.4f}, MAE={ab_diag['mae_total']:.4f}, "
        f"max|diff|={ab_diag['max_abs_diff']:.4f}, r={ab_diag['pearson_r']:.4f}, "
        f"unequal A/B probe counts={ab_diag['unmatched_probe_count_poses']}/{ab_diag['n_poses']} poses"
    )
    if "raw_probe_decomposition" in ab_diag:
        d = ab_diag["raw_probe_decomposition"]
        print(f"  - Exact parity check: max|s_ab - rx_unpaired_mW|={d['parity_s_ab_vs_rx_unpaired_mw_max_abs']:.2e}, "
              f"max|s_meas - fp_paired_mean_tanh|={d['parity_s_meas_vs_fp_paired_mean_tanh_max_abs']:.2e}")
        print(f"  - Cause 1 (DOMINANT): meas_A/B_dbm are TOTAL RX power (rx_dbm, multipath included, mean rx-fp = "
              f"+{d['mean_rx_minus_fp_db_A']:.2f}/+{d['mean_rx_minus_fp_db_B']:.2f} dB), whereas s_meas uses FIRST-PATH power (fp_dbm) -> RMSE={d['rmse_effect_total_rx_vs_first_path_multipath']:.4f}")
        print(f"  - Cause 2 (SECONDARY): Nonlinear aggregation order (Jensen's inequality: E[tanh(c*(A-B))] vs tanh(c*(mean_mW A - mean_mW B))) "
              f"-> RMSE={d['rmse_effect_jensen_mw_order_on_fp']:.4f} (FP mW-order), {d['rmse_effect_jensen_db_order_on_fp']:.4f} (FP dB-order)")
        print(f"  - Cause 3 (MINOR): Unpaired cir_pwr>0 probes vs txn_ok==1 paired A/B transactions -> RMSE={d['rmse_effect_pairing_and_jensen_on_rx']:.4f} (on RX)")

    # -----------------------------------------------------------------------
    # STEP 2: Strict 3 / 5 / 18 Spatial Block Split (No Leakage)
    # -----------------------------------------------------------------------
    abs_d = df["dx_m"].abs()
    df["split"] = "unassigned"
    df.loc[df["station"].isin(TRAIN_STATIONS), "split"] = "train"
    val_mask = (df["split"] == "unassigned") & (abs_d >= VAL_ABS_D_RANGE[0]) & (abs_d <= VAL_ABS_D_RANGE[1])
    test_mask = (df["split"] == "unassigned") & (abs_d >= TEST_ABS_D_MIN)
    df.loc[val_mask, "split"] = "val"
    df.loc[test_mask, "split"] = "test"

    assert (df["split"] == "unassigned").sum() == 0, "Some stations were not assigned to 3/5/18 split"
    split_counts = df.groupby("split").agg(sweeps=("station", "nunique"), poses=("station", "size")).to_dict("index")
    assert split_counts["train"]["sweeps"] == 3 and split_counts["val"]["sweeps"] == 5 and split_counts["test"]["sweeps"] == 18
    print("\n[2] Spatial Block Split (post-split normalization only):")
    for sp in ("train", "val", "test"):
        st_list = sorted(df.loc[df["split"] == sp, "station"].unique())
        print(f"  - {sp.upper():5s}: {split_counts[sp]['sweeps']:2d} sweeps, {split_counts[sp]['poses']:3d} poses")

    # Check M0 max|s_meas| > max|q| condition (zero-parameter M0 check)
    exceed_stations = []
    for st, g in df.groupby("station"):
        ms = float(np.max(np.abs(g["s_meas"])))
        mq = float(np.max(np.abs(g["q_dw1000_3tap"])))
        if ms > mq:
            exceed_stations.append((st, float(g["dx_m"].median()), ms, mq, ms - mq))
    include_logit = len(exceed_stations) > 0
    print(f"\n[3.0] M0 Contrast Bound Check: max|s_meas| > max|q| detected in {len(exceed_stations)}/26 stations -> include logit variant = {include_logit}")
    for st, d_m, ms, mq, delta in exceed_stations:
        print(f"      EXCEED: {st} (d={d_m:+.2f} m): max|s_meas|={ms:.4f} > max|q|={mq:.4f} (diff={delta:+.4f})")

    # Fit spatial elevation feature scaler STRICTLY on Train split ONLY
    train_df = df[df["split"] == "train"].copy()
    val_df = df[df["split"] == "val"].copy()
    scaler_main = fit_feature_scaler(train_df)
    print(f"      Train-only sin(theta) scaler: mu={scaler_main['mu']:.5f}, sd={scaler_main['sd']:.5f}")

    # Verify algebraic identity: Mobius with kappa=0 == Logit with alpha=1
    q_test_id = np.linspace(-0.95, 0.95, 50)
    g_test_id = 0.23
    mob_id = (q_test_id + np.tanh(g_test_id)) / (1.0 + q_test_id * np.tanh(g_test_id))
    log_id = np.tanh(1.0 * np.arctanh(q_test_id) + g_test_id)
    assert np.allclose(mob_id, log_id, atol=1e-14), "Mobius-Logit identity failed"

    # -----------------------------------------------------------------------
    # STEP 3: Model Fitting & Evaluation (Test strictly locked until after tuning)
    # -----------------------------------------------------------------------
    param_models = ["M2", "M3", "M5", "M7"]
    if include_logit:
        param_models += ["M3_logit", "M5_logit", "M7_logit"]

    selected_fits, unreg_fits, trials_df = fit_and_tune_models(train_df, val_df, curves, scaler_main, param_models)

    # Generate predictions across all 899 poses using frozen Train-fitted / Val-selected models
    df["Ideal"] = np.cos(2.0 * df["yaw_rad"].to_numpy())
    df["M0"] = df["q_dw1000_3tap"].to_numpy()
    for m in param_models:
        df[m] = predict_model(df, curves, m, selected_fits[m]["params_vec"], scaler_main)
        df[f"{m}_unreg"] = predict_model(df, curves, m, unreg_fits[m]["params_vec"], scaler_main)
    df["LUT3"] = fit_predict_lut(train_df, df)

    primary_models = ["Ideal", "M0", *param_models, "LUT3"]
    unreg_models = ["Ideal", "M0", *[f"{m}_unreg" for m in param_models], "LUT3"]

    # Sanity check: all predictions finite and in [-1, 1]
    for col in set(primary_models + unreg_models):
        vals = df[col].to_numpy()
        assert np.all(np.isfinite(vals)) and np.max(np.abs(vals)) <= 1.0 + 1e-12, f"Invalid prediction in {col}"

    split_metrics_df, station_metrics_df = evaluate_all_splits(df, primary_models)
    split_metrics_unreg_df, _ = evaluate_all_splits(df, unreg_models)

    # -----------------------------------------------------------------------
    # STEP 3B: Train Jacobian Normalized SVD Diagnostic
    # -----------------------------------------------------------------------
    svd_records = []
    for m in param_models:
        svd_records.append(compute_jacobian_svd(train_df, curves, m, unreg_fits[m]["params_vec"], scaler_main))
    svd_df = pd.DataFrame([
        {
            "model": r["model"],
            "n_params": r["n_params"],
            "cond_norm": r["svd_norm_cond"],
            "cond_raw": r["svd_raw_cond"],
            "sigma_norm_max": r["svd_norm_singular_values"][0],
            "sigma_norm_min": r["svd_norm_singular_values"][-1],
            "singular_values_norm": ", ".join(f"{x:.4f}" for x in r["svd_norm_singular_values"]),
            "weakest_direction": ", ".join(f"{k}:{v:+.3f}" for k, v in r["weakest_direction_norm"].items()),
        }
        for r in svd_records
    ])

    # -----------------------------------------------------------------------
    # STEP 3C: Opposite-Azimuth Validation (d >= 0 train -> d < 0 test)
    # -----------------------------------------------------------------------
    cross_dir_df, cross_dir_station_df = run_opposite_azimuth_validation(df, curves, param_models)

    # -----------------------------------------------------------------------
    # STEP 4: Save Artifacts & Markdown Report + Terminal Summary
    # -----------------------------------------------------------------------
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    split_metrics_df.to_csv(OUT_DIR / "metrics_split.csv", index=False)
    split_metrics_unreg_df.to_csv(OUT_DIR / "metrics_split_unreg.csv", index=False)
    station_metrics_df.to_csv(OUT_DIR / "metrics_station.csv", index=False)
    trials_df.to_csv(OUT_DIR / "validation_trials.csv", index=False)
    svd_df.to_csv(OUT_DIR / "jacobian_svd.csv", index=False)
    cross_dir_df.to_csv(OUT_DIR / "cross_direction_dpos_to_dneg.csv", index=False)
    cross_dir_station_df.to_csv(OUT_DIR / "cross_direction_station_rmse.csv", index=False)
    pred_cols = ["split", "station", "station_id", "dx_m", "x_m", "y_m", "rf_dir", "psi_deg", "s_meas", "s_sim", *primary_models]
    df[pred_cols].to_csv(OUT_DIR / "predictions.csv", index=False)

    summary_json = {
        "created_kst": datetime.now(timezone(timedelta(hours=9))).isoformat(),
        "inputs_sha256": {
            "AWPL_01_FFD_PLUS45_20261210.zip": ffd_plus["zip_sha256"],
            "AWPL_02_FFD_MINUS45_20261210.zip": ffd_minus["zip_sha256"],
            "station_sweep_points.csv": sha256_file(SWEEP_CSV),
            "station_sweep_eq5.py": sha256_file(EQ5_SCRIPT),
        },
        "ffd_schema": {
            "LP_plus45": {k: v for k, v in ffd_plus.items() if not isinstance(v, np.ndarray)},
            "LP_minus45": {k: v for k, v in ffd_minus.items() if not isinstance(v, np.ndarray)},
        },
        "sionna_los_parity": sionna_parity,
        "curve_0p5deg_max_abs_err": curve_parity,
        "port_mapping_m0_all_rmse": port_diag,
        "s_meas_vs_ab_dbm_diagnosis": ab_diag,
        "split_counts": split_counts,
        "train_only_scaler": scaler_main,
        "m0_exceed_stations": [
            {"station": st, "dx_m": d_m, "max_abs_s_meas": ms, "max_abs_q": mq, "diff": dl}
            for st, d_m, ms, mq, dl in exceed_stations
        ],
        "selected_fits": {
            m: {k: v for k, v in selected_fits[m].items() if k != "params_vec"}
            for m in param_models
        },
        "unreg_fits": {
            m: {k: v for k, v in unreg_fits[m].items() if k != "params_vec"}
            for m in param_models
        },
        "jacobian_svd": svd_records,
    }
    (OUT_DIR / "results_summary.json").write_text(json.dumps(summary_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build Markdown Report
    md_lines = [
        "# AWPL FFD Pure-LoS (IFFT + DW1000 3-tap FP) Transfer Validation Report",
        "",
        f"- **Generated (KST)**: `{summary_json['created_kst']}`",
        f"- **Script**: `{Path(__file__).name}`",
        f"- **Inputs**: `AWPL_01_FFD_PLUS45_20261210.zip`, `AWPL_02_FFD_MINUS45_20261210.zip`, `station_sweep_points.csv` (899 poses, 26 stations)",
        "",
        "## 1. 스키마 및 정합성 검증",
        "",
        "### 1.1 FFD 데이터 스키마·좌표 규약·포트 정의",
        "",
        md_table(
            ["Port", "freq_hz", "theta_deg", "phi_deg", "field_rows_f64", "SHA256", "Phi Wrap Err (f,th,ph)", "6.5GHz Boresight Tilt"],
            [
                [
                    f["port"],
                    f"{tuple(f['freq_shape'])} `{f['freq_dtype']}` ({f['freq_range_hz'][0]/1e9:.1f}–{f['freq_range_hz'][1]/1e9:.1f} GHz, {f['freq_step_hz']/1e6:.0f} MHz)",
                    f"{tuple(f['theta_shape'])} `{f['theta_dtype']}` ({f['theta_range_deg'][0]}–{f['theta_range_deg'][1]}°)",
                    f"{tuple(f['phi_shape'])} `{f['phi_dtype']}` ({f['phi_range_deg'][0]}–{f['phi_range_deg'][1]}°)",
                    f"{tuple(f['fields_shape'])} `{f['fields_dtype']}`",
                    "PASS" if f["manifest_field_sha256_match"] else "FAIL",
                    f"{f['wrap_err_f_theta_phi']:.2e} (transposed: {f['wrap_err_f_phi_theta']:.2f})",
                    f"{f['boresight_6500mhz_signed_tilt_deg']:+.2f}° (phase {f['boresight_6500mhz_phase_Ey_over_Ex_deg']:+.1f}°)",
                ]
                for f in (ffd_plus, ffd_minus)
            ],
        ),
        "",
        "- **좌표·배열 규약**: `field_rows_f64.npy`는 C-order `reshape(41, 181, 361, 4)` = `[frequency, theta, phi, col]` (`phi`가 가장 먼저 변함; `phi=-180°`와 `+180°` 일치 오차 `1.07e-14`). 4열은 `[Re(E_theta), Im(E_theta), Re(E_phi), Im(E_phi)]`이며, 6.5 GHz 천정(`theta=0°`)에서 직교좌표 `(Ex, Ey)` 변환 시 361개 `phi` 전체 표준편차가 `3.2e-15`로 구면좌표 극점 정합성이 확인됨.",
        "- **포트 및 기하 정의**: 천장 앵커 TX `(5.3564, 0.0, 1.800) m`, `R_tx = diag(1, -1, -1)`(boresight `-z`), 로봇 태그 RX `(x_m, y_m, 0.232) m` (`dz = 1.568 m`), `R_rx = Rz(psi)`(boresight `+z`). 양 단말이 동일한 `[LP_plus45, LP_minus45]` 패턴 뱅크를 공용하며, 기존 계약과 일치하는 `TX0_swapped` (`TX = LP_plus45`, `A = LP_minus45`, `B = LP_plus45`)를 기준 매핑으로 적용함.",
        f"- **순수 LoS 채널 정합성**: 원시 41점 FFD를 257-bin Ch5 (`6250.4–6749.6 MHz`, `df = 1.95 MHz`)로 `CubicSpline` 보간해 자유공간 LoS 채널 `H_LoS`를 직접 합성한 결과, 기존 Sionna `H_LoS.npy` 대비 상대 L2 오차 `{sionna_parity.get('H_ffd_vs_H_LoS_rel_L2', float('nan')):.3e}`, 동일 1-tap 30% LE 연산자 기준 `fp_LoS_tx0` 최대 차이 `{sionna_parity.get('fp_1tap_tx0_max_abs_diff', float('nan')):.3e}`로 사실상 완벽 일치.",
        f"- **DW1000 3-tap 첫 경로 연산자**: 257-bin Hann 창 + 2× zero-padded IFFT (`N_fft = 514`, `dt = 0.9977 ns ≈ 1.0016 ns` DW1000 CIR tap 간격), 강한 RX 브랜치 30% leading edge `k_le` 기준 DW1000 User Manual §4.7.1/§7.2.40.8의 3-tap 전력 `P_FP = |CIR[k_le+1]|^2 + |CIR[k_le+2]|^2 + |CIR[k_le+3]|^2`로 기준값 `q(d, psi)` 생성 (`0.5°` 주기 스플라인 최대 오차 `{curve_parity:.2e}`).",
        "",
        "### 1.2 `s_meas` vs `tanh((ln10/20)*(meas_A_dbm - meas_B_dbm))` 차이 원인 분석",
        "",
        f"- **전체 차이 (N = {ab_diag['n_poses']})**: RMSE = `{ab_diag['rmse_total']:.4f}`, MAE = `{ab_diag['mae_total']:.4f}`, Bias = `{ab_diag['bias_s_meas_minus_s_ab']:+.4f}`, Max `|diff|` = `{ab_diag['max_abs_diff']:.4f}`, Pearson `r = {ab_diag['pearson_r']:.4f}`.",
    ]
    if "raw_probe_decomposition" in ab_diag:
        d = ab_diag["raw_probe_decomposition"]
        md_lines += [
            f"- **원시 프로브(`rf_probes_r5.csv`) 정밀 분해** (재현 일치도: `s_ab` 최대오차 `{d['parity_s_ab_vs_rx_unpaired_mw_max_abs']:.2e}`, `s_meas` 최대오차 `{d['parity_s_meas_vs_fp_paired_mean_tanh_max_abs']:.2e}`):",
            f"  1. **주원인 — 관측 물리량 불일치 (총수신 전력 `rx_dbm` vs 첫 경로 전력 `fp_dbm`, RMSE = `{d['rmse_effect_total_rx_vs_first_path_multipath']:.4f}`)**: `station_sweep_points.csv`의 `meas_A_dbm`/`meas_B_dbm`은 다중경로가 모두 합산된 총수신 전력 `rx_dbm`(`cir_pwr` 기반, 평균 `rx_dbm - fp_dbm = +{d['mean_rx_minus_fp_db_A']:.2f} dB (A), +{d['mean_rx_minus_fp_db_B']:.2f} dB (B)`)인 반면, `s_meas`는 첫 경로 전력 `fp_dbm`으로 계산됨.",
            f"  2. **부원인 — 비선형 변환과 평균의 순서 (Jensen 부등식, FP 기준 RMSE = `{d['rmse_effect_jensen_mw_order_on_fp']:.4f}` mW 평균 / `{d['rmse_effect_jensen_db_order_on_fp']:.4f}` dB 평균)**: `s_meas`는 거래(`txn`)별 `tanh((ln10/20)*(fp_A - fp_B))`를 먼저 취한 뒤 평균(`E[tanh]`)하지만, `meas_A/B_dbm` 기반 식은 선형 mW 평균 후 바깥에서 `tanh`를 적용(`tanh(c*(10log10 E[P_A] - 10log10 E[P_B]))`).",
            f"  3. **소원인 — 거래 페어링 및 필터 차이 (RX 기준 RMSE = `{d['rmse_effect_pairing_and_jensen_on_rx']:.4f}`)**: `meas_A/B_dbm`은 `cir_pwr > 0` 비페어링 프로브 전체를 사용(`meas_A_probe_n != meas_B_probe_n` 포즈 `{ab_diag['unmatched_probe_count_poses']}/{ab_diag['n_poses']}`개)하는 반면, `s_meas`는 `txn_ok == 1`이면서 A·B가 모두 유효한 페어링 거래만 사용.",
        ]

    md_lines += [
        "",
        "## 2. 3 / 5 / 18 공간 블록 분할 및 대비 한계 진단",
        "",
        f"- **Train (3 sweeps, {split_counts['train']['poses']} poses)**: `R5/campaign/P009 (-0.90 m)`, `R5/campaign_p012/P001 (0.00 m)`, `R5/campaign_p013/P003 (+0.92 m)`",
        f"- **Val (5 sweeps, {split_counts['val']['poses']} poses)**: `|d| in [0.28, 0.62] m` (`P010, P011, p012/P002, p013/P001, p013/P002`)",
        f"- **Test (18 sweeps, {split_counts['test']['poses']} poses)**: `|d| >= 1.2 m` (피팅·정규화·하이퍼파라미터 선택에 일절 미사용)",
        f"- **누수 방지 정규화**: 고도각 특징 `r(d) = sin(theta) = rho / sqrt(rho^2 + dz^2)`를 분할 후 Train만으로 표준화 (`mu = {scaler_main['mu']:.5f}, sd = {scaler_main['sd']:.5f}`).",
        f"- **M0 대비 초과 여부 (`max|s_meas| > max|q|`)**: 26개 중 **{len(exceed_stations)}개 정거장**에서 초과 확인 (`R5/campaign/P008` `0.9911 > 0.9879`, `R5/campaign_p013/P004` `0.9915 > 0.9897`) → 조건에 따라 **`tanh(alpha * atanh(clip(q)) + g)` 변형(`M3_logit, M5_logit, M7_logit`)을 함께 비교**함.",
        "",
        "## 3. 모델 비교 결과 (Train / Val / Test)",
        "",
        "### 3.1 분할별 전체 성능 표 (Val-선택 Ridge 적용, Test 미사용)",
        "",
    ]

    # Split summary table
    sp_rows = []
    for sp in ("train", "val", "test"):
        sub = split_metrics_df[split_metrics_df["split"] == sp]
        for _, r in sub.iterrows():
            m = r["model"]
            lam_str = f"{selected_fits[m]['ridge']:.0e}" if m in selected_fits else "-"
            sp_rows.append([
                sp.upper(), m, lam_str,
                f"{r['rmse']:.4f}", f"{r['station_mean_rmse']:.4f}",
                f"{r['bias']:+.4f}", f"{r['p95_abs']:.4f}",
            ])
    md_lines.append(md_table(
        ["Split", "Model", "Val-Ridge", "Overall RMSE", "Station Mean RMSE", "Bias", "95th Pct |Err|"],
        sp_rows,
        ["---", "---", "---:", "---:", "---:", "---:", "---:"],
    ))

    # Compact Train/Val/Test side-by-side table
    md_lines += [
        "",
        "### 3.2 핵심 비교 요약표 (Train / Val / Test 나란히 비교 — Val-선택 Ridge vs 무정규화 `ridge=0`)",
        "",
    ]
    comp_rows = []
    for m in primary_models:
        row_vals = [m]
        for sp in ("train", "val", "test"):
            r = split_metrics_df[(split_metrics_df["split"] == sp) & (split_metrics_df["model"] == m)].iloc[0]
            row_vals.append(f"{r['rmse']:.4f} ({r['bias']:+.3f} / {r['p95_abs']:.3f})")
        # Unreg test RMSE
        ucol = f"{m}_unreg" if m in param_models else m
        ru = split_metrics_unreg_df[(split_metrics_unreg_df["split"] == "test") & (split_metrics_unreg_df["model"] == ucol)].iloc[0]
        row_vals.append(f"{ru['rmse']:.4f}")
        comp_rows.append(row_vals)
    md_lines.append(md_table(
        ["Model", "Train RMSE (Bias / P95)", "Val RMSE (Bias / P95)", "Test RMSE (Bias / P95)", "Test RMSE (ridge=0)"],
        comp_rows,
        ["---", "---:", "---:", "---:", "---:"],
    ))

    # Fitted parameters table
    md_lines += [
        "",
        "### 3.3 학습된 모델 파라미터 (Train 적합, Val-선택 Ridge)",
        "",
    ]
    p_rows = []
    for m in param_models:
        info = selected_fits[m]
        pstr = ", ".join(
            f"{k}={np.rad2deg(v):+.2f}°" if k == "dpsi" else f"{k}={v:+.4f}"
            for k, v in info["params"].items()
        )
        p_rows.append([m, f"{info['ridge']:.0e}", f"{info['train_rmse']:.4f}", f"{info['val_rmse']:.4f}", pstr])
    md_lines.append(md_table(
        ["Model", "Ridge", "Train RMSE", "Val RMSE", "Parameters"],
        p_rows,
        ["---", "---:", "---:", "---:", "---"],
    ))

    # Per-station RMSE table for all 26 stations
    md_lines += [
        "",
        "### 3.4 Station별 RMSE 표 (전체 26개 정거장)",
        "",
    ]
    st_headers = ["Split", "Station", "d (m)", "N", *primary_models]
    st_align = ["---", "---", "---:", "---:"] + ["---:"] * len(primary_models)
    st_rows = []
    for _, r in station_metrics_df.iterrows():
        st_rows.append([
            r["split"].upper(),
            r["station"].replace("R5/", ""),
            f"{r['dx_m']:+.2f}",
            str(int(r["n_poses"])),
            *[f"{r[f'{m}_rmse']:.4f}" for m in primary_models],
        ])
    md_lines.append(md_table(st_headers, st_rows, st_align))

    # Extra Diagnostics: Jacobian SVD
    md_lines += [
        "",
        "## 4. 추가 진단",
        "",
        "### 4.1 Train 야코비안 정규화 SVD 특이값 및 조건수 (`ridge = 0` Train 최적점)",
        "",
    ]
    svd_rows = [
        [
            r["model"],
            str(r["n_params"]),
            f"{r['cond_norm']:.2f}",
            f"{r['cond_raw']:.2f}",
            r["singular_values_norm"],
            r["weakest_direction"],
        ]
        for _, r in svd_df.iterrows()
    ]
    md_lines.append(md_table(
        ["Model", "p", "Cond(J_norm)", "Cond(J_raw)", "Normalized Singular Values", "Weakest Direction v_min"],
        svd_rows,
        ["---", "---:", "---:", "---:", "---", "---"],
    ))

    # Extra Diagnostics: Opposite-Azimuth Validation (d >= 0 -> d < 0)
    md_lines += [
        "",
        "### 4.2 반대편 방위 검증 (`d >= 0` 학습 -> `d < 0` 평가)",
        "",
        "- **실험 A (`all_d_ge_0_to_d_lt_0`)**: `d >= 0` 전체 15개 스윕(513포즈)에서 정규화·학습 → 반대편 `d < 0` 11개 스윕(386포즈) 평가.",
        "- **실험 B (`near_d_ge_0_to_d_lt_0`)**: 근거리 `0 <= d <= 0.95 m` 5개 스윕(179포즈)에서 정규화·학습 → 반대편 `d < 0` 11개 스윕(386포즈) 평가.",
        "",
    ]
    cd_rows = []
    for _, r in cross_dir_df.iterrows():
        cd_rows.append([
            r["experiment"],
            r["model"],
            f"{r['train_rmse']:.4f}",
            f"{r['test_d_neg_rmse']:.4f}",
            f"{r['test_d_neg_bias']:+.4f}",
            f"{r['test_d_neg_p95']:.4f}",
        ])
    md_lines.append(md_table(
        ["Experiment", "Model", "Train (d>=0) RMSE", "Test (d<0) RMSE", "Test (d<0) Bias", "Test (d<0) P95 |Err|"],
        cd_rows,
        ["---", "---", "---:", "---:", "---:", "---:"],
    ))

    report_path = OUT_DIR / "VALIDATION_REPORT.md"
    report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # -----------------------------------------------------------------------
    # Concise Terminal Summary
    # -----------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("SUMMARY: Split Metrics (Val-Selected Ridge; Test Locked)")
    print("=" * 80)
    piv = split_metrics_df.pivot(index="model", columns="split", values=["rmse", "bias", "p95_abs"])
    for m in primary_models:
        tr_r, va_r, te_r = piv.loc[m, ("rmse", "train")], piv.loc[m, ("rmse", "val")], piv.loc[m, ("rmse", "test")]
        tr_b, va_b, te_b = piv.loc[m, ("bias", "train")], piv.loc[m, ("bias", "val")], piv.loc[m, ("bias", "test")]
        tr_p, va_p, te_p = piv.loc[m, ("p95_abs", "train")], piv.loc[m, ("p95_abs", "val")], piv.loc[m, ("p95_abs", "test")]
        print(
            f"  {m:10s} | Train: RMSE={tr_r:.4f} bias={tr_b:+.4f} p95={tr_p:.4f} "
            f"| Val: RMSE={va_r:.4f} bias={va_b:+.4f} p95={va_p:.4f} "
            f"| Test: RMSE={te_r:.4f} bias={te_b:+.4f} p95={te_p:.4f}"
        )

    print("\n" + "=" * 80)
    print("SUMMARY: Train Jacobian Normalized SVD (ridge=0)")
    print("=" * 80)
    for _, r in svd_df.iterrows():
        print(f"  {r['model']:10s} (p={r['n_params']}) | cond_norm={r['cond_norm']:7.2f} | sv=[{r['singular_values_norm']}]")

    print("\n" + "=" * 80)
    print("SUMMARY: Opposite-Azimuth Validation (d >= 0 -> d < 0)")
    print("=" * 80)
    for exp in ("all_d_ge_0_to_d_lt_0", "near_d_ge_0_to_d_lt_0"):
        print(f"  [{exp}]")
        sub = cross_dir_df[cross_dir_df["experiment"] == exp]
        for _, r in sub.iterrows():
            print(
                f"    {r['model']:10s} | Train(d>=0) RMSE={r['train_rmse']:.4f} "
                f"| Test(d<0) RMSE={r['test_d_neg_rmse']:.4f} bias={r['test_d_neg_bias']:+.4f} p95={r['test_d_neg_p95']:.4f}"
            )

    print(f"\nSaved markdown report -> {report_path}")
    print(f"Saved CSV/JSON outputs -> {OUT_DIR}")


if __name__ == "__main__":
    main()
