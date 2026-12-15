#!/usr/bin/env python3
"""
EKF v3 Ablation & Step 0-2 Diagnostics (Frozen B & C2 v4 Observations + Frozen 26-Station R5 Models)
Runs Step 0 (Internal NIS/Gate/Time-Series Diagnostics), Step 1 (kappa_r = 6.98 & Sensitivity Ablation),
and Step 2 (Sweep-Separated Variant B with Ld=0.3 m, Lpsi=10 deg) on BOTH B (Loop) and C2 (Zigzag).

Strict no-leakage invariants:
  - Observations (rf_txn_B_v4.csv, rf_txn_C2_v4.csv) and 26-station R5 models (station_model_v4.csv,
    zone_table_v4.csv) are read-only and byte-identical to v4.
  - kappa_r = 6.98 is derived solely from stationary R5 sweep range lag-1 autocorrelation (pair_leg=='A', c1_r=0.7493).
  - Variant B separates Q_es = loso_s_rms^2 * dyf * (1 - phi^2) and R_w = sigma_p^2 from R5 sweep,
    with Ld = 0.3 m (station spacing) and Lpsi = 10 deg (rotation step).
  - Step 0 reproduces archived PRIMARY M5 H2 R2 medians (B=5.851413 deg, C2=2.157214 deg) and verifies
    hooked vs unhooked bit-for-bit equality before proceeding.

Example:
  python ekf_v3_ablation.py \
      --stage <path to upstream baseline stage> \
      --b-dir <folder containing rf_txn_B_v4.csv> \
      --c2-dir <folder containing rf_txn_C2_v4.csv> \
      --r5-dir <folder containing station_model_v4.csv & zone_table_v4.csv> \
      --out-dir ./ekf_v3_ablation_out
"""
import argparse
import inspect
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
KAPPA_R_SWEEP = 6.98  # R5 stationary sweep pair_leg=='A' (n=12,983): c1_r=0.7493 -> (1+c1)/(1-c1)=6.98
DYF = np.array([1.0, 1.68, 1.27])
TRACE_SEEDS = (10, 11)

