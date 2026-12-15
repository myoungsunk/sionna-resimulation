#!/usr/bin/env python3
"""
EKF v3 Model Continuity Ablation: 22-Station Deduplication & Continuous Variance Model
Tests whether eliminating the two numerical discontinuities discovered in Step 0 traces
  (1) 26 -> 22 unique-x station merge (removing 1.84-3.39 cm duplicate pairs & H_x spikes up to 8.1 m^-1)
  (2) Continuous R_ss(|dx|), R_rr(|dx|), dyf(|dy|) (removing the 2.1x variance cliff at |dx|=2.00 m)
  (3) Optional C^1-smooth PCHIP interpolation of h_s(x, psi) on the 22-station grid
resolves the B Loop bimodal bifurcation (M4 vs M5, R2 vs box) and establishes an artifact-free
comparison of all 6 CIR extractors on BOTH B (Loop) and C2 (Zigzag).

Strict no-leakage invariants:
  - Frozen v4 observations (rf_txn_B_v4.csv, rf_txn_C2_v4.csv) and frozen R5 tables
    (station_model_v4.csv, zone_table_v4.csv) are read-only and unchanged.
  - Zero new parameters fitted to driving data: continuous variance uses the exact 3 zone centers
    |dx| = [0.4, 1.4, 2.65] m and |dy| = [0.075, 0.25, 0.40] m with the frozen zone table values.
  - Parity check verifies C0_st26_stepR_kr1 matches upstream rs.run_ekf5f to 1e-12 on B & C2.

Example:
  python ekf_v3_model_continuity_test.py \
      --stage <path to upstream baseline stage> \
      --r5-dir <folder with station_model_v4.csv & zone_table_v4.csv> \
      --b-dir <folder with rf_txn_B_v4.csv> \
      --c2-dir <folder with rf_txn_C2_v4.csv> \
      --out-dir ./ekf_v3_continuity_out
"""
import argparse
import json
import math
import os
import re
import shutil
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

try:
    from scipy.interpolate import PchipInterpolator
except ImportError:
    PchipInterpolator = None

METHODS = (
    "PRIMARY",
    "CIR_3tap",
    "Deconv_MP_indep",
    "Deconv_MP_cons",
    "Hybrid_RX_3tap_MP",
    "Hybrid_Zone_Geom_MP",
)
MODELS = ("M5", "M4")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]
BOX_OFFSET = {"B": 49.8, "C2": 41.7}
B_LAP_BOUNDARY = 544.2
KAPPA_S_BASE = 7.309
KAPPA_R_SWEEP = 6.98
DYF = np.array([1.0, 1.68, 1.27])
MERGE_GAP_M = 0.05  # Merge duplicate stations within 5 cm (26 -> 22 unique x stations)

# Zone center knots for continuous variance interpolation (no extra fitted parameters)
ZONE_DX_KNOTS = np.array([0.40, 1.40, 2.65])   # Midpoints of [0, 0.8], [0.8, 2.0], [2.0, 3.3]
ZONE_DY_KNOTS = np.array([0.075, 0.25, 0.40])  # Midpoints of [0, 0.15], [0.15, 0.35], [0.35, 0.45]

TRACE_SEEDS = (10, 11)

# 2x2 Continuity Ablation at kappa_r=1.0 and kappa_r=6.98 + C^1 PCHIP test (Variant A)
CONFIGS = [
    dict(name="C0_st26_stepR_kr1",           grid="st26",       cont_r=False, kappa_r=1.0,           rss_mode="matched"),
    dict(name="C1_st22_stepR_kr1",           grid="st22_lin",   cont_r=False, kappa_r=1.0,           rss_mode="matched"),
    dict(name="C2_st26_contR_kr1",           grid="st26",       cont_r=True,  kappa_r=1.0,           rss_mode="matched"),
    dict(name="C3_st22_contR_kr1",           grid="st22_lin",   cont_r=True,  kappa_r=1.0,           rss_mode="matched"),
    dict(name="C4_st26_stepR_kr6.98",        grid="st26",       cont_r=False, kappa_r=KAPPA_R_SWEEP, rss_mode="matched"),
    dict(name="C5_st22_stepR_kr6.98",        grid="st22_lin",   cont_r=False, kappa_r=KAPPA_R_SWEEP, rss_mode="matched"),
    dict(name="C6_st22_contR_kr6.98_matched",grid="st22_lin",   cont_r=True,  kappa_r=KAPPA_R_SWEEP, rss_mode="matched"),
    dict(name="C7_st22_contR_kr6.98_fixed",  grid="st22_lin",   cont_r=True,  kappa_r=KAPPA_R_SWEEP, rss_mode="fixed"),
    dict(name="C8_st22_pchip_contR_kr6.98",  grid="st22_pchip", cont_r=True,  kappa_r=KAPPA_R_SWEEP, rss_mode="matched"),
]

KEY_PER_SEED_CONFIGS = {
    "C0_st26_stepR_kr1",
    "C3_st22_contR_kr1",
    "C4_st26_stepR_kr6.98",
    "C6_st22_contR_kr6.98_matched",
    "C7_st22_contR_kr6.98_fixed",
    "C8_st22_pchip_contR_kr6.98",
}


