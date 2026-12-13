"""Run the blinded Step 1 state and observation extension on eight measured recordings."""

import argparse
import hashlib
import json
import os
import sqlite3
import multiprocessing
import subprocess
import sys
import tempfile
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from run_measured_ffd_ekf import (
    LEGACY_GIT_BLOBS, MEAS_STAGE_SEEDS, SHORT_RUNS, STAGE_METRICS, RecordedDrive,
    benchmark_models, file_hash, json_write, legacy_process, linear_models, load_r13,
    measured_seed_metrics, phase2_replay_batch, record_file, ref_positions, reuse_reference,
    short_cache, stage_b_worker_init,
)


from run_measured_ffd_ekf import (
    MEASURED_SEEDS, _MEASURED_ARW, _MEASURED_GATE, _MEASURED_GYRO_RW,
    _MEASURED_HW_HEIGHT, _MEASURED_RANGE_RW, _MEASURED_WINDOW, _measured_bartlett,
    _measured_joseph, _measured_noise_spec, _measured_zone_variance, measured_ekf,
)


RUNS = ("B", "C2", *SHORT_RUNS)
FEATURES = ("D_db", "P_dbm", "rx_A_dbm", "rx_B_dbm", "fp_A_dbm", "fp_B_dbm",
            "range_a_direct_m", "range_b_direct_m")
TOL = 1e-12
LOG_RATIO = np.log(10.) / 20.
DB_FACTOR = 1. / LOG_RATIO
S_CLIP = .98
FD_STEP = 1e-6
JAC_TOL = 1e-5
REGRESSION_MODELS = ("M3_radial", "LUT5", "M5")
ROUNDING_BOUND = .5e-5 + LOG_RATIO * .5e-3
PHASE2B_RECEIPT_SHA256 = "e2f48adb71bf749a3a82ee7ca016051057482d5e5bb80d6e38f2b19feb978f84"
PHASE2B_PUBLISHED = {
    "repository": "myoungsunk/sionna-resimulation",
    "commit": "dbfee181168a3ef73e2349023444bf0d019deb14",
    "parity_git_blob": "ed6c23123ca17753043753dd66471882b9d42c83",
}
SWEEP_PROBES = "station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv"


def verify_frozen(args, receipt):
    hashes = receipt["input_sha256"]
    baseline = record_file(args.phase2b_parity, hashes)
    if hashes[str(baseline)] != PHASE2B_RECEIPT_SHA256:
        raise ValueError("Phase 2B parity receipt does not match the published SHA-256")
    phase2b = json.loads(baseline.read_bytes())
    if not phase2b["passed"] or phase2b["status"] != "COMPLETED" or phase2b["exit_code"] != 0:
        raise ValueError("Completed Phase 2B receipt is required")
    expected = phase2b["input_sha256"]
    for path, digest in expected.items():
        frozen = record_file(Path(path), hashes)
        if hashes[str(frozen)] != digest:
            raise ValueError(f"Phase 2B input SHA-256 differs: {frozen}")
    for name, digest in phase2b["output_sha256"].items():
        frozen = record_file(baseline.parent / name, hashes)
        if hashes[str(frozen)] != digest:
            raise ValueError(f"Phase 2B output SHA-256 differs: {frozen}")

    short_rf = {run: args.short_cache / run / f"rf_txn_{run}.csv" for run in SHORT_RUNS}
    long_rf = {run: args.bc2_root / "ekf_export" / f"rf_txn_{run}.csv" for run in RUNS[:2]}
    required = [*short_rf.values(), *long_rf.values(),
                args.short_cache / "short_routes_export_report.json",
                args.prepared_reference / "reference_manifest.json",
                *(args.prepared_reference / f"mapicp_{run}.pkl" for run in RUNS[:2]),
                *(args.short_cache / run / leaf for run in SHORT_RUNS
                  for leaf in ("controls.csv", "truth.csv", f"scans_{run}.pkl", f"mapicp_{run}.pkl")),
                *(args.analysis_root / name for name in LEGACY_GIT_BLOBS),
                args.eq5_data / "station_sweep_points.csv", args.eq5_data / "station_fits.csv",
                args.sweep_3zone_dir / "results/fitted_knots.csv",
                args.sweep_3zone_dir / "results/predictions.csv",
                args.bc2_root / SWEEP_PROBES, args.corridor_zip, *args.bank257,
                *(Path(__file__).with_name(name) for name in
                  ("meas_ffd_forward.py", "export_short_routes.py", "run_measured_ffd_ekf.py"))]
    for path in required:
        if str(path.resolve()) not in expected:
            raise ValueError(f"Requested input is outside the frozen Phase 2B receipt: {path}")
    receipt["gates"]["S0-1"] = dict(status="PASS", phase2b_input_count=len(expected),
                                   phase2b_output_count=len(phase2b["output_sha256"]),
                                   rf_capture_count=len(long_rf) + len(short_rf))
    return long_rf | short_rf, phase2b


def stationary_features(args):
    keys = ["new_name", "rf_dir", "txn"]
    ranges = ["range_a_direct_m", "range_b_direct_m"]
    fields = [*keys, "route", "probe", "fp_dbm", "rx_dbm", *ranges]
    probes = pd.read_csv(args.bc2_root / SWEEP_PROBES, usecols=fields, float_precision="round_trip")
    active = probes.loc[probes.probe.ne("POLL") & probes.route.isin(("A", "B"))].copy()
    active["fp_mw"] = 10. ** (active.fp_dbm / 10.)
    active["rx_mw"] = 10. ** (active.rx_dbm / 10.)
    powers = active.groupby([*keys, "route"])[["fp_mw", "rx_mw"]].mean().unstack("route")
    powers.columns = [f"{meas}_{leg}" for meas, leg in powers.columns]
    powers = powers.join(active.groupby(keys)[ranges].first()).reset_index()
    points = pd.read_csv(args.eq5_data / "station_sweep_points.csv", usecols=["station", "rf_dir"])
    joined = powers.merge(points, left_on=["new_name", "rf_dir"], right_on=["station", "rf_dir"],
                          validate="many_to_one")
    valid = np.isfinite(joined.fp_mw_A) & np.isfinite(joined.fp_mw_B)
    joined = joined.loc[valid & joined.fp_mw_A.gt(0.) & joined.fp_mw_B.gt(0.)].copy()
    pa, pb = joined.fp_mw_A, joined.fp_mw_B
    joined["s"] = (pa - pb) / (pa + pb)
    joined["D_db"] = 10. * np.log10(pa / pb)
    joined["P_dbm"] = 10. * np.log10((pa + pb) / 2.)
    for port in ("A", "B"):
        for field in ("fp", "rx"):
            power = joined[f"{field}_mw_{port}"]
            joined[f"{field}_{port}_dbm"] = 10. * np.log10(power.where(power.gt(0.)))
    return joined


def summarize_rf(run, frame, *, stationary=False):
    fields = ["s", *FEATURES]
    missing_columns = sorted(set(fields) - set(frame))
    f = frame.reindex(columns=fields).apply(pd.to_numeric, errors="coerce")
    finite = np.isfinite(f)
    d_ports = f.fp_A_dbm - f.fp_B_dbm
    fallback = finite.s & ~finite.D_db & np.isfinite(d_ports)
    stored = finite.s & finite.D_db
    d_for_identity = f.D_db.where(~fallback, d_ports)
    error = abs(f.s - np.tanh(LOG_RATIO * d_for_identity))
    f["rx_minus_fp_A_db"] = f.rx_A_dbm - f.fp_A_dbm
    f["rx_minus_fp_B_db"] = f.rx_B_dbm - f.fp_B_dbm
    f["delta_MP_db"] = np.maximum(f.rx_minus_fp_A_db, f.rx_minus_fp_B_db)
    f["abs_range_leg_diff_m"] = abs(f.range_a_direct_m - f.range_b_direct_m)
    f["abs_D_db_minus_fp_diff_db"] = abs(f.D_db - d_ports)
    f["abs_s_minus_tanh_D"] = error
    rows = []
    for feature, column in f.items():
        valid = column[np.isfinite(column)]
        p05, p50, p95 = np.quantile(valid, [.05, .50, .95]) if len(valid) else (np.nan,) * 3
        rows.append(dict(run=run, dataset="stationary" if stationary else "dynamic", feature=feature,
                         n_rows=len(f), n_finite=len(valid), n_missing=len(f) - len(valid),
                         finite_ratio=len(valid) / len(f), p05=p05, p50=p50, p95=p95,
                         max_abs_s_D=float(valid.max()) if feature == "abs_s_minus_tanh_D" and len(valid) else np.nan))
    failed = np.isfinite(error) & error.ge(TOL)
    unresolved = finite.s & ~(stored | fallback)
    detail = dict(n_rows=len(f), n_finite_s=int(finite.s.sum()), n_stored_pairs=int(stored.sum()),
                  n_fp_fallback_pairs=int(fallback.sum()), n_untestable_finite_s=int(unresolved.sum()),
                  n_at_or_above_tolerance=int(failed.sum()), n_exceeding_csv_rounding_bound=int(
                      (error[stored] > ROUNDING_BOUND).sum()),
                  max_abs_s_D=float(error.max()) if np.isfinite(error).any() else None,
                  max_abs_D_minus_fp_diff_db=float(f.abs_D_db_minus_fp_diff_db.max())
                      if np.isfinite(f.abs_D_db_minus_fp_diff_db).any() else None,
                  finite_ratios=finite.mean().to_dict(), missing_columns=missing_columns,
                  finite_pattern_fields=fields,
                  finite_patterns=[dict(mask="".join("1" if b else "0" for b in key), n=int(count))
                                   for key, count in finite.value_counts().items()])
    return detail, rows