# Ablation configurations (ordered Step 0 -> Step 1 -> Step 2)
CONFIGS = [
    dict(name="S0_base_kr1",            step="Step0", variant="A", kappa_r=1.0,           rss_mode="matched", kappa_s=KAPPA_S_BASE, sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S1_kr4",                 step="Step1", variant="A", kappa_r=4.0,           rss_mode="matched", kappa_s=KAPPA_S_BASE, sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S1_kr6.98_matched",      step="Step1", variant="A", kappa_r=KAPPA_R_SWEEP, rss_mode="matched", kappa_s=KAPPA_S_BASE, sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S1_kr6.98_fixed",        step="Step1", variant="A", kappa_r=KAPPA_R_SWEEP, rss_mode="fixed",   kappa_s=KAPPA_S_BASE, sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S1_kr10",                step="Step1", variant="A", kappa_r=10.0,          rss_mode="matched", kappa_s=KAPPA_S_BASE, sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S2_varB_sep_Ld03_kr6.98",step="Step2", variant="B", kappa_r=KAPPA_R_SWEEP, rss_mode="matched", kappa_s=1.0,          sep_varB=True,  slow=0.7, Ld=0.3, Lpsi_deg=10.0),
    dict(name="S2_varB_sep_Ld06_kr6.98",step="Step2", variant="B", kappa_r=KAPPA_R_SWEEP, rss_mode="matched", kappa_s=1.0,          sep_varB=True,  slow=0.7, Ld=0.6, Lpsi_deg=10.0),
    dict(name="S2_varB_up07_Ld03_kr6.98",step="Step2",variant="B", kappa_r=KAPPA_R_SWEEP, rss_mode="matched", kappa_s=1.0,          sep_varB=False, slow=0.7, Ld=0.3, Lpsi_deg=10.0),
]

KEY_PER_SEED_CONFIGS = {"S0_base_kr1", "S1_kr6.98_matched", "S1_kr6.98_fixed", "S2_varB_sep_Ld03_kr6.98", "S2_varB_up07_Ld03_kr6.98"}


# ============================================================
# 1. Upstream Initialization & Safe Dynamic Instrumentation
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


def build_instrumented_ekf(rs, out_dir: Path):
    """
    Instrument upstream rs.src (run_ekf5f) cleanly without modifying upstream files on disk:
      1) Always exposes rej, nupd, full nis arrays (r and s), and full out/trace arrays.
      2) Injects optional sweep-separated Variant B parameters (loso_var=None, sig_p2=None)
         so Q_es = loso_var[z]*dyf*(1-phi^2) and R_w = sig_p2 while preserving exact upstream zupt & gating.
      3) Injects optional detailed per-timestep internal trace recording (record_seeds=None) for Step 0/1/2 diagnostics.
    """
    src = rs.src
    (out_dir / "00_upstream_run_ekf5f_snapshot.txt").write_text(src, encoding="utf-8")

    # 1. Add optional keyword params to def run_ekf5f(...) using parenthesis-depth matching
    m_def = re.search(r"def\s+run_ekf5f\s*\(", src)
    if not m_def:
        raise ValueError("Could not locate def run_ekf5f(...) signature in rs.src")
    pos = m_def.end() - 1  # at '('
    depth = 0
    close_idx = -1
    for i in range(pos, len(src)):
        ch = src[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                close_idx = i
                break
    if close_idx < 0:
        raise ValueError("Unbalanced parentheses in def run_ekf5f(...) signature")
    extra_args = ", loso_var=None, sig_p2=None, record_seeds=None"
    src_mod = src[:close_idx] + extra_args + src[close_idx:]

    # 2. Inject helper functions right after `def rs(xx,yy): ...`
    rs_pat = re.compile(r"([ \t]*)(def\s+rs\s*\(\s*xx\s*,\s*yy\s*\)\s*:[^\n]+\n)")
    m_rs = rs_pat.search(src_mod)
    varb_sep_supported = False
    if m_rs:
        ind = m_rs.group(1)
        helpers = (
            f"{ind}def _rs_slow(xx,yy):\n"
            f"{ind}    if loso_var is not None: return loso_var[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)\n"
            f"{ind}    return slow*rs(xx,yy)\n"
            f"{ind}def _rs_white(xx,yy):\n"
            f"{ind}    if sig_p2 is not None: return np.full(len(xx), float(sig_p2), dtype=float)\n"
            f"{ind}    return (1-slow)*rs(xx,yy)\n"
            f"{ind}_rec_idx = [int(i) for i, _sd in enumerate(SEEDS) if record_seeds and int(_sd) in record_seeds]\n"
            f"{ind}_rec_rows = []\n"
            f"{ind}_nis_t = dict(r=[], s=[])\n"
        )
        src_mod = src_mod[:m_rs.end()] + helpers + src_mod[m_rs.end():]

        # Replace slow*rs(St[:,0],St[:,1]) and (1-slow)*rs(St[:,0],St[:,1])
        pat_slow = re.compile(r"(?<!-)\bslow\s*\*\s*rs\(\s*St\[:\s*,\s*0\]\s*,\s*St\[:\s*,\s*1\]\s*\)")
        pat_white = re.compile(r"\(\s*1\s*-\s*slow\s*\)\s*\*\s*rs\(\s*St\[:\s*,\s*0\]\s*,\s*St\[:\s*,\s*1\]\s*\)")
        n_slow = len(pat_slow.findall(src_mod))
        n_white = len(pat_white.findall(src_mod))
        if n_slow >= 2 and n_white >= 1:
            src_mod = pat_white.sub("_rs_white(St[:,0],St[:,1])", src_mod)
            src_mod = pat_slow.sub("_rs_slow(St[:,0],St[:,1])", src_mod)
            varb_sep_supported = True

    # 3. Inject detailed per-transaction step logging (only active when record_seeds is not None -> zero overhead otherwise)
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

    # 4. Replace guaranteed return line to expose full traces, rej, nupd, nis arrays, and _rec_rows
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
    exec(compile(src_mod, "<ekf_v3_ablation instrumented run_ekf5f>", "exec"), ns)
    meta = {
        "varb_sep_supported": varb_sep_supported,
        "trace_ext_supported": trace_ext_supported,
        "has_kappa_r_param": "kappa_r" in inspect.signature(rs.run_ekf5f).parameters,
        "has_Ld_param": "Ld" in inspect.signature(rs.run_ekf5f).parameters,
    }
    return ns["run_ekf5f"], meta


# ============================================================
# 2. Load Frozen R5 Policies, M4-vs-M5 Diff, and B/C2 Inputs
# ============================================================

def export_m4_vs_m5_station_diff(r5_dir: Path, out_dir: Path) -> pd.DataFrame:
    df = pd.read_csv(r5_dir / "station_model_v4.csv")
    psi_grid = np.linspace(0.0, np.pi, 361)
    c2 = np.cos(2.0 * psi_grid)
    s2 = np.sin(2.0 * psi_grid)
    rows = []
    for r in df.itertuples(index=False):
        s_m4 = r.c0 + r.a * c2 + r.b * s2
        s_m5 = r.e0 + r.ea * c2 + r.eb * s2
        diff = s_m5 - s_m4
        eta4 = math.hypot(r.a, r.b)
        eta5 = math.hypot(r.ea, r.eb)
        psi4 = 0.5 * math.degrees(math.atan2(r.b, r.a))
        psi5 = 0.5 * math.degrees(math.atan2(r.eb, r.ea))
        dpsi = ((psi5 - psi4 + 90.0) % 180.0) - 90.0
        rows.append({
            "calibration": r.calibration,
            "station": r.station,
            "dx": float(r.dx),
            "s0_M4": float(r.c0), "s0_M5": float(r.e0), "ds0": float(r.e0 - r.c0),
            "eta_M4": eta4, "eta_M5": eta5, "deta": eta5 - eta4,
            "psi0_M4_deg": psi4, "psi0_M5_deg": psi5, "dpsi0_deg": dpsi,
            "rms_diff_M5_M4": float(np.sqrt(np.mean(diff ** 2))),
            "max_abs_diff_M5_M4": float(np.max(np.abs(diff))),
        })
    out = pd.DataFrame(rows)
    out.to_csv(out_dir / "00_m4_vs_m5_station_diff.csv", index=False)
    return out


def load_v4_policies(r5_dir: Path, rs) -> tuple[dict, pd.DataFrame]:
    coeff = pd.read_csv(r5_dir / "station_model_v4.csv").set_index(["calibration", "station"])
    zone = pd.read_csv(r5_dir / "zone_table_v4.csv").set_index(["calibration", "model", "zone"])
    policies = {}
    for m in METHODS:
        st = rs.ST.copy(deep=True)
        side = coeff.loc[m]
        if set(side.index) != set(st.station):
            raise ValueError(f"{m}: 26-station identities differ from rs.ST")
        st[COEFFICIENTS] = side.loc[st.station, COEFFICIENTS].to_numpy(dtype=float)
        for model in MODELS:
            zsub = zone.loc[(m, model)].loc[list(ZONES)]
            loso_rms = zsub["loso_s_rms"].to_numpy(float)
            sig_p = zsub["sigma_p"].to_numpy(float)
            rss = loso_rms ** 2 + sig_p ** 2
            policies[m, model] = {
                "geom": rs.Model4(st, model, "elev"),
                "rss": rss,
                "loso_var": loso_rms ** 2,
                "sig_p2": float(sig_p[0] ** 2),
                "loso_rms": loso_rms,
            }
    return policies, zone


def load_run_v4_input(run: str, run_dir: Path, stage: Path, rs):
    rs.use_run(run)
    u, truth, base_loaded = rs.load_run(run)
    orig = pd.read_csv(stage / "inputs" / "ekf_export" / f"rf_txn_{run}.csv")
    v4_path = run_dir / f"rf_txn_{run}_v4.csv"
    if not v4_path.exists():
        raise FileNotFoundError(f"Missing {v4_path}")
    v4 = pd.read_csv(v4_path)
    if v4.columns[:len(orig.columns)].to_list() != orig.columns.to_list():
        raise ValueError(f"{run}: rf_txn_{run}_v4.csv must preserve baseline columns in exact order")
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


# ============================================================
# 3. Metric Extraction & Time-Series Trace Formatting
# ============================================================

def summarize_run(run: str, basis: str, segment: str, lo: float, hi: float, exclusive: bool,
                  cfg: dict, model: str, arm: str, method: str,
                  rss_used: np.ndarray, traces, per) -> tuple[dict, list[dict]]:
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
    rej_r_pct = (100.0 * int(rej.get("r", 0)) / nupd_r) if nupd_r > 0 else np.nan
    rej_s_pct = (100.0 * int(rej.get("s", 0)) / nupd_s) if nupd_s > 0 else np.nan

    q25_h, med_h, q75_h = np.percentile(head_rmse, [25, 50, 75])
    q25_xy, med_xy, q75_xy = np.percentile(xy_rmse_cm, [25, 50, 75])

    summ = {
        "run": run, "basis": basis, "segment": segment,
        "step": cfg["step"], "config": cfg["name"], "variant": cfg["variant"],
        "sep_varB": cfg["sep_varB"], "rss_mode": cfg["rss_mode"],
        "kappa_r": float(cfg["kappa_r"]), "kappa_s": float(cfg["kappa_s"]) if arm in ("H2", "H2s") else np.nan,
        "Ld": float(cfg["Ld"]) if cfg["variant"] == "B" else np.nan,
        "Lpsi_deg": float(cfg["Lpsi_deg"]) if cfg["variant"] == "B" else np.nan,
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
        "nees3_q75": float(np.percentile(nees_mean, 75)),
        "mirror_seeds": int(np.sum(mirror)),
        "nis_r_mean": float(np.mean(nis_r)) if nis_r.size else np.nan,
        "nis_r_med": float(np.median(nis_r)) if nis_r.size else np.nan,
        "nis_r_p95": float(np.percentile(nis_r, 95)) if nis_r.size else np.nan,
        "rej_r_pct": float(rej_r_pct) if np.isfinite(rej_r_pct) else np.nan,
        "nupd_r": nupd_r,
        "nis_s_mean": float(np.mean(nis_s)) if nis_s.size else np.nan,
        "nis_s_med": float(np.median(nis_s)) if nis_s.size else np.nan,
        "nis_s_p95": float(np.percentile(nis_s, 95)) if nis_s.size else np.nan,
        "rej_s_pct": float(rej_s_pct) if np.isfinite(rej_s_pct) else np.nan,
        "nupd_s": nupd_s,
    }

    seed_rows = []
    if segment == "full" and arm in ("H0", "H1", "H2", "H2s") and cfg["name"] in KEY_PER_SEED_CONFIGS:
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
    # Retain every transaction on both routes.
    stride = 1
    for k in range(0, len(rec_rows), stride):
        rr = rec_rows[k]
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
                "es": round(float(st[5]), 4),
                "std_x_m": round(math.sqrt(max(float(pdg[0]), 0.0)), 4),
                "std_y_m": round(math.sqrt(max(float(pdg[1]), 0.0)), 4),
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


# ============================================================
# 4. Main Execution
# ============================================================

def should_record_trace(run: str, basis: str, cfg_name: str, model: str, arm: str, method: str) -> bool:
    if basis != "R2" or arm != "H2":
        return False
    if run == "B":
        if cfg_name == "S0_base_kr1" and model == "M5" and method in ("PRIMARY", "Deconv_MP_indep", "Deconv_MP_cons", "Hybrid_RX_3tap_MP"):
            return True
        if cfg_name == "S0_base_kr1" and model == "M4" and method == "PRIMARY":
            return True
        if cfg_name in ("S1_kr6.98_matched", "S2_varB_sep_Ld03_kr6.98") and model == "M5" and method in ("PRIMARY", "Deconv_MP_indep", "Deconv_MP_cons"):
            return True
    elif run == "C2":
        if cfg_name in ("S0_base_kr1", "S1_kr6.98_matched", "S2_varB_sep_Ld03_kr6.98") and model == "M5" and method in ("PRIMARY", "Deconv_MP_indep", "Hybrid_RX_3tap_MP"):
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", type=Path, required=True, help="Upstream baseline stage directory")
    ap.add_argument("--v4-dir", type=Path, default=None, help="Single folder if all v4 files are together")
    ap.add_argument("--r5-dir", type=Path, default=None, help="Folder with station_model_v4.csv & zone_table_v4.csv")
    ap.add_argument("--b-dir", type=Path, default=None, help="Folder with rf_txn_B_v4.csv")
    ap.add_argument("--c2-dir", type=Path, default=None, help="Folder with rf_txn_C2_v4.csv")
    ap.add_argument("--out-dir", type=Path, default=Path("./ekf_v3_ablation_out"))
    args = ap.parse_args()

    stage = args.stage.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    b_dir = (args.b_dir or args.v4_dir)
    c2_dir = (args.c2_dir or args.v4_dir)
    r5_dir = (args.r5_dir or args.v4_dir or c2_dir or b_dir)
    if r5_dir is None:
        raise ValueError("Provide --v4-dir or --r5-dir along with --b-dir / --c2-dir")
    r5_dir = r5_dir.resolve()

    run_dirs = {}
    if b_dir is not None and (b_dir.resolve() / "rf_txn_B_v4.csv").exists():
        run_dirs["B"] = b_dir.resolve()
    if c2_dir is not None and (c2_dir.resolve() / "rf_txn_C2_v4.csv").exists():
        run_dirs["C2"] = c2_dir.resolve()
    if not run_dirs:
        raise FileNotFoundError("No rf_txn_B_v4.csv or rf_txn_C2_v4.csv found in specified directories")

    t_start = time.time()
    print(f"[1/4] Exporting 26-station M4 vs M5 coefficient diffs from {r5_dir}...")
    m45_df = export_m4_vs_m5_station_diff(r5_dir, out_dir)
    prim_m45 = m45_df[m45_df["calibration"] == "PRIMARY"].sort_values("max_abs_diff_M5_M4", ascending=False)
    print("      Top 3 PRIMARY M4-vs-M5 stations:",
          [(r.station, round(r.dx, 2), round(r.max_abs_diff_M5_M4, 4)) for r in prim_m45.head(3).itertuples()])

    all_summ = []
    all_seeds = []
    all_traces = []
    parity_check = {}

    with TemporaryDirectory(prefix="ekf_v3_ablation_", dir=out_dir) as tmp_dir:
        rs = init_baseline(stage, Path(tmp_dir))
        inst_ekf, hook_meta = build_instrumented_ekf(rs, out_dir)
        print(f"[2/4] Instrumented rs.run_ekf5f: {hook_meta}")
        assert all(hook_meta.values()), hook_meta
        policies, zone_df = load_v4_policies(r5_dir, rs)
        seeds_list = list(range(10, 30))

        for run, rdir in run_dirs.items():
            print(f"[3/4] Running {run} ({rdir}) across {len(CONFIGS)} EKF configs x 6 methods x M5/M4...")
            u, truth, base_x, obs_mat = load_run_v4_input(run, rdir, stage, rs)
            bases = segment_defs(rs, run, base_x, truth)

            if os.environ.get("ABL_PART"):
                which, model_choice = os.environ["ABL_PART"].split("_")
                bases = [row for row in bases if row[0]==which]
                p_pol = policies["PRIMARY","M5"]
                obs_p = base_x.assign(s=obs_mat[:,0])
                assert json.loads((out_dir.parent/"parity.json").read_bytes())["parity_check"][run]["max_seed_diff_vs_upstream"]==0
            # Bit-for-bit parity verification: instrumented S0_base_kr1 vs unpatched rs.run_ekf5f on PRIMARY R2 H2 M5
            else:
                _, r2_start, r2_end, _ = bases[0]
                p_pol = policies["PRIMARY", "M5"]
                obs_p = base_x.assign(s=obs_mat[:, 0])
                per_orig, ex_orig, _, _ = rs.run_ekf5f(
                    U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H2", t0=r2_start, t1=r2_end,
                    rss=p_pol["rss"], rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                    zupt=True, s_far_off=False,
                )
                per_inst, ex_inst, _, _ = inst_ekf(
                    U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H2", t0=r2_start, t1=r2_end,
                    rss=p_pol["rss"], rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                    zupt=True, s_far_off=False,
                )
                np.testing.assert_allclose(per_inst.head_rmse.to_numpy(), per_orig.head_rmse.to_numpy(), rtol=0, atol=1e-12)
                np.testing.assert_allclose(per_inst.xy_rmse.to_numpy(), per_orig.xy_rmse.to_numpy(), rtol=0, atol=1e-12)
                parity_check[run] = {
                    "PRIMARY_R2_H2_M5_head_med_deg": round(float(np.median(per_inst.head_rmse)), 6),
                    "PRIMARY_R2_H2_M5_xy_med_cm": round(float(100.0 * np.median(per_inst.xy_rmse)), 4),
                    "max_seed_diff_vs_upstream": float(np.max(np.abs(per_inst.head_rmse - per_orig.head_rmse))),
                }
                np.testing.assert_array_equal(per_inst.head_rmse,per_orig.head_rmse)
                np.testing.assert_array_equal(per_inst.xy_rmse,per_orig.xy_rmse)
                np.testing.assert_allclose(np.median(per_inst.head_rmse), {"B":5.851413,"C2":2.157214}[run],rtol=0,atol=2e-6)
                parity_check[run]["max_seed_xy_diff_m_vs_upstream"] = float(np.max(np.abs(per_inst.xy_rmse - per_orig.xy_rmse)))
                print(f"      {run} Parity PASS: PRIMARY R2 H2 M5 = {parity_check[run]['PRIMARY_R2_H2_M5_head_med_deg']} deg / {parity_check[run]['PRIMARY_R2_H2_M5_xy_med_cm']} cm")
    
            if os.environ.get("ABL_PARITY_ONLY")=="1":
                continue
            for basis, start, end, lap in bases:
                segments = [("full", start, end, False)]
                if lap is not None:
                    segments += [("lap1", start, lap, True), ("lap2_partial", lap, end, False)]

                # Run H0 once per (run, basis) and H1 once per unique kappa_r
                skip_controls = os.environ.get("ABL_PART","").endswith("_M4")
                seen_h0 = skip_controls
                seen_h1_kr = {cfg["kappa_r"] for cfg in CONFIGS} if skip_controls else set()

                for cfg in CONFIGS:
                    print(run,basis,cfg["name"],flush=True)
                    if cfg["sep_varB"] and not hook_meta["varb_sep_supported"]:
                        print(f"      [WARN] Skipping {cfg['name']} (Variant B sweep-sep hook unavailable in rs.src)")
                        continue

                    # Scale rrr directly by kappa_r (mathematically identical to kappa_r*rrr and works regardless of signature)
                    rrr_scaled = float(cfg["kappa_r"]) * rs.RR["elev"]

                    # H0 (DR only)
                    if not seen_h0:
                        per0, _, _, tr0 = inst_ekf(
                            U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H0", t0=start, t1=end,
                            rss=p_pol["rss"], rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                            zupt=True, s_far_off=False,
                        )
                        for seg, lo, hi, excl in segments:
                            sm, sr = summarize_run(run, basis, seg, lo, hi, excl, cfg, "M5", "H0", "PRIMARY", p_pol["rss"], tr0, per0)
                            all_summ.append(sm); all_seeds.extend(sr)
                        seen_h0 = True

                    # H1 (DR + range) for each distinct kappa_r
                    if cfg["kappa_r"] not in seen_h1_kr:
                        per1, _, _, tr1 = inst_ekf(
                            U=u, X=obs_p, Tr=truth, model=p_pol["geom"], arm="H1", t0=start, t1=end,
                            rss=p_pol["rss"], rrr=rrr_scaled, dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE,
                            zupt=True, s_far_off=False,
                        )
                        for seg, lo, hi, excl in segments:
                            sm, sr = summarize_run(run, basis, seg, lo, hi, excl, cfg, "M5", "H1", "PRIMARY", p_pol["rss"], tr1, per1)
                            all_summ.append(sm); all_seeds.extend(sr)
                        seen_h1_kr.add(cfg["kappa_r"])

                    # H2 (and H2s on S0_base_kr1 and S2_varB_sep_Ld03_kr6.98)
                    arms_run = ("H2", "H2s") if cfg["name"] in ("S0_base_kr1", "S2_varB_sep_Ld03_kr6.98") else ("H2",)
                    models_run = (model_choice,) if os.environ.get("ABL_PART") else MODELS

                    for model in models_run:
                        p_ref_rss = policies["PRIMARY", model]["rss"]
                        for mi, m in enumerate(METHODS):
                            obs_df = base_x.assign(s=obs_mat[:, mi])
                            pol = policies[m, model]
                            rss_use = p_ref_rss if cfg["rss_mode"] == "fixed" else pol["rss"]

                            for arm in arms_run:
                                do_rec = should_record_trace(run, basis, cfg["name"], model, arm, m)
                                kw = dict(
                                    U=u, X=obs_df, Tr=truth, model=pol["geom"], arm=arm, t0=start, t1=end,
                                    rss=rss_use, rrr=rrr_scaled, dyf=DYF,
                                    variant=cfg["variant"], kappa_s=cfg["kappa_s"],
                                    zupt=True, s_far_off=False,
                                    record_seeds=TRACE_SEEDS if do_rec else None,
                                )
                                if cfg["variant"] == "B":
                                    if hook_meta["has_Ld_param"]:
                                        kw["Ld"] = cfg["Ld"]
                                        kw["Lpsi"] = math.radians(cfg["Lpsi_deg"])
                                        kw["slow"] = cfg["slow"]
                                    if cfg["sep_varB"]:
                                        kw["loso_var"] = pol["loso_var"]
                                        kw["sig_p2"] = pol["sig_p2"]

                                if "MANAGED_PROCESS_STOP_FILE" in os.environ and Path(os.environ["MANAGED_PROCESS_STOP_FILE"]).exists():
                                    raise SystemExit("stop requested")
                                per, _, _, tr = inst_ekf(**kw)
                                if any(not np.isfinite(val).all() for val in tr[:7]):
                                    raise ValueError(f"Non-finite trace in {run} {basis} {cfg['name']} {model} {arm} {m}")
                                for seg, lo, hi, excl in segments:
                                    sm, sr = summarize_run(run, basis, seg, lo, hi, excl, cfg, model, arm, m, rss_use, tr, per)
                                    all_summ.append(sm); all_seeds.extend(sr)
                                if do_rec:
                                    all_traces.extend(format_rec_rows(run, basis, cfg["name"], model, m, float(rs.AXd), tr[7], seeds_list))

    if os.environ.get("ABL_PARITY_ONLY")=="1":
        (out_dir/"parity.json").write_text(json.dumps(dict(parity_check=parity_check,hook_meta=hook_meta),indent=2), encoding="utf8")
        return
    print("[4/4] Saving outputs & compact JSON report...")
    return save_results(all_summ, all_seeds, all_traces, out_dir, run_dirs, t_start, hook_meta, parity_check)


def save_results(all_summ, all_seeds, all_traces, out_dir, run_dirs, t_start, hook_meta, parity_check):
    summ_df = pd.DataFrame(all_summ)
    seed_df = pd.DataFrame(all_seeds)
    trace_df = pd.DataFrame(all_traces)

    summ_df.to_csv(out_dir / "01_ekf_v3_ablation_summary.csv", index=False)
    seed_df.to_csv(out_dir / "02_ekf_v3_per_seed.csv", index=False)
    if len(trace_df):
        trace_df.to_csv(out_dir / "03_step0_and_step1_time_traces.csv", index=False)

    if os.environ.get("ABL_PART"):
        return
    # Build concise structured report JSON
    report = {
        "elapsed_s": round(time.time() - t_start, 2),
        "runs_executed": list(run_dirs.keys()),
        "hook_meta": hook_meta,
        "parity_check": parity_check,
        "step0_gate_and_nis_diagnosis": {},
        "ablation_overview_R2_H2_M5": {},
        "ablation_overview_box_H2_M5": {},
    }

    for run in run_dirs:
        s0 = summ_df[(summ_df["run"] == run) & (summ_df["basis"] == "R2") & (summ_df["segment"] == "full") &
                     (summ_df["config"] == "S0_base_kr1") & (summ_df["model"] == "M5") & (summ_df["arm"] == "H2")]
        report["step0_gate_and_nis_diagnosis"][run] = {
            r.method: {
                "head_med": round(r.head_rmse_med_deg, 3),
                "xy_med": round(r.xy_rmse_med_cm, 2),
                "nees3": round(r.nees3_med, 2),
                "n_drift_gt6": int(r.n_seeds_last60_gt6),
                "nis_r_mean": round(r.nis_r_mean, 3),
                "rej_r_pct": round(r.rej_r_pct, 3),
                "nis_s_mean": round(r.nis_s_mean, 3),
                "rej_s_pct": round(r.rej_s_pct, 3),
            }
            for r in s0.itertuples()
        }
        for basis, key in (("R2", "ablation_overview_R2_H2_M5"), ("box", "ablation_overview_box_H2_M5")):
            sub = summ_df[(summ_df["run"] == run) & (summ_df["basis"] == basis) & (summ_df["segment"] == "full") &
                          (summ_df["model"] == "M5") & (summ_df["arm"] == "H2")]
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
                        "rej_r_pct": round(r.rej_r_pct, 3) if pd.notna(r.rej_r_pct) else None,
                        "rej_s_pct": round(r.rej_s_pct, 3) if pd.notna(r.rej_s_pct) else None,
                    }
                    for r in g.itertuples()
                }

    (out_dir / "04_ekf_v3_ablation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['elapsed_s']} s! Upload these files in {out_dir} to Gemini:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