# ============================================================
# 1. Upstream Initialization & Dynamic Continuous-R Hook
# ============================================================

def init_baseline(stage: Path, work: Path):
    code = stage / "code"
    for name in ("sweep_txn.pkl", "mapicp_B.pkl", "mapicp_C2.pkl"):
        src = stage / "work" / name
        if src.exists():
            shutil.copyfile(src, work / name)
    (work / "out").mkdir(exist_ok=True)
    os.environ.update(
        BC2_ROOT=str(stage / "inputs"),
        BC2_WORK=str(work),
        WORK=str(work),
        SR_ROOT=str(stage / "short_inputs"),
        SR_WORK=str(work),
        EQ5_DATA=str(stage / "eq5"),
    )
    os.environ.pop("TRUTH_DELTA", None)
    sys.path[:0] = [str(code), str(code / "rs")]
    import common_rs
    from ekf_v2 import GATE, SEEDS

    if GATE != 10.83 or list(SEEDS) != list(range(10, 30)):
        raise ValueError(f"Upstream GATE ({GATE}) or SEEDS ({list(SEEDS)}) differ from handover")
    return common_rs


def build_instrumented_ekf(rs):
    """
    Instrument upstream rs.src (run_ekf5f) cleanly:
      - Adds `cont_r=False` (continuous interpolation of R_ss(|dx|), R_rr(|dx|), dyf(|dy|) across zone centers)
      - Adds `record_seeds=None` for Step-level trace capture
      - Exposes rej, nupd, nis_r, nis_s, rec_rows
      - Preserves 0.0 bit-for-bit parity when cont_r=False.
    """
    src = rs.src

    # 1. Add optional kwargs using parenthesis-depth matching
    m_def = re.search(r"def\s+run_ekf5f\s*\(", src)
    if not m_def:
        raise ValueError("Could not locate def run_ekf5f(...) signature in rs.src")
    pos = m_def.end() - 1
    depth = 0
    close_idx = -1
    for i in range(pos, len(src)):
        if src[i] == "(":
            depth += 1
        elif src[i] == ")":
            depth -= 1
            if depth == 0:
                close_idx = i
                break
    if close_idx < 0:
        raise ValueError("Unbalanced parentheses in def run_ekf5f(...) signature")
    src_mod = src[:close_idx] + ", cont_r=False, record_seeds=None" + src[close_idx:]

    # 2. Replace `def rs(xx,yy): ...` with continuous-capable version + `_rrr_eval` + trace buffers
    rs_pat = re.compile(r"([ \t]*)(def\s+rs\s*\(\s*xx\s*,\s*yy\s*\)\s*:[^\n]+\n)")
    m_rs = rs_pat.search(src_mod)
    if not m_rs:
        raise ValueError("Could not locate def rs(xx,yy): in rs.src")
    ind = m_rs.group(1)
    dx_k = ZONE_DX_KNOTS.tolist()
    dy_k = ZONE_DY_KNOTS.tolist()
    new_rs_block = (
        f"{ind}def rs(xx,yy):\n"
        f"{ind}    if cont_r:\n"
        f"{ind}        return np.interp(np.abs(xx-AXd), {dx_k}, rss) * np.interp(np.abs(yy-AYd), {dy_k}, dyf)\n"
        f"{ind}    return rss[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)\n"
        f"{ind}def _rrr_eval(xx):\n"
        f"{ind}    if cont_r:\n"
        f"{ind}        return np.interp(np.abs(xx-AXd), {dx_k}, rrr)\n"
        f"{ind}    return rrr[zidx(xx-AXd)]\n"
        f"{ind}_rec_idx = [int(i) for i, _sd in enumerate(SEEDS) if record_seeds and int(_sd) in record_seeds]\n"
        f"{ind}_rec_rows = []\n"
        f"{ind}_nis_t = dict(r=[], s=[])\n"
    )
    src_mod = src_mod[:m_rs.start()] + new_rs_block + src_mod[m_rs.end():]

    # 3. Replace rrr[zidx(St[:,0]-AXd)] with _rrr_eval(St[:,0])
    pat_rrr = re.compile(r"rrr\s*\[\s*zidx\(\s*St\[:\s*,\s*0\]\s*-\s*AXd\s*\)\s*\]")
    n_rrr = len(pat_rrr.findall(src_mod))
    if n_rrr < 1:
        raise ValueError("Could not locate rrr[zidx(St[:,0]-AXd)] in rs.src")
    src_mod = pat_rrr.sub("_rrr_eval(St[:,0])", src_mod)

    # 4. Inject per-step diagnostic trace capture (zero overhead when record_seeds=None)
    trace_ext_supported = False
    pat_forq = re.compile(r"([ \t]*)(for\s+q\s+in\s+ups\s*:)")
    pat_ok = re.compile(r"([ \t]*)(nis\[q\]\+=ni\.tolist\(\);[^\n]+\n)")
    pat_outapp = re.compile(r"([ \t]*)(out\.append\(dict\([^\n]+\)\))")
    if pat_forq.search(src_mod) and pat_ok.search(src_mod) and pat_outapp.search(src_mod):
        m_fq = pat_forq.search(src_mod)
        src_mod = src_mod[:m_fq.start()] + f"{m_fq.group(1)}_step_rec = {{}}\n" + src_mod[m_fq.start():]

        m_ok = pat_ok.search(src_mod)
        ind_ok = m_ok.group(1)
        rec_q = (
            f"{ind_ok}_nis_t[q].append(row.t)\n"
            f"{ind_ok}if _rec_idx:\n"
            f"{ind_ok}    _step_rec[q] = (nu[_rec_idx].copy(), Sn[_rec_idx].copy(), ni[_rec_idx].copy(), (~ok[_rec_idx]).copy())\n"
        )
        src_mod = src_mod[:m_ok.end()] + rec_q + src_mod[m_ok.end():]

        m_oa = pat_outapp.search(src_mod)
        ind_oa = m_oa.group(1)
        rec_out = (
            f"\n{ind_oa}if _rec_idx:\n"
            f"{ind_oa}    _rec_rows.append(dict(\n"
            f"{ind_oa}        t=float(tt), x_t=float(tx(tt)), y_t=float(ty(tt)), p_t=float(tp(tt)),\n"
            f"{ind_oa}        St=St[_rec_idx].copy(), e=e[_rec_idx].copy(), nees=nees[_rec_idx].copy(),\n"
            f"{ind_oa}        Pdiag=np.diagonal(P[_rec_idx], axis1=1, axis2=2).copy(), step=_step_rec,\n"
            f"{ind_oa}    ))\n"
        )
        src_mod = src_mod[:m_oa.end()] + rec_out + src_mod[m_oa.end():]
        trace_ext_supported = True

    # 5. Expose full trace & diagnostics on return
    old_ret = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh)'
    new_ret = (
        'return per,ex,trace,('
        'np.array([o["t"] for o in out]),eh,exy,NE,'
        'np.array([o["ex"] for o in out]),'
        'np.array([o["ey"] for o in out]),'
        'np.array([o["rb"] for o in out]),'
        'dict(nis_t=_nis_t, rej=dict(locals().get("rej", {})), nupd=dict(locals().get("nupd", {})), '
        'nis_r=np.array(locals().get("nis", {}).get("r", []), dtype=float), '
        'nis_s=np.array(locals().get("nis", {}).get("s", []), dtype=float), '
        'rec_idx=locals().get("_rec_idx", []), rec_rows=locals().get("_rec_rows", [])))'
    )
    if src_mod.count(old_ret) != 1:
        raise ValueError("Unexpected upstream run_ekf5f return signature in rs.src")
    src_mod = src_mod.replace(old_ret, new_ret, 1)

    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(src_mod, "<ekf_v3_continuity instrumented run_ekf5f>", "exec"), ns)
    meta = {
        "cont_r_supported": True,
        "rrr_hooks": n_rrr,
        "trace_ext_supported": trace_ext_supported,
        "pchip_available": PchipInterpolator is not None,
    }
    return ns["run_ekf5f"], meta


