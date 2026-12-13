"""Verify the Step 1B A_Cross covariance ladder on the eight frozen recordings."""

import argparse
import hashlib
import json
import multiprocessing
import os
import sqlite3
import sys
import tempfile
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing, nullcontext
from pathlib import Path

import numpy as np
import pandas as pd

import run_measured_ffd_ekf as measured
import run_step1_state_obs_extension as step1
from run_measured_ffd_ekf import (
    AX_MAP, AY_MAP, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED, MEAS_STAGE_SEEDS, REAR0,
    STAGE_METRICS, _MEASURED_ARW, _MEASURED_GATE, _MEASURED_GYRO_RW, _MEASURED_HW_HEIGHT,
    _MEASURED_RANGE_RW, _MEASURED_WINDOW, _measured_joseph, _measured_noise_spec,
    _measured_zone_variance, file_hash, json_write, measured_ekf, measured_seed_metrics,
    record_file, ref_positions,
)


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "meas_ffd_ekf_results"
RECEIPT = "step1b_parity.json"
STEP1_SHA256 = "44eb55807df8041f065ff6d748fa8f5cdc5be8a4949a89a07875f53ace9d57e5"
RUNS = step1.RUNS
RF_MODELS = ("M0", "M3_global", "M3_radial", "LUT5", "M5")
MODELS = ("H0", *RF_MODELS)
BASELINE = "S1_A1b"
FULL = "S5_FullCross"
POLAR_ONLY = "S5_FullCross_H2s"
CANDIDATES = ("S2_SE2_15", "S2_SE2_20", "S3_Pool", "S4_A3Cross", FULL)
PRIOR = {
    BASELINE: "S0_B0", CANDIDATES[0]: BASELINE, CANDIDATES[1]: BASELINE,
    "S3_Pool": CANDIDATES[0], "S4_A3Cross": "S3_Pool", FULL: "S4_A3Cross",
    POLAR_ONLY: FULL,
}
VARIANTS = ("S0_B0", *PRIOR)
FIT_TOL, FD_STEP, JAC_TOL = 1e-12, 1e-6, 1e-5
RF_CONFIG = {
    BASELINE: (None, False, False, 1., True),
    "S2_SE2_15": (15., False, False, 1., True),
    "S2_SE2_20": (20., False, False, 1., True),
    "S3_Pool": (15., True, False, 1., True),
    "S4_A3Cross": (15., True, True, 1., True),
    FULL: (15., True, True, 3., True),
    POLAR_ONLY: (15., True, True, 3., False),
}
WORKER = None


def verify_inputs(args, receipt):
    hashes = receipt["input_sha256"]

    def verify(path, expected):
        path = Path(path).resolve(strict=True)
        if str(path) not in hashes:
            record_file(path, hashes)
        if hashes[str(path)] != expected:
            raise ValueError(f"Frozen SHA-256 differs: {path}")

    verify(args.step1_parity, STEP1_SHA256)
    frozen = json.loads(args.step1_parity.read_bytes())
    if frozen["status"] != "COMPLETED" or frozen["exit_code"] or not all(
            gate["status"] == "PASS" for gate in frozen["gates"].values()):
        raise ValueError("Completed four-gate Step 1 receipt required")
    for path, digest in frozen["input_sha256"].items():
        verify(path, digest)
    for name, digest in frozen["output_sha256"].items():
        verify(args.step1_parity.parent / name, digest)
    _, phase2b = step1.verify_frozen(args, {"input_sha256": hashes, "gates": {}})
    n_original = len(phase2b["input_sha256"])
    if n_original != 90 or n_original != frozen["gates"]["S0-1"]["phase2b_input_count"]:
        raise ValueError("Phase 2B 90-file input seal differs")

    report_path = args.short_cache / "short_routes_export_report.json"
    if str(report_path) not in frozen["input_sha256"]:
        raise ValueError("Short route raw evidence report is outside the Step 1 seal")
    export = json.loads(report_path.read_bytes())
    short_root, = (Path(path).parent for path in export["legacy_input_sha256"]
                   if Path(path).name == "plan_steps.json")
    raw_evidence = {}
    if not export["complete"] or not export["gate_e1"]["passed"]:
        raise ValueError("Completed short route export required")
    for run in measured.SHORT_RUNS:
        manifest = export["runs"][run]["input_sha256"]
        for leaf, digest in manifest.items():
            verify(short_root / leaf, digest)
        raw_evidence[run] = len(manifest)
    for run, row in export["gate_e1"]["rows"].items():
        for path, digest in row["input_sha256"].items():
            verify(path, digest)
        raw_evidence[run] = len(row["input_sha256"])
    reconstructed = frozen["gates"]["S0-2"]["high_precision"]["runs"]
    for row in reconstructed.values():
        for path in row["inputs"]:
            verify(path, frozen["input_sha256"][path])
    receipt["gates"]["F0-1"] = dict(status="PASS", phase2b_input_count=n_original,
        step1_input_count=len(frozen["input_sha256"]), step1_output_count=len(frozen["output_sha256"]),
        raw_evidence_count_by_recording=raw_evidence, distinct_verified_files=len(hashes),
        step1_receipt_sha256=STEP1_SHA256)
    return frozen, phase2b


def global_jacobian_gate(receipt, forward, drives):
    cases = []
    gate = dict(status="RUNNING", fd_step=FD_STEP, tolerance=JAC_TOL, cases=cases)
    receipt["gates"]["F0-2"] = gate
    for run in RUNS:
        drive = drives[run]
        states = drive.truth[["x", "y", "yaw"]].to_numpy(float)
        ffd = forward.with_map_frame(drive.offset)
        value, analytic = ffd.predict_and_jacobian(states, "M3_global")
        fd = np.column_stack([
            (ffd.predict(states + delta, "M3_global") - ffd.predict(states - delta, "M3_global"))
            / (2. * FD_STEP) for delta in FD_STEP * np.eye(3)
        ])
        ok = np.isfinite(analytic) & np.isfinite(fd) & np.isfinite(value[:, None])
        error = np.where(ok, np.abs(analytic - fd), -1.)
        row, axis = np.unravel_index(error.argmax(), error.shape)
        cases.append(dict(run=run, model="M3_global", n_pose=len(states), max_abs=float(error.max()),
                          worst_pose_row=int(row), worst_axis=("x", "y", "yaw")[axis],
                          nonfinite=int(np.count_nonzero(~ok)),
                          over_1e3=int(np.count_nonzero((np.abs(analytic) > 1e3) | (np.abs(fd) > 1e3))),
                          outside_tolerance=int(np.count_nonzero(error >= JAC_TOL))))
    gate.update(max_abs=max(row["max_abs"] for row in cases), n_pose=sum(row["n_pose"] for row in cases),
                nonfinite=sum(row["nonfinite"] for row in cases), over_1e3=sum(row["over_1e3"] for row in cases))
    if gate["max_abs"] >= JAC_TOL or gate["nonfinite"] or gate["over_1e3"]:
        raise ValueError(f"M3_global Jacobian exceeds contract: max_abs={gate['max_abs']}")
    gate["status"] = "PASS"


