#!/usr/bin/env python3
"""
CIR Purification v7 Polarimetric Prototype:
  Evaluates two previously unapplied polarimetric mechanisms against frozen V6_ContTpl_RXBackoff
  on R5_sweep, R13 (B, C2), and R30 (6 drives), with dedicated Cross-Pol Null (|s|>0.7) & Far-zone scoring:
    1) ABA/BAB 40-bit `rx_hw` Midpoint Clock Alignment (`delta_BA` minus R5 Near hardware offset `hw_BA`)
       + Strong-Port-Guided LoS Delay Transfer onto the weak (cross-pol null) port.
    2) Exact Calibrated Noise-Floor GLRT/CFAR Earliest-Path Detection (`T_m = |a_m|^2 / (64*sigma_n^2*[(D^H D)^-1]_mm) >= 10.0`),
       replacing the NLoS-vulnerable `0.25 * max` relative amplitude threshold.

Zero-Leakage Protocol:
  - Continuous templates & bench differential self-cal fitted ONLY on absorber_03.
  - Hardware path offset `hw_BA` (ns), frozen scale `S_R5`, and 26-station M5/M4 models fitted ONLY on R5_sweep.
  - Built-in empirical physics audit on R5_sweep balanced poses: verifies sign, slope, and correlation between
    independent MP delay difference `(tau1_B - tau1_A)` and `-(delta_BA - hw_BA) / Ts`.

Methods (6-way ablation):
  1. PRIMARY
  2. V6_ContTpl_MP                (v5/v6 unconstrained continuous-template Joint FB-MP, no backoff)
  3. V6_ContTpl_RXBackoff         (frozen v6 winner: symmetric Far RX backoff -88.5 dBm / 1.2 dB)
  4. V7_CFAR_Only                 (independent ports + GLRT/CFAR gamma=10.0, no backoff)
  5. V7_StrongGuide_CFAR          (rx_hw alignment + Strong-Port-Guided LoS Transfer + CFAR, no backoff)
  6. V7_StrongGuide_CFAR_RXBackoff (StrongGuide + CFAR + symmetric Far RX backoff)

Example (Fast Open-Loop Prototype on R5 + R13 + R30, ~25-40 s):
  python cir_v7_polarimetric_proto.py \
      --cir-dir <folder with absorber_03.npz, R5_sweep.npz, C2.npz> \
      --diag-dir <folder extracted from CIR_diagnostics.zip> \
      --b-cir-dir <folder with B.npz and B_diag.npz> \
      --r30-rfb5-root <CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip or R30_drive folder> \
      --stage <upstream baseline stage folder> \
      --eq5-archive <AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip> \
      --skip-ekf \
      --out-dir ./cir_v7_proto_out

Remove `--skip-ekf` to also run C7_fixed & C6_matched EKF replay on all drives.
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
# 0. Frozen Physics Constants
# ============================================================

METHODS = (
    "PRIMARY",
    "V6_ContTpl_MP",
    "V6_ContTpl_RXBackoff",
    "V7_CFAR_Only",
    "V7_StrongGuide_CFAR",
    "V7_StrongGuide_CFAR_RXBackoff",
)
MODELS = ("M5", "M4")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]

L_FFT = 64
PRE_TAP = 16
T3_SLICE = slice(PRE_TAP + 1, PRE_TAP + 4)
CIR_N_TAPS = 992
CIR_BYTES = CIR_N_TAPS * 4

TS_NS = 1.0016025641025641         # DW1000 accumulator tap period (ns)
TICK_NS = 1e9 / 63897600000.0      # DW1000 40-bit RX clock tick (0.01565004 ns)
MOD40 = 1 << 40

# Joint FB-MP + CFAR + Strong-Port Transfer hyperparameters (fixed a priori)
REG_WIENER = 0.03
POLE_MERGE_GAP = 0.35
CFAR_GAMMA = 10.0                  # Calibrated GLRT threshold: P_FA < 1e-5 under complex Gaussian noise
CFAR_TAU_MIN = -2.0                # Earliest valid tap for LoS candidate
STRONG_GUIDE_MIN_MP_GAP = 0.55     # Keep weak-port post-LoS MP poles >= tau1_pred + 0.55 taps
STRONG_GUIDE_CLOSE_GAP = 1.20      # Mild ridge only for sub-1.2-tap weak-port MP poles
STRONG_GUIDE_CLOSE_RIDGE = 0.02    # Multipath-only ridge (zero penalty on transferred LoS)
DELTA_RX_MAX_ABS_NS = 3.0          # Guard rail against clock wrap / non-triplet outliers
XPOL_NULL_S_THRESH = 0.70          # |s_PRIMARY| > 0.70 <=> |D_AB| > 7.5 dB (cross-pol null regime)

# Frozen v6 symmetric Far RX backoff
RX_BACKOFF_CENTER_DBM = -88.5
RX_BACKOFF_WIDTH_DB = 1.2

# Fixed C6/C7 EKF constants
BOX_OFFSET = {"B": 49.8, "C2": 41.7}
KAPPA_S_BASE = 7.309
KAPPA_R_SWEEP = 6.98
DYF = np.array([1.0, 1.68, 1.27])
ZONE_DX_KNOTS = np.array([0.40, 1.40, 2.65])
ZONE_DY_KNOTS = np.array([0.075, 0.25, 0.40])
MERGE_GAP_M = 0.05
BASE_DRIVE_COLS_N = 34
EKF_REGIMES = ("C7_fixed", "C6_matched")

WIRE = struct.Struct("<IBBHIIII")
MAGIC = b"RFB5"


# ============================================================
# 1. Loaders, Exact recal.py & Direct RFB5 Reader (with rx_hw)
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
    """Decode multi-piece tag_raw.rfb5 including 40-bit `rx_hw` timestamps and `cir_pwr==0` NaN guard."""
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
    rx_hw = np.full((N, 3), -1, dtype=np.int64)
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
            for rk in ("rx_hw", "rx_ts", "rx_timestamp", "rx_ts_40"):
                if rx.get(rk) is not None:
                    rx_hw[i, si] = int(rx[rk]); break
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
         "cir": cir_c, "repeat_cir": rep_c, "has_cir": has_cir, "fp_index": fp_index,
         "rx_hw": rx_hw, "repeat_port": repeat_port}
    d = {"frame_id": np.arange(N, dtype=np.int64), "rx_hw": rx_hw, "rxpacc": rxpacc, "f1": f1, "f2": f2, "f3": f3,
         "fp_dbm_uncorrected": fp_unc, "rx_dbm_uncorrected": rx_unc, "fp_primary_dbm": fp_prim,
         "primary_used": primary_used, "s_PRIMARY": s_primary}
    return x, d


# ============================================================
# 2. Alignment, Pre-FP Noise Floor, Clock Midpoint & Templates
# ============================================================

def _mod40_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    d = (a.astype(np.int64) - b.astype(np.int64)) % MOD40
    return np.where(d >= (MOD40 // 2), d - MOD40, d)


def compute_rx_hw_delta_BA_ns(rx_hw: np.ndarray, repeat_port: np.ndarray, has_cir: np.ndarray) -> np.ndarray:
    """
    Compute 40-bit symmetric midpoint clock residual delta_{B-A} (ns) for complete ABA/BAB triplets:
      ABA (repeat_port==0, order A1, B, A2): delta_{B-A} =  0.5 * ((t_B - t_A1) - (t_A2 - t_B)) * TICK_NS
      BAB (repeat_port==1, order B1, A, B2): delta_{B-A} = -0.5 * ((t_A - t_B1) - (t_B2 - t_A)) * TICK_NS
    Cancels 1st-order CFO and linear robot velocity exactly!
    Positive delta_{B-A} means Port B's DW1000 timestamp triggered LATER than Port A's.
    """
    N = len(repeat_port)
    out = np.full(N, np.nan, dtype=np.float64)
    valid_t = has_cir.all(axis=1) & (rx_hw >= 0).all(axis=1)
    aba = valid_t & (repeat_port == 0)
    bab = valid_t & (repeat_port == 1)
    if np.any(aba):
        d1 = _mod40_diff(rx_hw[aba, 1], rx_hw[aba, 0])
        d2 = _mod40_diff(rx_hw[aba, 2], rx_hw[aba, 1])
        out[aba] = 0.5 * (d1 - d2) * TICK_NS
    if np.any(bab):
        d1 = _mod40_diff(rx_hw[bab, 0], rx_hw[bab, 1])
        d2 = _mod40_diff(rx_hw[bab, 2], rx_hw[bab, 0])
        out[bab] = -0.5 * (d1 - d2) * TICK_NS
    return out


def extract_aligned_64_and_noise_batch(cir_arr: np.ndarray, fp_arr: np.ndarray, valid_mask: np.ndarray,
                                       L: int = L_FFT, pre: int = PRE_TAP) -> tuple[np.ndarray, np.ndarray]:
    """
    Vectorized fractional alignment [M, 992] -> [M, 64] AND pre-FP per-tap complex noise variance sigma_n^2
    measured on 40 noise-only taps [f0-50 : f0-10].
    """
    M = cir_arr.shape[0]
    out_seg = np.zeros((M, L), dtype=np.complex128)
    out_nvar = np.full(M, np.nan, dtype=np.float64)
    idx_m = np.where(valid_mask)[0]
    if len(idx_m) == 0:
        return out_seg, out_nvar

    fp_v = fp_arr[idx_m]
    f0 = np.floor(fp_v).astype(np.int64)
    frac = fp_v - f0
    ok = (f0 - pre >= 0) & (f0 - pre + L <= cir_arr.shape[1])
    idx_m, f0, frac = idx_m[ok], f0[ok], frac[ok]
    if len(idx_m) == 0:
        return out_seg, out_nvar

    taps = (f0 - pre)[:, None] + np.arange(L)[None, :]
    segs = cir_arr[idx_m[:, None], taps].astype(np.complex128)
    freqs = np.fft.fftfreq(L)
    phase = np.exp(1j * 2.0 * np.pi * frac[:, None] * freqs[None, :])
    out_seg[idx_m] = np.fft.ifft(np.fft.fft(segs, axis=1) * phase, axis=1)

    n_start = np.maximum(0, f0 - 50)
    taps_n = n_start[:, None] + np.arange(40)[None, :]
    noise_segs = cir_arr[idx_m[:, None], taps_n].astype(np.complex128)
    out_nvar[idx_m] = np.mean(np.abs(noise_segs) ** 2, axis=1)
    return out_seg, out_nvar


def build_continuous_absorber_templates(x_abs: dict, d_abs: dict,
                                        L: int = L_FFT, pre: int = PRE_TAP) -> dict:
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp, rx = x_abs["has_cir"], x_abs["fp_index"], d_abs["rx_dbm_uncorrected"]
    core = slice(pre - 2, pre + 7)
    segs_all, rx_all = [], []
    for slot in range(3):
        m = has[:, slot] & np.isfinite(fp[:, slot]) & np.isfinite(rx[:, slot])
        al, _ = extract_aligned_64_and_noise_batch(c3[:, slot, :], fp[:, slot], m, L=L, pre=pre)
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
# 3. Core v7 Extractor: Joint FB-MP + CFAR + Strong-Port LoS Transfer
# ============================================================

def batched_mp_cfar_and_poles(segs: np.ndarray, rx_vals: np.ndarray, nvar_vals: np.ndarray,
                              tpl_model: dict, valid_mask: np.ndarray,
                              cfar_gamma: float = CFAR_GAMMA, reg: float = REG_WIENER,
                              sv_rel: float = 0.12, m_max: int = 4, batch_size: int = 2048):
    """
    Runs Continuous-Template Joint FB-MP once per probe and returns:
      - e_v6   [M]: Exact V6_ContTpl_MP energy (0.25*max earliest pole)
      - e_cfar [M]: V7_CFAR_Only energy (calibrated GLRT T_m >= cfar_gamma earliest pole)
      - t1_cfar [M]: Selected CFAR LoS delay (taps)
      - poles_list (list of np.ndarray): All merged poles per probe (for Strong-Port Transfer)
      - Y_pb_all [M, K], G_pb_all [M, K]: Passband spectra (for weak-port LS refit)
    """
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]
    K = len(pb_idx)

    e_v6 = np.full(M_tot, np.nan, dtype=np.float64)
    e_cfar = np.full(M_tot, np.nan, dtype=np.float64)
    t1_cfar = np.full(M_tot, np.nan, dtype=np.float64)
    poles_list: list[np.ndarray] = [np.empty(0, dtype=np.float64) for _ in range(M_tot)]
    Y_pb_all = np.zeros((M_tot, K), dtype=np.complex128)
    G_pb_all = np.zeros((M_tot, K), dtype=np.complex128)

    n_cfar_rescued = 0  # cases where CFAR picked an EARLIER pole than 0.25*max!
    n_total_ok = 0

    idx_v = np.where(valid_mask)[0]
    for s0 in range(0, len(idx_v), batch_size):
        chunk = idx_v[s0:s0 + batch_size]
        B = len(chunk)
        seg_c = segs[chunk]
        seg_w = np.zeros((B, L), dtype=np.complex128)
        seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
        Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
        G_pb = interp_continuous_G_pb(rx_vals[chunk], tpl_model)
        Y_pb_all[chunk] = Y_pb
        G_pb_all[chunk] = G_pb

        g_max2 = np.max(np.abs(G_pb) ** 2, axis=1, keepdims=True)
        H_hat = Y_pb * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg * g_max2)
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
                    e_v6[gi] = e_cfar[gi] = float(e_fb[bi])
                    t1_cfar[gi] = 0.0
                    continue
                dt_k = np.sort(dt[keep])
                merged = [dt_k[0]]
                for dk in dt_k[1:]:
                    if dk - merged[-1] >= POLE_MERGE_GAP:
                        merged.append(dk)
                dt_k = np.array(merged)
                poles_list[gi] = dt_k

                D = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_k[None, :] / L)
                coef, _, _, _ = np.linalg.lstsq(D, Y_pb[bi], rcond=None)
                amp = np.abs(coef)

                # --- V6_ContTpl_MP exact selection (0.25*max) ---
                sig_v6 = np.where((amp >= 0.25 * amp.max()) & (dt_k >= CFAR_TAU_MIN))[0]
                i0_v6 = int(sig_v6[0]) if len(sig_v6) else int(np.argmin(np.abs(dt_k)))
                e_v6[gi] = float(amp[i0_v6] ** 2)

                # --- V7_CFAR_Only selection (calibrated GLRT noise floor) ---
                nv = float(nvar_vals[gi])
                if np.isfinite(nv) and nv > 0.0:
                    gram = D.conj().T @ D
                    diag_inv = np.maximum(np.real(np.diag(np.linalg.pinv(gram))), 1e-18)
                    T_stat = (amp ** 2) / (float(L) * nv * diag_inv)
                    sig_cf = np.where((T_stat >= cfar_gamma) & (dt_k >= CFAR_TAU_MIN))[0]
                else:
                    sig_cf = sig_v6
                i0_cf = int(sig_cf[0]) if len(sig_cf) else i0_v6
                e_cfar[gi] = float(amp[i0_cf] ** 2)
                t1_cfar[gi] = float(dt_k[i0_cf])

                n_total_ok += 1
                if i0_cf < i0_v6:
                    n_cfar_rescued += 1
            except Exception:
                e_v6[gi] = e_cfar[gi] = float(e_fb[bi])
                t1_cfar[gi] = 0.0

    diag = {
        "n_ok": n_total_ok,
        "cfar_rescued_earlier_pct": round(100.0 * n_cfar_rescued / max(n_total_ok, 1), 2),
    }
    return e_v6, e_cfar, t1_cfar, poles_list, Y_pb_all, G_pb_all, diag


def apply_strong_port_guided_los_transfer(
    e_cfar: np.ndarray, t1_cfar: np.ndarray, poles_list: list[np.ndarray],
    Y_pb_all: np.ndarray, G_pb_all: np.ndarray, tpl_model: dict,
    fp_prim_u: np.ndarray, rep_u: np.ndarray, valid_p: np.ndarray,
    delta_BA_ns: np.ndarray, hw_BA_ns: float,
) -> tuple[np.ndarray, dict]:
    """
    For each transaction with valid ABA/BAB rx_hw midpoint delta_BA_ns:
      1) Identify strong port p* in {0 (A), 1 (B)} from port-mean fp_primary_dbm.
      2) Transfer strong port's LoS delay tau1(p*) into weak port's frame via:
           tau1_pred(B) = tau1(A) - (delta_BA_ns - hw_BA_ns) / TS_NS   (if A is strong)
           tau1_pred(A) = tau1(B) + (delta_BA_ns - hw_BA_ns) / TS_NS   (if B is strong)
      3) Refit weak port(s) using D = [d(tau1_pred), {d(tau_m) : tau_m >= tau1_pred + 0.55}],
         with tiny multipath-only ridge (0.02) only for sub-1.2-tap MP poles.
    """
    n_use = e_cfar.shape[0]
    L = tpl_model["L"]
    k_rel = tpl_model["k_rel"]
    e_sg = e_cfar.copy()

    n_applied = 0
    n_xpol_applied = 0
    tau_diff_list, pred_diff_list = [], []

    for i in range(n_use):
        d_ns = float(delta_BA_ns[i])
        if not np.isfinite(d_ns):
            continue
        slip_ns = d_ns - hw_BA_ns
        if abs(slip_ns) > DELTA_RX_MAX_ABS_NS:
            continue
        slip_taps = slip_ns / TS_NS

        # Port slots: A_slots and B_slots
        a_slots = [0, 2] if (rep_u[i] == 0 and valid_p[i, 2]) else [0]
        b_slots = [1, 2] if (rep_u[i] == 1 and valid_p[i, 2]) else [1]
        if not (all(valid_p[i, s] for s in a_slots) and all(valid_p[i, s] for s in b_slots)):
            continue

        fpA = float(np.nanmean([fp_prim_u[i, s] for s in a_slots]))
        fpB = float(np.nanmean([fp_prim_u[i, s] for s in b_slots]))
        if not (np.isfinite(fpA) and np.isfinite(fpB)):
            continue

        t1A = float(np.nanmean([t1_cfar[i, s] for s in a_slots]))
        t1B = float(np.nanmean([t1_cfar[i, s] for s in b_slots]))
        if abs(fpA - fpB) < 2.0 and np.isfinite(t1A) and np.isfinite(t1B):
            # Diagnostic check on balanced high-SNR pairs: compare measured (t1B - t1A) vs -slip_taps
            tau_diff_list.append(t1B - t1A)
            pred_diff_list.append(-slip_taps)

        if fpA >= fpB:
            strong_slots, weak_slots = a_slots, b_slots
            t1_strong = t1A
            t1_weak_pred = t1_strong - slip_taps
        else:
            strong_slots, weak_slots = b_slots, a_slots
            t1_strong = t1B
            t1_weak_pred = t1_strong + slip_taps

        if not np.isfinite(t1_weak_pred) or t1_weak_pred < -2.5 or t1_weak_pred > 3.5:
            continue

        n_applied += 1
        if abs(fpA - fpB) >= 7.5:
            n_xpol_applied += 1

        for ws in weak_slots:
            gi = i * 3 + ws
            dt_k = poles_list[gi]
            mp_poles = dt_k[dt_k >= t1_weak_pred + STRONG_GUIDE_MIN_MP_GAP] if dt_k.size else np.empty(0)
            all_poles = np.r_[t1_weak_pred, mp_poles]
            G_p = G_pb_all[gi]
            Y_p = Y_pb_all[gi]
            try:
                D = G_p[:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * all_poles[None, :] / L)
                Gram = D.conj().T @ D
                g00 = float(np.real(Gram[0, 0]))
                for j in range(1, Gram.shape[0]):
                    if (all_poles[j] - t1_weak_pred) < STRONG_GUIDE_CLOSE_GAP:
                        Gram[j, j] += STRONG_GUIDE_CLOSE_RIDGE * g00
                coef = np.linalg.solve(Gram, D.conj().T @ Y_p)
                e_sg[i, ws] = float(abs(coef[0]) ** 2)
            except Exception:
                pass

    # Empirical clock-vs-MP delay alignment verification on balanced poses
    align_audit = {"n_balanced_pairs": len(tau_diff_list)}
    if len(tau_diff_list) >= 20:
        td = np.array(tau_diff_list); pd_a = np.array(pred_diff_list)
        ok_a = (np.abs(td) < 2.0) & (np.abs(pd_a) < 2.0)
        if ok_a.sum() >= 20:
            corr = float(np.corrcoef(td[ok_a], pd_a[ok_a])[0, 1])
            slope = float(np.cov(td[ok_a], pd_a[ok_a])[0, 1] / (np.var(pd_a[ok_a]) + 1e-12))
            resid_rms = float(np.sqrt(np.mean((td[ok_a] - pd_a[ok_a]) ** 2)))
            raw_rms = float(np.sqrt(np.mean(td[ok_a] ** 2)))
            align_audit.update({
                "corr_tauDiff_vs_negSlip": round(corr, 4),
                "slope": round(slope, 4),
                "tauDiff_rms_before_clock_taps": round(raw_rms, 4),
                "tauDiff_rms_after_clock_taps": round(resid_rms, 4),
            })

    diag = {
        "hw_BA_ns_used": round(float(hw_BA_ns), 4),
        "n_txns_guided": n_applied,
        "pct_txns_guided": round(100.0 * n_applied / max(n_use, 1), 2),
        "n_xpol_null_txns_guided": n_xpol_applied,
        "clock_alignment_audit": align_audit,
    }
    return e_sg, diag


# ============================================================
# 4. Differential Bench Self-Cal & Dataset Extractor
# ============================================================

def fit_differential_selfcal(rx_abs: np.ndarray, fp_reg_unc: np.ndarray, fp_pur_unc: np.ndarray,
                             valid_mask: np.ndarray, n_knots: int = 8) -> dict:
    m = valid_mask & np.isfinite(rx_abs) & np.isfinite(fp_reg_unc) & np.isfinite(fp_pur_unc)
    r = rx_abs[m]; diff = fp_pur_unc[m] - fp_reg_unc[m]
    if r.size < 20:
        return {"rx_knots": [-95.0, -80.0], "delta_db": [0.0, 0.0], "n_fit": int(r.size), "span_db": 0.0}
    edges = np.percentile(r, np.linspace(0.0, 100.0, n_knots + 1))
    kx_l, ky_l = [], []
    for i in range(n_knots):
        lo, hi = edges[i], edges[i + 1]
        mb = (r >= lo) & (r <= hi if i == n_knots - 1 else r < hi)
        if np.sum(mb) >= 5:
            kx_l.append(float(np.median(r[mb]))); ky_l.append(float(np.median(diff[mb])))
    order = np.argsort(kx_l)
    kx, ky = np.array(kx_l)[order], np.array(ky_l)[order]
    ux, uy = [float(kx[0])], [[float(ky[0])]]
    for xi, yi in zip(kx[1:], ky[1:]):
        if xi - ux[-1] < 0.05: uy[-1].append(float(yi))
        else: ux.append(float(xi)); uy.append([float(yi)])
    ky_f = [float(np.mean(v)) for v in uy]
    return {"rx_knots": [round(v, 4) for v in ux], "delta_db": [round(v, 5) for v in ky_f],
            "n_fit": int(r.size), "span_db": round(float(max(ky_f) - min(ky_f)), 4)}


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


def _get_rx_hw_matrix(x: dict, d: dict, use_idx: np.ndarray) -> np.ndarray:
    if "rx_hw" in x:
        return x["rx_hw"][use_idx].astype(np.int64)
    if "rx_hw" in d:
        return d["rx_hw"][use_idx].astype(np.int64)
    return np.full((len(use_idx), 3), -1, dtype=np.int64)


def fit_bench_selfcals_v7(x_abs: dict, d_abs: dict, tpl_model: dict, params: dict) -> tuple[dict, dict]:
    n_abs = len(x_abs["frame_id"])
    use_idx = np.arange(n_abs, dtype=np.int64)
    c3 = np.concatenate([x_abs["cir"], x_abs["repeat_cir"][:, None, :]], axis=1)
    has, fp = x_abs["has_cir"], x_abs["fp_index"]
    rxp = d_abs["rxpacc"].astype(np.float64)
    rx_u = d_abs["rx_dbm_uncorrected"].astype(np.float64)
    fp_reg_u = d_abs["fp_dbm_uncorrected"].astype(np.float64)
    valid_p = has & np.isfinite(fp) & (rxp > 0) & np.isfinite(rx_u)

    segs = np.zeros((n_abs, 3, L_FFT), dtype=np.complex128)
    nvars = np.full((n_abs, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        segs[:, slot, :], nvars[:, slot] = extract_aligned_64_and_noise_batch(c3[:, slot, :], fp[:, slot], valid_p[:, slot])
    scale_abs = _compute_int3_scale(c3, use_idx, fp, valid_p, d_abs)

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_abs, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_abs, 1e-12) / (rxp[m] ** 2)) - 113.77
        return out

    e_v6, e_cfar, _, _, _, _, diag_abs = batched_mp_cfar_and_poles(
        segs.reshape(-1, L_FFT), rx_u.reshape(-1), nvars.reshape(-1), tpl_model, valid_p.reshape(-1)
    )
    unc_v6 = _e_to_unc(e_v6.reshape(n_abs, 3))
    unc_cf = _e_to_unc(e_cfar.reshape(n_abs, 3))

    rx_hw_abs = _get_rx_hw_matrix(x_abs, d_abs, use_idx)
    del_abs = compute_rx_hw_delta_BA_ns(rx_hw_abs, x_abs["repeat_port"], has)
    del_ok = del_abs[np.isfinite(del_abs)]

    selfcals = {
        "V6_ContTpl_MP": fit_differential_selfcal(rx_u, fp_reg_u, unc_v6, valid_p),
        "V7_CFAR":       fit_differential_selfcal(rx_u, fp_reg_u, unc_cf, valid_p),
    }
    bench_rep = {
        "scale_abs": round(scale_abs, 6),
        "absorber_delta_BA_ns_med": round(float(np.median(del_ok)), 4) if del_ok.size else None,
        "diag_abs": diag_abs,
        "selfcals": selfcals,
    }
    return selfcals, bench_rep


def estimate_r5_hardware_delay_offset_ns(x_r5: dict, d_r5: dict, pose_df: pd.DataFrame, params: dict) -> dict:
    """
    Estimate December hardware port delay offset hw_BA (ns) SOLELY from stationary R5_sweep Near balanced poses
    (|dx| < 0.8 m and |fpA - fpB| < 2.0 dB), with zero leakage from driving runs.
    """
    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    rx_hw = _get_rx_hw_matrix(x_r5, d_r5, use_r5)
    rep_u = x_r5["repeat_port"][use_r5].astype(np.int64)
    has_u = x_r5["has_cir"][use_r5]
    del_BA = compute_rx_hw_delta_BA_ns(rx_hw, rep_u, has_u)

    pr = d_r5["primary_pose_row"][use_r5].astype(np.int64)
    dx_map = pose_df.set_index("pose_row")["dx_m"].to_dict()
    dx_u = np.array([dx_map.get(int(p), np.nan) for p in pr], dtype=np.float64)

    fp_p = d_r5["fp_primary_dbm"][use_r5].astype(np.float64)
    fpA = np.where((rep_u == 0) & np.isfinite(fp_p[:, 2]), 0.5 * (fp_p[:, 0] + fp_p[:, 2]), fp_p[:, 0])
    fpB = np.where((rep_u == 1) & np.isfinite(fp_p[:, 2]), 0.5 * (fp_p[:, 1] + fp_p[:, 2]), fp_p[:, 1])
    d_ab = fpA - fpB

    m_near_bal = np.isfinite(del_BA) & (np.abs(del_BA) < 5.0) & (np.abs(dx_u) < 0.8) & (np.abs(d_ab) < 2.0)
    m_all_bal = np.isfinite(del_BA) & (np.abs(del_BA) < 5.0) & (np.abs(d_ab) < 2.0)

    sel = m_near_bal if m_near_bal.sum() >= 50 else m_all_bal
    hw_ba = float(np.median(del_BA[sel])) if sel.any() else 0.0
    aba_sel = sel & (rep_u == 0)
    bab_sel = sel & (rep_u == 1)
    return {
        "hw_BA_ns": round(hw_ba, 4),
        "n_used": int(sel.sum()),
        "hw_BA_ABA_med_ns": round(float(np.median(del_BA[aba_sel])), 4) if aba_sel.any() else None,
        "hw_BA_BAB_med_ns": round(float(np.median(del_BA[bab_sel])), 4) if bab_sel.any() else None,
        "hw_BA_iqr_ns": round(float(np.percentile(del_BA[sel], 75) - np.percentile(del_BA[sel], 25)), 4) if sel.any() else None,
    }


def extract_6_methods_v7(x: dict, d: dict, use_idx: np.ndarray, tpl_model: dict, selfcals: dict,
                         params: dict, hw_BA_ns: float, frozen_scale: float | None = None) -> tuple[dict[str, np.ndarray], dict]:
    n_use = len(use_idx)
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has_u = x["has_cir"][use_idx]
    fp_u = x["fp_index"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    rx_hw_u = _get_rx_hw_matrix(x, d, use_idx)
    rxp_u = d["rxpacc"][use_idx].astype(np.float64)
    rx_u = d["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db_recal(rx_u, params)
    valid_p = has_u & np.isfinite(fp_u) & (rxp_u > 0)

    segs_u = np.zeros((n_use, 3, L_FFT), dtype=np.complex128)
    nvars_u = np.full((n_use, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        segs_u[:, slot, :], nvars_u[:, slot] = extract_aligned_64_and_noise_batch(
            c3[use_idx, slot, :], fp_u[:, slot], valid_p[:, slot]
        )

    emp_scale = _compute_int3_scale(c3, use_idx, fp_u, valid_p, d)
    scale_use = float(frozen_scale) if (frozen_scale is not None and np.isfinite(frozen_scale)) else emp_scale

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_use, 1e-12) / (rxp_u[m] ** 2)) - 113.77
        return out

    dbm_prim = d["fp_primary_dbm"][use_idx].astype(np.float64) if "fp_primary_dbm" in d else (
        d["fp_dbm_uncorrected"][use_idx].astype(np.float64) + corr_u
    )

    t0 = time.time()
    e_v6_f, e_cf_f, t1_cf_f, poles_list, Y_pb_all, G_pb_all, diag_mp = batched_mp_cfar_and_poles(
        segs_u.reshape(-1, L_FFT), rx_u.reshape(-1), nvars_u.reshape(-1), tpl_model, valid_p.reshape(-1)
    )
    t_mp = time.time() - t0

    e_v6 = e_v6_f.reshape(n_use, 3)
    e_cf = e_cf_f.reshape(n_use, 3)
    t1_cf = t1_cf_f.reshape(n_use, 3)

    t0 = time.time()
    delta_BA_ns = compute_rx_hw_delta_BA_ns(rx_hw_u, rep_u, has_u)
    e_sg, diag_sg = apply_strong_port_guided_los_transfer(
        e_cf, t1_cf, poles_list, Y_pb_all, G_pb_all, tpl_model,
        dbm_prim, rep_u, valid_p, delta_BA_ns, hw_BA_ns
    )
    t_sg = time.time() - t0

    sc_v6 = apply_differential_selfcal(rx_u, selfcals["V6_ContTpl_MP"])
    sc_cf = apply_differential_selfcal(rx_u, selfcals["V7_CFAR"])

    dbm_v6 = _e_to_unc(e_v6) + corr_u - sc_v6
    dbm_cf = _e_to_unc(e_cf) + corr_u - sc_cf
    dbm_sg = _e_to_unc(e_sg) + corr_u - sc_cf

    # Transaction-level port-symmetric Far RX backoff (identical to frozen v6)
    rx_A = np.where((rep_u == 0) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 0] + rx_u[:, 2]), rx_u[:, 0])
    rx_B = np.where((rep_u == 1) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 1] + rx_u[:, 2]), rx_u[:, 1])
    rx_pair = 0.5 * (rx_A + rx_B)
    w_rx_txn = 1.0 / (1.0 + np.exp(-np.clip((rx_pair - RX_BACKOFF_CENTER_DBM) / RX_BACKOFF_WIDTH_DB, -40.0, 40.0)))
    w_rx_txn = np.where(np.isfinite(w_rx_txn), w_rx_txn, 0.0)[:, None]

    dbm_v6_rxb = w_rx_txn * dbm_v6 + (1.0 - w_rx_txn) * dbm_prim
    dbm_sg_rxb = w_rx_txn * dbm_sg + (1.0 - w_rx_txn) * dbm_prim

    del_ok = delta_BA_ns[np.isfinite(delta_BA_ns) & (np.abs(delta_BA_ns) < 5.0)]
    stats = {
        "n_txns": int(n_use), "n_probes_valid": int(valid_p.sum()),
        "scale_used": round(scale_use, 6), "scale_empirical_diag": round(emp_scale, 6),
        "t_mp_s": round(t_mp, 2), "t_strong_guide_s": round(t_sg, 2),
        "mean_w_rx_mp": round(float(np.mean(w_rx_txn)), 4),
        "delta_BA_p10_50_90_ns": [round(float(v), 3) for v in np.percentile(del_ok, [10, 50, 90])] if del_ok.size else None,
        "diag_mp_cfar": diag_mp,
        "diag_strong_guide": diag_sg,
    }
    return {
        "PRIMARY": dbm_prim,
        "V6_ContTpl_MP": dbm_v6,
        "V6_ContTpl_RXBackoff": dbm_v6_rxb,
        "V7_CFAR_Only": dbm_cf,
        "V7_StrongGuide_CFAR": dbm_sg,
        "V7_StrongGuide_CFAR_RXBackoff": dbm_sg_rxb,
    }, stats


# ============================================================
# 5. R5 26-Station Fit + Cross-Pol Null & Far Breakdown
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


def fit_26_stations_and_null_far_loso(pose_df: pd.DataFrame, method_pose_s: dict, method_pose_std: dict,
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
            st_rows.append({"station": st_name, "dx": float(g["dx_m"].mean()),
                            "dy": float(g["y_m"].mean()) if "y_m" in g.columns else 0.0,
                            "c0": 0.0, "a": 0.0, "b": 0.0, "e0": 0.0, "ea": 0.0, "eb": 0.0, "r_med": 0.0, "rbias": 0.0})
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

    model_recs, zone_recs, null_far_recs = [], [], []
    r5_summary = {"eq5_source": eq5_src, "used_upstream_model": use_up, "n_stations": len(base_st), "methods": {}}

    for m in METHODS:
        cur_st = base_st.copy(deep=True)
        st_eta, st_rms = [], []
        for i, row in cur_st.iterrows():
            grp = matched[matched["station"] == row["station"]]
            deg = grp["psi_deg"].to_numpy(float); val = grp[f"s_{m}"].to_numpy(float)
            ok = np.isfinite(deg) & np.isfinite(val)
            deg, val = deg[ok], val[ok]
            if len(deg) < 5: continue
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
            st_rms.append(float(np.sqrt(np.mean((val - X2 @ coef) ** 2))))
            st_eta.append(float(math.hypot(coef[1], coef[2])))

        model_recs.extend(cur_st.assign(calibration=m).to_dict(orient="records"))
        sigma_p = float(matched[f"packet_std_{m}"].median())
        m_info = {"sigma_p_median": round(sigma_p, 6), "eta_median": round(float(np.median(st_eta)), 5),
                  "fit_rms_median": round(float(np.median(st_rms)), 5), "loso": {}}

        for kind in ("M5", "M4"):
            res_rows = []
            c1_a, c1_b = [], []
            for i, row in cur_st.iterrows():
                grp = matched[matched["station"] == row["station"]]
                if len(grp) == 0: continue
                dx_g = grp["dx_m"].to_numpy(float)
                psi_g = np.deg2rad(grp["psi_deg"].to_numpy(float))
                val_g = grp[f"s_{m}"].to_numpy(float)
                prim_g = grp["s_PRIMARY"].to_numpy(float)
                pred_g = _pred_loso(cur_st, i, kind, dx_g, psi_g)
                zid = _zid(float(row["dx"]))
                for pr_i, v_i, p_i, sp_i in zip(grp["pose_row"].to_numpy(int), val_g, pred_g, prim_g):
                    if np.isfinite(v_i) and np.isfinite(p_i):
                        res_rows.append((zid, float(v_i - p_i), abs(float(sp_i)) > XPOL_NULL_S_THRESH))
                        ts = method_txn_by_pose[m].get(pr_i)
                        if ts is not None and len(ts) >= 5:
                            rt = ts - p_i; c1_a.append(rt[:-1]); c1_b.append(rt[1:])
            c1_v = float(np.corrcoef(np.concatenate(c1_a), np.concatenate(c1_b))[0, 1]) if c1_a else np.nan
            kap = (1.0 + c1_v) / (1.0 - c1_v) if (np.isfinite(c1_v) and c1_v < 0.999) else np.nan
            res_df = pd.DataFrame(res_rows, columns=["zone_id", "error", "is_xpol_null"])
            z_dict = {}
            for zid, zname in enumerate(ZONES):
                ez = res_df.loc[res_df["zone_id"] == zid, "error"].to_numpy(float)
                rmse = float(np.sqrt(np.mean(ez ** 2))) if len(ez) else np.nan
                rr = float(ref_r_map[kind][zid])
                zone_recs.append({"model": kind, "zone": zname, "loso_s_rms": rmse, "loso_r_rms": rr,
                                  "R_ss": rmse ** 2 + sigma_p ** 2 if np.isfinite(rmse) else np.nan,
                                  "R_rr": rr ** 2, "calibration": m, "sigma_p": sigma_p,
                                  "c1_lag1_loso": c1_v, "kappa_s_sweep": kap})
                z_dict[zname] = round(rmse, 6) if np.isfinite(rmse) else None
            if kind == "M5":
                # Dedicated Cross-Pol Null vs Balanced x Zone LOSO breakdown
                for z_lbl, z_mask in [("all", np.ones(len(res_df), dtype=bool)),
                                      ("near", res_df["zone_id"] == 0),
                                      ("mid", res_df["zone_id"] == 1),
                                      ("far", res_df["zone_id"] == 2)]:
                    for pol_lbl, pol_mask in [("all_pol", np.ones(len(res_df), dtype=bool)),
                                              ("xpol_null", res_df["is_xpol_null"].to_numpy(bool)),
                                              ("balanced", ~res_df["is_xpol_null"].to_numpy(bool))]:
                        sel = z_mask & pol_mask
                        e_sub = res_df.loc[sel, "error"].to_numpy(float)
                        null_far_recs.append({
                            "method": m, "zone": z_lbl, "pol_regime": pol_lbl, "n_poses": int(sel.sum()),
                            "loso_rms": float(np.sqrt(np.mean(e_sub ** 2))) if len(e_sub) else np.nan,
                            "mean_err": float(np.mean(e_sub)) if len(e_sub) else np.nan,
                        })
            m_info["loso"][kind] = {**z_dict, "c1_lag1": round(c1_v, 5) if np.isfinite(c1_v) else None,
                                    "kappa_s_sweep": round(kap, 4) if np.isfinite(kap) else None}
        r5_summary["methods"][m] = m_info

    return pd.DataFrame(model_recs), pd.DataFrame(zone_recs), pd.DataFrame(null_far_recs), r5_summary


# ============================================================
# 6. S2 Residual Breakdown (Zone x Cross-Pol Null) & Optional EKF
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
    src_mod = src_mod.replace(old_ret, new_ret, 1)
    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(src_mod, "<v7 C6 run_ekf5f>", "exec"), ns)
    return ns["run_ekf5f"]


def find_base_txn_csv(run_id: str, stage_run: str | None, stage: Path | None,
                      extra_csv_dir: Path | None, manifest_entry: dict | None) -> Path | None:
    if manifest_entry and manifest_entry.get("base_csv"):
        p = Path(manifest_entry["base_csv"])
        if p.is_file(): return p
    roots = [d for d in (extra_csv_dir,
                         stage / "inputs" / "ekf_export" if stage else None,
                         stage / "short_inputs" / "ekf_export" if stage else None,
                         stage / "short_inputs" if stage else None) if d and d.is_dir()]
    stems = [run_id, run_id.replace("r30_", "")]
    if stage_run: stems = [stage_run] + stems
    for root in roots:
        for st in stems:
            for pat in (f"rf_txn_{st}.csv", f"rf_txn_{st}_recal.csv", f"{st}.csv"):
                p = root / pat
                if p.is_file(): return p
        for st in stems:
            hits = list(root.rglob(f"rf_txn_{st}.csv"))
            if hits: return hits[0]
    return None


def export_drive_v7_csv(run_id: str, x: dict, d: dict, tpl_model: dict, selfcals: dict,
                        params: dict, hw_BA_ns: float, frozen_scale: float,
                        base_csv: Path | None, out_dir: Path) -> dict:
    use_idx = np.where(d["primary_used"].astype(bool))[0]
    has_u = x["has_cir"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    txn_u = x["txn"][use_idx].astype(np.int64)
    beg_u = x["begin_us"][use_idx].astype(np.int64)
    s_prim_ref = d["s_PRIMARY"][use_idx].astype(np.float64)

    dbm_map, ext_stats = extract_6_methods_v7(x, d, use_idx, tpl_model, selfcals, params, hw_BA_ns, frozen_scale=frozen_scale)

    def _drive_agg(mat: np.ndarray) -> np.ndarray:
        mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
        a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return np.round((a - b) / (a + b), 5)

    s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
    prim_err = float(np.nanmax(np.abs(s_vecs["PRIMARY"] - s_prim_ref))) if len(use_idx) else None

    out_csv_path = out_dir / f"rf_txn_{run_id}_v7.csv"
    if base_csv is not None and base_csv.is_file():
        base_df = pd.read_csv(base_csv)
        out_df = base_df.iloc[:, :min(BASE_DRIVE_COLS_N, len(base_df.columns))].copy()
        key_to_row = {(int(r.txn), int(r.begin_us)): idx for idx, r in enumerate(out_df.itertuples(index=False)) if pd.notna(r.begin_us)}
        common_v = np.ones(len(use_idx), dtype=bool)
        for m in METHODS:
            common_v &= np.isfinite(s_vecs[m]) & (np.abs(s_vecs[m]) <= 1.0)
        for m in METHODS:
            out_df[f"s_{m}"] = np.nan
        out_df["s_common_valid"] = False
        for i_loc in range(len(use_idx)):
            bi = key_to_row.get((int(txn_u[i_loc]), int(beg_u[i_loc])), -1)
            if bi < 0 or not common_v[i_loc]: continue
            if "ok" in out_df.columns and str(out_df.at[bi, "ok"]).lower() != "true": continue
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

    return {
        "out_csv": str(out_csv_path),
        "extraction": {**ext_stats, "primary_txn_repro_max_err": prim_err, "common_valid_rows": n_joined},
    }


def run_s2_and_optional_ekf_v7(stage: Path, out_dir: Path, run_stage_map: dict[str, str],
                               model_df: pd.DataFrame, zone_df: pd.DataFrame, skip_ekf: bool = False):
    with TemporaryDirectory(prefix="cir_v7_proto_", dir=stage.parent) as tmp_dir:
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

        cont_ekf = None if skip_ekf else build_cont_ekf(common_rs)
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
                policies[m, model] = {"geom22": common_rs.Model4(st22, model, "elev"), "rss": rss}

        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        for run_id, stage_run in run_stage_map.items():
            if stage_run not in common_rs.STARTS.index:
                continue
            common_rs.use_run(stage_run)
            u, truth, base_x = common_rs.load_run(stage_run)
            v7_df = pd.read_csv(out_dir / f"rf_txn_{run_id}_v7.csv")
            v7_ok = v7_df.loc[v7_df["ok"].eq(True)].copy() if "ok" in v7_df.columns else v7_df.copy()
            if len(v7_ok) == len(base_x) and np.array_equal(v7_ok["txn"].to_numpy(), base_x["txn"].to_numpy()):
                obs_mat = v7_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
            else:
                v7_idx = v7_ok.drop_duplicates("txn").set_index("txn")
                obs_mat = v7_idx.reindex(base_x["txn"].to_numpy())[[f"s_{m}" for m in METHODS]].to_numpy(float)

            # S2 Open-Loop residuals (st22, M5) with Zone AND Cross-Pol Null slices!
            xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            z_arr = common_rs.zidx(xx - common_rs.AXd)
            s_prim_col = obs_mat[:, 0]
            is_xpol = np.abs(s_prim_col) > XPOL_NULL_S_THRESH

            slice_defs = [
                ("all", np.ones(len(z_arr), dtype=bool)),
                ("near", z_arr == 0),
                ("mid", z_arr == 1),
                ("far", z_arr == 2),
                ("xpol_null", is_xpol),
                ("balanced", ~is_xpol),
                ("far_xpol_null", (z_arr == 2) & is_xpol),
                ("near_mid_xpol_null", (z_arr < 2) & is_xpol),
            ]
            for i_m, m in enumerate(METHODS):
                res = obs_mat[:, i_m] - policies[m, "M5"]["geom22"].hs(xx, psi)[0]
                v_m = np.isfinite(res)
                for sl_lbl, sl_mask in slice_defs:
                    sel = v_m & sl_mask
                    paired = sel[1:] & sel[:-1]
                    rho = float(np.corrcoef(res[:-1][paired], res[1:][paired])[0, 1]) if paired.sum() > 2 else np.nan
                    rms_s = float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else np.nan
                    s2_rows.append({
                        "run": run_id, "method": m, "slice": sl_lbl, "n_txn": int(sel.sum()),
                        "rms": rms_s,
                        "mean_res": float(np.mean(res[sel])) if sel.any() else np.nan,
                        "lag1_corr": rho,
                    })

            if skip_ekf:
                continue

            # Fixed C7_fixed & C6_matched EKF (R2, M5)
            end_t = min(float(base_x.t.max()), float(truth.t.max()))
            r2_t0 = float(dict(common_rs.bases(stage_run, base_x, truth))["R2"])
            rrr_c6 = KAPPA_R_SWEEP * common_rs.RR["elev"]
            rss_prim = policies["PRIMARY", "M5"]["rss"]
            for mi, m in enumerate(METHODS):
                obs_df = base_x.assign(s=obs_mat[:, mi])
                pol = policies[m, "M5"]
                for reg, rss_use in (("C7_fixed", rss_prim), ("C6_matched", pol["rss"])):
                    per, _, _, (tt, h, xy, ne) = cont_ekf(
                        U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2",
                        t0=r2_t0, t1=end_t, rss=rss_use, rrr=rrr_c6, dyf=DYF,
                        variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=True,
                    )
                    l60 = (tt - tt[0]) > (tt[-1] - tt[0] - 60.0)
                    h_rmse = np.sqrt(np.mean(h ** 2, axis=0))
                    l60_rmse = np.sqrt(np.mean(h[l60] ** 2, axis=0))
                    xy_cm = 100.0 * np.sqrt(np.mean(xy ** 2, axis=0))
                    ne_m = np.mean(ne, axis=0)
                    ekf_summ_rows.append({
                        "run": run_id, "basis": "R2", "regime": reg, "model": "M5", "method": m,
                        "head_rmse_med_deg": float(np.median(h_rmse)),
                        "head_rmse_max_deg": float(np.max(h_rmse)),
                        "last60_rmse_med_deg": float(np.median(l60_rmse)),
                        "n_seeds_last60_gt6": int(np.sum(l60_rmse > 6.0)),
                        "xy_rmse_med_cm": float(np.median(xy_cm)),
                        "nees3_med": float(np.median(ne_m)),
                    })
                    for si, sd in enumerate(per.seed.to_numpy(int)):
                        ekf_seed_rows.append({
                            "run": run_id, "basis": "R2", "regime": reg, "model": "M5", "method": m,
                            "seed": int(sd), "head_rmse_deg": float(h_rmse[si]),
                            "xy_rmse_cm": float(xy_cm[si]), "nees3": float(ne_m[si]),
                        })

        return pd.DataFrame(s2_rows), pd.DataFrame(ekf_summ_rows), pd.DataFrame(ekf_seed_rows)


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
    ap.add_argument("--manifest", type=Path, default=None, help="Optional JSON mapping per run: stage_run, base_csv")
    ap.add_argument("--stage", type=Path, default=None, help="Upstream baseline stage directory")
    ap.add_argument("--eq5-archive", type=Path, default=None, help="Optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip")
    ap.add_argument("--skip-ekf", action="store_true", help="Run fast open-loop R5 + S2 null/Far prototype only")
    ap.add_argument("--out-dir", type=Path, default=Path("./cir_v7_proto_out"))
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

    # 1. Bench absorber_03 continuous templates & differential self-cal
    print("[1/5] Building continuous templates & bench self-cal on absorber_03...")
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag("absorber_03", len(x_abs["frame_id"]), [diag_dir]))
    tpl_model = build_continuous_absorber_templates(x_abs, d_abs)
    selfcals, bench_rep = fit_bench_selfcals_v7(x_abs, d_abs, tpl_model, params)

    # 2. Estimate hardware port delay offset hw_BA SOLELY from stationary R5_sweep Near balanced poses
    print("[2/5] Estimating December hardware delay hw_BA & extracting 6 v7 methods on R5_sweep...")
    x_r5 = load_pair(cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag("R5_sweep", len(x_r5["frame_id"]), [diag_dir]))
    pose_df = pd.read_csv(diag_dir / "R5_pose_PRIMARY.csv")
    hw_info = estimate_r5_hardware_delay_offset_ns(x_r5, d_r5, pose_df, params)
    hw_BA_ns = float(hw_info["hw_BA_ns"])
    print(f"      R5 Near-balanced hw_BA = {hw_BA_ns:+.4f} ns (n={hw_info['n_used']}, ABA={hw_info['hw_BA_ABA_med_ns']}, BAB={hw_info['hw_BA_BAB_med_ns']})")

    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    rep_r5 = x_r5["repeat_port"][use_r5].astype(np.int64)
    pr_r5 = d_r5["primary_pose_row"][use_r5].astype(np.int64)
    r5_dbm_map, r5_ext_stats = extract_6_methods_v7(x_r5, d_r5, use_r5, tpl_model, selfcals, params, hw_BA_ns, frozen_scale=None)
    frozen_r5_scale = float(r5_ext_stats["scale_used"])
    print(f"      R5 Clock Alignment Audit: {r5_ext_stats['diag_strong_guide']['clock_alignment_audit']}")
    print(f"      R5 CFAR rescued earlier pole: {r5_ext_stats['diag_mp_cfar']['cfar_rescued_earlier_pct']}%")

    def _r5_agg(mat: np.ndarray) -> np.ndarray:
        M = np.round(mat, 4)
        a = np.where(rep_r5 == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
        b = np.where(rep_r5 == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
        return np.tanh((a - b) * math.log(10.0) / 20.0)

    pose_to_idx: dict[int, list[int]] = {}
    for i_loc, pr_i in enumerate(pr_r5):
        if pr_i >= 0: pose_to_idx.setdefault(int(pr_i), []).append(i_loc)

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

    model_df, zone_df, null_far_df, r5_summary = fit_26_stations_and_null_far_loso(
        pose_df, method_pose_s, method_pose_std, method_txn_by_pose, stage, args.eq5_archive
    )
    model_df.to_csv(out_dir / "station_model_v7.csv", index=False)
    zone_df.to_csv(out_dir / "zone_table_v7.csv", index=False)
    null_far_df.to_csv(out_dir / "02_v7_r5_null_far_breakdown.csv", index=False)

    # 3. Extract R13 (B, C2) and R30 (6 drives)
    drive_reports, run_stage_map = {}, {}
    for run_id in ("B", "C2"):
        npz_p = find_file(f"{run_id}.npz", [cir_dir, b_cir_dir, diag_dir])
        if npz_p is None: continue
        x_d = load_pair(npz_p)
        d_d = align_diag_by_frame_id(x_d, load_diag(run_id, len(x_d["frame_id"]), [diag_dir, b_cir_dir, cir_dir]))
        base_csv = find_base_txn_csv(run_id, run_id, stage, None, manifest.get(run_id))
        print(f"[3/5] Extracting 6 v7 methods on R13 '{run_id}'...")
        drive_reports[run_id] = export_drive_v7_csv(run_id, x_d, d_d, tpl_model, selfcals, params, hw_BA_ns, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = manifest.get(run_id, {}).get("stage_run", run_id)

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
        if x_r is None: continue
        stage_run = mentry.get("stage_run", run_id.replace("r30_", "") + "_rf")
        base_csv = find_base_txn_csv(run_id, stage_run, stage, args.r30_csv_dir.resolve() if args.r30_csv_dir else None, mentry)
        print(f"[3/5] Extracting 6 v7 methods on R30 '{run_id}'...")
        drive_reports[run_id] = export_drive_v7_csv(run_id, x_r, d_r, tpl_model, selfcals, params, hw_BA_ns, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = stage_run

    # 4. S2 Residual Breakdown (Cross-Pol Null & Far) + Optional EKF
    s2_summary = {}
    if stage is not None and run_stage_map:
        print(f"[4/5] Running S2 Cross-Pol Null / Far breakdown {'(skipping EKF)' if args.skip_ekf else '+ C7_fixed/C6_matched EKF'}...")
        s2_df, ekf_summ_df, ekf_seed_df = run_s2_and_optional_ekf_v7(stage, out_dir, run_stage_map, model_df, zone_df, skip_ekf=args.skip_ekf)
        if len(s2_df):
            s2_df.to_csv(out_dir / "03_v7_drive_residuals_S2_null_far.csv", index=False)
            for sl in ("all", "near", "mid", "far", "xpol_null", "far_xpol_null", "near_mid_xpol_null"):
                ps = s2_df[s2_df["slice"] == sl].pivot(index="run", columns="method", values="rms")
                if "PRIMARY" in ps.columns and "V6_ContTpl_RXBackoff" in ps.columns:
                    s2_summary[sl] = {
                        m: {
                            "mean_pct_vs_PRIMARY": round(float(((ps[m] / ps["PRIMARY"] - 1.0) * 100.0).mean()), 2),
                            "mean_pct_vs_V6_RXBackoff": round(float(((ps[m] / ps["V6_ContTpl_RXBackoff"] - 1.0) * 100.0).mean()), 2),
                        }
                        for m in METHODS
                    }
        if len(ekf_summ_df):
            ekf_summ_df.to_csv(out_dir / "04_v7_ekf_summary.csv", index=False)
        if len(ekf_seed_df):
            ekf_seed_df.to_csv(out_dir / "05_v7_ekf_per_seed.csv", index=False)
    else:
        print("[4/5] Skipping S2/EKF (--stage omitted).")

    print("[5/5] Saving v7 prototype report...")
    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "methods": list(METHODS),
        "hyperparameters": {
            "cfar_gamma": CFAR_GAMMA, "strong_guide_min_mp_gap": STRONG_GUIDE_MIN_MP_GAP,
            "strong_guide_close_ridge": STRONG_GUIDE_CLOSE_RIDGE,
            "rx_backoff_center_width_dbm": [RX_BACKOFF_CENTER_DBM, RX_BACKOFF_WIDTH_DB],
            "xpol_null_s_thresh": XPOL_NULL_S_THRESH, "frozen_r5_scale": frozen_r5_scale,
        },
        "bench_absorber": bench_rep,
        "r5_hardware_delay_hw_BA": hw_info,
        "r5_extraction": r5_ext_stats,
        "r5_26station_models": r5_summary,
        "drives": drive_reports,
        "s2_pooled_null_far_summary": s2_summary,
    }
    (out_dir / "01_v7_polarimetric_proto_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Upload these files in {out_dir}:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