# ============================================================
# 2. 26 -> 22 Station Deduplication & C^1 PCHIP Wrapper
# ============================================================

def merge_26_to_22_stations(st26: pd.DataFrame, merge_gap_m: float = MERGE_GAP_M) -> pd.DataFrame:
    """
    Cluster consecutive stations sorted by `dx` with gap < merge_gap_m (5 cm) into 22 unique-x stations.
    Averages all numeric columns (dx, dy, c0, a, b, e0, ea, eb, r_med, rbias, ...) per cluster so
    piecewise linear curves are exact pointwise averages with uniform ~0.30 m spacing.
    """
    df = st26.sort_values("dx").reset_index(drop=True)
    clusters: list[list[int]] = []
    for i in range(len(df)):
        if clusters and (float(df.at[i, "dx"]) - float(df.at[clusters[-1][-1], "dx"])) < merge_gap_m:
            clusters[-1].append(i)
        else:
            clusters.append([i])

    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    other_cols = [c for c in df.columns if c not in num_cols]

    rows = []
    for cl in clusters:
        sub = df.iloc[cl]
        rec = {}
        for c in num_cols:
            rec[c] = float(sub[c].mean())
        for c in other_cols:
            if c == "station" and len(cl) > 1:
                rec[c] = "+".join(str(v) for v in sub[c].tolist())
            else:
                rec[c] = sub[c].iloc[0]
        rows.append(rec)

    st22 = pd.DataFrame(rows)[df.columns].sort_values("dx").reset_index(drop=True)
    if len(st22) != 22:
        raise ValueError(f"Expected 22 merged stations, got {len(st22)}")
    min_gap = float(np.min(np.diff(st22["dx"].to_numpy(float))))
    if min_gap < 0.20:
        raise ValueError(f"Unexpected small spacing after merge: {min_gap:.4f} m")
    return st22