def stationary_calibration(args, receipt, frozen, phase2b, linear):
    points = pd.read_csv(args.eq5_data / "station_sweep_points.csv", float_precision="round_trip")
    pred = pd.read_csv(args.sweep_3zone_dir / "results/predictions.csv", float_precision="round_trip")
    keys = ["station", "rf_dir"]
    alignment = pred.merge(points[keys + ["s_meas", "psi_deg"]], on=keys, validate="one_to_one",
                           suffixes=("", "_points"))
    if len(points) != 899 or len(pred) != 899 or len(alignment) != 899 or any(
            not np.array_equal(alignment[col], alignment[f"{col}_points"]) for col in ("s_meas", "psi_deg")):
        raise ValueError("Frozen sweep observations do not align")
    stationary_receipt = Path(phase2b["frozen_inputs"]["phase1"])
    published = json.loads(stationary_receipt.read_bytes())["blinded_variance"]
    s_pkt_var = float(published["sig_sp"] ** 2)
    old_cal = frozen["stationary_calibration"]
    if s_pkt_var != old_cal["rf_cal"]["s_pkt_var"] or s_pkt_var != step1.STEP1_PACKET_VARIANCE_S:
        raise ValueError("Stationary white packet variance differs from Step 1")
    val = pred.loc[pred.split.eq("val")]
    if len(val) != 246 or val.physical_block.nunique() != 6:
        raise ValueError("Frozen Val partition differs")
    pool, zone_var = {}, {}
    for model in RF_MODELS[:-1]:
        residual = val.s_meas - val[model]
        center = residual.groupby(val.physical_block).mean().mean()
        pool[model] = float(((residual - center)**2).groupby(val.physical_block).mean().mean())
        zone_var[model] = published["sweep_variances"][model]

    # Reconstruct M5 at each held-out station with the other 25 fitted stationary knots.
    knots, coeff, _ = linear["M5"]
    labels = pd.read_csv(args.eq5_data / "station_fits.csv", float_precision="round_trip")
    labels = labels.loc[labels.source.eq("meas"), "station"].unique()
    centers = points.loc[points.station.isin(labels), ["station", "dx_m"]].drop_duplicates().sort_values("dx_m")
    if len(centers) != 26 or not np.allclose(centers.dx_m, knots, rtol=0., atol=FIT_TOL):
        raise ValueError("Stationary M5 LOSO knots do not align with the frozen hull")
    loso, zone = [], []
    anchor_drive = AX_MAP - REAR0
    for i, station in enumerate(centers.station):
        test = points.loc[points.station.eq(station)]
        keep = np.arange(len(knots)) != i
        x = (test.dx_m.to_numpy() + anchor_drive) - anchor_drive
        yaw = np.deg2rad(test.psi_deg.to_numpy())
        c0, a, b = [np.interp(x, knots[keep], c[keep]) for c in coeff.T]
        loso.extend(test.s_meas - (c0 + a * np.cos(2. * yaw) + b * np.sin(2. * yaw)))
        zone.extend([np.searchsorted((.8, 2.), abs(knots[i]), side="right")] * len(test))
    loso, zone = np.asarray(loso), np.asarray(zone)
    zone_var["M5"] = published["sweep_variances"]["M5"]
    if len(loso) != 899 or not np.allclose([loso[zone == z].var(ddof=1) for z in range(3)],
                                         zone_var["M5"], rtol=0., atol=FIT_TOL):
        raise ValueError("Stationary M5 LOSO regression differs")
    pool["M5"] = float(loso.var(ddof=1))

    rf = step1.stationary_features(args).merge(points[keys + ["x_m", "y_m"]], on=keys,
                                               how="left", validate="many_to_one")
    d = np.hypot(np.hypot(rf.x_m - AX_MAP, rf.y_m - AY_MAP), _MEASURED_HW_HEIGHT)
    power = rf.P_dbm + 20. * np.log10(d)
    mp = np.fmax(rf.rx_A_dbm - rf.fp_A_dbm, rf.rx_B_dbm - rf.fp_B_dbm)
    p_norm_ref, mp_p90 = float(power.median()), float(mp.quantile(.90))
    expected_pool = (.096915, .075327, .063370, .064372)
    if (len(rf) != 26291 or not np.isfinite(d).all() or not np.isfinite(power).all()
            or not np.isfinite([p_norm_ref, mp_p90, *pool.values()]).all()
            or not np.allclose([pool[name] for name in RF_MODELS[:-1]], expected_pool, rtol=0., atol=.5e-6)
            or abs(mp_p90 - old_cal["rf_cal"]["mp_p90_db"]) >= FIT_TOL):
        raise ValueError("Frozen stationary calibration does not meet the stated values")
    rss0 = {m: published["Rss0"][m] for m in RF_MODELS}
    for model in RF_MODELS:
        expected = phase2b["blind_contract"]["Rss0"].get(model, rss0[model])
        if not np.allclose(np.asarray(zone_var[model]) + s_pkt_var, expected, rtol=0., atol=FIT_TOL):
            raise ValueError(f"Frozen baseline variance differs for {model}")
    receipt["stationary_calibration"] = dict(
        P_norm_ref=p_norm_ref, s_spatial_pool=pool, mp_p90_db=mp_p90, s_pkt_var=s_pkt_var,
        s_spatial_zoned=zone_var, baseline_rss0=rss0, n_power_txn=len(power), n_mp_txn=int(mp.notna().sum()),
        val_poses=len(val), val_blocks=int(val.physical_block.nunique()), m5_loso_poses=len(loso),
        source_sha256={name: digest for name, digest in old_cal["source_sha256"].items()
                       if not name.startswith("derived/")},
        power="stationary per-transaction P_dbm + 20 log10(3D geometric distance in m), median",
        pooled_centering="equal total weight per Val physical block; M5 pooled LOSO sample variance, ddof=1",
        s_pkt_source="frozen stationary within-pose SIG_SP=0.0906, squared")
    return receipt["stationary_calibration"]


