#!/usr/bin/env python3
"""
CIR v4 Final Showdown — Step 3: Standalone C2 EKF Replay (6 Methods x 3 Variance Regimes x 20 Seeds)
Preserves upstream run_recal_ekf.py / ekf_v2.py invariants:
  - GATE == 10.83, SEEDS == 10..29 (init std: 0.1 m x/y, 3 deg heading)
  - KAPPA_S = 7.309, DYF = [1.0, 1.68, 1.27], variant='A', zupt=True, s_far_off=False, rrr=rs.RR['elev']
  - Exact H0/H1 seed-by-seed trace identity across all 6 methods
  - Standalone C2 execution (both R2 and box bases), M5 & M4 models, per-seed + IQR/worst/peak exports
  - Strict Go/No-Go verdict against unrounded PRIMARY M5 LOSO & PRIMARY C2 EKF

Example:
  python cir_v4_run_ekf_c2.py \
      --stage <path to upstream baseline stage> \
      --v4-dir ./cir_v4_out
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

RUN = "C2"
METHODS = (
    "PRIMARY",
    "CIR_3tap",
    "Deconv_MP_indep",
    "Deconv_MP_cons",
    "Hybrid_RX_3tap_MP",
    "Hybrid_Zone_Geom_MP",
)
MODELS = ("M5", "M4")
ARMS = ("H0", "H1", "H2", "H2s")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]
BOX_OFFSET_C2 = 41.7
KAPPA_S = 7.309
DYF = np.array([1.0, 1.68, 1.27])
VARIANCE_REGIMES = ("matched_rss", "fixed_rss", "matched_rss_kappa")

# Exact published unrounded M5 PRIMARY LOSO RMS reference for strict verification
PUBLISHED_M5_PRIMARY_LOSO = {"near": 0.185504, "mid": 0.201450, "far": 0.298617}


def init_baseline_c2(stage: Path, work: Path):
    """Initialize upstream common_rs / ekf_v2 cleanly in a temp working directory."""
    code = stage / "code"
    for name in ("sweep_txn.pkl", "mapicp_C2.pkl", "mapicp_B.pkl"):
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
        raise ValueError(f"Upstream EKF gate ({GATE}) or seeds ({list(SEEDS)}) differ from handover")
    return common_rs


def filter_with_trace(rs):
    """Expose full per-seed arrays from upstream run_ekf5f without mutating upstream files."""
    old = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh)'
    new = (
        'return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,NE,\n'
        '                         np.array([o["ex"] for o in out]),\n'
        '                         np.array([o["ey"] for o in out]),\n'
        '                         np.array([o["rb"] for o in out]))'
    )
    if rs.src.count(old) != 1:
        raise ValueError("Unexpected upstream run_ekf5f return signature")
    ns = dict(rs.run_ekf5f.__globals__)
    exec(compile(rs.src.replace(old, new), "<upstream run_ekf5f with trace>", "exec"), ns)
    return ns["run_ekf5f"]


def load_v4_policies(v4_dir: Path, rs) -> tuple[dict, pd.DataFrame]:
    coeff = pd.read_csv(v4_dir / "station_model_v4.csv").set_index(["calibration", "station"])
    zone = pd.read_csv(v4_dir / "zone_table_v4.csv").set_index(["calibration", "model", "zone"])
    if not coeff.index.is_unique or not zone.index.is_unique:
        raise ValueError("Duplicate keys in station_model_v4.csv or zone_table_v4.csv")
    missing_m = set(METHODS) - set(coeff.index.get_level_values("calibration"))
    if missing_m:
        raise ValueError(f"Missing methods in station_model_v4.csv: {missing_m}")

    policies = {}
    for m in METHODS:
        st = rs.ST.copy(deep=True)
        side = coeff.loc[m]
        if set(side.index) != set(st.station):
            raise ValueError(f"{m}: 26-station identities differ from upstream rs.ST")
        vals = side.loc[st.station, COEFFICIENTS].to_numpy(dtype=float)
        if not np.isfinite(vals).all():
            raise ValueError(f"{m}: non-finite station coefficients")
        st[COEFFICIENTS] = vals
        for model in MODELS:
            zsub = zone.loc[(m, model)].loc[list(ZONES)]
            noise = zsub[["loso_s_rms", "sigma_p"]].to_numpy(float)
            rss = np.sum(noise ** 2, axis=1)
            if not np.isfinite(noise).all() or np.any(noise < 0) or np.any(rss <= 0):
                raise ValueError(f"{m} {model}: invalid loso_s_rms or sigma_p")
            k_sw = float(zsub["kappa_s_sweep"].iloc[0]) if "kappa_s_sweep" in zsub.columns and np.isfinite(zsub["kappa_s_sweep"].iloc[0]) else KAPPA_S
            policies[m, model] = (rs.Model4(st, model, "elev"), rss, k_sw)
    return policies, zone


def load_c2_v4_input(v4_dir: Path, stage: Path, rs):
    rs.use_run(RUN)
    u, truth, base_loaded = rs.load_run(RUN)
    orig = pd.read_csv(stage / "inputs" / "ekf_export" / f"rf_txn_{RUN}.csv")
    v4 = pd.read_csv(v4_dir / f"rf_txn_{RUN}_v4.csv")
    if v4.columns[:len(orig.columns)].to_list() != orig.columns.to_list():
        raise ValueError("rf_txn_C2_v4.csv must preserve the 34 baseline columns in exact order")
    pd.testing.assert_frame_equal(v4[orig.columns], orig, check_dtype=False, check_exact=True)
    v4_ok = v4.loc[v4.ok.eq(True)].copy()
    np.testing.assert_array_equal(v4_ok.txn.to_numpy(), base_loaded.txn.to_numpy())
    if not base_loaded.t.is_monotonic_increasing or not np.isfinite(base_loaded.t).all():
        raise ValueError("C2 baseline transaction timestamps invalid")

    obs_mat = v4_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
    valid = np.isfinite(obs_mat)
    # Enforce identical validity mask across all 6 methods & s_common_valid
    np.testing.assert_array_equal(valid, np.repeat(valid[:, :1], len(METHODS), axis=1))
    np.testing.assert_array_equal(valid[:, 0], v4_ok["s_common_valid"].to_numpy(dtype=bool))
    if np.isinf(obs_mat).any() or np.any(np.abs(obs_mat[valid]) > 1.0):
        raise ValueError("C2 v4 observations contain invalid |s| > 1 or inf")
    return u, truth, base_loaded, obs_mat


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def compute_drive_residuals(rs, truth, x, obs_mat, policies) -> pd.DataFrame:
    xx, yy, psi = (np.interp(x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
    z_arr = rs.zidx(xx - rs.AXd)
    rows = []
    for i, m in enumerate(METHODS):
        for model in MODELS:
            geom, _, _ = policies[m, model]
            res = obs_mat[:, i] - geom.hs(xx, psi)[0]
            valid = np.isfinite(res)
            for j, lbl in enumerate((*ZONES, "all")):
                sel = valid & (z_arr == j) if lbl != "all" else valid
                paired = sel[1:] & sel[:-1]
                rho = _corr(res[:-1][paired], res[1:][paired])
                rows.append({
                    "run": RUN, "method": m, "model": model, "zone": lbl,
                    "n_txn": int(sel.sum()), "n_pairs": int(paired.sum()),
                    "rms": float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else float("nan"),
                    "lag1_corr": rho,
                    "kappa_s_diagnostic": (1.0 + rho) / (1.0 - rho) if (np.isfinite(rho) and rho < 1.0) else float("nan"),
                })
    return pd.DataFrame(rows)


def c2_bases(rs, x, truth):
    row = rs.STARTS.loc[RUN]
    end = min(x.t.max(), truth.t.max())
    r2 = dict(rs.bases(RUN, x, truth))["R2"]
    box = float(row.p01_mono) + BOX_OFFSET_C2
    if not (truth.t.min() <= min(r2, box) < max(r2, box) < end):
        raise ValueError("C2 evaluation start outside usable record")
    return (("R2", r2, end), ("box", box, end))


def extract_seed_and_summary(meta, basis, start, end, arm, model, method, regime, kappa_used,
                             rss_used, truth, obs_t, traces, per):
    tt, heading, horizontal, nees, *_ = traces
    if not np.array_equal(per.seed, np.arange(10, 30)):
        raise ValueError("Seed sequence mismatch")
    rel_t = tt - tt[0]
    last60 = rel_t > rel_t[-1] - 60.0

    head_rmse = np.sqrt(np.mean(heading ** 2, axis=0))
    head_p95 = np.percentile(np.abs(heading), 95, axis=0)
    head_max_abs = np.max(np.abs(heading), axis=0)
    last60_rmse = np.sqrt(np.mean(heading[last60] ** 2, axis=0))
    xy_rmse_cm = 100.0 * np.sqrt(np.mean(horizontal ** 2, axis=0))
    nees_mean = np.mean(nees, axis=0)
    mirror = ((np.abs(heading) > 30.0).mean(axis=0) > 0.10).astype(int)

    # Sanity assertion vs upstream per DataFrame
    np.testing.assert_allclose(per.head_rmse.to_numpy(), head_rmse, rtol=0, atol=1e-12)
    np.testing.assert_allclose(per.xy_rmse.to_numpy() * 100.0, xy_rmse_cm, rtol=0, atol=1e-10)

    seed_rows = []
    for si, seed in enumerate(per.seed.to_numpy(int)):
        seed_rows.append({
            "run": RUN, "basis": basis, "arm": arm, "model": model, "method": method,
            "variance_regime": regime, "kappa_s": kappa_used if arm in ("H2", "H2s") else np.nan,
            "seed": int(seed),
            "head_rmse_deg": float(head_rmse[si]),
            "head_p95_deg": float(head_p95[si]),
            "head_max_abs_deg": float(head_max_abs[si]),
            "last60_rmse_deg": float(last60_rmse[si]),
            "xy_rmse_cm": float(xy_rmse_cm[si]),
            "nees3": float(nees_mean[si]),
            "mirror": int(mirror[si]),
        })

    q25_h, med_h, q75_h = np.percentile(head_rmse, [25, 50, 75])
    q25_xy, med_xy, q75_xy = np.percentile(xy_rmse_cm, [25, 50, 75])
    pose = truth[(truth.t >= start) & (truth.t <= end)]
    summ = {
        "run": RUN, "basis": basis, "arm": arm, "model": model, "method": method,
        "variance_regime": regime,
        "kappa_s": float(kappa_used) if arm in ("H2", "H2s") else np.nan,
        "rss_near": float(rss_used[0]), "rss_mid": float(rss_used[1]), "rss_far": float(rss_used[2]),
        "duration_s": float(end - start),
        "path_m": float(np.hypot(np.diff(pose.x), np.diff(pose.y)).sum()),
        "n_eval_txn": int(len(tt)),
        "head_rmse_med_deg": float(med_h),
        "head_rmse_q25_deg": float(q25_h),
        "head_rmse_q75_deg": float(q75_h),
        "head_rmse_iqr_deg": float(q75_h - q25_h),
        "head_rmse_min_deg": float(np.min(head_rmse)),
        "head_rmse_max_deg": float(np.max(head_rmse)),
        "head_p95_med_deg": float(np.median(head_p95)),
        "head_max_abs_med_deg": float(np.median(head_max_abs)),
        "head_max_abs_max_deg": float(np.max(head_max_abs)),
        "last60_rmse_med_deg": float(np.median(last60_rmse)),
        "xy_rmse_med_cm": float(med_xy),
        "xy_rmse_iqr_cm": float(q75_xy - q25_xy),
        "xy_rmse_min_cm": float(np.min(xy_rmse_cm)),
        "xy_rmse_max_cm": float(np.max(xy_rmse_cm)),
        "nees3_med": float(np.median(nees_mean)),
        "mirror_seeds": int(mirror.sum()),
    }
    return seed_rows, summ


def evaluate_go_nogo(summary_df: pd.DataFrame, zone_df: pd.DataFrame) -> dict:
    """
    Strict Go/No-Go Gate evaluation against exact unrounded PRIMARY M5 LOSO & C2 EKF.
    """
    z_prim_m5 = zone_df.loc[("PRIMARY", "M5")].loc[list(ZONES), "loso_s_rms"].to_dict()
    prim_m5_loso_diff = {z: round(float(z_prim_m5[z]) - PUBLISHED_M5_PRIMARY_LOSO[z], 7) for z in ZONES}

    def _get_ekf_row(method: str, regime: str, basis: str = "R2", model: str = "M5", arm: str = "H2"):
        sub = summary_df[
            (summary_df["method"] == method) & (summary_df["variance_regime"] == regime) &
            (summary_df["basis"] == basis) & (summary_df["model"] == model) & (summary_df["arm"] == arm)
        ]
        return sub.iloc[0].to_dict() if len(sub) == 1 else None

    p_r2_m = _get_ekf_row("PRIMARY", "matched_rss", "R2", "M5", "H2")
    p_box_m = _get_ekf_row("PRIMARY", "matched_rss", "box", "M5", "H2")

    verdicts = {}
    for m in METHODS:
        if m == "PRIMARY":
            continue
        zm = zone_df.loc[(m, "M5")].loc[list(ZONES), "loso_s_rms"].to_dict()
        # Gate 1: R5 26-station M5 LOSO (>= 2 zones improved AND no zone degraded vs unrounded PRIMARY)
        deltas_loso = {z: float(zm[z]) - float(z_prim_m5[z]) for z in ZONES}
        n_improved = sum(d < -1e-6 for d in deltas_loso.values())
        no_degrade = all(d <= 1e-6 for d in deltas_loso.values())
        gate1_pass = (n_improved >= 2) and no_degrade

        # Gate 2: C2 EKF R2/full H2 M5 (matched_rss)
        r_m = _get_ekf_row(m, "matched_rss", "R2", "M5", "H2")
        r_f = _get_ekf_row(m, "fixed_rss", "R2", "M5", "H2")
        r_box = _get_ekf_row(m, "matched_rss", "box", "M5", "H2")

        dh_med = r_m["head_rmse_med_deg"] - p_r2_m["head_rmse_med_deg"]
        dh_pct = (p_r2_m["head_rmse_med_deg"] - r_m["head_rmse_med_deg"]) / p_r2_m["head_rmse_med_deg"]
        dxy_med = r_m["xy_rmse_med_cm"] - p_r2_m["xy_rmse_med_cm"]
        dh_worst = r_m["head_rmse_max_deg"] - p_r2_m["head_rmse_max_deg"]
        gate2_pass = ((dh_pct >= 0.10) or (dh_med <= -0.5)) and (dxy_med < 0.0) and (dh_worst <= 0.05)

        # Gate 3: Fixed R_ss control consistency (pure observation gain)
        dh_fixed = r_f["head_rmse_med_deg"] - p_r2_m["head_rmse_med_deg"]
        dxy_fixed = r_f["xy_rmse_med_cm"] - p_r2_m["xy_rmse_med_cm"]
        gate3_pass = (dh_fixed < 0.0) and (dxy_fixed < 0.0)

        verdicts[m] = {
            "verdict": "GO" if (gate1_pass and gate2_pass and gate3_pass) else "NO_GO",
            "gate1_r5_m5_loso_pass": gate1_pass,
            "gate1_details": {
                "loso_m5": {z: round(float(zm[z]), 6) for z in ZONES},
                "delta_vs_primary": {z: round(deltas_loso[z], 6) for z in ZONES},
                "n_zones_improved": n_improved,
                "no_zone_degraded": no_degrade,
            },
            "gate2_c2_ekf_matched_pass": gate2_pass,
            "gate2_details_R2_H2_M5": {
                "head_med_deg": round(r_m["head_rmse_med_deg"], 4),
                "delta_head_med_deg": round(dh_med, 4),
                "head_improve_pct": round(dh_pct * 100.0, 2),
                "head_worst_deg": round(r_m["head_rmse_max_deg"], 4),
                "delta_head_worst_deg": round(dh_worst, 4),
                "xy_med_cm": round(r_m["xy_rmse_med_cm"], 3),
                "delta_xy_med_cm": round(dxy_med, 3),
                "box_head_med_deg": round(r_box["head_rmse_med_deg"], 4),
                "box_delta_head_deg": round(r_box["head_rmse_med_deg"] - p_box_m["head_rmse_med_deg"], 4),
            },
            "gate3_c2_ekf_fixed_rss_pass": gate3_pass,
            "gate3_details_R2_H2_M5_fixed": {
                "head_med_deg": round(r_f["head_rmse_med_deg"], 4),
                "delta_head_med_deg": round(dh_fixed, 4),
                "xy_med_cm": round(r_f["xy_rmse_med_cm"], 3),
                "delta_xy_med_cm": round(dxy_fixed, 3),
            },
        }

    return {
        "primary_reference_check": {
            "r5_m5_loso_actual": {z: round(float(z_prim_m5[z]), 6) for z in ZONES},
            "r5_m5_loso_vs_published_diff": prim_m5_loso_diff,
            "c2_R2_H2_M5_head_med_deg": round(p_r2_m["head_rmse_med_deg"], 6),
            "c2_R2_H2_M5_xy_med_cm": round(p_r2_m["xy_rmse_med_cm"], 4),
            "c2_box_H2_M5_head_med_deg": round(p_box_m["head_rmse_med_deg"], 6),
            "c2_box_H2_M5_xy_med_cm": round(p_box_m["xy_rmse_med_cm"], 4),
        },
        "methods": verdicts,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", type=Path, required=True, help="Upstream baseline stage directory")
    ap.add_argument("--v4-dir", type=Path, required=True, help="Output directory from cir_v4_extract_and_fit.py")
    args = ap.parse_args()
    stage = args.stage.resolve()
    v4_dir = args.v4_dir.resolve()

    with TemporaryDirectory(prefix="cir_v4_ekf_c2_", dir=stage.parent) as tmp_dir:
        rs = init_baseline_c2(stage, Path(tmp_dir))
        policies, zone_df = load_v4_policies(v4_dir, rs)
        u, truth, base_x, obs_mat = load_c2_v4_input(v4_dir, stage, rs)
        traced_ekf = filter_with_trace(rs)

        print("[1/3] Computing C2 S2-style drive residuals across 6 methods x M5/M4...")
        res_df = compute_drive_residuals(rs, truth, base_x, obs_mat, policies)
        res_df.to_csv(v4_dir / "04_c2_v4_drive_residuals.csv", index=False)

        print("[2/3] Running C2 standalone EKF (20 seeds x 2 bases x 2 models x 6 methods x 3 variance regimes)...")
        all_seed_rows = []
        all_summ_rows = []
        meta = rs.STARTS.loc[RUN]

        for basis, start, end in c2_bases(rs, base_x, truth):
            control_h01 = {}
            for i, m in enumerate(METHODS):
                obs_df = base_x.assign(s=obs_mat[:, i])
                for model in MODELS:
                    geom, rss_own, kappa_own = policies[m, model]
                    _, rss_prim, _ = policies["PRIMARY", model]

                    # H0 & H1 only depend on range/odometry -> verify seed-by-seed identity across all methods!
                    for arm in ("H0", "H1"):
                        per, _, _, traces = traced_ekf(
                            U=u, X=obs_df, Tr=truth, model=geom, arm=arm, t0=start, t1=end,
                            rss=rss_own, rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S,
                            zupt=True, s_far_off=False,
                        )
                        if any(not np.isfinite(val).all() for val in traces):
                            raise ValueError(f"Non-finite trace in C2 {basis} {arm} {model} {m}")
                        if arm not in control_h01:
                            control_h01[arm] = traces
                        else:
                            for act, exp in zip(traces, control_h01[arm]):
                                np.testing.assert_array_equal(act, exp, err_msg=f"C2 {basis} {arm} invariance broken at {m}")
                        if m == "PRIMARY":
                            s_rows, summ = extract_seed_and_summary(
                                meta, basis, start, end, arm, model, m, "baseline", KAPPA_S,
                                rss_own, truth, base_x.t, traces, per
                            )
                            all_seed_rows.extend(s_rows)
                            all_summ_rows.append(summ)

                    # H2 & H2s across all 3 variance control regimes
                    for regime in VARIANCE_REGIMES:
                        if regime == "matched_rss":
                            rss_use, kap_use = rss_own, KAPPA_S
                        elif regime == "fixed_rss":
                            rss_use, kap_use = rss_prim, KAPPA_S
                        else:  # matched_rss_kappa
                            rss_use, kap_use = rss_own, kappa_own

                        for arm in ("H2", "H2s"):
                            per, _, _, traces = traced_ekf(
                                U=u, X=obs_df, Tr=truth, model=geom, arm=arm, t0=start, t1=end,
                                rss=rss_use, rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=kap_use,
                                zupt=True, s_far_off=False,
                            )
                            if any(not np.isfinite(val).all() for val in traces):
                                raise ValueError(f"Non-finite trace in C2 {basis} {arm} {model} {m} {regime}")
                            s_rows, summ = extract_seed_and_summary(
                                meta, basis, start, end, arm, model, m, regime, kap_use,
                                rss_use, truth, base_x.t, traces, per
                            )
                            all_seed_rows.extend(s_rows)
                            all_summ_rows.append(summ)
            print(f"      C2 {basis}: H0/H1 seed-by-seed identity PASS across all 6 methods", flush=True)

        seed_df = pd.DataFrame(all_seed_rows)
        summ_df = pd.DataFrame(all_summ_rows)
        seed_df.to_csv(v4_dir / "02_c2_ekf_v4_per_seed.csv", index=False)
        summ_df.to_csv(v4_dir / "03_c2_ekf_v4_summary.csv", index=False)

        print("[3/3] Evaluating strict Go/No-Go verdict...")
        verdict = evaluate_go_nogo(summ_df, zone_df)
        (v4_dir / "05_v4_showdown_verdict.json").write_text(
            json.dumps(verdict, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    print("Done! Upload these files from --v4-dir to Gemini:")
    for fn in (
        "01_v4_extract_and_loso_report.json",
        "03_c2_ekf_v4_summary.csv",
        "04_c2_v4_drive_residuals.csv",
        "05_v4_showdown_verdict.json",
        "02_c2_ekf_v4_per_seed.csv",
    ):
        p = v4_dir / fn
        if p.exists():
            print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