class PchipHSModel:
    """
    Wraps a 22-station upstream Model4 so `hr(x, y)` is 100% unchanged while `hs(x, psi)` uses
    C^1-smooth shape-preserving PCHIP interpolation along dx (zero derivative discontinuities).
    """
    def __init__(self, base_model, st22: pd.DataFrame, kind: str, axd: float):
        if PchipInterpolator is None:
            raise RuntimeError("scipy is required for PchipHSModel")
        self._base = base_model
        self._axd = float(axd)
        sub = st22.sort_values("dx").reset_index(drop=True)
        self._dx = sub["dx"].to_numpy(float)
        cols = ("c0", "a", "b") if kind == "M4" else ("e0", "ea", "eb")
        self._f0 = PchipInterpolator(self._dx, sub[cols[0]].to_numpy(float))
        self._fa = PchipInterpolator(self._dx, sub[cols[1]].to_numpy(float))
        self._fb = PchipInterpolator(self._dx, sub[cols[2]].to_numpy(float))
        self._d0 = self._f0.derivative()
        self._da = self._fa.derivative()
        self._db = self._fb.derivative()

    def hr(self, x, y):
        return self._base.hr(x, y)

    def hs(self, x, psi):
        dx_raw = np.asarray(x, dtype=float) - self._axd
        lo, hi = self._dx[0], self._dx[-1]
        in_rng = (dx_raw >= lo) & (dx_raw <= hi)
        dx_c = np.clip(dx_raw, lo, hi)
        c0 = self._f0(dx_c)
        ca = self._fa(dx_c)
        cb = self._fb(dx_c)
        c2 = np.cos(2.0 * psi)
        s2 = np.sin(2.0 * psi)
        hv = c0 + ca * c2 + cb * s2
        hx = np.where(in_rng, self._d0(dx_c) + self._da(dx_c) * c2 + self._db(dx_c) * s2, 0.0)
        hp = -2.0 * ca * s2 + 2.0 * cb * c2
        return hv, hx, hp


def audit_jacobian_continuity(policies: dict, axd: float, out_dir: Path) -> dict:
    """Measure max |H_x| across dx in [-3.3, +3.05] for st26 vs st22_lin vs st22_pchip."""
    x_grid = axd + np.linspace(-3.30, 3.04, 1269)  # 0.5 cm resolution
    psi_grid = np.deg2rad(np.linspace(-180.0, 180.0, 37)[:-1])
    rows = []
    summary = {}
    for m in METHODS:
        summary[m] = {}
        for model in ("M5", "M4"):
            for grid in ("st26", "st22_lin", "st22_pchip"):
                if (m, model, grid) not in policies:
                    continue
                geom = policies[m, model, grid]["geom"]
                hx_max_all = 0.0
                hx_p95_list = []
                hx_p019_max = 0.0
                p019_mask = (x_grid - axd >= 1.95) & (x_grid - axd <= 2.20)
                for p in psi_grid:
                    _, hx, _ = geom.hs(x_grid, np.full_like(x_grid, p))
                    ahx = np.abs(hx)
                    hx_max_all = max(hx_max_all, float(np.max(ahx)))
                    hx_p95_list.append(float(np.percentile(ahx, 95)))
                    hx_p019_max = max(hx_p019_max, float(np.max(ahx[p019_mask])))
                rows.append({
                    "method": m, "model": model, "grid": grid,
                    "max_abs_Hx_corridor": round(hx_max_all, 4),
                    "p95_abs_Hx_corridor": round(float(np.mean(hx_p95_list)), 4),
                    "max_abs_Hx_near_P019": round(hx_p019_max, 4),
                })
                if model == "M5":
                    summary[m][grid] = {
                        "max_abs_Hx": round(hx_max_all, 3),
                        "max_abs_Hx_P019": round(hx_p019_max, 3),
                    }
    pd.DataFrame(rows).to_csv(out_dir / "00_st26_vs_st22_jacobian_audit.csv", index=False)
    return summary


# ============================================================
# 3. Load Policies, Inputs, Summaries & Traces
# ============================================================

def load_all_policies(r5_dir: Path, rs) -> tuple[dict, pd.DataFrame]:
    coeff = pd.read_csv(r5_dir / "station_model_v4.csv").set_index(["calibration", "station"])
    zone = pd.read_csv(r5_dir / "zone_table_v4.csv").set_index(["calibration", "model", "zone"])
    policies = {}
    for m in METHODS:
        st26 = rs.ST.copy(deep=True)
        side = coeff.loc[m]
        if set(side.index) != set(st26.station):
            raise ValueError(f"{m}: station identities differ from rs.ST")
        st26[COEFFICIENTS] = side.loc[st26.station, COEFFICIENTS].to_numpy(dtype=float)
        st22 = merge_26_to_22_stations(st26)

        for model in MODELS:
            zsub = zone.loc[(m, model)].loc[list(ZONES)]
            rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
            m26 = rs.Model4(st26, model, "elev")
            m22 = rs.Model4(st22, model, "elev")
            policies[m, model, "st26"] = {"geom": m26, "rss": rss}
            policies[m, model, "st22_lin"] = {"geom": m22, "rss": rss}
            if PchipInterpolator is not None:
                policies[m, model, "st22_pchip"] = {"geom": PchipHSModel(m22, st22, model, float(rs.AXd)), "rss": rss}
    return policies, zone


