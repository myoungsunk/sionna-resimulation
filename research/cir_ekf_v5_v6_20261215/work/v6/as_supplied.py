#!/usr/bin/env python3
"""
CIR Purification v6:
  Addresses the two exact root causes identified across R13 (B, C2) and Blind R30 (6 drives):
    1) JointMP + Bounded LoS (fixes V5_ResMP's tau1=+0.40 saturation & +4-tap sidelobe ghost dipoles
       while eliminating V4/V5_ContTpl's unconstrained early noise spurs < -0.75 taps).
    2) Low-SNR Far Backoff (SNR-Adaptive Wiener regularization + Transaction-level Port-Symmetric
       backoff to PRIMARY in Far/low-SNR, preserving V5_ContTpl's 6/6 Near/Mid purification gain
       without port-asymmetric blending bias or Far low-SNR blowup).
    3) Sweep-Ratio EKF Autocorrelation Scaling (C6_kratio: kappa_s(m) = 7.309 * kappa_sw(m) / kappa_sw(PRIMARY),
       zero drive fitting, eliminating the C6_matched variance overconfidence when sigma_p drops).

Strict Zero-Leakage Protocol:
  - Continuous templates & differential bench self-calibration fitted SOLELY on bench absorber_03.
  - 26-station M5/M4 models, zone variances, kappa_s_sweep, and frozen scale_cir_to_reg fitted SOLELY on R5_sweep.
  - All backoff & adaptive-Wiener parameters are fixed a priori from R5 physics (NO fitting on R13 or R30).
  - Supports R13 (B, C2) and R30 (6 drives, via pre-converted NPZ or CRC32-verified RFB5 ZIP/folder) in one pipeline.

Example (R5 + R13 B/C2 + R30 6 drives):
  python cir_purification_v6.py \
      --cir-dir <folder with absorber_03.npz, R5_sweep.npz, C2.npz, [reflection_02.npz]> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --b-cir-dir <folder with B.npz and B_diag.npz> \
      --r30-rfb5-root <CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip or R30_drive folder> \
      --stage <upstream baseline stage folder> \
      --eq5-archive <AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip> \
      --out-dir ./cir_v6_out
"""
import argparse
import ast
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
    from scipy.optimize import least_squares
except ImportError:
    least_squares = None
try:
    from scipy.stats import wilcoxon as scipy_wilcoxon
except ImportError:
    scipy_wilcoxon = None

# ============================================================
# 0. Frozen Physics-Grounded Hyperparameters (No Drive Tuning)
# ============================================================

METHODS = (
    "PRIMARY",
    "V5_ContTpl_MP",
    "V6_JointMP_BndLoS",
    "V6_JointMP_BndLoS_AdaptW",
    "V6_ContTpl_RXBackoff",
    "V6_JointMP_BndLoS_RXBackoff",
    "V6_JointMP_BndLoS_SNRBackoff",
)
MODELS = ("M5", "M4")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]

L_FFT = 64
PRE_TAP = 16
T3_SLICE = slice(PRE_TAP + 1, PRE_TAP + 4)
CIR_N_TAPS = 992
CIR_BYTES = CIR_N_TAPS * 4

# JointMP + Bounded LoS parameters
LOS_TAU_MIN = -0.75        # Physically valid DW1000 LoS window lower bound (taps)
LOS_TAU_MAX = +0.40        # Physically valid DW1000 LoS window upper bound (taps)
POLE_MERGE_GAP = 0.35      # Minimum separation between distinct MP poles (taps)
CLOSE_POLE_GAP = 1.20      # Mild ridge applied only to sub-1.2-tap multipath poles
CLOSE_POLE_RIDGE = 0.02    # Multipath-only ridge (zero penalty on LoS)
REG_WIENER_FLOOR = 0.03    # High-SNR Wiener floor (identical to v4/v5)
REG_WIENER_CEIL = 0.35     # Low-SNR Wiener ceiling
ADAPT_WIENER_GAMMA = 4.0   # reg(SNR) = clip(4.0 / SNR_3tap_linear, 0.03, 0.35) -> ramps below 21.2 dB

# Symmetric Transaction-Level Far/Low-SNR Backoff parameters (derived from R5 Mid/Far boundary)
RX_BACKOFF_CENTER_DBM = -88.5  # R5 Far p90 = -88.5 dBm, Mid med = -85.5 dBm, Far med = -91.8 dBm
RX_BACKOFF_WIDTH_DB = 1.2      # Smooth transition width (dB): Near~1.0, Mid~0.92, Far~0.06
SNR_BACKOFF_CENTER_DB = 24.0   # Weak-port pre-FP 3-tap SNR transition (R5 P001 med=24.4 dB)
SNR_BACKOFF_WIDTH_DB = 2.5     # Smooth transition width (dB)

# Fixed C6 EKF parameters (validated in continuity ablation)
BOX_OFFSET = {"B": 49.8, "C2": 41.7}
B_LAP_BOUNDARY = 544.2
KAPPA_S_BASE = 7.309
KAPPA_R_SWEEP = 6.98
DYF = np.array([1.0, 1.68, 1.27])
ZONE_DX_KNOTS = np.array([0.40, 1.40, 2.65])
ZONE_DY_KNOTS = np.array([0.075, 0.25, 0.40])
MERGE_GAP_M = 0.05
BASE_DRIVE_COLS_N = 34
EKF_REGIMES = ("C6_matched", "C7_fixed", "C6_kratio")

WIRE = struct.Struct("<IBBHIIII")
MAGIC = b"RFB5"


# ============================================================
# 1. Loaders, Exact recal.py & Direct RFB5 Reader (with cir_pwr=0 guard)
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


def _iter_rfb5_events_with_raw(data: bytes):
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
    if not raw_bytes or len(raw_bytes) < CIR_BYTES:
        return None
    expected_crc = rx.get("cir_crc")
    if expected_crc is not None:
        expected_crc = int(expected_crc) & 0xFFFFFFFF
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
                return np.frombuffer(chunk, dtype="<i2").reshape(CIR_N_TAPS, 2).copy()
    return None


def _read_rfb5_bytes(source_root: Path, rel_paths: list[str]) -> list[tuple[str, bytes]]:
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
                hits = [h for h in source_root.rglob(Path(rp).name) if h.as_posix().endswith(rp)]
                if not hits:
                    raise FileNotFoundError(f"Could not find {rp} under {source_root}")
                p = hits[0]
            out.append((str(p), p.read_bytes()))
    return out


def discover_r30_rfb5_pieces(rfb5_root: Path) -> dict[str, list[str]]:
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
    def _piece_key(path_s: str):
        mp = re.search(r"piece_(\d+)", path_s)
        return (1, int(mp.group(1)), path_s) if mp else (0, 0, path_s)
    return {k: sorted(v, key=_piece_key) for k, v in sorted(grouped.items())}