def motion_rho_floor(travel, turn, scale_rad):
    motion = travel / .20
    if scale_rad is not None:
        motion = np.hypot(motion, turn / scale_rad)
    return max(2. / 3., np.exp(-motion))


def packet_variance(power, xy, calibration):
    base = calibration["s_pkt_var"]
    if not np.isfinite(power):
        return np.full(len(xy), base)
    distance = np.hypot(np.hypot(*xy.T), _MEASURED_HW_HEIGHT)
    loss = calibration["P_norm_ref"] - (power + 20. * np.log10(distance))
    return base * 10. ** (np.clip(loss, 0., 10.) / 10.)


def replay_split(drive, anchor, init_pose, polarization, model, variant, zupt, stress, calibration, contract):
    """Five-state Step 1 propagation with controlled switches for split RF covariance."""
    angle_deg, pooled, use_features, kappa_r, use_range = RF_CONFIG[variant]
    scale_rad = None if angle_deg is None else np.deg2rad(angle_deg)
    spatial = calibration["s_spatial_pool" if pooled else "s_spatial_zoned"][model]
    spatial = _measured_noise_spec(spatial, "spatial")
    rrr = _measured_noise_spec(contract["Rrr"], "rrr")
    b0, b1 = contract["elevation"]
    lo, hi = drive.segments["full"]
    u = drive.controls.loc[drive.controls.t.between(lo, hi)]
    txn = drive.rf.loc[drive.rf.t.between(lo, hi)]
    if "ok" in txn:
        txn = txn.loc[txn.ok.eq(True)]
    ut, gyro, ds = (u[key].to_numpy(float) for key in ("t", "wz", "ds"))
    tt = txn.t.to_numpy(float)
    if (len(ut) < 2 or not np.isfinite(np.column_stack((ut, gyro, ds))).all()
            or np.any(np.diff(ut) <= 0.) or not len(tt) or not np.isfinite(tt).all() or np.any(np.diff(tt) < 0.)):
        raise ValueError("Invalid frozen control or RF timing")
    if zupt and ("still" not in u or u.still.isna().any()):
        raise ValueError("ZUPT requires frozen finite standstill flags")
    still = u.still.to_numpy(bool) if zupt else np.zeros(len(u), dtype=bool)
    leg_a, range_m = txn.pair_leg.eq("A").to_numpy(), txn.range_direct_m.to_numpy(float)
    s_meas = txn.s.to_numpy(float)
    power = step1.step1_optional_column(txn, "P_dbm") if use_features else np.full(len(tt), np.nan)
    alpha = np.ones(len(tt))
    if use_features:
        a, b, fa, fb = [step1.step1_optional_column(txn, key)
                        for key in ("rx_A_dbm", "rx_B_dbm", "fp_A_dbm", "fp_B_dbm")]
        mp = np.fmax(a - fa, b - fb)
        finite = np.isfinite(mp)
        alpha[finite] = np.clip(1. + (mp[finite] - calibration["mp_p90_db"]) / 3., 1., 4.)

    n = len(MEAS_STAGE_SEEDS)
    state = np.zeros((n, 5))
    state[:, :3] = [init_pose + np.random.default_rng(seed).normal(0., [.1, .1, np.deg2rad(3.)])
                    for seed in MEAS_STAGE_SEEDS]
    state[:, 2] += np.deg2rad(stress) * np.where((np.asarray(MEAS_STAGE_SEEDS) - 10) % 2 == 0, 1., -1.)
    prior = [.01, .01, np.deg2rad(max(abs(stress), 3.))**2, np.deg2rad(.03)**2, .1**2]
    covariance = np.tile(np.diag(prior), (n, 1, 1))
    polar_history, packet_history = deque(maxlen=_MEASURED_WINDOW), deque(maxlen=_MEASURED_WINDOW)
    state_trace, cov_trace = np.empty((len(tt), n, 5)), np.empty((len(tt), n, 5, 5))
    numeric = {key: np.full((len(tt), n), np.nan) for key in
               ("nis_r", "Rrr", "nis_s", "Rss", "rho_spatial", "kappa_s", "kappa_r", "alpha_mp", "sig_pkt2")}
    flags = {key: np.zeros((len(tt), n), dtype=bool) for key in
             ("eligible_r", "eligible_s", "rejected_r", "rejected_s")}

    xi = 0
    travel = last_travel = turn = last_turn = 0.
    for k in range(1, len(ut)):
        dt = ut[k] - ut[k - 1]
        dpm = .5 * (gyro[k] + gyro[k - 1]) * dt
        travel += abs(ds[k])
        turn += abs(dpm)
        dpe = dpm - state[:, 3] * dt
        c, s = np.cos(state[:, 2] + dpe / 2.), np.sin(state[:, 2] + dpe / 2.)
        state[:, 0] += ds[k] * c
        state[:, 1] += ds[k] * s
        state[:, 2] += dpe
        f = np.tile(np.eye(5), (n, 1, 1))
        f[:, 0, 2], f[:, 1, 2], f[:, 2, 3] = -ds[k] * s, ds[k] * c, -dt
        q = np.zeros_like(f)
        qs = (.01 * ds[k])**2 + 1e-8
        q[:, 0, 0], q[:, 1, 1] = qs * c * c + 1e-8, qs * s * s + 1e-8
        q[:, 0, 1] = q[:, 1, 0] = qs * c * s
        q[:, 2, 2] = _MEASURED_ARW**2 * dt + (.01 * dpm)**2
        q[:, 3, 3], q[:, 4, 4] = _MEASURED_GYRO_RW * dt, _MEASURED_RANGE_RW * dt
        covariance = f @ covariance @ f.swapaxes(1, 2) + q
        if still[k]:
            h = np.zeros_like(state)
            h[:, 3] = 1.
            _measured_joseph(state, covariance, h, gyro[k] - state[:, 3],
                              np.full(n, _MEASURED_ARW**2 / dt), np.inf)

        while xi < len(tt) and tt[xi] <= ut[k]:
            if use_range and leg_a[xi] and .5 < range_m[xi] < 15.:
                xy = state[:, :2] - anchor
                rho_xy = np.hypot(*xy.T)
                d = np.hypot(rho_xy, _MEASURED_HW_HEIGHT)
                prediction = d + b0 + b1 * rho_xy / d
                gradient = 1. / d + b1 * (1. / ((rho_xy + 1e-9) * d) - rho_xy / d**3)
                h = np.zeros_like(state)
                h[:, :2], h[:, 4] = xy * gradient[:, None], 1.
                innovation = range_m[xi] - (prediction + state[:, 4])
                variance = kappa_r * _measured_zone_variance(rrr, xy[:, 0])
                nis, accepted, _ = _measured_joseph(state, covariance, h, innovation, variance, _MEASURED_GATE)
                numeric["nis_r"][xi], numeric["Rrr"][xi], numeric["kappa_r"][xi] = nis, variance, kappa_r
                flags["eligible_r"][xi], flags["rejected_r"][xi] = True, ~accepted

            if np.isfinite(s_meas[xi]):
                prediction, dx, dy, dyaw = (np.broadcast_to(np.asarray(v, dtype=float), (n,))
                                            for v in polarization(*state[:, :3].T))
                jac = np.column_stack((dx, dy, dyaw))
                if not np.isfinite(prediction).all() or not np.isfinite(jac).all():
                    raise ValueError("Nonfinite polarization observation model")
                h = np.zeros_like(state)
                h[:, :3] = jac
                innovation = s_meas[xi] - prediction
                xy = state[:, :2] - anchor
                pkt = packet_variance(power[xi], xy, calibration) if use_features else calibration["s_pkt_var"]
                floor = _measured_zone_variance(spatial, xy[:, 0])
                rho_floor = motion_rho_floor(travel - last_travel, turn - last_turn, scale_rad)
                # Vector packet variances in A_Cross require one historical white variance per seed.
                if use_features:
                    variance, rho, kappa = split_noise_per_seed(
                        polar_history, packet_history, pkt, floor, rho_floor, alpha[xi])
                else:
                    variance, rho, kappa = step1.step1_split_noise(
                        polar_history, packet_history, pkt, floor, rho_floor, alpha[xi])
                nis, accepted, _ = _measured_joseph(state, covariance, h, innovation, variance, _MEASURED_GATE)
                polar_history.append(innovation)
                packet_history.append(pkt)
                last_travel, last_turn = travel, turn
                for key, value in (("nis_s", nis), ("Rss", variance), ("rho_spatial", rho), ("kappa_s", kappa),
                                   ("alpha_mp", alpha[xi]), ("sig_pkt2", pkt)):
                    numeric[key][xi] = value
                flags["eligible_s"][xi], flags["rejected_s"][xi] = True, ~accepted
            state_trace[xi], cov_trace[xi] = state, covariance
            xi += 1

    if not xi or not np.isfinite(state_trace[:xi]).all() or not np.isfinite(cov_trace[:xi]).all():
        raise ValueError("Split-covariance filter produced an empty or nonfinite trace")
    return dict(t=tt[:xi], seed=np.asarray(MEAS_STAGE_SEEDS), state=state_trace[:xi], P=cov_trace[:xi],
                **{key: value[:xi] for key, value in {**numeric, **flags}.items()})