def load_run_v4_input(run: str, run_dir: Path, stage: Path, rs):
    rs.use_run(run)
    u, truth, base_loaded = rs.load_run(run)
    orig = pd.read_csv(stage / "inputs" / "ekf_export" / f"rf_txn_{run}.csv")
    v4 = pd.read_csv(run_dir / f"rf_txn_{run}_v4.csv")
    if v4.columns[:len(orig.columns)].to_list() != orig.columns.to_list():
        raise ValueError(f"{run}: rf_txn_{run}_v4.csv baseline columns mismatch")
    pd.testing.assert_frame_equal(v4[orig.columns], orig, check_dtype=False, check_exact=True)
    v4_ok = v4.loc[v4.ok.eq(True)].copy()
    np.testing.assert_array_equal(v4_ok.txn.to_numpy(), base_loaded.txn.to_numpy())
    obs_mat = v4_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
    valid = np.isfinite(obs_mat)
    np.testing.assert_array_equal(valid, np.repeat(valid[:, :1], len(METHODS), axis=1))
    np.testing.assert_array_equal(valid[:, 0], v4_ok["s_common_valid"].to_numpy(dtype=bool))
    return u, truth, base_loaded, obs_mat


def segment_defs(rs, run: str, x, truth):
    row = rs.STARTS.loc[run]
    end = min(x.t.max(), truth.t.max())
    r2 = dict(rs.bases(run, x, truth))["R2"]
    box = float(row.p01_mono) + BOX_OFFSET[run]
    boundary = float(row.p01_mono) + B_LAP_BOUNDARY
    return (("R2", r2, end, None), ("box", box, end, boundary if run == "B" else None))


def summarize_run(run: str, basis: str, segment: str, lo: float, hi: float, exclusive: bool,
                  cfg: dict, model: str, arm: str, method: str, traces, per) -> tuple[dict, list[dict]]:
    tt, heading, horizontal, nees, _ex, _ey, _rb, diag = traces
    within = (tt >= lo) & ((tt < hi) if exclusive else (tt <= hi))
    h, xy, ne, t = heading[within], horizontal[within], nees[within], tt[within]
    rel_t = t - t[0]
    last60 = rel_t > rel_t[-1] - 60.0

    head_rmse = np.sqrt(np.mean(h ** 2, axis=0))
    head_p95 = np.percentile(np.abs(h), 95, axis=0)
    head_max_abs = np.max(np.abs(h), axis=0)
    last60_rmse = np.sqrt(np.mean(h[last60] ** 2, axis=0))
    xy_rmse_cm = 100.0 * np.sqrt(np.mean(xy ** 2, axis=0))
    nees_mean = np.mean(ne, axis=0)
    mirror = ((np.abs(h) > 30.0).mean(axis=0) > 0.10).astype(int)

    if segment == "full":
        np.testing.assert_allclose(per.head_rmse.to_numpy(), head_rmse, rtol=0, atol=1e-12)

    rej = diag.get("rej", {})
    nupd = diag.get("nupd", {})
    nis_r = diag.get("nis_r", np.array([]))
    nis_s = diag.get("nis_s", np.array([]))
    # Select NIS by the actual update time, then count gated observations per segment.
    if segment != "full":
        def sub(q, values):
            stamps = np.array(diag["nis_t"][q])
            mask = (stamps >= lo) & ((stamps < hi) if exclusive else (stamps <= hi))
            return values.reshape((-1, len(per)))[mask].ravel()
        nis_r, nis_s = sub("r", nis_r), sub("s", nis_s)
        rej = {"r": (nis_r>10.83).sum(), "s": (nis_s>10.83).sum()}
        nupd = {"r": nis_r.size, "s": nis_s.size}
    nupd_r = int(nupd.get("r", 0))
    nupd_s = int(nupd.get("s", 0))

    assert nupd_r == len(nis_r) and nupd_s == len(nis_s)
    assert all(int(rej[q])==int((z>10.83).sum()) for q,z in [('r',nis_r),('s',nis_s)])
    if segment=="full":
        np.testing.assert_allclose(100*per.xy_rmse.to_numpy(),xy_rmse_cm,rtol=0,atol=1e-12)
    q25_h, med_h, q75_h = np.percentile(head_rmse, [25, 50, 75])
    q25_xy, med_xy, q75_xy = np.percentile(xy_rmse_cm, [25, 50, 75])

    summ = {
        "run": run, "basis": basis, "segment": segment,
        "config": cfg["name"], "grid": cfg["grid"], "cont_r": cfg["cont_r"],
        "kappa_r": float(cfg["kappa_r"]), "rss_mode": cfg["rss_mode"],
        "model": model, "arm": arm, "method": method,
        "n_eval_txn": int(len(t)),
        "head_rmse_med_deg": float(med_h),
        "head_rmse_iqr_deg": float(q75_h - q25_h),
        "head_rmse_min_deg": float(np.min(head_rmse)),
        "head_rmse_max_deg": float(np.max(head_rmse)),
        "head_p95_med_deg": float(np.median(head_p95)),
        "head_max_abs_med_deg": float(np.median(head_max_abs)),
        "last60_rmse_med_deg": float(np.median(last60_rmse)),
        "n_seeds_last60_gt6": int(np.sum(last60_rmse > 6.0)),
        "xy_rmse_med_cm": float(med_xy),
        "xy_rmse_iqr_cm": float(q75_xy - q25_xy),
        "xy_rmse_max_cm": float(np.max(xy_rmse_cm)),
        "nees3_med": float(np.median(nees_mean)),
        "mirror_seeds": int(np.sum(mirror)),
        "nis_r_mean": float(np.mean(nis_r)) if nis_r.size else np.nan,
        "rej_r_pct": (100.0 * int(rej.get("r", 0)) / nupd_r) if nupd_r > 0 else np.nan,
        "nis_s_mean": float(np.mean(nis_s)) if nis_s.size else np.nan,
        "rej_s_pct": (100.0 * int(rej.get("s", 0)) / nupd_s) if nupd_s > 0 else np.nan,
    }

    seed_rows = []
    if segment == "full" and cfg["name"] in KEY_PER_SEED_CONFIGS:
        for si, sd in enumerate(per.seed.to_numpy(int)):
            seed_rows.append({
                "run": run, "basis": basis, "config": cfg["name"], "model": model, "arm": arm,
                "method": method, "seed": int(sd),
                "head_rmse_deg": float(head_rmse[si]),
                "head_max_abs_deg": float(head_max_abs[si]),
                "last60_rmse_deg": float(last60_rmse[si]),
                "xy_rmse_cm": float(xy_rmse_cm[si]),
                "nees3": float(nees_mean[si]),
            })
    return summ, seed_rows