def reconstruct_precise_rf(args, rf_paths, receipt):
    """Rebuild the two observables from the frozen raw port powers, then replay CSV rounding."""
    import math

    import export_short_routes as exporter

    report = exporter.json_file(args.short_cache / exporter.REPORT_NAME)
    bc2_raw = Path(report["bc2_raw_root"]).resolve()
    plan_paths = [Path(path) for path in report["legacy_input_sha256"]
                  if Path(path).name == "plan_steps.json"]
    if len(plan_paths) != 1 or not report["complete"] or not report["gate_e1"]["passed"]:
        raise ValueError("Cannot identify complete frozen raw RF sources")
    short_root = plan_paths[0].resolve().parent
    hashes = receipt["input_sha256"]

    def verify_rf_source(path, pin, expected_sha256):
        path = path.resolve()
        digest = exporter.verify(path, pin)
        if digest != expected_sha256 or hashes.get(str(path), digest) != digest:
            raise ValueError(f"Raw RF source SHA-256 mismatch: {path}")
        hashes[str(path)] = digest

    parser_path = bc2_raw / "ekf_export/rfb5.py"
    parser_digest = report["legacy_input_sha256"][str(parser_path)]
    verify_rf_source(parser_path, parser_digest, parser_digest)
    detail, tables = {}, []
    with exporter.legacy_modules(args.bc2_root, bc2_raw, args.analysis_root) as (_, parser, _, _):
        for run, path in rf_paths.items():
            if run in exporter.BC2_RF_INPUTS:
                spec = exporter.BC2_RF_INPUTS[run]
                session = spec["session"]
                stream = bc2_raw / run / "collection/capture/rf_stream"
                tags = [(stream / tag, pin) for tag, pin in spec["tags"]]
                anchor_path = bc2_raw / "labpc" / spec["anchor"][0]
                anchor_pin = spec["anchor"][1]
                sealed = report["gate_e1"]["rows"][run]["input_sha256"]
                expected_sha = {Path(p).resolve(): digest for p, digest in sealed.items()}
                repeated = True
            else:
                session, anchor_time, *_ = exporter.ROUTES[run]
                raw = exporter.route_paths(short_root, run, session, anchor_time)
                pins = dict(zip(exporter.PIN_KEYS, exporter.ROUTE_PINS[run]))
                tags = [(raw["tag"], pins["tag"])]
                anchor_path, anchor_pin = raw["anchor"], pins["anchor"]
                sealed = report["runs"][run]["input_sha256"]
                expected_sha = {(short_root / p).resolve(): digest for p, digest in sealed.items()}
                repeated = False
            tag = {}
            for tag_path, pin in tags:
                verify_rf_source(tag_path, pin, expected_sha[tag_path.resolve()])
                tag.update(exporter.rfb5_results(parser, tag_path, session, True, allow_repeated=repeated))
            verify_rf_source(anchor_path, anchor_pin, expected_sha[anchor_path.resolve()])
            anchor = exporter.rfb5_results(parser, anchor_path, session, False, allow_repeated=repeated)
            frozen = pd.read_csv(path, float_precision="round_trip")
            txn_ids = sorted(tag.keys() | anchor.keys())
            if (not np.array_equal(frozen["txn"], txn_ids)
                    or ("session" in frozen and not frozen["session"].eq(session).all())):
                raise ValueError(f"{run}: raw and frozen RF transaction identities differ")

            rows, projected = [], []
            for txn in txn_ids:
                observed = tag.get(txn, {})
                powers, _ = exporter.powers(observed)
                a, b = powers["fp_dbm"]["A"], powers["fp_dbm"]["B"]
                pa, pb = (sum(p) / len(p) if p else None for p in (a, b))
                if pa is not None and pb is not None:
                    if not all(math.isfinite(p) and p > 0 for p in (pa, pb)):
                        raise ValueError(f"{run}/{txn}: nonpositive or nonfinite port power")
                    sp = (pa - pb) / (pa + pb)
                    dp = 10. * math.log10(pa / pb)
                else:
                    sp = dp = None
                rows.append((run, session, txn, pa, pb, sp, dp))
                projected.append((observed.get("begin_us"), len(a), len(b),
                                  round(sp, 5) if sp is not None else None,
                                  round(dp, 3) if dp is not None else None,
                                  round(10. * math.log10(pa), 3) if pa is not None else None,
                                  round(10. * math.log10(pb), 3) if pb is not None else None))
            checked = ["begin_us", "n_A", "n_B", "s", "D_db", "fp_A_dbm", "fp_B_dbm"]
            expected = frozen[checked].to_numpy(float)
            actual = np.array(projected, float)
            if not np.array_equal(actual, expected, equal_nan=True):
                mismatches = np.sum(~((actual == expected) | (np.isnan(actual) & np.isnan(expected))), axis=0)
                raise ValueError(f"{run}: raw-to-frozen RF projection differs: "
                                 f"{dict(zip(checked, map(int, mismatches)))}")

            table = pd.DataFrame(rows, columns=["run", "session", "txn", "fp_A_mw", "fp_B_mw",
                                                "s_precise", "D_db_precise"])
            sp, dp = table["s_precise"].to_numpy(float), table["D_db_precise"].to_numpy(float)
            finite = np.isfinite(sp) & np.isfinite(dp)
            difference = np.abs(sp[finite] - np.tanh((np.log(10.) / 20.) * dp[finite]))
            n_pairs = int(finite.sum())
            n_failed = int(np.count_nonzero(difference >= 1e-12))
            if not n_pairs or n_failed:
                raise ValueError(f"{run}: reconstructed high-precision RF identity failed "
                                 f"({n_failed}/{n_pairs} above tolerance)")
            detail[run] = dict(n_rows=len(table), n_pairs=n_pairs,
                               n_missing=len(table) - n_pairs, max_abs=float(difference.max()),
                               rounded_projection_exact=True, session=session,
                               inputs=[str(p.resolve()) for p, _ in tags] + [str(anchor_path.resolve())])
            tables.append(table)
    return pd.concat(tables, ignore_index=True), dict(
        runs=detail, n_pairs=sum(x["n_pairs"] for x in detail.values()),
        max_abs=max(x["max_abs"] for x in detail.values()), tolerance=1e-12,
        reconstruction="Independent pre-round s and D from the same corrected first-path mW means",
        rounded_projection_columns=checked, raw_parser=str(parser_path))


def audit_features(args, rf_paths, receipt):
    cases, rows = {}, []
    for run, path in rf_paths.items():
        tables = pd.read_csv(path, float_precision="round_trip")
        cases[run], features = summarize_rf(run, tables)
        rows.extend(features)
    stationary, features = summarize_rf("StationSweep", stationary_features(args), stationary=True)
    rows.extend(features)
    path = args.out / "step1_feature_audit.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    receipt.setdefault("output_sha256", {})[path.name] = file_hash(path)
    n_failed = sum(row["n_at_or_above_tolerance"] for row in cases.values())
    n_missing = sum(row["n_untestable_finite_s"] for row in cases.values())
    errors = [row["max_abs_s_D"] for row in cases.values() if row["max_abs_s_D"] is not None]
    gate = dict(
        status="RUNNING", tolerance=TOL, stored_csv_max_abs_s_D=max(errors, default=None),
        stored_csv_n_at_or_above_tolerance=n_failed, stored_csv_n_untestable_s=n_missing,
        csv_rounding_bound=ROUNDING_BOUND,
        rounding_source="Frozen exporter rounds s to 5 decimal places and D_db to 3",
        comparison="Gate uses separate full-precision raw RF reconstruction; stored CSV errors are diagnostic",
        runs=cases, station_sweep=stationary,
        station_sweep_description="Non-POLL probe power means by transaction and physical port in mW, "
                                "joined to frozen poses; s and D_db are computed from the same port powers")
    receipt["gates"]["S0-2"] = gate
    companion, precise = reconstruct_precise_rf(args, rf_paths, receipt)
    if set(precise["runs"]) != set(cases) or any(
            precise["runs"][run]["n_pairs"] != case["n_finite_s"] for run, case in cases.items()):
        raise ValueError("Precise RF reconstruction did not preserve the frozen observation support")
    companion_path = args.out / "rf_reconstruction/rf_pairs.csv"
    companion_path.parent.mkdir()
    companion.to_csv(companion_path, index=False, float_format="%.17g")
    reloaded = pd.read_csv(companion_path, float_precision="round_trip")
    keys = ["run", "session", "txn"]
    numbers = ["fp_A_mw", "fp_B_mw", "s_precise", "D_db_precise"]
    if companion.duplicated(keys).any() or not companion[keys].equals(reloaded[keys]) or not np.array_equal(
            companion[numbers].to_numpy(), reloaded[numbers].to_numpy(), equal_nan=True):
        raise ValueError("Precise RF companion CSV did not round-trip")
    gate.update(status="PASS", high_precision=precise, max_abs_s_D=precise["max_abs"], n_failed=0)
    receipt["output_sha256"][companion_path.relative_to(args.out).as_posix()] = file_hash(companion_path)
    print(f"S0-2 matched {precise['n_pairs']} full-precision RF pairs, max_abs={precise['max_abs']:.3g}.",
          flush=True)


def prepare_baseline(args, work, receipt, phase2b):
    from meas_ffd_forward import load_forward

    forward = load_forward(args.corridor_zip, args.sweep_3zone_dir, bank41=(), bank257=args.bank257)
    if forward.parity["selected_bank"] != "direct_257" or forward.parity["pose_count"] != 899:
        raise ValueError("A certified 899-pose direct_257 bank is required")
    drives, _ = short_cache(args.short_cache, receipt["input_sha256"])
    reuse_reference(args, work, receipt)
    legacy_process(args, work, "inputs")
    calibration = json.loads((work / "legacy_inputs.json").read_bytes())
    for run, drive in load_r13(work, calibration["registration"]).items():
        lo, hi = drive.segments["full"]
        end = drive.controls.loc[drive.controls.t.between(lo, hi), "t"].iloc[-1]
        drives[run] = RecordedDrive(drive.controls, drive.rf, drive.truth, drive.offset, {"full": (lo, end)})
    recorded_windows = phase2b["blind_contract"]["evaluation_windows"]
    if any(list(drive.segments["full"]) != recorded_windows[run] for run, drive in drives.items()):
        raise ValueError("Step 1 baseline windows differ from Phase 2B")
    linear = linear_models(pd.read_csv(work / "station_table.csv", float_precision="round_trip"),
                           args.sweep_3zone_dir)
    return forward, drives, linear