def split_noise_per_seed(history, packet_history, packet, floor, rho_floor, alpha):
    # The frozen scalar routine already supports vector innovation streams. Subtract the
    # matched white variance of each seed's previous packets instead of mixing the seeds.
    rho = min(rho_floor, .90)
    spatial = floor
    if len(history) == _MEASURED_WINDOW:
        innovations = np.asarray(history)
        left = innovations[:-1] - innovations[:-1].mean(axis=0)
        right = innovations[1:] - innovations[1:].mean(axis=0)
        gamma0 = innovations.var(axis=0, ddof=1)
        gamma1 = np.sum(left * right, axis=0) / (len(innovations) - 2)
        white = np.asarray(packet_history).mean(axis=0)
        colored = np.maximum(0., gamma0 - white)
        rho = np.clip(gamma1 / np.maximum(colored, 1e-4), rho, .90)
        spatial = np.maximum(floor, colored)
    kappa = (1. + rho) / (1. - rho)
    return packet + kappa * alpha * spatial, rho, kappa


def init_worker(banks, fits, drives, linear, calibration, contract):
    global WORKER
    measured.stage_b_worker_init("direct_257", banks, fits, drives, linear, calibration["baseline_rss0"],
                                 (np.asarray(contract["Rrr"], float), contract["elevation"]))
    _, callbacks, _, _ = measured._STAGE_B_WORKER
    WORKER = drives, callbacks, calibration, contract


def run_case(case):
    run, model, variant, zupt, stress = case
    drives, callbacks, calibration, contract = WORKER
    drive = drives[run]
    _, h, anchor = callbacks[run]
    lo, hi = drive.segments["full"]
    active = drive.controls.loc[drive.controls.t.between(lo, hi)]
    init = ref_positions(drive.truth, [active.t.iloc[0]])[0]
    if model == "H0" or variant == "S0_B0":
        trace = measured_ekf(drive.controls, drive.rf, t0=lo, t1=hi, anchor=anchor, init_pose=init,
            arm="H0" if model == "H0" else "H2", polarization=h.get(model),
            rss0=calibration["baseline_rss0"].get(model), rrr=contract["Rrr"],
            policy="N/A" if model == "H0" else "A_Bartlett_floor5", zupt=zupt, psi0_off_deg=stress,
            seeds=MEAS_STAGE_SEEDS, elev_coefficients=contract["elevation"], _observability=("none", 0.))
    else:
        trace = replay_split(drive, anchor, init, h[model], model, variant, zupt, stress, calibration, contract)
    parity_metrics = {}
    if case == ("A1_R19B", "M3_radial", BASELINE, False, 0):
        reference = step1.step1_filter(drive.controls, drive.rf, t0=lo, t1=hi, anchor=anchor, init_pose=init,
            polarization=h[model], variant="A1b_floor5", model_cal={"s_spatial": calibration["s_spatial_zoned"][model]},
            rf_cal={}, rrr=contract["Rrr"], elev_coefficients=contract["elevation"])
        for key in ("t", "seed", "state", "P", "nis_r", "nis_s", "Rrr", "Rss", "kappa_s", "rho_spatial",
                    "eligible_r", "eligible_s", "rejected_r", "rejected_s"):
            got, expected = trace[key], reference[key]
            exact = np.array_equal(got, expected, equal_nan=True)
            if not exact:
                raise ValueError(f"Degenerate S1 trace differs from frozen A1b_floor5: {key}")
            parity_metrics[key] = {"exact": exact, "shape": list(got.shape)}

    times = drive.rf.loc[drive.rf.t.between(lo, hi), "t"].to_numpy(float)
    if not np.array_equal(trace["t"], times):
        raise ValueError(f"RF evaluation window differs from Step 1: {case}")
    scores = measured_seed_metrics(trace, drive.truth).set_index("seed", verify_integrity=True)
    if tuple(scores.index) != MEAS_STAGE_SEEDS:
        raise ValueError(f"Seed identities differ: {case}")
    draws = scores[["head_rmse_deg", "xy_rmse_cm", "mean_nees3"]].to_numpy()
    if not np.isfinite(draws).all():
        raise ValueError(f"Nonfinite seed metrics: {case}")

    row = dict(run=run, route_group="Straight3" if run in step1._STEP1_STRAIGHT else "Turning5",
               aggregation="recording", model=model, variant=variant, zupt=zupt, init_err_deg=stress,
               n_recordings=1, n_txn=len(times), mirror_seeds=int(scores.mirror.sum()),
               nees3=float(scores.mean_nees3.median()),
               **{key: float(scores[key].median()) for key in STAGE_METRICS})
    for leg in ("r", "s"):
        eligible = trace[f"eligible_{leg}"]
        row[f"nis_{leg}"] = step1.step1_means(trace[f"nis_{leg}"][eligible])
        row[f"rej_{leg}"] = float(trace[f"rejected_{leg}"].sum() / max(int(eligible.sum()), 1))
    split = "rho_spatial" in trace
    kappa = trace["kappa_s"] if split else np.maximum(5., (1. + trace["rho"]) / (1. - trace["rho"]))
    row.update(mean_rho_spatial=step1.step1_means(trace["rho_spatial"]) if split else np.nan,
               mean_kappa_s=step1.step1_means(kappa),
               kappa_s_at_cap_pct=100. * float(np.isclose(kappa[np.isfinite(kappa)], 19., atol=1e-12, rtol=0.).mean())
               if np.isfinite(kappa).any() else np.nan,
               mean_kappa_r=step1.step1_means(trace["kappa_r"]) if split else
               (1. if trace["eligible_r"].any() else np.nan),
               mean_alpha_mp=step1.step1_means(trace["alpha_mp"]) if split else
               (1. if trace["eligible_s"].any() else np.nan),
               mean_sig_pkt2=step1.step1_means(trace["sig_pkt2"]) if split else np.nan,
               mean_Rss_eff=step1.step1_means(trace["Rss"]))
    if variant == POLAR_ONLY and trace["eligible_r"].any():
        raise ValueError("H2s replay executed a range update")
    heading = dict(last60_rmse_deg=float(scores.last60_rmse_deg.median()),
                   seeds_conv10=int(scores.converged10.sum()), mirror_seeds=int(scores.mirror.sum()),
                   flipped_180=int(scores.flipped_180.sum()), exact_trace=parity_metrics)
    return row, draws, heading