def format_rec_rows(run: str, basis: str, config_name: str, model: str, method: str,
                    axd: float, diag: dict, seeds_list: list[int]) -> list[dict]:
    rec_rows = diag.get("rec_rows", [])
    rec_idx = diag.get("rec_idx", [])
    if not rec_rows or not rec_idx:
        return []
    t0 = rec_rows[0]["t"]
    out = []
    for rr in rec_rows:
        step = rr["step"]
        for loc_i, si in enumerate(rec_idx):
            sd = int(seeds_list[si])
            st = rr["St"][loc_i]
            er = rr["e"][loc_i]
            pdg = rr["Pdiag"][loc_i]
            row = {
                "run": run, "basis": basis, "config": config_name, "model": model, "method": method, "seed": sd,
                "t_rel_s": round(rr["t"] - t0, 3),
                "dx_true": round(rr["x_t"] - axd, 4),
                "y_true": round(rr["y_t"], 4),
                "psi_true_deg": round(math.degrees(rr["p_t"]), 2),
                "ex_m": round(float(er[0]), 4),
                "ey_m": round(float(er[1]), 4),
                "eh_deg": round(math.degrees(float(er[2])), 3),
                "bg_deg_s": round(math.degrees(float(st[3])), 5),
                "br_m": round(float(st[4]), 4),
                "std_x_m": round(math.sqrt(max(float(pdg[0]), 0.0)), 4),
                "std_psi_deg": round(math.degrees(math.sqrt(max(float(pdg[2]), 0.0))), 3),
                "nees3": round(float(rr["nees"][loc_i]), 3),
            }
            for q in ("r", "s"):
                if q in step:
                    nu_q, sn_q, ni_q, rj_q = step[q]
                    row[f"nu_{q}"] = round(float(nu_q[loc_i]), 4)
                    row[f"std_S_{q}"] = round(math.sqrt(max(float(sn_q[loc_i]), 0.0)), 4)
                    row[f"nis_{q}"] = round(float(ni_q[loc_i]), 3)
                    row[f"rej_{q}"] = int(rj_q[loc_i])
                else:
                    row[f"nu_{q}"] = np.nan
                    row[f"std_S_{q}"] = np.nan
                    row[f"nis_{q}"] = np.nan
                    row[f"rej_{q}"] = np.nan
            out.append(row)
    return out


def should_record_trace(run: str, basis: str, cfg_name: str, model: str, arm: str, method: str) -> bool:
    if run != "B" or basis != "R2" or arm != "H2" or model != "M5":
        return False
    return (cfg_name in ("C0_st26_stepR_kr1", "C3_st22_contR_kr1", "C6_st22_contR_kr6.98_matched", "C8_st22_pchip_contR_kr6.98")
            and method in ("PRIMARY", "Deconv_MP_indep", "Hybrid_RX_3tap_MP"))