def load_drive_from_rfb5(run_id: str, rfb5_blobs: list[tuple[str, bytes]], params: dict) -> tuple[dict, dict]:
    """Decode multi-piece tag_raw.rfb5 with strict CRC32 check and cir_pwr==0 NaN guard."""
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

    crc_verified = 0
    for i, txn in enumerate(txns_sorted):
        ev, raw = events_by_txn[txn]
        txn_arr[i] = txn
        begin_us[i] = int(ev.get("begin_us", -1))
        ports_rx = {"A": [], "B": []}
        seq_cir = 0
        for rx in ev.get("rx", []):
            ptype = str(rx.get("type", ""))[:1]
            if ptype in ("A", "B") and rx.get("received"):
                iq = _extract_iq_from_raw(rx, raw, seq_cir)
                if iq is not None:
                    seq_cir += 1
                    crc_verified += 1
                ports_rx[ptype].append((rx, iq))
        if not (ports_rx["A"] and ports_rx["B"]):
            continue
        slots = [ports_rx["A"][0], ports_rx["B"][0]]
        if len(ports_rx["A"]) >= 2:
            slots.append(ports_rx["A"][1]); repeat_port[i] = 0
        elif len(ports_rx["B"]) >= 2:
            slots.append(ports_rx["B"][1]); repeat_port[i] = 1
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
                        arr_f[i, si] = int(rx[key_f]); break
            if rx.get("fp_dbm_uncorrected") is not None:
                fp_unc[i, si] = float(rx["fp_dbm_uncorrected"])
            else:
                e_fp = float(f1[i, si]) ** 2 + float(f2[i, si]) ** 2 + float(f3[i, si]) ** 2
                if e_fp > 0.0 and rxpacc[i, si] > 0:
                    fp_unc[i, si] = 10.0 * math.log10(e_fp / (float(rxpacc[i, si]) ** 2)) - 113.77
            # Guard cir_pwr <= 0 -> leave rx_unc as NaN (no log10(0) crash on interrupted frames!)
            if rx.get("rx_dbm_uncorrected") is not None and math.isfinite(float(rx["rx_dbm_uncorrected"])):
                rx_unc[i, si] = float(rx["rx_dbm_uncorrected"])
            elif rx.get("cir_pwr") is not None and float(rx["cir_pwr"]) > 0.0 and rxpacc[i, si] > 0:
                rx_unc[i, si] = 10.0 * math.log10((float(rx["cir_pwr"]) * 131072.0) / (float(rxpacc[i, si]) ** 2)) - 113.77
            if iq is not None:
                has_cir[i, si] = True
                c_val = iq[:, 0].astype(np.float32) + 1j * iq[:, 1].astype(np.float32)
                if si < 2:
                    cir_c[i, si, :] = c_val
                else:
                    rep_c[i, :] = c_val

        req_slots = [0, 1] + ([2] if repeat_port[i] in (0, 1) else [])
        if (ev.get("ok") is True) and all(np.isfinite(fp_unc[i, s]) and np.isfinite(rx_unc[i, s]) and has_cir[i, s] for s in req_slots):
            primary_used[i] = True

    if crc_verified == 0:
        raise ValueError(f"{run_id}: decoded 0 CRC-verified CIR probes from RFB5")

    fp_prim = fp_unc + rx_corr_db_recal(rx_unc, params)
    mw = np.where(has_cir & np.isfinite(fp_prim), np.power(10.0, fp_prim / 10.0), np.nan)
    a_mw = np.where((repeat_port == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
    b_mw = np.where((repeat_port == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
    s_primary = np.where(primary_used, np.round((a_mw - b_mw) / (a_mw + b_mw), 5), np.nan)

    x = {"frame_id": np.arange(N, dtype=np.int64), "txn": txn_arr, "begin_us": begin_us,
         "cir": cir_c, "repeat_cir": rep_c, "has_cir": has_cir, "fp_index": fp_index, "repeat_port": repeat_port}
    d = {"frame_id": np.arange(N, dtype=np.int64), "rxpacc": rxpacc, "f1": f1, "f2": f2, "f3": f3,
         "fp_dbm_uncorrected": fp_unc, "rx_dbm_uncorrected": rx_unc, "fp_primary_dbm": fp_prim,
         "primary_used": primary_used, "s_PRIMARY": s_primary}
    return x, d


# ============================================================
# 2. Fractional Alignment, Pre-FP SNR Estimator & Continuous Template
# ============================================================

def extract_aligned_64_and_snr_batch(cir_arr: np.ndarray, fp_arr: np.ndarray, valid_mask: np.ndarray,
                                     L: int = L_FFT, pre: int = PRE_TAP) -> tuple[np.ndarray, np.ndarray]:
    """
    Vectorized fractional alignment [M, 992] -> [M, 64] PLUS instantaneous pre-FP 3-tap SNR (linear)
    measured from taps [f0-50 : f0-10] strictly preceding the first path.
    """
    M = cir_arr.shape[0]
    out_seg = np.zeros((M, L), dtype=np.complex128)
    out_snr = np.full(M, np.nan, dtype=np.float64)
    idx_m = np.where(valid_mask)[0]
    if len(idx_m) == 0:
        return out_seg, out_snr

    fp_v = fp_arr[idx_m]
    f0 = np.floor(fp_v).astype(np.int64)
    frac = fp_v - f0
    ok = (f0 - pre >= 0) & (f0 - pre + L <= cir_arr.shape[1])
    idx_m, f0, frac = idx_m[ok], f0[ok], frac[ok]
    if len(idx_m) == 0:
        return out_seg, out_snr

    taps = (f0 - pre)[:, None] + np.arange(L)[None, :]
    segs = cir_arr[idx_m[:, None], taps].astype(np.complex128)
    freqs = np.fft.fftfreq(L)
    phase = np.exp(1j * 2.0 * np.pi * frac[:, None] * freqs[None, :])
    out_seg[idx_m] = np.fft.ifft(np.fft.fft(segs, axis=1) * phase, axis=1)

    # Pre-FP 40-tap noise variance [f0-50 .. f0-11] (guarded for low f0)
    n_start = np.maximum(0, f0 - 50)
    taps_n = n_start[:, None] + np.arange(40)[None, :]
    noise_segs = cir_arr[idx_m[:, None], taps_n].astype(np.complex128)
    noise_var = np.mean(np.abs(noise_segs) ** 2, axis=1)
    # Unshifted integer 3-tap signal energy [f0+1 .. f0+3]
    taps_s = (f0 + 1)[:, None] + np.arange(3)[None, :]
    sig_e3 = np.sum(np.abs(cir_arr[idx_m[:, None], taps_s].astype(np.complex128)) ** 2, axis=1)
    out_snr[idx_m] = sig_e3 / np.maximum(3.0 * noise_var, 1e-12)
    return out_seg, out_snr


def build_continuous_absorber_templates(x_abs: dict, d_abs: dict,
                                        L: int = L_FFT, pre: int = PRE_TAP) -> dict:
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp, rx = x_abs["has_cir"], x_abs["fp_index"], d_abs["rx_dbm_uncorrected"]
    core = slice(pre - 2, pre + 7)
    segs_all, rx_all = [], []
    for slot in range(3):
        m = has[:, slot] & np.isfinite(fp[:, slot]) & np.isfinite(rx[:, slot])
        al, _ = extract_aligned_64_and_snr_batch(c3[:, slot, :], fp[:, slot], m, L=L, pre=pre)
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

    return {
        "L": L, "pre": pre, "edges": edges, "rx_centers": rx_centers,
        "tpl_bins": tpl_bins, "G_bins_pb": G_bins_full[:, pb_idx],
        "pb_idx": pb_idx, "k_rel": k_rel, "h_idx": h_idx,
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


# ============================================================
# 3. Core v6 Purifiers: Shared Joint SVD -> Unconstrained vs Bounded LoS + Adaptive Wiener
# ============================================================

def batched_joint_mp_v6(segs: np.ndarray, rx_vals: np.ndarray, snr_lin: np.ndarray,
                        tpl_model: dict, valid_mask: np.ndarray,
                        adaptive_wiener: bool = False,
                        sv_rel: float = 0.12, m_max: int = 4,
                        batch_size: int = 2048) -> tuple[np.ndarray, np.ndarray, dict]:
    """
    Runs Continuous-Template Joint FB Matrix Pencil on Y_pb, returning BOTH:
      - e_uncon [M]: V5_ContTpl_MP unconstrained earliest significant pole (dt >= -2.0)
      - e_bnd   [M]: V6_JointMP_BndLoS (pole inside [-0.75, +0.40], drops pre-LoS noise spurs < -0.75,
                     inserts pinned tau1=0.0 + causal post-LoS poles if none lands in LoS window,
                     mild ridge=0.02 only on sub-1.2-tap multipath poles).
    When adaptive_wiener=True, replaces fixed reg=0.03 with clip(4.0 / snr_lin, 0.03, 0.35).
    """
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]

    e_uncon = np.full(M_tot, np.nan, dtype=np.float64)
    e_bnd = np.full(M_tot, np.nan, dtype=np.float64)
    n_in_los = 0
    n_pinned_fallback = 0
    n_dropped_pre_spurs = 0
    n_total_ok = 0
    reg_used_list = []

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

        if adaptive_wiener:
            s_c = np.where(np.isfinite(snr_lin[chunk]) & (snr_lin[chunk] > 0.1), snr_lin[chunk], 100.0)
            reg_vec = np.clip(ADAPT_WIENER_GAMMA / s_c, REG_WIENER_FLOOR, REG_WIENER_CEIL)[:, None]
        else:
            reg_vec = np.full((B, 1), REG_WIENER_FLOOR, dtype=np.float64)
        reg_used_list.append(reg_vec[:, 0])

        H_hat = Y_pb * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg_vec * g_max2)
        Yh = H_hat[:, h_idx]
        Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
        _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
        M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_max)
        e_fb = np.sum(np.abs(seg_c[:, T3_SLICE]) ** 2, axis=1)

        for bi in range(B):
            gi = chunk[bi]
            try:
                Mk = int(M_arr[bi])
                W = vh_b[bi, :Mk, :].T
                z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                dt = (-np.angle(z) / (2.0 * np.pi)) * L
                keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
                if not np.any(keep):
                    e_uncon[gi] = e_bnd[gi] = float(e_fb[bi])
                    continue
                dt_k = np.sort(dt[keep])
                merged = [dt_k[0]]
                for dk in dt_k[1:]:
                    if dk - merged[-1] >= POLE_MERGE_GAP:
                        merged.append(dk)
                dt_k = np.array(merged)

                # --- Mode 1: Unconstrained (V5_ContTpl_MP exact logic) ---
                D_all = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_k[None, :] / L)
                coef_u, _, _, _ = np.linalg.lstsq(D_all, Y_pb[bi], rcond=None)
                amp_u = np.abs(coef_u)
                sig_u = np.where((amp_u >= 0.25 * amp_u.max()) & (dt_k >= -2.0))[0]
                i0 = sig_u[0] if len(sig_u) else int(np.argmin(np.abs(dt_k)))
                e_uncon[gi] = float(amp_u[i0] ** 2)

                # --- Mode 2: JointMP + Bounded LoS ---
                n_total_ok += 1
                if np.any(dt_k < LOS_TAU_MIN):
                    n_dropped_pre_spurs += 1
                in_los = np.where((dt_k >= LOS_TAU_MIN) & (dt_k <= LOS_TAU_MAX))[0]
                if len(in_los) > 0:
                    n_in_los += 1
                    j_los = in_los[int(np.argmin(np.abs(dt_k[in_los])))]
                    t1 = float(dt_k[j_los])
                    mp_poles = dt_k[dt_k >= t1 + POLE_MERGE_GAP]
                else:
                    n_pinned_fallback += 1
                    t1 = 0.0
                    mp_poles = dt_k[dt_k >= 0.60]

                all_poles = np.r_[t1, mp_poles]
                D_b = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * all_poles[None, :] / L)
                Gram = D_b.conj().T @ D_b
                g00 = float(np.real(Gram[0, 0]))
                for j in range(1, Gram.shape[0]):
                    if (all_poles[j] - t1) < CLOSE_POLE_GAP:
                        Gram[j, j] += CLOSE_POLE_RIDGE * g00
                coef_b = np.linalg.solve(Gram, D_b.conj().T @ Y_pb[bi])
                e_bnd[gi] = float(abs(coef_b[0]) ** 2)
            except Exception:
                e_uncon[gi] = e_bnd[gi] = float(e_fb[bi])

    reg_all = np.concatenate(reg_used_list) if reg_used_list else np.array([REG_WIENER_FLOOR])
    diag = {
        "n_ok": n_total_ok,
        "in_los_window_pct": round(100.0 * n_in_los / max(n_total_ok, 1), 2),
        "pinned_fallback_pct": round(100.0 * n_pinned_fallback / max(n_total_ok, 1), 2),
        "dropped_pre_spur_pct": round(100.0 * n_dropped_pre_spurs / max(n_total_ok, 1), 2),
        "reg_p50_p90": [round(float(v), 4) for v in np.percentile(reg_all, [50, 90])],
    }
    return e_uncon, e_bnd, diag