def replays(cases, pool, archive, seal, name):
    results = {}
    jobs = {}
    for case in cases:
        label = json.dumps(case, separators=(",", ":"))
        saved = archive.execute("SELECT result FROM replay WHERE seal=? AND case_key=?", (seal, label)).fetchone()
        if saved is None:
            jobs[case] = label
        else:
            row, scores, heading = json.loads(saved[0])
            scores = np.asarray(scores, dtype=float)
            if scores.shape != (20, 3) or not np.isfinite(scores).all():
                raise ValueError(f"Sealed checkpoint has invalid seed metrics: {case}")
            results[case] = row, scores, heading
    if results:
        print(f"{name} resumed {len(results)}/{len(cases)} conditions.", flush=True)
    if pool is None:
        completed = ((case, run_case(case)) for case in jobs)
    else:
        futures = {pool.submit(run_case, case): case for case in jobs}
        completed = ((futures[future], future.result()) for future in as_completed(futures))
    for case, (row, scores, heading) in completed:
        with archive:
            archive.execute("INSERT INTO replay VALUES (?, ?, ?)",
                            (seal, jobs[case], json.dumps((row, scores.tolist(), heading), separators=(",", ":"))))
        results[case] = row, scores, heading
        if len(results) % 20 == 0 or len(results) == len(cases):
            print(f"{name} replay {len(results)}/{len(cases)}", flush=True)
    return {case: results[case] for case in cases}


def regression_gate(results, receipt, step1_path):
    cases = []
    gate = dict(status="RUNNING", tolerance=FIT_TOL, rows=cases)
    receipt["gates"]["F0-3"] = gate
    old = pd.read_csv(step1_path.parent / "step1_stageB_summary.csv", float_precision="round_trip")
    old = old.loc[old.aggregation.eq("recording") & ~old.zupt & old.init_err_deg.eq(0)].set_index(
        ["run", "model", "variant"], verify_integrity=True)
    metrics = ["n_txn", "mirror_seeds", *STAGE_METRICS, "nees3", "nis_s", "nis_r", "rej_s", "rej_r",
               "mean_rho_spatial", "mean_kappa_s", "mean_kappa_r", "mean_alpha_mp", "mean_Rss_eff"]
    for case, (row, _, _) in results.items():
        run, model, variant, zupt, stress = case
        old_variant = {"S0_B0": "B0_Phase2B", BASELINE: "A1b_floor5"}[variant]
        ref = old.loc[(run, model, old_variant), metrics].to_numpy(float)
        got = np.array([row[m] for m in metrics])
        err = np.where(np.isnan(ref) & np.isnan(got), 0., np.abs(ref - got))
        err = np.where(np.isfinite(err), err, np.inf)
        i = int(err.argmax())
        cases.append(dict(run=run, model=model, variant=variant, worst_metric=metrics[i],
                          max_abs=float(err[i]) if np.isfinite(err[i]) else None))
        if err[i] >= FIT_TOL:
            raise ValueError(f"F0-3 {run}/{model}/{variant}/{metrics[i]} differs: {err[i]}")
    trace = results["A1_R19B", "M3_radial", BASELINE, False, 0][2]["exact_trace"]
    if len(cases) != 64 or not trace or not all(item["exact"] for item in trace.values()):
        raise ValueError("F0-3 replay grid or trace comparison is incomplete")
    gate.update(status="PASS", max_abs=max(row["max_abs"] for row in cases), n_matched=len(cases),
                trace_reference="A1_R19B/M3_radial/S1_A1b vs fresh original A1b_floor5", trace_arrays=trace)