# ============================================================
# 4. Main Execution
# ============================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", type=Path, required=True, help="Upstream baseline stage directory")
    ap.add_argument("--v4-dir", type=Path, default=None, help="Single folder if all v4 files are together")
    ap.add_argument("--r5-dir", type=Path, default=None, help="Folder with station_model_v4.csv & zone_table_v4.csv")
    ap.add_argument("--b-dir", type=Path, default=None, help="Folder with rf_txn_B_v4.csv")
    ap.add_argument("--c2-dir", type=Path, default=None, help="Folder with rf_txn_C2_v4.csv")
    ap.add_argument("--out-dir", type=Path, default=Path("./ekf_v3_continuity_out"))
    args = ap.parse_args()

    stage = args.stage.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    b_dir = args.b_dir or args.v4_dir
    c2_dir = args.c2_dir or args.v4_dir
    r5_dir = args.r5_dir or args.v4_dir or c2_dir or b_dir
    if r5_dir is None:
        raise ValueError("Provide --v4-dir or --r5-dir along with --b-dir / --c2-dir")
    r5_dir = r5_dir.resolve()

    run_dirs = {}
    if b_dir is not None and (b_dir.resolve() / "rf_txn_B_v4.csv").exists():
        run_dirs["B"] = b_dir.resolve()
    if c2_dir is not None and (c2_dir.resolve() / "rf_txn_C2_v4.csv").exists():
        run_dirs["C2"] = c2_dir.resolve()
    if not run_dirs:
        raise FileNotFoundError("No rf_txn_B_v4.csv or rf_txn_C2_v4.csv found")

    t0 = time.time()
    all_summ, all_seeds, all_traces = [], [], []
    parity_check = {}

    with TemporaryDirectory(prefix="ekf_v3_cont_", dir=out_dir) as tmp_dir:
        rs = init_baseline(stage, Path(tmp_dir))
        inst_ekf, hook_meta = build_instrumented_ekf(rs)
        print(f"[1/4] Instrumented run_ekf5f: {hook_meta}")

        assert all(hook_meta.values()) and hook_meta["rrr_hooks"]==1, hook_meta
        policies, _ = load_all_policies(r5_dir, rs)
        jac_audit = audit_jacobian_continuity(policies, float(rs.AXd), out_dir)
        print("[2/4] Jacobian audit (PRIMARY M5 max |H_x|):", jac_audit["PRIMARY"])

        seeds_list = list(range(10, 30))

        for run, rdir in run_dirs.items():
            print(f"[3/4] Running {run} across {len(CONFIGS)} continuity configs x 6 methods x M5/M4...")
            u, truth, base_x, obs_mat = load_run_v4_input(run, rdir, stage, rs)
            bases = segment_defs(rs, run, base_x, truth)

            if os.environ.get("CONT_PART"):
                which, model_choice = os.environ["CONT_PART"].split("_")
                bases = [row for row in bases if row[0]==which]
                assert json.loads((out_dir.parent/"parity.json").read_bytes())["parity_check"][run]["max_seed_diff_vs_upstream"]==0
            else:
                # Bit-for-bit parity check vs unpatched rs.run_ekf5f
                _, r2_start, r2_end, _ = bases[0]
                p_pol = policies["PRIMARY", "M5", "st26"]
                obs_p = base_x.assign(s=obs_mat[:, 0])
                per_orig, _, _, _ = rs.run_ekf5f(
                    U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H2", t0=r2_start, t1=r2_end,
                    rss=p_pol["rss"], rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                    zupt=True, s_far_off=False,
                )
                per_inst, _, _, _ = inst_ekf(
                    U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H2", t0=r2_start, t1=r2_end,
                    rss=p_pol["rss"], rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                    zupt=True, s_far_off=False, cont_r=False,
                )
                np.testing.assert_allclose(per_inst.head_rmse.to_numpy(), per_orig.head_rmse.to_numpy(), rtol=0, atol=1e-12)
                np.testing.assert_allclose(per_inst.xy_rmse.to_numpy(), per_orig.xy_rmse.to_numpy(), rtol=0, atol=1e-12)
                parity_check[run] = {
                    "PRIMARY_R2_H2_M5_head_med_deg": round(float(np.median(per_inst.head_rmse)), 6),
                    "PRIMARY_R2_H2_M5_xy_med_cm": round(float(100.0 * np.median(per_inst.xy_rmse)), 4),
                    "max_seed_diff_vs_upstream": float(np.max(np.abs(per_inst.head_rmse - per_orig.head_rmse))),
                }
                np.testing.assert_array_equal(per_inst.head_rmse, per_orig.head_rmse)
                np.testing.assert_array_equal(per_inst.xy_rmse, per_orig.xy_rmse)
                np.testing.assert_allclose(np.median(per_inst.head_rmse), {"B":5.851413,"C2":2.157214}[run],rtol=0,atol=2e-6)
                parity_check[run]["max_seed_xy_diff_m_vs_upstream"]=float(np.max(np.abs(per_inst.xy_rmse-per_orig.xy_rmse)))
                print(f"      {run} Parity PASS: {parity_check[run]['PRIMARY_R2_H2_M5_head_med_deg']} deg / {parity_check[run]['PRIMARY_R2_H2_M5_xy_med_cm']} cm")
    
            if os.environ.get("CONT_PARITY_ONLY")=="1":
                continue
            for basis, start, end, lap in bases:
                segments = [("full", start, end, False)]
                if lap is not None:
                    segments += [("lap1", start, lap, True), ("lap2_partial", lap, end, False)]

                for cfg in CONFIGS:
                    if cfg["grid"] == "st22_pchip" and not hook_meta["pchip_available"]:
                        print(f"      [WARN] Skipping {cfg['name']} (scipy unavailable)")
                        continue
                    rrr_scaled = float(cfg["kappa_r"]) * rs.RR["elev"]

                    print(run,basis,cfg["name"],flush=True)
                    for model in ((model_choice,) if os.environ.get("CONT_PART") else MODELS):
                        p_ref_rss = policies["PRIMARY", model, cfg["grid"]]["rss"]
                        for mi, m in enumerate(METHODS):
                            obs_df = base_x.assign(s=obs_mat[:, mi])
                            pol = policies[m, model, cfg["grid"]]
                            rss_use = p_ref_rss if cfg["rss_mode"] == "fixed" else pol["rss"]
                            do_rec = should_record_trace(run, basis, cfg["name"], model, "H2", m)

                            if "MANAGED_PROCESS_STOP_FILE" in os.environ and Path(os.environ["MANAGED_PROCESS_STOP_FILE"]).exists():
                                raise SystemExit("stop requested")
                            per, _, _, tr = inst_ekf(
                                U=u, X=obs_df, Tr=truth, model=pol["geom"], arm="H2", t0=start, t1=end,
                                rss=rss_use, rrr=rrr_scaled, dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                                zupt=True, s_far_off=False, cont_r=cfg["cont_r"],
                                record_seeds=TRACE_SEEDS if do_rec else None,
                            )
                            if any(not np.isfinite(val).all() for val in tr[:7]):
                                raise ValueError(f"Non-finite trace in {run} {basis} {cfg['name']} {model} {m}")
                            for seg, lo, hi, excl in segments:
                                sm, sr = summarize_run(run, basis, seg, lo, hi, excl, cfg, model, "H2", m, tr, per)
                                all_summ.append(sm); all_seeds.extend(sr)
                            if do_rec:
                                all_traces.extend(format_rec_rows(run, basis, cfg["name"], model, m, float(rs.AXd), tr[7], seeds_list))

    if os.environ.get("CONT_PARITY_ONLY")=="1":
        from check_policy import details
        (out_dir/"parity.json").write_text(json.dumps(dict(parity_check=parity_check,hook_meta=hook_meta,jac_audit=jac_audit),indent=2),encoding="utf8")
        details(rs,policies,out_dir,merge_26_to_22_stations)
        return
    return save_results(all_summ,all_seeds,all_traces,out_dir,run_dirs,t0,hook_meta,parity_check,jac_audit)