# ============================================================
# 4. Differential Bench Self-Calibration (absorber_03 only)
# ============================================================

def fit_differential_selfcal(rx_abs: np.ndarray, fp_reg_unc: np.ndarray, fp_pur_unc: np.ndarray,
                             valid_mask: np.ndarray, n_knots: int = 8) -> dict:
    m = valid_mask & np.isfinite(rx_abs) & np.isfinite(fp_reg_unc) & np.isfinite(fp_pur_unc)
    r = rx_abs[m]
    diff = fp_pur_unc[m] - fp_reg_unc[m]
    if r.size < 20:
        return {"rx_knots": [-95.0, -80.0], "delta_db": [0.0, 0.0], "n_fit": int(r.size), "span_db": 0.0}
    edges = np.percentile(r, np.linspace(0.0, 100.0, n_knots + 1))
    kx_l, ky_l = [], []
    for i in range(n_knots):
        lo, hi = edges[i], edges[i + 1]
        mb = (r >= lo) & (r <= hi if i == n_knots - 1 else r < hi)
        if np.sum(mb) >= 5:
            kx_l.append(float(np.median(r[mb])))
            ky_l.append(float(np.median(diff[mb])))
    order = np.argsort(kx_l)
    kx, ky = np.array(kx_l)[order], np.array(ky_l)[order]
    ux, uy = [float(kx[0])], [[float(ky[0])]]
    for xi, yi in zip(kx[1:], ky[1:]):
        if xi - ux[-1] < 0.05:
            uy[-1].append(float(yi))
        else:
            ux.append(float(xi)); uy.append([float(yi)])
    ky_f = [float(np.mean(v)) for v in uy]
    return {
        "rx_knots": [round(v, 4) for v in ux],
        "delta_db": [round(v, 5) for v in ky_f],
        "n_fit": int(r.size),
        "span_db": round(float(max(ky_f) - min(ky_f)), 4),
    }