def bootstrap(nominal):
    pulls = np.random.default_rng(BOOTSTRAP_SEED).integers(
        0, len(MEAS_STAGE_SEEDS), size=(BOOTSTRAP_DRAWS, len(MEAS_STAGE_SEEDS)))
    values, samples = {}, {}
    for key, (_, scores, _) in nominal.items():
        values[key] = np.median(scores, axis=0)
        samples[key] = np.median(scores[pulls], axis=1)
    scopes = [(run, "recording", (run,), np.mean) for run in RUNS]
    for group, members in step1._STEP1_GROUPS.items():
        scopes.extend((group, label, members, aggregate) for label, aggregate in
                      (("run_equal_mean", np.mean), ("run_equal_median", np.median)))
    rows = []
    for variant, prior in PRIOR.items():
        for comparator in dict.fromkeys((prior, BASELINE)):
            if comparator == variant:
                continue
            for model in MODELS:
                for group, kind, members, aggregate in scopes:
                    high_key = [(run, model, variant, False, 0) for run in members]
                    low_key = [(run, model, comparator, False, 0) for run in members]
                    point = aggregate([values[k] for k in high_key], axis=0) - aggregate(
                        [values[k] for k in low_key], axis=0)
                    draws = aggregate([samples[k] for k in high_key], axis=0) - aggregate(
                        [samples[k] for k in low_key], axis=0)
                    lo, hi = np.quantile(draws, [.025, .975], axis=0)
                    row = dict(run=group, aggregation=kind, variant=variant, comparator=comparator, model=model,
                               vs_baseline=comparator == BASELINE, vs_prior=comparator == prior,
                               draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED)
                    for i, metric in enumerate(("head", "xy", "nees3")):
                        row.update({f"delta_{metric}": point[i], f"delta_{metric}_lo95": lo[i],
                                    f"delta_{metric}_hi95": hi[i]})
                    rows.append(row)
    return pd.DataFrame(rows)


def nominal_adoption(summary, paired):
    checks = {}
    deltas = paired.loc[paired.comparator.eq(BASELINE) & paired.aggregation.eq("run_equal_mean")].set_index(
        ["run", "model", "variant"], verify_integrity=True)
    per_recording = summary.loc[summary.aggregation.eq("recording")]
    for model in RF_MODELS:
        checks[model] = {}
        for variant in CANDIDATES:
            all8 = deltas.loc[("All8", model, variant)]
            turns = deltas.loc[("Turning5", model, variant)]
            mirrors = per_recording.loc[(per_recording.variant == variant) & (per_recording.model == model),
                                         "mirror_seeds"]
            checks[model][variant] = dict(
                mirror_seeds=int(mirrors.sum()), zero_mirrors=bool(len(mirrors) == 8 and mirrors.eq(0).all()),
                nees_reduction=bool(all8.delta_nees3_hi95 < 0.), nees_delta=float(all8.delta_nees3),
                nees_ci_hi95=float(all8.delta_nees3_hi95),
                all8_head_delta_deg=float(all8.delta_head), all8_xy_delta_cm=float(all8.delta_xy),
                turning_head_delta_deg=float(turns.delta_head), turning_xy_delta_cm=float(turns.delta_xy),
                rmse_noninferiority=bool(all(d.delta_head <= .2 and d.delta_xy <= .5 for d in (all8, turns))))
    return checks


def stress_result_rows(results):
    return [{**dict(run=run, model=model, variant=variant, zupt=zupt, init_err_deg=deg),
             **{key: val for key, val in heading.items() if key != "exact_trace"}}
            for (run, model, variant, zupt, deg), (_, _, heading) in results.items()]


def convergence_gate(model, variant, stress_rows):
    frame = pd.DataFrame(stress_rows)
    values = frame.loc[frame.model.eq(model) & frame.init_err_deg.eq(10)].pivot(
        index="run", columns="variant", values="seeds_conv10")
    if set(values.index) != set(step1._STEP1_STRESS_RUNS) or values[[BASELINE, variant]].isna().any().any():
        raise ValueError(f"Incomplete paired ±10° convergence evidence: {model}/{variant}")
    deltas = values[variant] - values[BASELINE]
    return bool(deltas.ge(0).all()), {str(run): int(delta) for run, delta in deltas.items()}