def save_results(all_summ,all_seeds,all_traces,out_dir,run_dirs,t0,hook_meta,parity_check,jac_audit):
    print("[4/4] Saving outputs & compact JSON report...")
    summ_df = pd.DataFrame(all_summ)
    seed_df = pd.DataFrame(all_seeds)
    trace_df = pd.DataFrame(all_traces)

    summ_df.to_csv(out_dir / "01_continuity_ablation_summary.csv", index=False)
    seed_df.to_csv(out_dir / "02_continuity_per_seed.csv", index=False)
    if len(trace_df):
        trace_df.to_csv(out_dir / "03_b_continuity_time_traces.csv", index=False)

    if os.environ.get("CONT_PART"):
        return
    report = {
        "elapsed_s": round(time.time() - t0, 2),
        "runs_executed": list(run_dirs.keys()),
        "hook_meta": hook_meta,
        "parity_check": parity_check,
        "jacobian_audit_M5": jac_audit,
        "overview_R2_H2_M5": {},
        "overview_box_H2_M5": {},
        "m4_vs_m5_gap_B_R2": {},
    }

    for run in run_dirs:
        for basis, key in (("R2", "overview_R2_H2_M5"), ("box", "overview_box_H2_M5")):
            sub = summ_df[(summ_df["run"] == run) & (summ_df["basis"] == basis) &
                          (summ_df["segment"] == "full") & (summ_df["model"] == "M5") & (summ_df["arm"] == "H2")]
            report[key][run] = {}
            for cfg_name, g in sub.groupby("config", sort=False):
                report[key][run][cfg_name] = {
                    r.method: {
                        "head_med": round(r.head_rmse_med_deg, 3),
                        "head_max": round(r.head_rmse_max_deg, 3),
                        "last60_med": round(r.last60_rmse_med_deg, 3),
                        "n_gt6": int(r.n_seeds_last60_gt6),
                        "xy_med": round(r.xy_rmse_med_cm, 2),
                        "nees3": round(r.nees3_med, 2),
                    }
                    for r in g.itertuples()
                }
        if run == "B":
            sub_b = summ_df[(summ_df["run"] == "B") & (summ_df["basis"] == "R2") &
                            (summ_df["segment"] == "full") & (summ_df["arm"] == "H2") & (summ_df["method"] == "PRIMARY")]
            for cfg_name, g in sub_b.groupby("config", sort=False):
                m4r = g[g["model"] == "M4"].iloc[0]
                m5r = g[g["model"] == "M5"].iloc[0]
                report["m4_vs_m5_gap_B_R2"][cfg_name] = {
                    "M4_head": round(m4r.head_rmse_med_deg, 3), "M4_l60": round(m4r.last60_rmse_med_deg, 3), "M4_gt6": int(m4r.n_seeds_last60_gt6),
                    "M5_head": round(m5r.head_rmse_med_deg, 3), "M5_l60": round(m5r.last60_rmse_med_deg, 3), "M5_gt6": int(m5r.n_seeds_last60_gt6),
                    "gap_M5_minus_M4_deg": round(m5r.head_rmse_med_deg - m4r.head_rmse_med_deg, 3),
                }

    (out_dir / "04_continuity_ablation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['elapsed_s']} s! Upload these files in {out_dir} to Gemini:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