def apply_differential_selfcal(rx_vals: np.ndarray, selfcal: dict) -> np.ndarray:
    kx = np.asarray(selfcal["rx_knots"], dtype=np.float64)
    ky = np.asarray(selfcal["delta_db"], dtype=np.float64)
    out = np.zeros_like(rx_vals, dtype=np.float64)
    m = np.isfinite(rx_vals)
    if np.any(m):
        out[m] = np.interp(rx_vals[m], kx, ky)
    return out


def _compute_int3_scale(c3: np.ndarray, use_idx: np.ndarray, fp_u: np.ndarray,
                        valid_p: np.ndarray, d: dict) -> float:
    e_reg = (d["f1"][use_idx].astype(float) ** 2 +
             d["f2"][use_idx].astype(float) ** 2 +
             d["f3"][use_idx].astype(float) ** 2)
    e3_int = np.zeros_like(e_reg)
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
    return float(np.median(e3_int[sc_m] / e_reg[sc_m])) if np.any(sc_m) else 1.0


def fit_bench_selfcals_v6(x_abs: dict, d_abs: dict, diag_dir: Path,
                          tpl_model: dict, params: dict) -> tuple[dict, dict]:
    n_abs = len(x_abs["frame_id"])
    use_idx = np.arange(n_abs, dtype=np.int64)
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp = x_abs["has_cir"], x_abs["fp_index"]
    rxp = d_abs["rxpacc"].astype(np.float64)
    rx_u = d_abs["rx_dbm_uncorrected"].astype(np.float64)
    fp_reg_u = d_abs["fp_dbm_uncorrected"].astype(np.float64)
    corr_prim = rx_corr_db_recal(rx_u, params)
    valid_p = has & np.isfinite(fp) & (rxp > 0) & np.isfinite(rx_u)

    segs = np.zeros((n_abs, 3, L_FFT), dtype=np.complex128)
    snrs = np.full((n_abs, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        segs[:, slot, :], snrs[:, slot] = extract_aligned_64_and_snr_batch(c3[:, slot, :], fp[:, slot], valid_p[:, slot])
    scale_abs = _compute_int3_scale(c3, use_idx, fp, valid_p, d_abs)

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_abs, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_abs, 1e-12) / (rxp[m] ** 2)) - 113.77
        return out

    f_segs = segs.reshape(-1, L_FFT); f_rx = rx_u.reshape(-1); f_snr = snrs.reshape(-1); f_val = valid_p.reshape(-1)
    e_v5, e_bnd, diag_f = batched_joint_mp_v6(f_segs, f_rx, f_snr, tpl_model, f_val, adaptive_wiener=False)
    _, e_adp, diag_a = batched_joint_mp_v6(f_segs, f_rx, f_snr, tpl_model, f_val, adaptive_wiener=True)

    unc_v5 = _e_to_unc(e_v5.reshape(n_abs, 3))
    unc_bnd = _e_to_unc(e_bnd.reshape(n_abs, 3))
    unc_adp = _e_to_unc(e_adp.reshape(n_abs, 3))

    selfcals = {
        "V5_ContTpl_MP":            fit_differential_selfcal(rx_u, fp_reg_u, unc_v5, valid_p),
        "V6_JointMP_BndLoS":        fit_differential_selfcal(rx_u, fp_reg_u, unc_bnd, valid_p),
        "V6_JointMP_BndLoS_AdaptW": fit_differential_selfcal(rx_u, fp_reg_u, unc_adp, valid_p),
    }

    # Check absorber_03 P0..P8 linearity
    dbm_prim = fp_reg_u + corr_prim
    dbm_v5 = unc_v5 + corr_prim - apply_differential_selfcal(rx_u, selfcals["V5_ContTpl_MP"])
    dbm_bnd = unc_bnd + corr_prim - apply_differential_selfcal(rx_u, selfcals["V6_JointMP_BndLoS"])
    dbm_adp = unc_adp + corr_prim - apply_differential_selfcal(rx_u, selfcals["V6_JointMP_BndLoS_AdaptW"])

    bench_rep = {"scale_abs": round(scale_abs, 6), "diag_fixedW": diag_f, "diag_adaptW": diag_a, "selfcals": selfcals}
    bs_path = diag_dir / "bench_sessions.csv"
    if bs_path.is_file():
        bs = pd.read_csv(bs_path)
        src_to_P = bs[bs["dataset"] == "absorber_03"].set_index("source_id")["tx_level"].to_dict()
        P_row = np.array([src_to_P.get(int(s), -1) for s in x_abs["source_id"]])
        ctrl = x_abs["ctrl"]
        lin_chk = {}
        for mname, dmat in (("PRIMARY", dbm_prim), ("V5_ContTpl_MP", dbm_v5),
                            ("V6_JointMP_BndLoS", dbm_bnd), ("V6_JointMP_BndLoS_AdaptW", dbm_adp)):
            recs = []
            for slot in range(3):
                m = valid_p[:, slot] & (P_row >= 0) & np.isfinite(dmat[:, slot])
                recs.append(pd.DataFrame({"P": P_row[m], "port": np.where(ctrl[m, slot] == 1, "A", "B"), "val": dmat[m, slot]}))
            df_m = pd.concat(recs).groupby(["P", "port"])["val"].median().unstack("port")
            if {"A", "B"}.issubset(df_m.columns) and len(df_m) >= 3:
                Pn = df_m.index.to_numpy(float)
                D = (df_m["A"] - df_m["B"]).to_numpy(float)
                rA = df_m["A"].to_numpy(float) - (np.mean(df_m["A"].to_numpy(float) + 2.0 * Pn) - 2.0 * Pn)
                rB = df_m["B"].to_numpy(float) - (np.mean(df_m["B"].to_numpy(float) + 2.0 * Pn) - 2.0 * Pn)
                lin_chk[mname] = {
                    "D_AB_mean_db": round(float(np.mean(D)), 3),
                    "D_AB_std_db": round(float(np.std(D)), 4),
                    "tx2db_linearity_rms_db": round(float(np.sqrt(np.mean(np.r_[rA, rB] ** 2))), 4),
                }
        bench_rep["absorber_P0_P8_linearity"] = lin_chk
    return selfcals, bench_rep