def evaluate(args, receipt, drives, forward, linear, calibration, contract):
    init_args = (args.bank257, forward.fits, drives, linear, calibration, contract)
    if args.workers == 1:
        init_worker(*init_args)
    context = (ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                  initializer=init_worker, initargs=init_args)
               if args.workers > 1 else nullcontext(None))
    manifest = dict(inputs=receipt["input_sha256"], calibration=calibration, seeds=list(MEAS_STAGE_SEEDS),
                    runtime=receipt["runtime"], protocol=receipt["contract"])
    seal = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    archive_path = args.out / ".checkpoints" / "replays.sqlite3"
    archive_path.parent.mkdir(exist_ok=True)
    receipt["checkpoint"] = dict(path=archive_path, input_seal=seal)
    json_write(args.out / RECEIPT, receipt)
    with closing(sqlite3.connect(archive_path, timeout=30.)) as archive, context as pool:
        archive.execute("CREATE TABLE IF NOT EXISTS replay (seal TEXT, case_key TEXT, result TEXT, "
                        "PRIMARY KEY(seal, case_key))")
        regression_cases = [(run, model, variant, False, 0) for run in RUNS for model in RF_MODELS
                            if model != "M3_global" for variant in VARIANTS[:2]]
        receipt["gates"]["F0-3"]["status"] = "RUNNING"
        regression = replays(regression_cases, pool, archive, seal, "F0-3")
        regression_gate(regression, receipt, args.step1_parity)
        json_write(args.out / RECEIPT, receipt)
        print(f"F0-3 passed: 64 comparisons, max_abs={receipt['gates']['F0-3']['max_abs']:.3g}.", flush=True)

        nominal_cases = [(run, model, variant, False, 0) for run in RUNS for model in MODELS
                         for variant in VARIANTS if model != "H0" or variant == "S0_B0"]
        novel = [case for case in nominal_cases if case not in regression]
        nominal = regression | replays(novel, pool, archive, seal, "Step 1B nominal")
        for run in RUNS:
            control, scores, heading = nominal[run, "H0", "S0_B0", False, 0]
            for variant in VARIANTS[1:]:
                nominal[run, "H0", variant, False, 0] = dict(control, variant=variant), scores, heading
        if len(nominal) != len(RUNS) * len(MODELS) * len(VARIANTS):
            raise ValueError("Incomplete Step 1B nominal matrix")
        summary = step1.step1_aggregate(pd.DataFrame([result[0] for result in nominal.values()]))
        paired = bootstrap(nominal)
        checks = nominal_adoption(summary, paired)
        receipt["nominal"] = dict(actual_replays=len(nominal_cases), grid_rows=len(nominal),
                                  nominal_checks=checks)
        json_write(args.out / RECEIPT, receipt)

        stress_runs = step1._STEP1_STRESS_RUNS
        stress_cases = [(run, model, variant, True, deg) for run in stress_runs for model in RF_MODELS
                        for variant in (BASELINE, FULL) for deg in (10, 30)]
        stress = stress_result_rows(replays(stress_cases, pool, archive, seal, "Step 1B heading stress"))
        accepted = {}
        for model in RF_MODELS:
            for variant in (FULL, *CANDIDATES[:-1]):
                cell = checks[model][variant]
                if variant != FULL and not all(cell[key] for key in ("zero_mirrors", "nees_reduction",
                                                                     "rmse_noninferiority")):
                    continue
                if variant != FULL:
                    cases = [(run, model, variant, True, deg) for run in stress_runs for deg in (10, 30)]
                    stress.extend(stress_result_rows(replays(cases, pool, archive, seal,
                                                            f"{model}/{variant} heading stress")))
                maintained, per_run = convergence_gate(model, variant, stress)
                cell.update(convergence_10_maintained=maintained, convergence_10_delta_by_recording=per_run)
                if maintained and all(cell[key] for key in ("zero_mirrors", "nees_reduction", "rmse_noninferiority")):
                    accepted[model] = variant
                    break

    primary = accepted.get("M3_global")
    receipt["freeze_decision"] = dict(
        status="GO" if primary else "NO_GO", primary_model="M3_global", selected_variant=primary,
        selected_config=dict(zip(("psi_scale_deg", "pooled", "a3_cross", "kappa_r", "enable_range"),
                                 RF_CONFIG[primary])) if primary else None,
        per_model_selected=accepted, checks=checks,
        claim_scope="Adoption depends on these eight corridor recordings; an independent space is unevaluated.")
    stress = pd.DataFrame(stress)
    summary = summary.sort_values(["aggregation", "run", "variant", "model"]).reset_index(drop=True)
    n_contrasts = sum(len({prior, BASELINE} - {variant}) for variant, prior in PRIOR.items())
    n_scopes = len(RUNS) + 2 * len(step1._STEP1_GROUPS)
    if (len(summary) != n_scopes * len(VARIANTS) * len(MODELS)
            or len(paired) != n_scopes * n_contrasts * len(MODELS)
            or summary.duplicated(["run", "aggregation", "variant", "model"]).any()
            or not np.isfinite(summary[[*STAGE_METRICS, "nees3"]].to_numpy()).all()
            or stress.duplicated(["run", "model", "variant", "init_err_deg"]).any()
            or set(stress.init_err_deg) != {10, 30} or len(stress) < 100):
        raise ValueError("Step 1B output matrix checks failed")
    outputs = {"step1b_stageB_summary.csv": summary, "step1b_stageB_bootstrap.csv": paired,
               "step1b_init_heading.csv": stress}
    receipt["output_sha256"] = {}
    receipt["output_rows"] = {}
    for name, frame in outputs.items():
        destination = args.out / name
        frame.to_csv(destination, index=False)
        receipt["output_sha256"][name] = file_hash(destination)
        receipt["output_rows"][name] = len(frame)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step1-parity", type=Path,
                        default=RESULTS / "step1_state_obs_ext" / "step1_parity.json")
    parser.add_argument("--out", type=Path, default=RESULTS / "step1b_across_freeze")
    parser.add_argument("--runs", default=",".join(RUNS))
    parser.add_argument("--workers", type=int, default=8)
    paths = ("short-cache", "prepared-reference", "phase2b-parity", "bc2-root",
             "analysis-root", "eq5-data", "sweep-3zone-dir", "corridor-zip")
    for key in paths:
        parser.add_argument(f"--{key}", type=Path)
    parser.add_argument("--bank257", type=Path, nargs=2)
    parser.add_argument("--resume", action="store_true", help="Resume an interrupted replay on identical inputs.")
    args = parser.parse_args()
    args.step1_parity = args.step1_parity.resolve()
    args.out = args.out.resolve()
    if args.workers < 1 or sorted(args.runs.split(",")) != sorted(RUNS):
        parser.error("Require all eight frozen recordings and at least one worker")
    if args.out.is_relative_to(RESULTS / "step1_state_obs_ext") or args.out.is_relative_to(args.step1_parity.parent):
        parser.error("--out must be separate from the frozen Step 1 results")
    return args, paths


def frozen_defaults(args, paths):
    # The sealed command binds the paths and bank order used by Step 1.
    if file_hash(args.step1_parity) != STEP1_SHA256:
        raise ValueError("Step 1 receipt does not match the previously verified SHA-256")
    command = json.loads(args.step1_parity.read_bytes())["command"]
    for flag in paths:
        name = flag.replace("-", "_")
        chosen = (getattr(args, name) or Path(command[command.index(f"--{flag}") + 1])).resolve()
        if str(chosen) != str(Path(command[command.index(f"--{flag}") + 1]).resolve()):
            raise ValueError(f"--{flag} differs from the frozen Step 1 command")
        setattr(args, name, chosen)
    i = command.index("--bank257")
    frozen_banks = [Path(name).resolve() for name in command[i + 1:i + 3]]
    args.bank257 = tuple(path.resolve() for path in (args.bank257 or frozen_banks))
    if list(args.bank257) != frozen_banks:
        raise ValueError("FFD banks differ from the frozen Step 1 command")


def self_checks(calibration):
    # Zero added turn reproduces the old floor. A 15° spin on the spot reaches floor 5.
    theta = np.deg2rad(15.)
    np.testing.assert_allclose(motion_rho_floor(.02, 0., theta), np.exp(-.1), rtol=0., atol=1e-15)
    np.testing.assert_allclose(motion_rho_floor(0., theta, theta), 2. / 3., rtol=0., atol=1e-15)
    xy = np.array([[0., 0.], [4., 3.]])
    distance = np.sqrt(np.sum(xy**2, axis=1) + _MEASURED_HW_HEIGHT**2)
    base = calibration["s_pkt_var"]
    for fade, expected in ((0., 1.), (3., 10.**.3), (40., 10.)):
        power = calibration["P_norm_ref"] - 20. * np.log10(distance) - fade
        found = [packet_variance(p, xy[i:i + 1], calibration)[0] for i, p in enumerate(power)]
        np.testing.assert_allclose(found, base * expected, rtol=1e-13, atol=0.)
    np.testing.assert_array_equal(packet_variance(np.nan, xy, calibration), np.full(2, base))
    history = np.sin(np.arange(_MEASURED_WINDOW))[:, None] * np.array([.7, 1.3])
    floors, packet = np.array([.01, .06]), np.array([.01, .1])
    vec = split_noise_per_seed(history, np.tile(packet, (_MEASURED_WINDOW, 1)), packet, floors, 2. / 3., 1.7)
    for i in range(2):
        scalar = step1.step1_split_noise(history[:, i:i + 1], np.repeat(packet[i], _MEASURED_WINDOW),
                                        packet[i], floors[i], 2. / 3., 1.7)
        np.testing.assert_allclose([np.asarray(v)[i] for v in vec], np.ravel(scalar), rtol=1e-13, atol=0.)
    for variant, prior in PRIOR.items():
        if prior in RF_CONFIG and sum(a != b for a, b in zip(RF_CONFIG[variant], RF_CONFIG[prior])) != 1:
            raise ValueError(f"Ladder contrast must switch exactly one setting: {variant}/{prior}")
    return dict(motion_zero_turn="PASS", motion_pure_rotation="PASS", fading_3d_caps="PASS",
                missing_power_nominal="PASS", per_seed_split_scalar_equivalence="PASS",
                one_switch_per_ladder_contrast="PASS")