def baseline_gate(args, receipt, phase2b, forward, drives, linear):
    contract = phase2b["blind_contract"]
    args_worker = ("direct_257", args.bank257, forward.fits, drives, linear, contract["Rss0"],
                   (np.asarray(contract["Rrr"], float), contract["elevation"]))
    reference = pd.read_csv(args.phase2b_parity.parent / "phase2b_stageB_summary.csv",
                            float_precision="round_trip")
    select = (reference.aggregation.eq("recording") & reference.obs_policy.eq("Obs_None")
              & reference.range_mode.eq("H2_AllZones") & ~reference.zupt & reference.init_err_deg.eq(0)
              & reference.run.isin(RUNS) & reference.model.isin(REGRESSION_MODELS))
    reference = reference.loc[select].set_index(["run", "model"], verify_integrity=True)
    jobs = [(run, model, False, 0, ("H2_AllZones",)) for run in RUNS for model in REGRESSION_MODELS]
    if set(reference.index) != {job[:2] for job in jobs}:
        raise ValueError("The Phase 2B regression grid is incomplete")
    replay = partial(phase2_replay_batch, obs=("none", 0.))
    metrics = [*STAGE_METRICS, "n_txn", "mirror_seeds", "nees3", "nupd_r", "nupd_s", "nis_r",
               "nis_s", "rej_r", "rej_s", "obs_skip_pct", "mean_obs_inflate_factor",
               "median_gpsi_rad_inv", "obs_candidate_seeds"]
    rows = []
    gate = dict(status="RUNNING", tolerance=TOL, metrics=metrics, rows=rows)
    receipt["gates"]["S0-3"] = gate

    def compare(results):
        for batch in results:
            row = batch[0][0]
            ids = (row["run"], row["model"])
            exp = reference.loc[ids, metrics].to_numpy(float)
            got = np.array([row[metric] for metric in metrics], float)
            err = np.where(np.isnan(exp) & np.isnan(got), 0., abs(exp - got))
            err = np.where(np.isfinite(err), err, np.inf)
            at = int(err.argmax())
            rows.append(dict(run=ids[0], model=ids[1], max_abs=float(err[at]) if np.isfinite(err[at]) else None,
                             worst_metric=metrics[at]))
            if err[at] >= TOL:
                raise ValueError(f"B0 differs from Phase 2B at {ids}/{metrics[at]}: {err[at]:.17g}")
            if len(rows) % 8 == 0:
                print(f"S0-3 baseline comparisons {len(rows)}/{len(jobs)}", flush=True)

    if args.workers == 1:
        stage_b_worker_init(*args_worker)
        compare(map(replay, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                 initializer=stage_b_worker_init, initargs=args_worker) as pool:
            compare(pool.map(replay, jobs))
    gate.update(status="PASS", n_matched=len(rows), max_abs=max(row["max_abs"] for row in rows))


def to_db(s):
    return DB_FACTOR * np.arctanh(np.clip(s, -S_CLIP, S_CLIP))


def analytic_db(s, js):
    # The derivative of clip vanishes on the saturated plateaus.
    clipped = np.clip(s, -S_CLIP, S_CLIP)
    factor = np.where(abs(s) < S_CLIP, DB_FACTOR / (1. - clipped**2), 0.)
    return factor[:, None] * js


def exact_m5_dx(states, linear, anchor_x):
    # B0 retains the frozen M5 update Jacobian. The dB model differentiates its prediction.
    return hull_x_slope(states, linear["M5"], anchor_x)


def hull_x_slope(states, parameters, anchor_x):
    knots, coefficients, _ = parameters
    dx = states[:, 0] - anchor_x
    indices = np.clip(np.searchsorted(knots, dx, side="right") - 1, 0, len(knots) - 2)
    slopes = np.diff(coefficients, axis=0) / np.diff(knots)[:, None]
    yaw = states[:, 2]
    basis = np.column_stack((np.ones(len(yaw)), np.cos(2. * yaw), np.sin(2. * yaw)))
    return np.where((dx > knots[0]) & (dx < knots[-1]), (slopes[indices] * basis).sum(axis=1), 0.)


def apply_knot_stencil(analytical, states, name, callback, linear, anchor_x):
    # Average the analytic derivative over the two sides of a crossed interpolation knot.
    parameters = linear[name]
    knots = parameters[0]
    x = states[:, 0]
    knot_x = knots + anchor_x
    crossing = (x[:, None] - FD_STEP < knot_x) & (knot_x < x[:, None] + FD_STEP)
    for row in np.flatnonzero(crossing.any(axis=1)):
        cuts = np.r_[-FD_STEP, knot_x[crossing[row]] - x[row], FD_STEP]
        probes = np.tile(states[row], (len(cuts) - 1, 1))
        probes[:, 0] += .5 * (cuts[:-1] + cuts[1:])
        sp = callback(*probes.T)[0]
        slope = hull_x_slope(probes, parameters, anchor_x)
        derivative = analytic_db(sp, slope[:, None])[:, 0]
        analytical[row, 0] = np.diff(cuts) @ derivative / (2. * FD_STEP)
    return int(crossing.any(axis=1).sum())


def jacobian_gate(receipt, forward, drives, linear):
    rows = []
    gate = dict(status="RUNNING", tolerance=JAC_TOL, step_m_or_rad=FD_STEP, s_clip=S_CLIP,
                D_lim_db=float(to_db(S_CLIP)), models=["M0", *REGRESSION_MODELS], cases=rows,
                saturation_derivative="zero on plateaus, unsmoothed hard clipping",
                M5="exact interval slope of frozen interpolated predictor; B0 keeps its frozen Jacobian",
                hull_x_knot_stencil="central interval split at each knot; segment-length weighted analytic derivative")
    receipt["gates"]["S0-4"] = gate
    for run in RUNS:
        drive = drives[run]
        ffd, callbacks, anchor = benchmark_models(forward, linear, drive.offset)
        states = drive.truth[["x", "y", "yaw"]].to_numpy(float)
        for name in gate["models"]:
            if name in ("M0", "M3_radial"):
                def predict(points):
                    return ffd.predict(points, name)
                s, js = ffd.predict_and_jacobian(states, name)
            else:
                def predict(points):
                    return callbacks[name](*points.T)[0]
                s, *partials = callbacks[name](*states.T)
                js = np.column_stack(partials)
                if name == "M5":
                    js[:, 0] = exact_m5_dx(states, linear, anchor[0])
            analytical = analytic_db(s, js)
            knot_crossings = (apply_knot_stencil(analytical, states, name, callbacks[name], linear, anchor[0])
                              if name in ("M5", "LUT5") else 0)
            plus = np.column_stack([predict(states + step) for step in FD_STEP * np.eye(3)])
            minus = np.column_stack([predict(states - step) for step in FD_STEP * np.eye(3)])
            fd = (to_db(plus) - to_db(minus)) / (2. * FD_STEP)
            finite = np.isfinite(analytical) & np.isfinite(fd) & np.isfinite(s[:, None])
            err = np.where(finite, abs(analytical - fd), -1.)
            worst = np.unravel_index(err.argmax(), err.shape)
            crossings = ((abs(plus) < S_CLIP) != (abs(minus) < S_CLIP))
            rows.append(dict(run=run, model=name, n_poses=len(states),
                             max_abs=float(err.max()) if finite.any() else None,
                             n_outside_tol=int(np.count_nonzero(err >= JAC_TOL)),
                             n_nonfinite=int(np.count_nonzero(~finite)),
                             n_over_1e3=int(np.count_nonzero((abs(analytical) > 1e3) | (abs(fd) > 1e3))),
                             n_saturated=int(np.count_nonzero(abs(s) >= S_CLIP)),
                             n_knot_stencil_crossings=knot_crossings,
                             n_clip_stencil_crossings=int(crossings.sum()),
                             worst_pose_row=int(worst[0]), worst_axis=("x", "y", "yaw")[worst[1]],
                             worst_s=float(s[worst[0]]) if finite.any() else None,
                             worst_analytic=float(analytical[worst]) if finite.any() else None,
                             worst_fd=float(fd[worst]) if finite.any() else None))
        print(f"S0-4 audited {run} ({len(states)} reference poses).", flush=True)
    n_failed = sum(bool(row["n_outside_tol"] or row["n_nonfinite"] or row["n_over_1e3"]) for row in rows)
    gate.update(status="FAIL" if n_failed else "PASS", max_abs=max(
        (row["max_abs"] for row in rows if row["max_abs"] is not None), default=None), n_failed=n_failed)
    if n_failed:
        raise ValueError(f"S0-4 failed in {n_failed}/{len(rows)} run/model cases: max_abs={gate['max_abs']}")


def freeze_calibration(args, receipt, work, forward, linear, phase2b):
    """Freeze Step 1 variances and RF coefficients using stationary captures only."""
    from scipy.optimize import nnls

    model_names = ("M0", "M3_radial", "LUT5", "M5")
    zones = ("Near", "Mid", "Far")
    phase1 = Path(phase2b["frozen_inputs"]["phase1"]).resolve()
    path_points = (args.eq5_data / "station_sweep_points.csv").resolve()
    path_predictions = (args.sweep_3zone_dir / "results/predictions.csv").resolve()
    path_probes = (args.bc2_root / SWEEP_PROBES).resolve()
    path_knots = (args.sweep_3zone_dir / "results/fitted_knots.csv").resolve()
    path_table = (work / "station_table.csv").resolve()
    sources = {}
    for path in (phase1, path_points, path_predictions, path_probes, path_knots):
        digest = file_hash(path)
        if digest != phase2b["input_sha256"].get(str(path)):
            raise ValueError(f"Stationary calibration input differs from Phase 2B: {path}")
        sources[str(path)] = digest
    receipt["input_sha256"].update(sources)
    sources["derived/station_table.csv"] = file_hash(path_table)

    published = json.loads(phase1.read_bytes())["blinded_variance"]
    s_pkt_var = float(published["sig_sp"] ** 2)
    d_limit = float(DB_FACTOR * np.arctanh(S_CLIP))

    def to_d(values):
        return DB_FACTOR * np.arctanh(np.clip(values, -S_CLIP, S_CLIP))

    keys = ["station", "rf_dir"]
    points = pd.read_csv(path_points, float_precision="round_trip")
    predictions = pd.read_csv(path_predictions, float_precision="round_trip")
    check = predictions.merge(points[keys + ["s_meas", "psi_deg"]], on=keys,
                              suffixes=("", "_eq5"), validate="one_to_one")
    if (len(check) != len(points) or len(check) != len(predictions) or len(check) != 899
            or not np.array_equal(check.s_meas, check.s_meas_eq5)
            or not np.array_equal(check.psi_deg, check.psi_deg_eq5)):
        raise ValueError("Station sweep and frozen predictions have different pose measurements")
    val = predictions.loc[predictions.split.eq("val")].copy()
    if len(val) != 246 or val.physical_block.nunique() != 6:
        raise ValueError("Unexpected stationary Val partition")

    # Match the frozen model.py LOSO interpolation, including its anchor translation.
    station_table = pd.read_csv(path_table, float_precision="round_trip")
    m5_knots, m5_coeff, _ = linear["M5"]
    if (station_table.station.nunique() != len(station_table) or len(station_table) != 26
            or set(station_table.station) != set(points.station)
            or not np.array_equal(station_table.dx.to_numpy(), m5_knots)
            or not np.array_equal(station_table[["e0", "ea", "eb"]].to_numpy(), m5_coeff)):
        raise ValueError("M5 LOSO station table differs from the frozen M5 inputs")
    x_anchor_drive = 5.3586 - 2.0476936631970295
    loso_rows = []
    for i, station in enumerate(station_table.itertuples(index=False)):
        keep = np.arange(len(m5_knots)) != i
        test = points.loc[points.station.eq(station.station), ["dx_m", "psi_deg", "s_meas"]].copy()
        x = (test.dx_m.to_numpy() + x_anchor_drive) - x_anchor_drive
        yaws = np.deg2rad(test.psi_deg.to_numpy())
        q0, qa, qb = [np.interp(x, m5_knots[keep], c[keep]) for c in m5_coeff.T]
        test["M5"] = q0 + qa * np.cos(2. * yaws) + qb * np.sin(2. * yaws)
        test["zone"] = zones[0 if abs(station.dx) < .8 else 1 if abs(station.dx) < 2. else 2]
        loso_rows.append(test)
    loso = pd.concat(loso_rows, ignore_index=True)

    theta_knots = _STEP1_KNOT_ANGLES
    dtheta2 = np.min(np.abs(np.deg2rad(val.theta_deg.to_numpy())[:, None]
                            - theta_knots[None, :]), axis=1) ** 2
    model_cal = {}
    for model in model_names:
        is_loso = model == "M5"
        poses = (loso if is_loso else val).copy()
        poses["e_s"] = poses.s_meas - poses[model]
        # Transform each measured/predicted pose before computing any moment.
        poses["e_D"] = to_d(poses.s_meas) - to_d(poses[model])
        if not np.isfinite(poses[["e_s", "e_D"]].to_numpy()).all():
            raise ValueError(f"Nonfinite stationary residual for {model}")
        s_spatial = np.asarray(published["sweep_variances"][model], dtype=float)
        s_bias, s_rebuilt, d_bias, d_spatial, counts = [], [], [], [], []
        for zone in zones:
            group = poses.loc[poses.zone.eq(zone)]
            counts.append(len(group))
            if len(group) < 2:
                raise ValueError(f"Insufficient stationary residuals for {model}/{zone}")
            if is_loso:
                s_bias.append(group.e_s.mean())
                s_rebuilt.append(group.e_s.var(ddof=1))
                d_bias.append(group.e_D.mean())
                d_spatial.append(group.e_D.var(ddof=1))
            else:
                centers = group.groupby("physical_block")[["e_s", "e_D"]].mean().mean()
                moments = ((group[["e_s", "e_D"]] - centers) ** 2
                           ).groupby(group.physical_block).mean().mean()
                s_bias.append(centers.e_s)
                s_rebuilt.append(moments.e_s)
                d_bias.append(centers.e_D)
                d_spatial.append(moments.e_D)
        if (not np.allclose(s_rebuilt, s_spatial, rtol=0., atol=1e-12)
                or not np.allclose(s_spatial + s_pkt_var, phase2b["blind_contract"]["Rss0"][model],
                                   rtol=0., atol=1e-12)):
            raise ValueError(f"Stationary s variance disagrees with the frozen receipt for {model}")
        if is_loso:
            ref = published["M4_M5_LOSO"][model]
            if counts != ref["n_pose"] or not np.allclose(s_bias, ref["bias"], rtol=0., atol=1e-12):
                raise ValueError("M5 LOSO stationary bias differs from frozen receipt")
        knot_coefficient = 0.
        if model in ("M3_radial", "LUT5"):
            knot_coefficient = float(nnls(dtheta2[:, None], poses.e_s.to_numpy() ** 2)[0][0])
        model_cal[model] = dict(s_spatial=s_spatial.tolist(),
                                s_bias=[float(x) for x in s_bias],
                                s_bias_squared=np.square(s_bias).tolist(),
                                d_spatial=[float(x) for x in d_spatial],
                                d_bias=[float(x) for x in d_bias],
                                d_bias_squared=np.square(d_bias).tolist(),
                                knot_coefficient=knot_coefficient, n_pose=counts,
                                partition="station_LOSO" if is_loso else "Val_physical_block")

    rf = stationary_features(args)
    rf["D_clipped"] = rf.D_db.clip(-d_limit, d_limit)
    pose_sd = rf.groupby(keys).D_clipped.std(ddof=1).dropna()
    mp = pd.concat([rf.rx_A_dbm - rf.fp_A_dbm, rf.rx_B_dbm - rf.fp_B_dbm], axis=1).max(axis=1)
    d_pkt_var = float(pose_sd.median() ** 2)
    p_ref = float(rf.P_dbm.median())
    mp_p90 = float(mp.quantile(.90))
    if not np.isfinite([d_pkt_var, p_ref, mp_p90]).all() or d_pkt_var <= 0.:
        raise ValueError("Invalid stationary RF feature calibration")
    rf_cal = dict(s_pkt_var=s_pkt_var, d_pkt_var=d_pkt_var, p_ref_dbm=p_ref, mp_p90_db=mp_p90,
                  theta_knots_rad=theta_knots.tolist(), d_clip_db=d_limit, n_txn=len(rf),
                  n_pose_packet=len(pose_sd), n_txn_mp=int(mp.notna().sum()))
    receipt["stationary_calibration"] = dict(model_cal=model_cal, rf_cal=rf_cal, source_sha256=sources,
        val_moments="equal total weight per physical block, centered population variance",
        m5_moments="leave-one-station-out, sample variance (ddof=1)",
        d_pose="clipped transform of each certified static pose s observation and its predicted s",
        d_packet="squared median within-pose sample SD of clipped raw transaction D",
        fitted_radial_knots_rad=np.asarray(forward.fits["M3_radial"][2], dtype=float).tolist(),
        knot_fit="unweighted NNLS of held-out squared s residual on squared nearest nominal "
                 "incidence knot distance; same nominal angles used online")
    return model_cal, rf_cal


STEP1_VARIANTS = (
    "B0_Phase2B", "A1a", "A1b_raw", "A1b_floor5", "A2", "A3", "A4", "A4_FixedKappaR3",
    "B1", "B2_sig1", "B2_sig2", "B3",
)
STEP1_PACKET_VARIANCE_S = 0.0906**2
_STEP1_KNOT_ANGLES = np.arctan(np.array([0.0, 1.2, 3.0]) / _MEASURED_HW_HEIGHT)


def step1_split_noise(history, packet_history, packet_var, spatial_floor, rho_floor, alpha_mp):
    rho = np.minimum(rho_floor, 0.90)
    spatial_variance = spatial_floor
    if len(history) == _MEASURED_WINDOW:
        innovations = np.asarray(history)
        left = innovations[:-1] - innovations[:-1].mean(axis=0)
        right = innovations[1:] - innovations[1:].mean(axis=0)
        gamma0 = innovations.var(axis=0, ddof=1)
        gamma1 = np.sum(left * right, axis=0) / (len(innovations) - 2)
        # The variance of the previous innovations contains the white noise of those packets.
        spatial = np.maximum(0.0, gamma0 - np.mean(packet_history))
        rho = np.clip(gamma1 / np.maximum(spatial, 1e-4), rho, 0.90)
        spatial_variance = np.maximum(spatial_floor, spatial)
    kappa = (1.0 + rho) / (1.0 - rho)
    return packet_var + kappa * alpha_mp * spatial_variance, rho, kappa


def step1_joseph(state, covariance, h, innovation, variance, gate, bias_locked):
    if state.shape[1] == 5:
        return _measured_joseph(state, covariance, h, innovation, variance, gate)
    ph = np.einsum("sij,sj->si", covariance, h)
    predictive = np.einsum("si,si->s", h, ph) + variance
    if not np.all(np.isfinite(predictive) & (predictive > 0.0)):
        raise ValueError("Invalid predictive innovation variance")
    nis = innovation**2 / predictive
    accepted = nis <= gate
    gain = ph / predictive[:, None]
    gain[~accepted] = 0.0
    if bias_locked:
        gain[:, 5] = 0.0
    state += gain * innovation[:, None]
    ikh = np.eye(6) - np.einsum("si,sj->sij", gain, h)
    covariance[:] = (ikh @ covariance @ ikh.swapaxes(1, 2)
                     + np.einsum("si,sj,s->sij", gain, gain, variance))
    return nis, accepted, predictive


def step1_optional_column(frame, name):
    if name not in frame:
        return np.full(len(frame), np.nan)
    return frame[name].to_numpy(float)


def step1_filter(U, X, *, t0, t1, anchor, init_pose, polarization, variant,
                 model_cal, rf_cal, rrr, elev_coefficients, psi0_off_deg=0.0,
                 zupt=False, seeds=MEASURED_SEEDS, exact_dx=None):
    """Replay a blinded treatment in the Phase 2B propagation order.

    A4_FixedKappaR3 changes only range kappa from A3. The optional
    exact_dx(x, y, yaw) can align A1a and B1 predictor derivatives.
    """
    if variant not in STEP1_VARIANTS:
        raise ValueError(f"Unknown Step 1 variant {variant!r}")
    if polarization is None or variant == "B0_Phase2B":
        use_rf = polarization is not None
        return measured_ekf(
            U, X, t0=t0, t1=t1, anchor=anchor, init_pose=init_pose,
            arm="H2" if use_rf else "H0", polarization=polarization,
            rss0=model_cal["rss0"] if use_rf else None, rrr=rrr,
            policy="A_Bartlett_floor5" if use_rf else "N/A",
            zupt=zupt, psi0_off_deg=psi0_off_deg, seeds=seeds,
            elev_coefficients=elev_coefficients, _observability=("none", 0.0))

    in_db = variant.startswith("B")
    bias_sig = {"B2_sig1": 1.0, "B2_sig2": 2.0, "B3": 2.0}.get(variant)
    dim = 5 if bias_sig is None else 6
    path_floor = variant in ("A1b_raw", "A1b_floor5")
    add_bias_knot = variant in ("A2", "A3", "A4", "A4_FixedKappaR3")
    use_rf_features = variant in ("A3", "A4", "A4_FixedKappaR3")
    adaptive_range = variant == "A4"
    fixed_kappa_r = 3.0 if variant == "A4_FixedKappaR3" else 1.0
    s_zone = _measured_noise_spec(model_cal["d_spatial" if in_db else "s_spatial"], "spatial")
    if add_bias_knot:
        s_zone = s_zone + np.square(model_cal["s_bias"])
    rrr = _measured_noise_spec(rrr, "rrr")
    base_packet_var = rf_cal["d_pkt_var"] if in_db else STEP1_PACKET_VARIANCE_S
    knot_coefficient = model_cal["knot_coefficient"] if add_bias_knot else 0.0
    if not np.isfinite(base_packet_var) or base_packet_var <= 0.0:
        raise ValueError("Invalid stationary packet variance")

    u = U.loc[U.t.between(t0, t1)]
    txn = X.loc[X.t.between(t0, t1)]
    if "ok" in txn:
        txn = txn.loc[txn["ok"].eq(True)]
    ut, gyro, ds = (u[key].to_numpy(float) for key in ("t", "wz", "ds"))
    tt = txn.t.to_numpy(float)
    if len(ut) < 2 or not np.isfinite(np.column_stack((ut, gyro, ds))).all() or np.any(np.diff(ut) <= 0.0):
        raise ValueError("Measured motion input must be finite with strictly increasing time")
    if not len(tt) or not np.isfinite(tt).all() or np.any(np.diff(tt) < 0.0):
        raise ValueError("Valid UWB transaction times must be nonempty and nondecreasing")
    if zupt and ("still" not in u or u.still.isna().any()):
        raise ValueError("ZUPT requires frozen finite standstill flags")
    still = u.still.to_numpy(bool) if zupt else np.zeros(len(u), dtype=bool)
    leg_a, range_m = txn.pair_leg.eq("A").to_numpy(), txn.range_direct_m.to_numpy(float)
    s_meas = txn.s.to_numpy(float)
    observation = s_meas
    if in_db:
        limit = float(to_db(S_CLIP))
        observation = np.clip(txn.D_db.to_numpy(float), -limit, limit)

    packet_var = np.full(len(tt), base_packet_var)
    alpha_mp = np.ones(len(tt))
    if use_rf_features:
        power = step1_optional_column(txn, "P_dbm")
        finite = np.isfinite(power)
        power_ratio_db = np.clip(rf_cal["p_ref_dbm"] - power[finite], 0.0, 10.0)
        packet_var[finite] *= 10.0 ** (power_ratio_db / 10.0)
        delta_a = step1_optional_column(txn, "rx_A_dbm") - step1_optional_column(txn, "fp_A_dbm")
        delta_b = step1_optional_column(txn, "rx_B_dbm") - step1_optional_column(txn, "fp_B_dbm")
        mp = np.fmax(delta_a, delta_b)
        finite = np.isfinite(mp)
        alpha_mp[finite] = np.clip(1.0 + (mp[finite] - rf_cal["mp_p90_db"]) / 3.0, 1.0, 4.0)
    range_disagreement = np.abs(step1_optional_column(txn, "range_a_direct_m")
                                - step1_optional_column(txn, "range_b_direct_m"))
    range_excess_sq = np.where(np.isfinite(range_disagreement),
                               np.maximum(0.0, range_disagreement - 0.30)**2, 0.0)

    seeds = tuple(seeds)
    n = len(seeds)
    if not n or len(set(seeds)) != n or not set(seeds).issubset(MEASURED_SEEDS):
        raise ValueError("Seeds must be drawn without duplicates from the frozen 10–29 grid")
    init_pose, anchor = np.asarray(init_pose, dtype=float), np.asarray(anchor, dtype=float)
    if init_pose.shape != (3,) or anchor.shape != (2,) or not np.isfinite(np.r_[init_pose, anchor, psi0_off_deg]).all():
        raise ValueError("Invalid initial pose, anchor, or heading stress magnitude")
    state = np.zeros((n, dim))
    state[:, :3] = [init_pose + np.random.default_rng(seed).normal(0.0, [0.1, 0.1, np.deg2rad(3.0)])
                    for seed in seeds]
    state[:, 2] += np.deg2rad(psi0_off_deg) * np.where((np.asarray(seeds) - 10) % 2 == 0, 1.0, -1.0)
    prior = [0.01, 0.01, np.deg2rad(max(abs(psi0_off_deg), 3.0))**2, np.deg2rad(0.03)**2, 0.1**2]
    if dim == 6:
        prior.append(bias_sig**2)
    covariance = np.tile(np.diag(prior), (n, 1, 1))
    polar_history, range_history = deque(maxlen=_MEASURED_WINDOW), deque(maxlen=_MEASURED_WINDOW)
    packet_history = deque(maxlen=_MEASURED_WINDOW)
    travel, last_polar_travel, rotation, unlock_s = 0.0, 0.0, 0.0, np.nan
    state_trace = np.empty((len(tt), n, dim))
    cov_trace = np.empty((len(tt), n, dim, dim))
    numeric = {
        name: np.full((len(tt), n), np.nan)
        for name in ("nis_r", "Rrr", "nis_s", "Rss", "rho", "nu_s", "S_ss", "s_hat",
                     "rho_spatial", "kappa_s", "kappa_r", "alpha_mp", "alpha_r")
    }
    flags = {name: np.zeros((len(tt), n), dtype=bool)
             for name in ("eligible_r", "eligible_s", "rejected_r", "rejected_s")}

    xi = 0
    for k in range(1, len(ut)):
        dt = ut[k] - ut[k - 1]
        dpm = 0.5 * (gyro[k] + gyro[k - 1]) * dt
        travel += abs(ds[k])
        if variant == "B3" and np.isnan(unlock_s):
            rotation += abs(gyro[k]) * dt
            if rotation >= np.deg2rad(45.0):
                unlock_s = ut[k] - ut[0]
        bias_locked = variant == "B3" and np.isnan(unlock_s)

        dpe = dpm - state[:, 3] * dt
        c, s = np.cos(state[:, 2] + dpe / 2.0), np.sin(state[:, 2] + dpe / 2.0)
        state[:, 0] += ds[k] * c
        state[:, 1] += ds[k] * s
        state[:, 2] += dpe
        f = np.tile(np.eye(dim), (n, 1, 1))
        f[:, 0, 2], f[:, 1, 2], f[:, 2, 3] = -ds[k] * s, ds[k] * c, -dt
        q = np.zeros_like(f)
        qs = (0.01 * ds[k])**2 + 1e-8
        q[:, 0, 0], q[:, 1, 1] = qs * c * c + 1e-8, qs * s * s + 1e-8
        q[:, 0, 1] = q[:, 1, 0] = qs * c * s
        q[:, 2, 2] = _MEASURED_ARW**2 * dt + (0.01 * dpm)**2
        q[:, 3, 3], q[:, 4, 4] = _MEASURED_GYRO_RW * dt, _MEASURED_RANGE_RW * dt
        covariance = f @ covariance @ f.swapaxes(1, 2) + q
        if still[k]:
            h = np.zeros_like(state)
            h[:, 3] = 1.0
            step1_joseph(state, covariance, h, gyro[k] - state[:, 3],
                         np.full(n, _MEASURED_ARW**2 / dt), np.inf, bias_locked)

        while xi < len(tt) and tt[xi] <= ut[k]:
            if leg_a[xi] and 0.5 < range_m[xi] < 15.0:
                xy = state[:, :2] - anchor
                rho_xy = np.hypot(*xy.T)
                distance = np.hypot(rho_xy, _MEASURED_HW_HEIGHT)
                b0, b1 = elev_coefficients
                prediction = distance + b0 + b1 * rho_xy / distance
                gradient = 1.0 / distance + b1 * (
                    1.0 / ((rho_xy + 1e-9) * distance) - rho_xy / distance**3)
                h = np.zeros_like(state)
                h[:, :2], h[:, 4] = xy * gradient[:, None], 1.0
                innovation = range_m[xi] - (prediction + state[:, 4])
                base_rr = _measured_zone_variance(rrr, xy[:, 0])
                kappa_r, alpha_r = fixed_kappa_r, 1.0
                if adaptive_range:
                    _, rho_r = _measured_bartlett(range_history, base_rr, 2.0 / 3.0)
                    kappa_r = np.clip((1.0 + rho_r) / (1.0 - rho_r), 1.0, 5.0)
                    alpha_r = 1.0 + range_excess_sq[xi] / base_rr
                variance = kappa_r * alpha_r * base_rr
                nis, accepted, _ = step1_joseph(
                    state, covariance, h, innovation, variance, _MEASURED_GATE, bias_locked)
                range_history.append(innovation)
                numeric["nis_r"][xi], numeric["Rrr"][xi] = nis, variance
                numeric["kappa_r"][xi], numeric["alpha_r"][xi] = kappa_r, alpha_r
                flags["eligible_r"][xi], flags["rejected_r"][xi] = True, ~accepted

            if np.isfinite(s_meas[xi]) and np.isfinite(observation[xi]):
                prediction, dx, dy, dyaw = (
                    np.broadcast_to(np.asarray(value, dtype=float), (n,))
                    for value in polarization(*state[:, :3].T))
                if exact_dx is not None:
                    dx = np.broadcast_to(exact_dx(*state[:, :3].T), (n,))
                jac = np.column_stack((dx, dy, dyaw))
                if not np.isfinite(prediction).all() or not np.isfinite(jac).all():
                    raise ValueError("Nonfinite polarization callback value or Jacobian")
                if in_db:
                    jac, prediction = analytic_db(prediction, jac), to_db(prediction)
                h = np.zeros_like(state)
                h[:, :3] = jac
                if dim == 6:
                    h[:, 5] = 0.0 if bias_locked else 1.0
                    prediction = prediction + state[:, 5]
                innovation = observation[xi] - prediction
                xy = state[:, :2] - anchor
                spatial_floor = _measured_zone_variance(s_zone, xy[:, 0])
                if knot_coefficient:
                    theta = np.arctan(np.hypot(*xy.T) / _MEASURED_HW_HEIGHT)
                    nearest = np.min(np.abs(theta[:, None] - _STEP1_KNOT_ANGLES), axis=1)
                    spatial_floor = spatial_floor + knot_coefficient * nearest**2
                rho_floor = 2.0 / 3.0
                if path_floor:
                    rho_floor = np.exp(-(travel - last_polar_travel) / 0.20)
                    if variant == "A1b_floor5":
                        rho_floor = max(2.0 / 3.0, rho_floor)
                variance, rho, kappa = step1_split_noise(
                    polar_history, packet_history, packet_var[xi], spatial_floor, rho_floor, alpha_mp[xi])
                nis, accepted, ss = step1_joseph(
                    state, covariance, h, innovation, variance, _MEASURED_GATE, bias_locked)
                polar_history.append(innovation)
                packet_history.append(packet_var[xi])
                last_polar_travel = travel
                for key, value in (
                    ("nis_s", nis), ("Rss", variance), ("rho", rho), ("nu_s", innovation),
                    ("S_ss", ss), ("s_hat", prediction), ("rho_spatial", rho),
                    ("kappa_s", kappa), ("alpha_mp", alpha_mp[xi]),
                ):
                    numeric[key][xi] = value
                flags["eligible_s"][xi], flags["rejected_s"][xi] = True, ~accepted

            state_trace[xi], cov_trace[xi] = state, covariance
            xi += 1
    if not xi or not np.isfinite(state_trace[:xi]).all() or not np.isfinite(cov_trace[:xi]).all():
        raise ValueError("Step 1 EKF produced an empty or nonfinite trace")
    return dict(t=tt[:xi], seed=np.asarray(seeds), state=state_trace[:xi], P=cov_trace[:xi],
                rot_gate_unlock_s=unlock_s, **{key: value[:xi] for key, value in {**numeric, **flags}.items()})


_STEP1_MODELS = ("H0", "M0", "M3_radial", "LUT5", "M5")
_STEP1_BRIDGE = "A1a_PreciseBridge"
_STEP1_NOMINAL = (*STEP1_VARIANTS, _STEP1_BRIDGE)
_STEP1_BASELINE = "B0_Phase2B"
_STEP1_PRIOR = {
    "A1a": _STEP1_BASELINE, "A1b_raw": "A1a", "A1b_floor5": "A1b_raw",
    "A2": "A1a", "A3": "A2", "A4": "A3", "A4_FixedKappaR3": "A3",
    _STEP1_BRIDGE: "A1a", "B1": _STEP1_BRIDGE,
    "B2_sig1": "B1", "B2_sig2": "B1", "B3": "B2_sig2",
}
_STEP1_STRESS_RUNS = ("B", "C2", "A1_R19B", "S1_R18", "C2S_R20")
_STEP1_STRAIGHT = ("A1_R19B", "A2_R19B", "A2_R20")
_STEP1_GROUPS = {
    "Straight3": _STEP1_STRAIGHT,
    "Turning5": tuple(run for run in RUNS if run not in _STEP1_STRAIGHT),
    "Short6": tuple(SHORT_RUNS),
    "All8": RUNS,
}
_STEP1_RESULT_METRICS = ("head_rmse_deg", "xy_rmse_cm", "nees3")
_STEP1_WORKER = None


def step1_means(values):
    values = np.asarray(values, dtype=float)
    finite = np.isfinite(values)
    return float(values[finite].mean()) if finite.any() else np.nan


def step1_precise_inputs(args, receipt, drives):
    relative = "rf_reconstruction/rf_pairs.csv"
    path = args.out / relative
    if file_hash(path) != receipt["output_sha256"][relative]:
        raise ValueError("Step 1 RF companion SHA-256 mismatch")
    companion = pd.read_csv(path, float_precision="round_trip")
    rf = {}
    for run, drive in drives.items():
        rows = companion[companion.run.eq(run)].set_index("txn", verify_integrity=True)
        if "txn" not in drive.rf or not drive.rf.txn.isin(rows.index).all():
            raise ValueError(f"Step 1 RF transaction identities do not align: {run}")
        aligned = rows.loc[drive.rf.txn]
        if "session" in drive.rf and not np.array_equal(aligned.session, drive.rf.session):
            raise ValueError(f"Step 1 RF sessions do not align: {run}")
        precise_s, precise_d = (aligned[col].to_numpy(float) for col in ("s_precise", "D_db_precise"))
        stored_s = drive.rf.s.to_numpy()
        if (not np.array_equal(np.isfinite(stored_s), np.isfinite(precise_s))
                or not np.allclose(precise_s, stored_s, rtol=0., atol=5.000001e-6, equal_nan=True)):
            raise ValueError(f"Step 1 RF s changed outside the verified rounding interval: {run}")
        rf[run] = drive.rf.assign(s_precise=precise_s, D_db_precise=precise_d)
    return rf


def step1_worker_init(bank_paths, fits, drives, rf, linear, model_cal, rf_cal, contract):
    global _STEP1_WORKER
    stage_b_worker_init("direct_257", bank_paths, fits, drives, linear, contract["Rss0"],
                        (np.asarray(contract["Rrr"], float), contract["elevation"]))
    import run_measured_ffd_ekf as frozen
    _, models, _, _ = frozen._STAGE_B_WORKER
    _STEP1_WORKER = drives, rf, linear, models, model_cal, rf_cal, contract


def step1_case(case):
    run, model, variant, zupt, stress = case
    drives, rf, linear, models, model_cal, rf_cal, contract = _STEP1_WORKER
    drive = drives[run]
    _, observations, anchor = models[run]
    lo, hi = drive.segments["full"]
    active = drive.controls[drive.controls.t.between(lo, hi)]
    first_pose = ref_positions(drive.truth, [active.t.iloc[0]])[0]
    transactions = rf[run]
    exact = None
    in_db = variant.startswith("B") and variant != _STEP1_BASELINE
    bridge = variant == _STEP1_BRIDGE
    if in_db or bridge:
        if model == "M5":
            def exact(x, y, yaw):
                return exact_m5_dx(np.column_stack((x, y, yaw)), linear, anchor[0])
        if in_db:
            transactions = transactions.assign(D_db=transactions.D_db_precise)
        else:
            transactions = transactions.assign(s=transactions.s_precise)
    trace = step1_filter(
        drive.controls, transactions, t0=lo, t1=hi, anchor=anchor, init_pose=first_pose,
        polarization=observations.get(model), variant="A1a" if bridge else variant,
        model_cal=model_cal.get(model, {}), rf_cal=rf_cal, rrr=contract["Rrr"],
        elev_coefficients=contract["elevation"], zupt=zupt, psi0_off_deg=stress,
        exact_dx=exact)
    measured = transactions[transactions.t.between(lo, hi)]
    if not np.array_equal(trace["t"], measured.t):
        raise ValueError(f"Step 1 RF evaluation window differs from Phase 2B: {case}")
    ordered = measured_seed_metrics(trace, drive.truth).set_index("seed", verify_integrity=True)
    if set(ordered.index) != set(MEAS_STAGE_SEEDS):
        raise ValueError(f"Step 1 seeds do not match the sealed grid: {case}")
    ordered = ordered.loc[list(MEAS_STAGE_SEEDS)]
    scores = ordered[[*_STEP1_RESULT_METRICS[:2], "mean_nees3"]].to_numpy()
    if not np.isfinite(scores).all():
        raise ValueError(f"Nonfinite Step 1 seed result: {case}")
    row = dict(run=run, route_group="Straight3" if run in _STEP1_STRAIGHT else "Turning5",
               aggregation="recording", variant=variant, model=model, zupt=zupt,
               init_err_deg=stress, n_recordings=1, n_txn=len(measured),
               mirror_seeds=int(ordered.mirror.sum()), nees3=float(ordered.mean_nees3.median()),
               **{key: float(ordered[key].median()) for key in STAGE_METRICS})
    for leg in ("r", "s"):
        eligible = trace[f"eligible_{leg}"]
        row[f"nis_{leg}"] = step1_means(trace[f"nis_{leg}"][eligible])
        row[f"rej_{leg}"] = float(trace[f"rejected_{leg}"].sum() / max(int(eligible.sum()), 1))
    rho = trace.get("rho_spatial", trace["rho"])
    row.update(mean_rho_spatial=step1_means(rho) if "rho_spatial" in trace else np.nan,
               mean_kappa_s=step1_means(trace.get("kappa_s", np.maximum(5., (1. + rho) / (1. - rho)))),
               mean_kappa_r=step1_means(trace["kappa_r"]) if "kappa_r" in trace else
               (1. if trace["eligible_r"].any() else np.nan),
               mean_alpha_mp=step1_means(trace["alpha_mp"]) if "alpha_mp" in trace else
               (1. if trace["eligible_s"].any() else np.nan),
               mean_alpha_r=step1_means(trace["alpha_r"]) if "alpha_r" in trace else
               (1. if trace["eligible_r"].any() else np.nan),
               mean_Rss_eff=step1_means(trace["Rss"]),
               bD_final_med_db=np.nan, bD_final_std_db=np.nan, bD_openloop_true_db=np.nan,
               abs_bD_err_db=np.nan, corr_bD_head_err=np.nan,
               rot_gate_unlock_s=trace.get("rot_gate_unlock_s", np.nan))
    if trace["state"].shape[-1] == 6:
        bias = trace["state"][-1, :, 5]
        support = trace["eligible_s"].any(axis=1)
        reference_poses = ref_positions(drive.truth, trace["t"][support])
        predicted_s = observations[model](*reference_poses.T)[0]
        lim = float(to_db(S_CLIP))
        d_meas = np.clip(measured.D_db.to_numpy()[support], -lim, lim)
        open_bias = step1_means(d_meas - to_db(predicted_s))
        yaw = trace["state"][-1, :, 2] - ref_positions(drive.truth, trace["t"][-1:])[0, 2]
        head = (yaw + np.pi) % (2. * np.pi) - np.pi
        correlation = (float(np.corrcoef(bias - open_bias, head)[0, 1])
                       if np.isfinite(open_bias) and bias.std() > 0 and head.std() > 0 else np.nan)
        row.update(bD_final_med_db=float(np.median(bias)), bD_final_std_db=float(bias.std(ddof=1)),
                   bD_openloop_true_db=open_bias, abs_bD_err_db=float(abs(np.median(bias) - open_bias)),
                   corr_bD_head_err=correlation)
    heading = dict(last60_rmse_deg=ordered.last60_rmse_deg.median(),
                   seeds_conv10=int(ordered.converged10.sum()), mirror_seeds=int(ordered.mirror.sum()),
                   flipped_180=int(ordered.flipped_180.sum()))
    return row, scores, heading


def step1_aggregate(recording):
    identity = {"run", "route_group", "aggregation", "variant", "model", "zupt", "init_err_deg"}
    counts = {"n_recordings", "n_txn", "mirror_seeds"}
    measurements = [key for key in recording.columns if key not in identity | counts]
    rows = []
    for group, runs in _STEP1_GROUPS.items():
        selected = recording[recording.run.isin(runs)]
        for (model, variant), subset in selected.groupby(["model", "variant"], sort=False):
            if set(subset.run) != set(runs) or len(subset) != len(runs):
                raise ValueError(f"Step 1 group is incomplete: {group}/{model}/{variant}")
            for kind, reduce in (("run_equal_mean", "mean"), ("run_equal_median", "median")):
                values = getattr(subset[measurements], reduce)().to_dict()
                rows.append(dict(run=group, route_group=group, aggregation=kind, model=model, variant=variant,
                                 zupt=False, init_err_deg=0, n_recordings=len(runs),
                                 n_txn=int(subset.n_txn.sum()), mirror_seeds=int(subset.mirror_seeds.sum()),
                                 **values))
    return pd.concat([recording, pd.DataFrame(rows)], ignore_index=True)


def step1_bootstrap(results):
    draws = np.random.default_rng(20261211).integers(0, len(MEAS_STAGE_SEEDS),
                                                   size=(10_000, len(MEAS_STAGE_SEEDS)))
    boot, point = {}, {}
    for (run, model, variant, zupt, stress), (_, scores, _) in results.items():
        if zupt or stress:
            raise ValueError("Only nominal results belong in the Step 1 bootstrap")
        key = (run, model, variant)
        point[key] = np.median(scores, axis=0)
        boot[key] = np.median(scores[draws], axis=1)
    rows = []
    for variant, prior in _STEP1_PRIOR.items():
        for comparator in dict.fromkeys((_STEP1_BASELINE, prior)):
            for model in _STEP1_MODELS:
                pa = np.stack([point[run, model, variant] for run in RUNS])
                pb = np.stack([point[run, model, comparator] for run in RUNS])
                ba = np.stack([boot[run, model, variant] for run in RUNS])
                bb = np.stack([boot[run, model, comparator] for run in RUNS])
                pairs = [(run, "recording", pa[i] - pb[i], ba[i] - bb[i])
                         for i, run in enumerate(RUNS)]
                for group, runs in _STEP1_GROUPS.items():
                    take = [RUNS.index(run) for run in runs]
                    for agg, reducer in (("run_equal_mean", np.mean), ("run_equal_median", np.median)):
                        pairs.append((group, agg, reducer(pa[take], axis=0) - reducer(pb[take], axis=0),
                                      reducer(ba[take], axis=0) - reducer(bb[take], axis=0)))
                for run, agg, diff, sample in pairs:
                    low, high = np.quantile(sample, [.025, .975], axis=0)
                    row = dict(run=run, aggregation=agg, variant=variant, comparator=comparator, model=model,
                               vs_baseline=comparator == _STEP1_BASELINE, vs_prior=comparator == prior,
                               draws=len(draws), seed=20261211)
                    for i, metric in enumerate(("head", "xy", "nees3")):
                        row.update({f"delta_{metric}": diff[i], f"delta_{metric}_lo95": low[i],
                                    f"delta_{metric}_hi95": high[i]})
                    rows.append(row)
    return pd.DataFrame(rows)


def step1_stress_selection(summary, receipt):
    all8 = summary[summary.run.eq("All8") & summary.aggregation.eq("run_equal_mean")
                   & summary.model.isin(_STEP1_MODELS[1:])]
    baseline = all8[all8.variant.eq(_STEP1_BASELINE)].set_index("model")
    best = {}
    candidates = {}
    for family in ("A", "B"):
        ranking = []
        for variant in STEP1_VARIANTS:
            if not variant.startswith(family) or variant == _STEP1_BASELINE:
                continue
            tested = all8[all8.variant.eq(variant)].set_index("model")
            ratio = (tested[["head_rmse_deg", "xy_rmse_cm"]]
                     / baseline[["head_rmse_deg", "xy_rmse_cm"]]).to_numpy()
            ranking.append((int(tested.mirror_seeds.sum()), float(ratio.mean()), variant))
        ranking.sort()
        candidates[family] = [dict(variant=variant, mirror_seeds=mirrors, normalized_rmse_score=score)
                              for mirrors, score, variant in ranking]
        best[family] = ranking[0][2]
    receipt["stress_selection"] = dict(selected=best, ranking=candidates,
        rule="Nominal All8 mirror sum first; then mean of model-specific head and XY RMSE ratios vs B0 "
             "across the four RF models; lexical tie break. H0 and the precision bridge are controls.",
        inference="Same-recording exploratory stress follow-up, not an independent confirmation sample.")
    return best


def step1_adoption(summary, bootstrap, stress, best):
    def delta(run, model, variant, comparator):
        selected = bootstrap[bootstrap.run.eq(run) & bootstrap.aggregation.eq("run_equal_mean")
                             & bootstrap.model.eq(model) & bootstrap.variant.eq(variant)
                             & bootstrap.comparator.eq(comparator)]
        return selected.iloc[0]

    def has_zero_mirrors(variant, models, runs):
        sel = summary[summary.aggregation.eq("recording") & summary.run.isin(runs)
                      & summary.variant.eq(variant) & summary.model.isin(models)]
        return bool(len(sel) == len(models) * len(runs) and sel.mirror_seeds.eq(0).all())

    a_candidates = {}
    targets = ("M3_radial", "M5")
    for variant in (name for name in STEP1_VARIANTS if name.startswith("A")):
        rows = [delta("All8", model, variant, _STEP1_BASELINE) for model in targets]
        prior = [delta("All8", model, variant, _STEP1_PRIOR[variant]) for model in targets]
        a_candidates[variant] = dict(
            zero_mirrors=has_zero_mirrors(variant, _STEP1_MODELS[1:], RUNS),
            noninferior_pose=bool(all(r.delta_head <= .2 and r.delta_xy <= .5 for r in rows)),
            reduced_nees=bool(all(r.delta_nees3_hi95 < 0 for r in rows)),
            incremental_improvement=bool(all(r.delta_head <= 0 and r.delta_xy <= 0 for r in prior)
                                         and any(r.delta_head_hi95 < 0 or r.delta_xy_hi95 < 0
                                                 or r.delta_nees3_hi95 < 0 for r in prior)))
    a_pass = [name for name, checks in a_candidates.items()
              if all(checks[key] for key in ("zero_mirrors", "noninferior_pose", "reduced_nees"))]
    b1_rows = [delta("All8", model, "B1", _STEP1_BRIDGE) for model in _STEP1_MODELS[1:]]
    b1_pass = (all(r.delta_head <= .3 and r.delta_xy <= .5 for r in b1_rows)
               and has_zero_mirrors("B1", _STEP1_MODELS[1:], RUNS))
    turning = {}
    for variant in ("B2_sig1", "B2_sig2", "B3"):
        d = delta("Turning5", "M0", variant, _STEP1_BASELINE)
        surveys = summary[summary.aggregation.eq("recording") & summary.model.eq("M0")
                           & summary.variant.eq(variant)].set_index("run").loc[list(RUNS)]
        medians = surveys.bD_final_med_db.to_numpy()
        turning[variant] = dict(head_ci_upper=float(d.delta_head_hi95), xy_ci_upper=float(d.delta_xy_hi95),
                                clear_pose_improvement=bool(d.delta_head_hi95 < 0 and d.delta_xy_hi95 < 0),
                                same_nonzero_sign=bool(np.all(medians > 0.) or np.all(medians < 0.)),
                                min_median_db=float(np.min(medians)), max_median_db=float(np.max(medians)))
    straight = [delta("Straight3", model, "B3", _STEP1_BASELINE) for model in _STEP1_MODELS[1:]]
    conv = stress[stress.init_err_deg.eq(10) & stress.model.isin(_STEP1_MODELS[1:])
                  & stress.variant.isin(("B3", _STEP1_BASELINE))]
    scores = conv.pivot(index=["run", "model"], columns="variant", values="seeds_conv10")
    b3_stable = bool(all(r.delta_head <= .3 for r in straight)
                     and has_zero_mirrors("B3", _STEP1_MODELS[1:], _STEP1_STRAIGHT)
                     and scores["B3"].ge(scores[_STEP1_BASELINE]).all())
    potential_b = b1_pass and b3_stable and any(
        row["clear_pose_improvement"] and row["same_nonzero_sign"] for row in turning.values())
    return dict(A="GO" if a_pass else "NO_GO",
                B="HARDWARE_BIAS_UNVERIFIED" if potential_b else "NO_GO",
                step2="REQUIRES_EVIDENCE_REVIEW", A_passing_variants=a_pass,
                A_criteria=a_candidates, B1_pass=bool(b1_pass), B2_B3_turning=turning,
                B3_straight_and_stress_pass=b3_stable, stress_representatives=best,
                bD_evidence_boundary="Open-loop db residual is a pose-conditioned proxy. Hardware-bias "
                                     "magnitude consistency is unverified without an independent tolerance or reference.")


def checkpoint_replays(cases, pool, archive, seal, label):
    def key(case):
        return json.dumps(case, separators=(",", ":"))

    results = {}
    for case in cases:
        saved = archive.execute("SELECT result FROM replay WHERE seal=? AND case_key=?",
                                (seal, key(case))).fetchone()
        if saved:
            row, scores, heading = json.loads(saved[0])
            scores = np.array(scores, dtype=float)
            if scores.shape != (len(MEAS_STAGE_SEEDS), 3) or not np.isfinite(scores).all():
                raise ValueError(f"Invalid saved Step 1 result: {case}")
            results[case] = row, scores, heading
    if results:
        print(f"Step 1 {label} resumed {len(results)}/{len(cases)} sealed conditions.", flush=True)
    jobs = [case for case in cases if case not in results]
    if pool is None:
        completed = ((case, step1_case(case)) for case in jobs)
    else:
        futures = {pool.submit(step1_case, case): case for case in jobs}
        completed = ((futures[future], future.result()) for future in as_completed(futures))
    for case, result in completed:
        row, scores, heading = result
        payload = json.dumps((row, scores.tolist(), heading), separators=(",", ":"))
        with archive:
            archive.execute("INSERT OR IGNORE INTO replay VALUES (?, ?, ?)", (seal, key(case), payload))
        results[case] = result
        if len(results) % 20 == 0 or len(results) == len(cases):
            print(f"Step 1 {label} replay {len(results)}/{len(cases)}", flush=True)
    return {case: results[case] for case in cases}


def run_step1_matrix(args, receipt, work, forward, drives, linear, phase2b):
    model_cal, rf_cal = freeze_calibration(args, receipt, work, forward, linear, phase2b)
    contract = phase2b["blind_contract"]
    for model, calibration in model_cal.items():
        calibration["rss0"] = contract["Rss0"][model]
    rf = step1_precise_inputs(args, receipt, drives)
    worker_args = args.bank257, forward.fits, drives, rf, linear, model_cal, rf_cal, contract
    nominal = [(run, model, variant, False, 0) for run in RUNS for model in _STEP1_MODELS
               for variant in _STEP1_NOMINAL
               if model != "H0" or variant == _STEP1_BASELINE]
    manifest = dict(hashes=receipt["input_sha256"], calibration=receipt["stationary_calibration"],
                    precision=receipt["output_sha256"]["rf_reconstruction/rf_pairs.csv"],
                    runtime=receipt["runtime"], seeds=list(MEAS_STAGE_SEEDS))
    seal = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    cache = args.out.parent / "checkpoints" / "replays.sqlite3"
    cache.parent.mkdir(exist_ok=True)
    receipt["checkpoint"] = dict(path=str(cache), input_seal=seal)
    json_write(args.out / "step1_parity.json", receipt)
    pool = (ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                               initializer=step1_worker_init, initargs=worker_args)
            if args.workers > 1 else None)
    if pool is None:
        step1_worker_init(*worker_args)
    try:
        with closing(sqlite3.connect(cache, timeout=30.)) as archive:
            archive.execute("CREATE TABLE IF NOT EXISTS replay (seal TEXT, case_key TEXT, result TEXT, "
                            "PRIMARY KEY(seal, case_key))")
            results = checkpoint_replays(nominal, pool, archive, seal, "nominal")
            for run in RUNS:
                row, scores, heading = results[run, "H0", _STEP1_BASELINE, False, 0]
                for variant in _STEP1_NOMINAL[1:]:
                    results[run, "H0", variant, False, 0] = (dict(row, variant=variant), scores, heading)
            if len(results) != len(RUNS) * len(_STEP1_MODELS) * len(_STEP1_NOMINAL):
                raise ValueError("Step 1 nominal matrix is incomplete")
            summary = step1_aggregate(pd.DataFrame([result[0] for result in results.values()]))
            bootstrap = step1_bootstrap(results)
            best = step1_stress_selection(summary, receipt)
            variants = tuple(dict.fromkeys((_STEP1_BASELINE, best["A"], best["B"], "B3")))
            stress_cases = [(run, model, variant, True, deg)
                            for run in _STEP1_STRESS_RUNS for model in _STEP1_MODELS
                            for deg in (0, 10, 30) for variant in variants
                            if model != "H0" or variant == _STEP1_BASELINE]
            stress = []
            replayed_stress = checkpoint_replays(stress_cases, pool, archive, seal, "stress")
            for case, (_, _, heading) in replayed_stress.items():
                run, model, variant, zupt, deg = case
                for label in (variants if model == "H0" else (variant,)):
                    comparison = "|".join(key for key, value in
                                          (("B0", _STEP1_BASELINE), ("A_best", best["A"]),
                                           ("B_best", best["B"]), ("B3_check", "B3")) if label == value)
                    stress.append(dict(run=run, model=model, variant=label, comparison=comparison, zupt=zupt,
                                       init_err_deg=deg, **heading))
            stress = pd.DataFrame(stress)
    finally:
        if pool is not None:
            pool.shutdown(cancel_futures=True)

    receipt["adoption"] = step1_adoption(summary, bootstrap, stress, best)
    receipt["matrix_contract"] = dict(
        nominal_recordings=list(RUNS), equal_recording_groups=_STEP1_GROUPS, bootstrap_draws=10_000,
        bootstrap_seed=20261211, prior_variants=_STEP1_PRIOR,
        bootstrap_statistic="difference of within-run medians on identical seed resamples, "
                            "then equal recording aggregation independently per variant",
        precision_bridge="A1a precise s plus exact M5 slope compared against B1 precise D",
        a1b_motion="accumulated absolute wheel travel since previous eligible polarization attempt",
        b3_rotation="cumulative absolute raw gyro times elapsed control interval",
        rotation_threshold_deg=45.,
        bD_correlation="Pearson correlation of final signed heading error and final bias error across seed IDs",
        stress_sign="even seed positive, odd seed negative, as in Phase 2B",
        h0_reuse="same frozen DR trace across variants",
        b1_static_d_bias="diagnostic only, keeping A1a centered-space covariance form")
    for filename, data in (("step1_stageB_summary.csv", summary),
                           ("step1_stageB_bootstrap.csv", bootstrap),
                           ("step1_init_heading.csv", stress)):
        output = args.out / filename
        data.to_csv(output, index=False)
        receipt.setdefault("output_sha256", {})[filename] = file_hash(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", required=True)
    for name in ("short-cache", "prepared-reference", "phase2b-parity", "out", "bc2-root",
                 "analysis-root", "eq5-data", "sweep-3zone-dir", "corridor-zip"):
        parser.add_argument(f"--{name}", required=True, type=lambda path: Path(path).resolve())
    parser.add_argument("--bank257", required=True, nargs=2, type=lambda path: Path(path).resolve())
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if sorted(args.runs.split(",")) != sorted(RUNS):
        parser.error("--runs must identify exactly the frozen eight recordings")
    if args.workers < 1:
        parser.error("--workers must be positive")
    if any(args.out.is_relative_to(path) for path in (args.short_cache, args.prepared_reference,
           args.phase2b_parity.parent, args.bc2_root, args.analysis_root, args.eq5_data, args.sweep_3zone_dir)):
        parser.error("--out must be outside the frozen input directories")
    args.out.mkdir(parents=True, exist_ok=False)
    receipt = dict(question_id="FAFB12R5-STEP1-STATE-OBS-EXT", role="IMPLEMENTER",
                   status="RUNNING",
                   execution_id=os.environ.get("MANAGED_PROCESS_RUN_ID"),
                   command=[sys.executable, *sys.argv], seeds=list(MEAS_STAGE_SEEDS),
                   input_sha256={}, phase2b_published=PHASE2B_PUBLISHED,
                   gates={f"S0-{i}": {"status": "NOT_RUN"} for i in range(1, 5)},
                   started_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat(),
                   runtime=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__))
    phase = "S0-1"
    try:
        record_file(Path(__file__), receipt["input_sha256"])
        governance = Path.home() / ".codex/research-governance"
        receipt["governance_sha256"] = {}
        for name in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md"):
            record_file(governance / name, receipt["governance_sha256"])
        paths, phase2b = verify_frozen(args, receipt)
        phase = "S0-2"
        audit_features(args, paths, receipt)
        json_write(args.out / "step1_parity.json", receipt)
        phase = "S0-3"
        print("S0-1 and S0-2 passed. Replaying the 24 frozen Phase 2B conditions.", flush=True)
        with tempfile.TemporaryDirectory(prefix="step1_mapicp_", dir=args.out) as temporary:
            forward, drives, linear = prepare_baseline(args, Path(temporary), receipt, phase2b)
            baseline_gate(args, receipt, phase2b, forward, drives, linear)
            json_write(args.out / "step1_parity.json", receipt)
            phase = "S0-4"
            print("S0-3 passed. Auditing the dB Jacobian at every reference pose.", flush=True)
            jacobian_gate(receipt, forward, drives, linear)
            phase = "Stage_B"
            receipt["step1_contract"] = dict(
                process="frozen Phase 2B controls, initialisation, 5-state propagation and Joseph update",
                history="previous eligible pre-update innovations including rejected attempts",
                window=_MEASURED_WINDOW, rho_cap=.90, d_clip_s=S_CLIP, nis_gate=_MEASURED_GATE,
                pair_range_missing="neutral disagreement multiplier for missing leg A or B",
                A3_white_removal="mean packet variance of the same previous innovations used for gamma0",
                B1="centered stationary dB spatial floor and separate stationary dB packet variance",
                B3="absolute gyro travel unlock at 45 degrees; zero process variance for bD")
            json_write(args.out / "step1_parity.json", receipt)
            print("S0-4 passed. Running the blinded Step 1 matrix.", flush=True)
            run_step1_matrix(args, receipt, Path(temporary), forward, drives, linear, phase2b)
            for path, digest in receipt["input_sha256"].items():
                if file_hash(Path(path)) != digest:
                    raise ValueError(f"An input changed during Step 1: {path}")
            outputs = ("step1_feature_audit.csv", "step1_stageB_summary.csv",
                       "step1_stageB_bootstrap.csv", "step1_init_heading.csv")
            receipt["output_sha256"].update({name: file_hash(args.out / name) for name in outputs})
    except (ValueError, OSError, KeyError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        details = receipt["gates"].get(phase, receipt.setdefault("stage_b", {}))
        details.update(status="FAIL", reason=str(exc))
        stopped = "STOPPED_AT_GATE" if phase in receipt["gates"] else "EXECUTION_FAILED"
        receipt.update(status=stopped, stopped_at=phase, exit_code=1,
                       adoption=dict(A="NOT_EVALUATED", B="NOT_EVALUATED", step2="NOT_REACHED"))
        print(str(exc), file=sys.stderr)
    else:
        receipt.update(status="COMPLETED", exit_code=0)
        print("Step 1 complete.", flush=True)
    receipt["completed_at"] = pd.Timestamp.now(tz="Asia/Seoul").isoformat()
    json_write(args.out / "step1_parity.json", receipt)
    return receipt["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