def extract_7_methods_v6(x: dict, d: dict, use_idx: np.ndarray, tpl_model: dict,
                         selfcals: dict, params: dict, frozen_scale: float | None = None) -> tuple[dict[str, np.ndarray], dict]:
    """
    Extract calibrated per-probe dBm [N_use, 3] for all 7 v6 methods with port-symmetric Far/Low-SNR backoff.
    """
    n_use = len(use_idx)
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has_u = x["has_cir"][use_idx]
    fp_u = x["fp_index"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    rxp_u = d["rxpacc"][use_idx].astype(np.float64)
    rx_u = d["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db_recal(rx_u, params)
    valid_p = has_u & np.isfinite(fp_u) & (rxp_u > 0)

    segs_u = np.zeros((n_use, 3, L_FFT), dtype=np.complex128)
    snrs_u = np.full((n_use, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        segs_u[:, slot, :], snrs_u[:, slot] = extract_aligned_64_and_snr_batch(
            c3[use_idx, slot, :], fp_u[:, slot], valid_p[:, slot]
        )

    emp_scale = _compute_int3_scale(c3, use_idx, fp_u, valid_p, d)
    scale_use = float(frozen_scale) if (frozen_scale is not None and np.isfinite(frozen_scale)) else emp_scale

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_use, 1e-12) / (rxp_u[m] ** 2)) - 113.77
        return out

    f_segs = segs_u.reshape(-1, L_FFT)
    f_rx = rx_u.reshape(-1)
    f_snr = snrs_u.reshape(-1)
    f_val = valid_p.reshape(-1)

    t0 = time.time()
    e_v5, e_bnd, diag_fixedW = batched_joint_mp_v6(f_segs, f_rx, f_snr, tpl_model, f_val, adaptive_wiener=False)
    t_fix = time.time() - t0

    t0 = time.time()
    _, e_adp, diag_adaptW = batched_joint_mp_v6(f_segs, f_rx, f_snr, tpl_model, f_val, adaptive_wiener=True)
    t_adp = time.time() - t0

    dbm_prim = d["fp_primary_dbm"][use_idx].astype(np.float64) if "fp_primary_dbm" in d else (
        d["fp_dbm_uncorrected"][use_idx].astype(np.float64) + corr_u
    )
    dbm_v5 = _e_to_unc(e_v5.reshape(n_use, 3)) + corr_u - apply_differential_selfcal(rx_u, selfcals["V5_ContTpl_MP"])
    dbm_bnd = _e_to_unc(e_bnd.reshape(n_use, 3)) + corr_u - apply_differential_selfcal(rx_u, selfcals["V6_JointMP_BndLoS"])
    dbm_adp = _e_to_unc(e_adp.reshape(n_use, 3)) + corr_u - apply_differential_selfcal(rx_u, selfcals["V6_JointMP_BndLoS_AdaptW"])

    # --- Transaction-Level Port-Symmetric Backoff Weights [N_use, 1] ---
    # 1) Pair-mean RX backoff: identical weight w_rx applied to ALL 3 probes in the transaction!
    rx_A = np.where((rep_u == 0) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 0] + rx_u[:, 2]), rx_u[:, 0])
    rx_B = np.where((rep_u == 1) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 1] + rx_u[:, 2]), rx_u[:, 1])
    rx_pair = 0.5 * (rx_A + rx_B)
    w_rx_txn = 1.0 / (1.0 + np.exp(-np.clip((rx_pair - RX_BACKOFF_CENTER_DBM) / RX_BACKOFF_WIDTH_DB, -40.0, 40.0)))
    w_rx_txn = np.where(np.isfinite(w_rx_txn), w_rx_txn, 0.0)[:, None]

    # 2) Weak-port pre-FP CIR 3-tap SNR backoff: identical weight w_snr applied to ALL 3 probes in the transaction!
    snr_db = 10.0 * np.log10(np.maximum(snrs_u, 1e-3))
    snr_A = np.where((rep_u == 0) & np.isfinite(snr_db[:, 2]), 0.5 * (snr_db[:, 0] + snr_db[:, 2]), snr_db[:, 0])
    snr_B = np.where((rep_u == 1) & np.isfinite(snr_db[:, 2]), 0.5 * (snr_db[:, 1] + snr_db[:, 2]), snr_db[:, 1])
    snr_min = np.fmin(snr_A, snr_B)
    w_snr_txn = 1.0 / (1.0 + np.exp(-np.clip((snr_min - SNR_BACKOFF_CENTER_DB) / SNR_BACKOFF_WIDTH_DB, -40.0, 40.0)))
    w_snr_txn = np.where(np.isfinite(w_snr_txn), w_snr_txn, 0.0)[:, None]

    dbm_v5_rxb = w_rx_txn * dbm_v5 + (1.0 - w_rx_txn) * dbm_prim
    dbm_adp_rxb = w_rx_txn * dbm_adp + (1.0 - w_rx_txn) * dbm_prim
    dbm_adp_snrb = w_snr_txn * dbm_adp + (1.0 - w_snr_txn) * dbm_prim

    snr_v = snr_min[np.isfinite(snr_min)]
    stats = {
        "n_txns": int(n_use),
        "n_probes_valid": int(valid_p.sum()),
        "scale_used": round(scale_use, 6),
        "scale_empirical_diag": round(emp_scale, 6),
        "t_fixedW_s": round(t_fix, 2),
        "t_adaptW_s": round(t_adp, 2),
        "snr_min_p10_50_90_db": [round(float(v), 2) for v in np.percentile(snr_v, [10, 50, 90])] if snr_v.size else None,
        "mean_w_rx_mp": round(float(np.mean(w_rx_txn)), 4),
        "mean_w_snr_mp": round(float(np.mean(w_snr_txn)), 4),
        "diag_fixedW": diag_fixedW,
        "diag_adaptW": diag_adaptW,
    }
    return {
        "PRIMARY": dbm_prim,
        "V5_ContTpl_MP": dbm_v5,
        "V6_JointMP_BndLoS": dbm_bnd,
        "V6_JointMP_BndLoS_AdaptW": dbm_adp,
        "V6_ContTpl_RXBackoff": dbm_v5_rxb,
        "V6_JointMP_BndLoS_RXBackoff": dbm_adp_rxb,
        "V6_JointMP_BndLoS_SNRBackoff": dbm_adp_snrb,
    }, stats


# ============================================================
# 5. 26-Station R5 Fitting & LOSO (Exact Upstream Parity)
# ============================================================

def free_fit(psi_rad: np.ndarray, s_vals: np.ndarray) -> tuple[np.ndarray, float]:
    X = np.column_stack([np.ones(len(psi_rad)), np.cos(2.0 * psi_rad), np.sin(2.0 * psi_rad)])
    coef = np.linalg.lstsq(X, s_vals, rcond=None)[0]
    return coef, float(np.arctan2(coef[2], coef[1]) / 2.0)


def load_eq5_fitter(eq5_archive: Path | None):
    if eq5_archive is not None and eq5_archive.is_file() and least_squares is not None:
        with zipfile.ZipFile(eq5_archive) as zf:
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
                continue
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
# 6. Fixed C6/C7/C6_kratio EKF Replay & Pooled Verdict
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
        raise ValueError("Unexpected run_ekf5f return line")
    src_mod = src_mod.replace(old_ret, new_ret, 1)

    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(src_mod, "<v6 C6 run_ekf5f>", "exec"), ns)
    return ns["run_ekf5f"]


def match_stage_run_id(run_id: str, starts_df: pd.DataFrame, manifest_entry: dict | None = None) -> str | None:
    if manifest_entry and manifest_entry.get("stage_run"):
        cand = str(manifest_entry["stage_run"])
        if cand in starts_df.index:
            return cand
    idx_list = [str(k) for k in starts_df.index]
    norm = run_id.lower().replace("_rf", "")
    for k in idx_list:
        if k.lower() == norm or k.lower() == run_id.lower():
            return k
    short_tok = norm.replace("r30_", "")
    for k in idx_list:
        kl = k.lower()
        if kl == short_tok or short_tok in kl or kl in short_tok:
            return k
    return None