def main():
    args, paths = parse_args()
    for root in (RESULTS / "phase1_inputs", RESULTS / "phase2_short_cache", RESULTS / "phase2b_final_check",
                 ROOT / "analysis", ROOT / "artifacts", ROOT / "deliverables", ROOT / "data"):
        if args.out.is_relative_to(root):
            raise ValueError(f"Output would mutate frozen input directory: {root}")
    args.out.mkdir(parents=True, exist_ok=args.resume)
    report = args.out / RECEIPT
    if report.exists():
        previous = json.loads(report.read_bytes())
        if previous["status"] in ("COMPLETED", "STOPPED_AT_GATE"):
            raise ValueError("Existing completed or stopped-gate receipt must be preserved")
        destination = args.out / ".checkpoints" / f"interrupted_receipt_{file_hash(report)[:16]}.json"
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(report.read_bytes())

    receipt = dict(question_id="FAFB12R5-STEP1B-ACROSS-FREEZE", role="IMPLEMENTER",
        status="RUNNING", command=[sys.executable, *sys.argv],
        execution_id=os.environ.get("MANAGED_PROCESS_RUN_ID"), input_sha256={},
        gates={f"F0-{i}": {"status": "NOT_RUN"} for i in range(1, 4)},
        runtime=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__),
        seeds=list(MEAS_STAGE_SEEDS), started_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat(),
        contract=dict(
            dataset=list(RUNS), models=list(MODELS), prior=PRIOR, cross_branch="15° (20° is sensitivity only)",
            zero_leakage="Stationary-only calibration; reference poses score replay and initialise each run as in Step 1.",
            motion="sum absolute wheel increments and trapezoid gyro increments since previous eligible RF polarization attempt",
            pol_history="previous 20 eligible pre-update innovations, rejected attempts included; per-seed matched white variance",
            split_config=RF_CONFIG, dyf=[1., 1., 1.], correlation_m=.20, kappa_s_bounds=[5., 19.],
            nis_gate=_MEASURED_GATE, range_zones=[.8, 2.], packet_range="predicted geometric 3D distance after eligible range update",
            power_missing="nominal packet variance", mp_missing="neutral if neither port has a valid pair",
            s0_packet_diagnostic="blank because white packet variance is embedded in the bundled B0 covariance",
            stress_sign="even seed +, odd seed − as in Step 1",
            stress_convergence="no reduction in seeds_conv10 on any of the five matched ±10° recordings",
            freeze_rule="Per RF model, prefer FullCross if all gates pass, then earliest passing earlier stage. "
                        "Step 2 joint decision is for primary M3_global. H2s is a diagnostic.",
            boot="10,000 paired seed resamples, seed 20261211. Within-run median then equal recording weight.",
        ))
    stage = "F0-1"
    json_write(report, receipt)
    try:
        frozen_defaults(args, paths)
        record_file(Path(__file__), receipt["input_sha256"])
        receipt["governance_sha256"] = {}
        for name in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md"):
            record_file(Path.home() / ".codex" / "research-governance" / name, receipt["governance_sha256"])
        frozen, phase2b = verify_inputs(args, receipt)
        json_write(report, receipt)
        print("F0-1 passed: Step 1 seal and all nested raw recording hashes match.", flush=True)
        stage = "F0-2"
        with tempfile.TemporaryDirectory(prefix="step1b_reference_", dir=args.out) as path:
            forward, drives, linear = step1.prepare_baseline(args, Path(path), receipt, phase2b)
            global_jacobian_gate(receipt, forward, drives)
            json_write(report, receipt)
            print(f"F0-2 passed: {receipt['gates']['F0-2']['n_pose']} poses, "
                  f"max_abs={receipt['gates']['F0-2']['max_abs']:.3g}.", flush=True)
            stage = "stationary_calibration"
            calibration = stationary_calibration(args, receipt, frozen, phase2b, linear)
            family, axis, _, fitted = forward.fits["M3_global"]
            delta_rad, g, shape = (float(value) for value in fitted[0])
            frozen_knots = args.sweep_3zone_dir / "results" / "fitted_knots.csv"
            receipt["frozen_global_model"] = dict(family=family, axis=axis, delta_rad=delta_rad, g=g,
                shape_name="kappa" if family == "M3_attenuation" else "beta", shape=shape,
                source_sha256=receipt["input_sha256"][str(frozen_knots)])
            receipt["numeric_self_checks"] = self_checks(calibration)
            print(f"Stationary calibration frozen: {calibration['n_power_txn']} transactions, "
                  f"P_norm_ref={calibration['P_norm_ref']:.8f} dBm.", flush=True)
            stage = "F0-3"
            evaluate(args, receipt, drives, forward, linear, calibration, phase2b["blind_contract"])
        stage = "output_verification"
        for path, digest in receipt["input_sha256"].items():
            if file_hash(Path(path)) != digest:
                raise ValueError(f"Input changed during replay: {path}")
        for name, digest in receipt["output_sha256"].items():
            if file_hash(args.out / name) != digest:
                raise ValueError(f"Output changed during replay: {name}")
        receipt.update(status="COMPLETED", exit_code=0)
        print("Step 1B complete.", flush=True)
    except Exception as error:
        failed_gates = (stage in receipt["gates"] and receipt["gates"][stage]["status"] != "PASS")
        if failed_gates:
            receipt["gates"][stage].update(status="FAIL", reason=str(error))
        receipt.update(status="STOPPED_AT_GATE" if failed_gates else "EXECUTION_FAILED",
                       stopped_at=stage if failed_gates or stage != "F0-3" else "stage_b",
                       error=f"{type(error).__name__}: {error}", exit_code=1)
        receipt["freeze_decision"] = dict(status="NOT_EVALUATED")
        raise
    finally:
        receipt["completed_at"] = pd.Timestamp.now(tz="Asia/Seoul").isoformat()
        json_write(report, receipt)
    return receipt["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