def find_base_txn_csv(run_id: str, stage_run: str | None, stage: Path | None,
                      extra_csv_dir: Path | None, manifest_entry: dict | None) -> Path | None:
    if manifest_entry and manifest_entry.get("base_csv"):
        p = Path(manifest_entry["base_csv"])
        if p.is_file():
            return p
    roots = [d for d in (extra_csv_dir,
                         stage / "inputs" / "ekf_export" if stage else None,
                         stage / "short_inputs" / "ekf_export" if stage else None,
                         stage / "short_inputs" if stage else None) if d and d.is_dir()]
    stems = [run_id, run_id.replace("r30_", "")]
    if stage_run:
        stems = [stage_run] + stems
    for root in roots:
        for st in stems:
            for pat in (f"rf_txn_{st}.csv", f"rf_txn_{st}_recal.csv", f"{st}.csv"):
                p = root / pat
                if p.is_file():
                    return p
        for st in stems:
            hits = list(root.rglob(f"rf_txn_{st}.csv"))
            if hits:
                return hits[0]
    return None


def export_drive_v6_csv(run_id: str, x: dict, d: dict, tpl_model: dict, selfcals: dict,
                        params: dict, frozen_scale: float, base_csv: Path | None, out_dir: Path) -> dict:
    use_idx = np.where(d["primary_used"].astype(bool))[0]
    has_u = x["has_cir"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    txn_u = x["txn"][use_idx].astype(np.int64)
    beg_u = x["begin_us"][use_idx].astype(np.int64)
    s_prim_ref = d["s_PRIMARY"][use_idx].astype(np.float64)

    dbm_map, ext_stats = extract_7_methods_v6(x, d, use_idx, tpl_model, selfcals, params, frozen_scale=frozen_scale)

    def _drive_agg(mat: np.ndarray) -> np.ndarray:
        mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
        a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return np.round((a - b) / (a + b), 5)

    s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
    prim_err = float(np.nanmax(np.abs(s_vecs["PRIMARY"] - s_prim_ref))) if len(use_idx) else None

    out_csv_path = out_dir / f"rf_txn_{run_id}_v6.csv"
    if base_csv is not None and base_csv.is_file():
        base_df = pd.read_csv(base_csv)
        out_df = base_df.iloc[:, :min(BASE_DRIVE_COLS_N, len(base_df.columns))].copy()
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
        stand = pd.DataFrame({"txn": txn_u, "begin_us": beg_u, **{f"s_{m}": s_vecs[m] for m in METHODS}})
        stand["s_common_valid"] = np.all([np.isfinite(s_vecs[m]) for m in METHODS], axis=0)
        n_joined = int(stand["s_common_valid"].sum())
        stand.to_csv(out_csv_path, index=False)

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
    return {
        "out_csv": str(out_csv_path),
        "extraction": {**ext_stats, "primary_txn_repro_max_err": prim_err, "common_valid_rows": n_joined},
        "pre_ekf_diagnostics": pre_diag,
    }


def evaluate_group_verdict(seed_df: pd.DataFrame, summ_df: pd.DataFrame, runs_subset: list[str], basis: str = "R2") -> dict:
    out = {}
    for reg in EKF_REGIMES:
        sub_s = summ_df[(summ_df["regime"] == reg) & (summ_df["model"] == "M5") &
                        (summ_df["basis"] == basis) & (summ_df["segment"] == "full") &
                        (summ_df["run"].isin(runs_subset))]
        sub_p = seed_df[(seed_df["regime"] == reg) & (seed_df["model"] == "M5") &
                        (seed_df["basis"] == basis) & (seed_df["run"].isin(runs_subset))]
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
            nh = nxy = nboth = 0
            for r in runs:
                hp0, xyp0 = float(p_summ.loc[r, "head_rmse_med_deg"]), float(p_summ.loc[r, "xy_rmse_med_cm"])
                hm, xym = float(ms.loc[r, "head_rmse_med_deg"]), float(ms.loc[r, "xy_rmse_med_cm"])
                gp = (hp0 - hm) / hp0 * 100.0
                xp = (xyp0 - xym) / xyp0 * 100.0
                dh_pcts.append(gp); dxy_pcts.append(xp)
                if hm < hp0: nh += 1
                if xym < xyp0: nxy += 1
                if hm < hp0 and xym < xyp0: nboth += 1
                per_run[r] = {"head_med": round(hm, 3), "dh_pct": round(gp, 2),
                              "xy_med": round(xym, 2), "dxy_pct": round(xp, 2),
                              "nees3": round(float(ms.loc[r, "nees3_med"]), 2),
                              "n_gt6": int(ms.loc[r, "n_seeds_last60_gt6"])}
            cidx = p_seed.index.intersection(mp.index)
            dh_all = (mp.loc[cidx, "head_rmse_deg"] - p_seed.loc[cidx, "head_rmse_deg"]).to_numpy(float)
            dxy_all = (mp.loc[cidx, "xy_rmse_cm"] - p_seed.loc[cidx, "xy_rmse_cm"]).to_numpy(float)
            p_h = float(scipy_wilcoxon(dh_all).pvalue) if (scipy_wilcoxon and m != "PRIMARY" and np.any(dh_all != 0)) else None
            p_xy = float(scipy_wilcoxon(dxy_all).pvalue) if (scipy_wilcoxon and m != "PRIMARY" and np.any(dxy_all != 0)) else None
            m_res[m] = {
                "n_runs": len(runs), "runs_head_improved": nh, "runs_xy_improved": nxy, "runs_both_improved": nboth,
                "mean_head_gain_pct": round(float(np.mean(dh_pcts)), 2),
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


def run_s2_and_ekf_v6(stage: Path, out_dir: Path, run_stage_map: dict[str, str],
                      model_df: pd.DataFrame, zone_df: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with TemporaryDirectory(prefix="cir_v6_ekf_", dir=stage.parent) as tmp_dir:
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

        cont_ekf = build_cont_ekf(common_rs)
        coeff = model_df.set_index(["calibration", "station"])
        zone = zone_df.set_index(["calibration", "model", "zone"])

        policies = {}
        kappa_ratio_map = {}
        for model in MODELS:
            kap_prim_sw = float(zone.loc[("PRIMARY", model, "near"), "kappa_s_sweep"])
            for m in METHODS:
                st26 = common_rs.ST.copy(deep=True)
                st26[COEFFICIENTS] = coeff.loc[m].loc[st26.station, COEFFICIENTS].to_numpy(float)
                st22 = merge_26_to_22_stations(st26)
                zsub = zone.loc[(m, model)].loc[list(ZONES)]
                rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
                kap_m_sw = float(zsub["kappa_s_sweep"].iloc[0])
                k_ratio = (KAPPA_S_BASE * (kap_m_sw / kap_prim_sw)) if (np.isfinite(kap_m_sw) and np.isfinite(kap_prim_sw) and kap_prim_sw > 0) else KAPPA_S_BASE
                kappa_ratio_map[m, model] = k_ratio
                policies[m, model] = {
                    "geom26": common_rs.Model4(st26, model, "elev"),
                    "geom22": common_rs.Model4(st22, model, "elev"),
                    "rss": rss,
                    "kappa_s_ratio": k_ratio,
                }

        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        c0_controls = {}

        for run_id, stage_run in run_stage_map.items():
            if stage_run not in common_rs.STARTS.index:
                continue
            common_rs.use_run(stage_run)
            u, truth, base_x = common_rs.load_run(stage_run)
            v6_df = pd.read_csv(out_dir / f"rf_txn_{run_id}_v6.csv")
            v6_ok = v6_df.loc[v6_df["ok"].eq(True)].copy() if "ok" in v6_df.columns else v6_df.copy()
            if len(v6_ok) == len(base_x) and np.array_equal(v6_ok["txn"].to_numpy(), base_x["txn"].to_numpy()):
                obs_mat = v6_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
            else:
                v6_idx = v6_ok.drop_duplicates("txn").set_index("txn")
                obs_mat = v6_idx.reindex(base_x["txn"].to_numpy())[[f"s_{m}" for m in METHODS]].to_numpy(float)

            # S2 Open-Loop drive residuals
            xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            z_arr = common_rs.zidx(xx - common_rs.AXd)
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

            # Bases (R2 + box for R13 B/C2, or upstream bases for R30)
            row_st = common_rs.STARTS.loc[stage_run]
            end_t = min(float(base_x.t.max()), float(truth.t.max()))
            if run_id in ("B", "C2"):
                r2_t0 = dict(common_rs.bases(stage_run, base_x, truth))["R2"]
                box_t0 = float(row_st.p01_mono) + BOX_OFFSET[run_id]
                lap_b = float(row_st.p01_mono) + B_LAP_BOUNDARY if run_id == "B" else None
                eval_bases = [("R2", float(r2_t0), end_t, None), ("box", float(box_t0), end_t, lap_b)]
            else:
                raw_b = list(common_rs.bases(stage_run, base_x, truth))
                eval_bases = [(bn, float(bt0), end_t, None) for bn, bt0 in raw_b if float(bt0) < end_t - 10.0]

            # C0 baseline control on PRIMARY
            b0_name, b0_t0, b0_t1, _ = eval_bases[0]
            p_pol = policies["PRIMARY", "M5"]
            per_c0, _, _, (_, _, _, ne0) = cont_ekf(
                U=u, X=base_x.assign(s=obs_mat[:, 0]), Tr=truth, model=p_pol["geom26"],
                arm="H2", t0=b0_t0, t1=b0_t1, rss=p_pol["rss"], rrr=common_rs.RR["elev"],
                dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=False,
            )
            c0_controls[run_id] = {
                "basis": b0_name,
                "C0_PRIMARY_head_med_deg": round(float(np.median(per_c0.head_rmse)), 4),
                "C0_PRIMARY_xy_med_cm": round(float(100.0 * np.median(per_c0.xy_rmse)), 2),
                "C0_PRIMARY_nees3": round(float(np.median(np.mean(ne0, axis=0))), 2),
            }

            rrr_c6 = KAPPA_R_SWEEP * common_rs.RR["elev"]
            for bname, t0_b, t1_b, lap in eval_bases:
                segs = [("full", t0_b, t1_b, False)]
                if lap is not None:
                    segs += [("lap1", t0_b, lap, True), ("lap2_partial", lap, t1_b, False)]
                for model in MODELS:
                    rss_prim = policies["PRIMARY", model]["rss"]
                    for mi, m in enumerate(METHODS):
                        obs_df = base_x.assign(s=obs_mat[:, mi])
                        pol = policies[m, model]
                        reg_defs = (
                            ("C6_matched", pol["rss"], KAPPA_S_BASE),
                            ("C7_fixed",   rss_prim,   KAPPA_S_BASE),
                            ("C6_kratio",  pol["rss"], pol["kappa_s_ratio"]),
                        )
                        for reg, rss_use, kap_use in reg_defs:
                            per, _, _, (tt, h, xy, ne) = cont_ekf(
                                U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2",
                                t0=t0_b, t1=t1_b, rss=rss_use, rrr=rrr_c6, dyf=DYF,
                                variant="A", kappa_s=kap_use, zupt=True, s_far_off=False, cont_r=True,
                            )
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
                                    "run": run_id, "stage_run": stage_run, "basis": bname, "segment": seg,
                                    "regime": reg, "kappa_s_used": round(float(kap_use), 4),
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
                                if seg == "full" and model == "M5":
                                    for si, sd in enumerate(per.seed.to_numpy(int)):
                                        ekf_seed_rows.append({
                                            "run": run_id, "stage_run": stage_run, "basis": bname,
                                            "regime": reg, "model": model, "method": m, "seed": int(sd),
                                            "head_rmse_deg": float(h_rmse[si]),
                                            "last60_rmse_deg": float(l60_rmse[si]),
                                            "xy_rmse_cm": float(xy_cm[si]),
                                            "nees3": float(ne_m[si]),
                                        })

        s2_df = pd.DataFrame(s2_rows)
        summ_df = pd.DataFrame(ekf_summ_rows)
        seed_df = pd.DataFrame(ekf_seed_rows)
        return {
            "c0_controls": c0_controls,
            "kappa_s_ratio_M5": {m: round(float(kappa_ratio_map[m, "M5"]), 4) for m in METHODS},
        }, s2_df, summ_df, seed_df


# ============================================================
# 7. Main CLI Entry Point
# ============================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder with absorber_03.npz, R5_sweep.npz, C2.npz")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--b-cir-dir", type=Path, default=None, help="Optional folder containing B.npz and B_diag.npz")
    ap.add_argument("--r30-rfb5-root", type=Path, default=None, help="Optional R30_drive folder or CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip")
    ap.add_argument("--r30-npz-dir", type=Path, default=None, help="Optional folder containing pre-converted r30_*.npz")
    ap.add_argument("--r30-csv-dir", type=Path, default=None, help="Optional folder containing R30 baseline rf_txn_*.csv")
    ap.add_argument("--manifest", type=Path, default=None, help="Optional JSON mapping per run: stage_run, base_csv, npz, diag_npz, rfb5")
    ap.add_argument("--stage", type=Path, default=None, help="Upstream baseline stage directory for exact M5/LOSO and C6/C7/C6_kratio EKF")
    ap.add_argument("--eq5-archive", type=Path, default=None, help="Optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip")
    ap.add_argument("--b-base-csv", type=Path, default=None, help="Optional override for rf_txn_B.csv")
    ap.add_argument("--c2-base-csv", type=Path, default=None, help="Optional override for rf_txn_C2.csv")
    ap.add_argument("--skip-ekf", action="store_true", help="Skip EKF replay")
    ap.add_argument("--out-dir", type=Path, default=Path("./cir_v6_out"))
    args = ap.parse_args()

    t_start = time.time()
    cir_dir = args.cir_dir.resolve()
    diag_dir = args.diag_dir.resolve()
    b_cir_dir = args.b_cir_dir.resolve() if args.b_cir_dir else None
    stage = args.stage.resolve() if args.stage else None
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    params = load_rx_params(diag_dir)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else {}

    # 1. Bench absorber_03 continuous templates & differential self-calibration
    print("[1/5] Building continuous templates & bench differential self-cal on absorber_03...")
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag("absorber_03", len(x_abs["frame_id"]), [diag_dir]))
    tpl_model = build_continuous_absorber_templates(x_abs, d_abs)
    selfcals, bench_rep = fit_bench_selfcals_v6(x_abs, d_abs, diag_dir, tpl_model, params)
    for k, sc in selfcals.items():
        print(f"      Self-cal {k:26s}: span={sc['span_db']} dB (n={sc['n_fit']})")

    # 2. Stationary R5_sweep extraction & 26-station M5/M4 model fitting
    print("[2/5] Extracting 7 v6 methods on R5_sweep & fitting 26-station M5/M4 LOSO...")
    x_r5 = load_pair(cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag("R5_sweep", len(x_r5["frame_id"]), [diag_dir]))
    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    rep_r5 = x_r5["repeat_port"][use_r5].astype(np.int64)
    pr_r5 = d_r5["primary_pose_row"][use_r5].astype(np.int64)

    r5_dbm_map, r5_ext_stats = extract_7_methods_v6(x_r5, d_r5, use_r5, tpl_model, selfcals, params, frozen_scale=None)
    frozen_r5_scale = float(r5_ext_stats["scale_used"])
    print(f"      R5 frozen scale_cir_to_reg = {frozen_r5_scale} | "
          f"BndLoS in_window={r5_ext_stats['diag_adaptW']['in_los_window_pct']}%, "
          f"dropped_pre_spurs={r5_ext_stats['diag_adaptW']['dropped_pre_spur_pct']}%")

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
    r5_prim_err = float(max(r5_repro)) if r5_repro else None
    print(f"      R5 PRIMARY pose repro max |ds| = {r5_prim_err}")

    pts_df, model_df, zone_df, st_diag_df, r5_summary = fit_26_stations_and_loso(
        pose_df, method_pose_s, method_pose_std, method_txn_by_pose, stage, args.eq5_archive
    )
    pts_df.to_csv(out_dir / "station_sweep_points_v6.csv", index=False)
    model_df.to_csv(out_dir / "station_model_v6.csv", index=False)
    zone_df.to_csv(out_dir / "zone_table_v6.csv", index=False)
    st_diag_df.to_csv(out_dir / "02_v6_r5_station_summary.csv", index=False)

    # 3. Extract R13 (B, C2) and R30 (6 drives) using FROZEN R5 scale
    drive_reports = {}
    run_stage_map = {}

    # 3a. R13 B and C2
    for run_id, ov_csv in (("B", args.b_base_csv), ("C2", args.c2_base_csv)):
        npz_p = find_file(f"{run_id}.npz", [cir_dir, b_cir_dir, diag_dir])
        if npz_p is None:
            continue
        x_d = load_pair(npz_p)
        d_d = align_diag_by_frame_id(x_d, load_diag(run_id, len(x_d["frame_id"]), [diag_dir, b_cir_dir, cir_dir]))
        base_csv = ov_csv.resolve() if ov_csv else find_base_txn_csv(run_id, run_id, stage, None, manifest.get(run_id))
        print(f"[3/5] Extracting 7 v6 methods on R13 '{run_id}' ({npz_p.name})...")
        drive_reports[run_id] = export_drive_v6_csv(run_id, x_d, d_d, tpl_model, selfcals, params, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = manifest.get(run_id, {}).get("stage_run", run_id)

    # 3b. R30 drives (RFB5 ZIP/folder or pre-converted NPZ)
    rfb5_map = discover_r30_rfb5_pieces(args.r30_rfb5_root.resolve()) if args.r30_rfb5_root else {}
    r30_runs = list(rfb5_map.keys())
    if not r30_runs and args.r30_npz_dir:
        r30_runs = sorted(p.stem.replace("_rf", "") for p in args.r30_npz_dir.resolve().glob("r30_*.npz") if not p.stem.endswith("_diag"))

    for run_id in r30_runs:
        mentry = manifest.get(run_id, {})
        x_r, d_r = None, None
        if args.r30_npz_dir:
            npz_p = next((p for p in (args.r30_npz_dir.resolve() / f"{run_id}.npz", args.r30_npz_dir.resolve() / f"{run_id}_rf.npz") if p.is_file()), None)
            if npz_p:
                x_r = load_pair(npz_p)
                d_r = align_diag_by_frame_id(x_r, load_diag(run_id, len(x_r["frame_id"]), [args.r30_npz_dir.resolve(), diag_dir]))
        if x_r is None and run_id in rfb5_map:
            blobs = _read_rfb5_bytes(args.r30_rfb5_root.resolve(), rfb5_map[run_id])
            x_r, d_r = load_drive_from_rfb5(run_id, blobs, params)
        if x_r is None:
            continue
        stage_run = mentry.get("stage_run", run_id.replace("r30_", "") + "_rf")
        base_csv = find_base_txn_csv(run_id, stage_run, stage, args.r30_csv_dir.resolve() if args.r30_csv_dir else None, mentry)
        print(f"[3/5] Extracting 7 v6 methods on R30 '{run_id}'...")
        drive_reports[run_id] = export_drive_v6_csv(run_id, x_r, d_r, tpl_model, selfcals, params, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = stage_run

    # 4. Run S2 & C6/C7/C6_kratio EKF replay if --stage supplied
    ekf_meta, verdict_r13, verdict_r30 = {}, {}, {}
    if stage is not None and (not args.skip_ekf) and run_stage_map:
        print(f"[4/5] Running S2 residuals & Fixed C6/C7/C6_kratio EKF on {list(run_stage_map.keys())}...")
        ekf_meta, s2_df, summ_df, seed_df = run_s2_and_ekf_v6(stage, out_dir, run_stage_map, model_df, zone_df)
        if len(s2_df):
            s2_df.to_csv(out_dir / "03_v6_drive_residuals_S2.csv", index=False)
        if len(summ_df):
            summ_df.to_csv(out_dir / "04_v6_ekf_C6_summary.csv", index=False)
        if len(seed_df):
            seed_df.to_csv(out_dir / "05_v6_ekf_C6_per_seed.csv", index=False)
        r13_list = [r for r in ("B", "C2") if r in set(summ_df["run"])]
        r30_list = [r for r in r30_runs if r in set(summ_df["run"])]
        if r13_list:
            verdict_r13 = evaluate_group_verdict(seed_df, summ_df, r13_list, basis="R2")
        if r30_list:
            verdict_r30 = evaluate_group_verdict(seed_df, summ_df, r30_list, basis="R2")
    else:
        print("[4/5] Skipping EKF replay (--stage omitted or --skip-ekf set).")

    print("[5/5] Saving unified v6 report JSON...")
    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "methods": list(METHODS),
        "hyperparameters": {
            "los_tau_window_taps": [LOS_TAU_MIN, LOS_TAU_MAX],
            "pole_merge_gap_taps": POLE_MERGE_GAP,
            "close_pole_gap_taps": CLOSE_POLE_GAP,
            "close_pole_ridge": CLOSE_POLE_RIDGE,
            "reg_wiener_floor_ceil": [REG_WIENER_FLOOR, REG_WIENER_CEIL],
            "adapt_wiener_gamma": ADAPT_WIENER_GAMMA,
            "rx_backoff_center_width_dbm": [RX_BACKOFF_CENTER_DBM, RX_BACKOFF_WIDTH_DB],
            "snr_backoff_center_width_db": [SNR_BACKOFF_CENTER_DB, SNR_BACKOFF_WIDTH_DB],
            "frozen_r5_scale": frozen_r5_scale,
        },
        "bench_absorber": bench_rep,
        "r5_extraction": {**r5_ext_stats, "primary_pose_repro_max_err": r5_prim_err},
        "r5_26station_models": r5_summary,
        "drives": drive_reports,
        "ekf_meta": ekf_meta,
        "verdict_R13_R2_M5": verdict_r13,
        "verdict_R30_R2_M5": verdict_r30,
    }
    (out_dir / "01_v6_bench_r5_r13_r30_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Upload these files in {out_dir} to Gemini:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
