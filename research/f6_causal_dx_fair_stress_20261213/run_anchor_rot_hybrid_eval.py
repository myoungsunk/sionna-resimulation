"""Evaluate the F6 anchor-rotation experiment against the frozen replay inputs."""

from __future__ import annotations

from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import multiprocessing
import sqlite3
import tempfile

import numpy as np
import pandas as pd

import meas_ffd_forward as frozen


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "meas_ffd_ekf_results"
PREFLIGHT = RESULTS / "sim_anchor_rot_preflight_20261213"
OUT = RESULTS / "sim_anchor_rot_feasibility"
PHASE2B = RESULTS / "phase2b_final_check" / "phase2b_parity.json"
ALPHAS = (0, 45, 90)
AXES = np.eye(3)
TAP_SECONDS = 1e-9 * np.arange(3)
_F = frozen.FREQUENCIES_HZ
TAP_KERNEL = (
    np.exp(2j * np.pi * np.outer(TAP_SECONDS, _F - _F[0]))
    * frozen.WINDOW * (_F.mean() / _F)
)


def rz(angle):
    sine, cosine = np.sin(angle), np.cos(angle)
    matrix = np.zeros((*np.shape(angle), 3, 3))
    matrix[..., 0, 0] = matrix[..., 1, 1] = cosine
    matrix[..., 1, 0] = sine
    matrix[..., 0, 1] = -sine
    matrix[..., 2, 2] = 1.
    return matrix


class RotatedForward:
    """Direct-only q using the same geometric-delay taps as the RT cache."""

    def __init__(self, bank_paths):
        self.bank = frozen._DirectBank(bank_paths, "direct_257")

    def _evaluate_chunk(self, states, anchor, alpha_deg, jacobian):
        delta = np.column_stack((states[:, :2], np.full(len(states), frozen.TAG_HEIGHT_M))) - anchor
        radius = np.linalg.norm(delta, axis=1)
        direction = delta / radius[:, None]
        rx_rotation = rz(states[:, 2])
        tx_rotation = np.broadcast_to(rz(np.deg2rad(alpha_deg)) @ frozen.TX_ROTATION, rx_rotation.shape)
        if jacobian:
            steps = AXES.copy()
            steps[2, 2] = 0.
            dr = direction @ steps.T
            dd = (steps - dr[..., None] * direction[:, None]) / radius[:, None, None]
            tx, dtx = self.bank._field(direction, tx_rotation, self.bank.angular[0], dd)
            pairs = [self.bank._field(-direction, rx_rotation, arm, -dd, 2) for arm in self.bank.angular]
            rx, drx = (np.stack(items, axis=2) for items in zip(*pairs))
        else:
            tx = self.bank._field(direction, tx_rotation, self.bank.angular[0])
            rx = np.stack([self.bank._field(-direction, rx_rotation, arm) for arm in self.bank.angular], axis=2)
        # Sampling at the geometric arrival cancels the propagation phase at all bins.
        # The remaining common amplitude factor and tap phases cancel in normalized q.
        channel = np.einsum("nfri,nfi->nfr", rx, tx)
        pulse = np.einsum("tf,nfr->ntr", TAP_KERNEL, channel)
        power = (abs(pulse) ** 2).sum(axis=1)
        total = power.sum(axis=1)
        if np.any(~np.isfinite(total) | (total <= 0.)):
            raise ValueError("Invalid three-tap direct field power")
        q = (power[:, 1] - power[:, 0]) / total
        if not jacobian:
            return q
        dchannel = np.einsum("nfrki,nfi->nfrk", drx, tx) + np.einsum("nfri,nfki->nfrk", rx, dtx)
        dpulse = np.einsum("tf,nfrk->ntrk", TAP_KERNEL, dchannel)
        dpower = 2. * (pulse.conj()[..., None] * dpulse).real.sum(axis=1)
        return q, (dpower[:, 1] - dpower[:, 0] - q[:, None] * dpower.sum(axis=1)) / total[:, None]

    def evaluate(self, states, anchor, alpha_deg, jacobian=False):
        states = np.asarray(states, dtype=float)
        if states.ndim != 2 or states.shape[1] != 3 or not np.isfinite(states).all():
            raise ValueError("Expected a finite (n, 3) array in m, m, radians")
        chunks = [self._evaluate_chunk(states[i:i + 128], anchor, alpha_deg, jacobian)
                  for i in range(0, len(states), 128)]
        if jacobian:
            return tuple(np.concatenate(parts) for parts in zip(*chunks))
        return np.concatenate(chunks)

    def predict_and_jacobian(self, states, anchor, alpha_deg):
        q, slope = self.evaluate(states, anchor, alpha_deg, jacobian=True)
        # Match the frozen forward model's convention at an angular interpolation knot.
        # A 1e-6 stencil there has two or more one-sided analytic slopes.
        step = frozen.FD_STEP * AXES
        probes = states[None, None] + np.stack((-step, step))[:, :, None]
        dx, dy = (probes[..., :2] - anchor[:2]).transpose(3, 0, 1, 2)
        angles = np.stack((
            np.rad2deg(np.arctan2(np.hypot(dx, dy), anchor[2] - frozen.TAG_HEIGHT_M)),
            alpha_deg - np.rad2deg(np.arctan2(dy, dx)),
            np.rad2deg(np.arctan2(-dy, -dx) - probes[..., 2]),
        ), axis=-1)
        lower, upper = angles
        upper[..., 1:] = lower[..., 1:] + (upper[..., 1:] - lower[..., 1:] + 180.) % 360. - 180.
        first = np.ceil(np.minimum(lower, upper))
        last = np.floor(np.maximum(lower, upper))
        crossing = (first <= last) & (lower != upper)
        centers, spans, axes, rows = [], [], [], []
        for axis, row in zip(*np.nonzero(crossing.any(axis=-1))):
            fractions = [0., 1.]
            for angle in np.flatnonzero(crossing[axis, row]):
                index = axis, row, angle
                knots = np.arange(first[index], last[index] + 1)
                fractions.extend((knots - lower[index]) / (upper[index] - lower[index]))
            cuts = np.unique(np.clip(fractions, 0., 1.))
            centers.extend(states[row] + (cuts[:-1] + cuts[1:] - 1.)[:, None] * step[axis])
            spans.extend(np.diff(cuts))
            axes.extend([axis] * (len(cuts) - 1))
            rows.extend([row] * (len(cuts) - 1))
        if centers:
            _, one_sided = self.evaluate(centers, anchor, alpha_deg, jacobian=True)
            slope[rows, axes] = 0.
            np.add.at(slope, (rows, axes), np.asarray(spans) * one_sided[np.arange(len(centers)), axes])
        return q, slope


def jacobian_gate(forward, path):
    dynamic = pd.read_csv(path, float_precision="round_trip")
    states = dynamic[["x_map_m", "y_map_m", "yaw_rad"]].to_numpy(float)
    if len(states) != 9482 or dynamic[["run", "txn"]].duplicated().any():
        raise ValueError("Invalid dynamic pose coverage for P0-2")
    checks = []
    for alpha in ALPHAS:
        for run, indices in dynamic.groupby("run", sort=False).indices.items():
            poses = states[indices]
            q, analytic = forward.predict_and_jacobian(poses, frozen.V4_ANCHOR, alpha)
            central = np.column_stack([
                (forward.evaluate(poses + axis * frozen.FD_STEP, frozen.V4_ANCHOR, alpha)
                 - forward.evaluate(poses - axis * frozen.FD_STEP, frozen.V4_ANCHOR, alpha))
                / (2. * frozen.FD_STEP) for axis in AXES
            ])
            delta = np.abs(analytic - central)
            finite = np.isfinite(delta) & np.isfinite(q[:, None])
            row, col = np.unravel_index(np.where(finite, delta, -1.).argmax(), delta.shape)
            peak = np.maximum(abs(analytic), abs(central))
            checks.append({
                "run": run, "alpha_deg": alpha, "poses": len(poses),
                "max_abs": float(delta[finite].max()) if finite.any() else None,
                "max_abs_jacobian": float(peak[finite].max()) if finite.any() else None,
                "txn_at_max": int(dynamic.iloc[indices[row]].txn), "axis_at_max": ("x", "y", "yaw")[col],
                "n_nonfinite": int((~finite).sum()), "n_outside_tol": int((delta >= frozen.JACOBIAN_TOL).sum()),
                "n_over_1e3": int((peak > 1e3).sum()),
            })
    return {
        "gate": "P0-2", "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213",
        "frequency_center_hz": float(_F.mean()), "mapping": "TX0_swapped",
        "tap_offsets_s": TAP_SECONDS.tolist(), "fd_step": frozen.FD_STEP, "tol": frozen.JACOBIAN_TOL,
        "pose_count": len(states), "rotation_count": len(ALPHAS), "inputs_sha256": frozen._sha(path),
        "grid_knot_rule": "Integrate the piecewise analytic slopes across the frozen central stencil",
        "passed": all(not (c["n_outside_tol"] or c["n_nonfinite"] or c["n_over_1e3"]) for c in checks),
        "cases": checks,
    }


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, allow_nan=False, indent=2)
        stream.write("\n")


def prepare_replay(args):
    import run_step1b_across_freeze as step1b

    step1b_path = args.step1b_parity.resolve()
    receipt = json.loads(step1b_path.read_bytes())
    decision = receipt.get("freeze_decision") or {}
    if receipt["status"] != "COMPLETED" or decision.get("status") != "GO":
        raise ValueError(f"Step 1B has no completed GO freeze: {receipt['status']}/{decision.get('status')}")
    variant = decision["selected_variant"]
    if variant != step1b.FULL:
        raise ValueError(f"Step 1B froze {variant}; the anchor-rotation plan requires A_Cross ({step1b.FULL})")
    for name, digest in receipt["output_sha256"].items():
        frozen._verify_file(step1b_path.parent / name, digest)
    args.step1_parity = RESULTS / "step1_state_obs_ext" / "step1_parity.json"
    step1b.frozen_defaults(args, ("short-cache", "prepared-reference", "bc2-root", "analysis-root",
                                 "sweep-3zone-dir", "corridor-zip", "phase2b-parity", "eq5-data"))
    for path in args.bank257:
        frozen._verify_file(path, receipt["input_sha256"][str(path)])
    inputs = {"input_sha256": {}}
    phase2b = json.loads(args.phase2b_parity.read_bytes())
    with tempfile.TemporaryDirectory(prefix="anchor_rot_reference_", dir=args.out) as work:
        _, drives, _ = step1b.step1.prepare_baseline(args, Path(work), inputs, phase2b)
    for path, digest in inputs["input_sha256"].items():
        original = receipt["input_sha256"].get(path)
        if original is not None and original != digest:
            raise ValueError(f"Hybrid input differs from Step 1B: {path}")
    return drives, receipt["stationary_calibration"], phase2b["blind_contract"], inputs["input_sha256"]


def replace_rf(drive, observations, power_offset_db):
    rf = drive.rf.copy()
    expected = rf.loc[rf.ok.eq(True) & rf.t.between(*drive.segments["full"])]
    observations = observations.reset_index(drop=True)
    if len(expected) != len(observations):
        raise ValueError("Hybrid RF replacement count differs from the frozen evaluation window")
    for key in ("txn", "pair_leg"):
        np.testing.assert_array_equal(expected[key].to_numpy(), observations[key].to_numpy())
    np.testing.assert_array_equal(expected.t.to_numpy(float), observations.t_mono_s.to_numpy(float))
    columns = ["s", "D_db", "P_dbm", "fp_A_dbm", "fp_B_dbm", "rx_A_dbm", "rx_B_dbm", "delta_MP_db"]
    values = observations[columns].to_numpy(float, copy=True)
    values[:, [2, 3, 4, 5, 6]] += power_offset_db
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite synthetic observation")
    for col in columns:
        if col not in rf:
            rf[col] = np.nan
    rf.loc[expected.index, columns] = values
    pd.testing.assert_frame_equal(rf.drop(columns=columns), drive.rf.drop(columns=columns, errors="ignore"),
                                  check_exact=True)
    return replace(drive, rf=rf)


def nominal_power_offset(static_cache, calibration):
    at_zero = static_cache.loc[
        static_cache.alpha_deg.eq(0) & static_cache.max_depth.eq(3) & static_cache.scenario.eq("Ideal")
    ]
    length = np.linalg.norm(
        at_zero[["x_map_m", "y_map_m", "z_m"]].to_numpy(float) - frozen.RT_ANCHOR, axis=1
    )
    if len(length) != 899:
        raise ValueError("A complete 899-pose static power reference is required")
    level = np.median(at_zero.P_dbm.to_numpy(float) + 20. * np.log10(length))
    return float(calibration["P_norm_ref"] - level)


_REPLAY = None


def replay_worker_init(bank, drives, observations, models, calibration, contract, offset):
    import run_step1b_across_freeze as step1b

    global _REPLAY
    step1b.RF_CONFIG["S1_A1b_H2s"] = (*step1b.RF_CONFIG[step1b.BASELINE][:-1], False)
    _REPLAY = RotatedForward(bank), drives, observations, models, calibration, contract, offset


def replay_case(case):
    from anchor_rot_open_loop import model_predict
    import run_step1b_across_freeze as step1b

    forward, drives, observations, models, calibration, contract, offset = _REPLAY
    scenario, mode, policy, train, test, run, model, zupt, stress = case
    measured = step1b.measured
    drive = drives[run]
    lo, hi = drive.segments["full"]
    active = drive.controls.loc[drive.controls.t.between(lo, hi)]
    init = measured.ref_positions(drive.truth, [active.t.iloc[0]])[0]
    # Frozen offset transforms the replay state into the channel map frame.
    drive_offset = np.asarray(drive.offset)
    anchor = frozen.V4_ANCHOR_XY - drive_offset
    if model == "H0":
        trace = measured.measured_ekf(
            drive.controls, drive.rf, t0=lo, t1=hi, anchor=anchor, init_pose=init, arm="H0",
            policy="N/A", zupt=zupt, psi0_off_deg=stress, seeds=step1b.MEAS_STAGE_SEEDS,
        )
    else:
        obs = observations[run, scenario, test]
        drive = replace_rf(drive, obs, offset)
        params = models[scenario, 3, train, test, 0, model]

        def polarization(x, y, yaw):
            states = np.column_stack((x + drive_offset[0], y + drive_offset[1], yaw))
            value, slope = model_predict(params, states, frozen.V4_ANCHOR, test, forward, jacobian=True)
            return value, *slope.T

        variant = {
            ("A_Cross", "H2"): step1b.FULL, ("A_Cross", "H2s"): step1b.POLAR_ONLY,
            ("A1b_floor5", "H2"): step1b.BASELINE, ("A1b_floor5", "H2s"): "S1_A1b_H2s",
        }[policy, mode]
        calibration_key = {"LUT5_shifted": "LUT5", "M5_shifted": "M5", "Target_Oracle": "M5"}.get(model, model)
        trace = step1b.replay_split(
            drive, anchor, init, polarization, calibration_key, variant, zupt, stress, calibration, contract,
        )
        if mode == "H2s" and trace["eligible_r"].any():
            raise ValueError("Hybrid H2s executed a range update")
    expected = drive.rf.loc[drive.rf.ok.eq(True) & drive.rf.t.between(lo, hi), "t"]
    np.testing.assert_array_equal(trace["t"], expected.to_numpy(float))
    scores = measured.measured_seed_metrics(trace, drive.truth)
    if tuple(scores.seed) != step1b.MEAS_STAGE_SEEDS:
        raise ValueError("Hybrid seed coverage differs from Step 1B")
    metrics = ["head_rmse_deg", "xy_rmse_cm", "head_p95_deg", "xy_p95_cm", "mean_nees3", "last60_rmse_deg"]
    if not np.isfinite(scores[metrics]).all().all():
        raise ValueError("Nonfinite hybrid replay metrics")
    return {
        "scenario": scenario, "range_mode": mode, "filter_policy": policy, "alpha_train": train,
        "alpha_test": test, "run": run, "model": model, "zupt": zupt, "init_err_deg": stress,
        "n_txn": len(expected), "scores": scores[["seed", *metrics, "mirror", "converged10", "flipped_180"]].to_dict("list"),
    }


def build_replay_grid(models):
    from run_step1b_across_freeze import RUNS

    cases = []
    for scenario, depth, train, test, shots, model in models:
        if depth != 3 or shots:
            continue
        for run in RUNS:
            for mode in ("H2", "H2s"):
                for policy in ("A_Cross", "A1b_floor5"):
                    cases.append((scenario, mode, policy, train, test, run, model, False, 0))
        if scenario == "HW_NOMINAL" and train == 0 and test in (0, 45):
            for run in ("A1_R19B", "B", "C2", "S1_R18"):
                for mode in ("H2", "H2s"):
                    for policy in ("A_Cross", "A1b_floor5"):
                        for stress in (10, 30):
                            cases.append((scenario, mode, policy, train, test, run, model, True, stress))
    cases.extend(("DR", "H0", "N/A", -1, -1, run, "H0", False, 0) for run in RUNS)
    return list(dict.fromkeys(cases))


def replay_batches(cases, init, checkpoint, seal, workers):
    models = init[3]
    canonical, aliases = {}, {}
    for case in cases:
        scenario, mode, policy, train, test, run, model, zupt, stress = case
        # M0 and the target oracle are often byte-identical across source angles.
        params = models.get((scenario, 3, train, test, 0, model))
        ident = (scenario, mode, policy, test, run, model, zupt, stress, json.dumps(params, sort_keys=True))
        aliases[case] = canonical.setdefault(ident, case)
    targets = list(canonical.values())
    with sqlite3.connect(checkpoint) as db:
        db.execute("CREATE TABLE IF NOT EXISTS replay (seal TEXT, key TEXT, metrics TEXT, PRIMARY KEY(seal, key))")
        saved = {tuple(json.loads(key)): json.loads(metrics)
                 for key, metrics in db.execute("SELECT key, metrics FROM replay WHERE seal=?", (seal,))}
        todo = [case for case in targets if case not in saved]
        print(f"Hybrid unique replays {len(targets) - len(todo)}/{len(targets)} restored "
              f"({len(cases)} evaluation cells)", flush=True)
        if todo:
            context = multiprocessing.get_context("spawn")
            with ProcessPoolExecutor(max_workers=min(workers, len(todo)), mp_context=context,
                                     initializer=replay_worker_init, initargs=init) as pool:
                for case, result in zip(todo, pool.map(replay_case, todo), strict=True):
                    db.execute("INSERT INTO replay VALUES (?, ?, ?)",
                               (seal, json.dumps(case), json.dumps(result, allow_nan=False)))
                    db.commit()
                    saved[case] = result
                    if len(saved) % 16 == 0 or len(saved) == len(targets):
                        print(f"Hybrid unique replays {len(saved)}/{len(targets)}", flush=True)
    return [dict(saved[aliases[key]], alpha_train=key[3]) for key in cases], len(targets)


def jacobian_cli(args):
    report = jacobian_gate(RotatedForward(args.bank257), args.dynamic_poses)
    report["bank257_sha256"] = {path.name: frozen._sha(path) for path in args.bank257}
    args.jacobian_report.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.jacobian_report, report)
    print(f"P0-2 {'PASS' if report['passed'] else 'FAIL'} | max abs "
          f"{max(case['max_abs'] for case in report['cases']):.9g}")
    return 0 if report["passed"] else 2


def measured_reference_for_open_loop():
    derived = PREFLIGHT / "DYNAMIC_8RUNS_MEASURED_Rf.csv"
    receipt_path = derived.with_suffix(".json")
    path = PREFLIGHT / "DYNAMIC_8RUNS_POSE_MANIFEST.json"
    manifest = json.loads(path.read_bytes())
    frozen._verify_file(PHASE2B, manifest["source_sha256"])
    if receipt_path.is_file():
        receipt = json.loads(receipt_path.read_bytes())
        frozen._verify_file(path, receipt["parent_manifest_sha256"])
        frozen._verify_file(derived, receipt["output_sha256"])
        return pd.read_csv(derived, float_precision="round_trip")
    parent_hash = frozen._sha(path)
    path = PREFLIGHT / "DYNAMIC_8RUNS_POSES.csv"
    frozen._verify_file(path, manifest["output_sha256"])
    poses = pd.read_csv(path, float_precision="round_trip")
    rows = []
    for run, source in manifest["runs"].items():
        selected = poses.loc[poses.run.eq(run)]
        paths = [Path(name) for name in source["input_sha256"] if "rf" in Path(name).name]
        if len(paths) != 1:
            raise ValueError(f"Expected one frozen RF table for {run}")
        path = paths[0]
        frozen._verify_file(path, source["input_sha256"][str(path)])
        rf = pd.read_csv(path, float_precision="round_trip")
        rf = rf.loc[rf.ok.eq(True) & rf.t.between(*source["window_s"])].sort_values("t", kind="stable")
        np.testing.assert_array_equal(rf.txn.to_numpy(), selected.txn.to_numpy())
        np.testing.assert_array_equal(rf.t.to_numpy(), selected.t_mono_s.to_numpy())
        mp = np.fmax(rf.rx_A_dbm - rf.fp_A_dbm, rf.rx_B_dbm - rf.fp_B_dbm)
        rows.append(pd.DataFrame({"run": run, "txn": rf.txn, "s_meas": rf.s, "delta_MP_db_meas": mp}))
    output = pd.concat(rows, ignore_index=True)
    output.to_csv(derived, index=False, mode="x", float_format="%.17g", lineterminator="\n")
    write_json(receipt_path, {"parent_manifest_sha256": parent_hash, "rows": len(output),
                              "output_sha256": frozen._sha(derived)})
    return output


def measured_static_mp(step1_receipt):
    import run_step1_state_obs_extension as step1

    command = step1_receipt["command"]
    paths = SimpleNamespace(**{
        flag.replace("-", "_"): Path(command[command.index(f"--{flag}") + 1])
        for flag in ("bc2-root", "eq5-data")
    })
    sources = step1_receipt["stationary_calibration"]["source_sha256"]
    for path in (paths.bc2_root / step1.SWEEP_PROBES, paths.eq5_data / "station_sweep_points.csv"):
        frozen._verify_file(path, sources[str(path.resolve())])
    rf = step1.stationary_features(paths)
    mp = np.fmax(rf.rx_A_dbm - rf.fp_A_dbm, rf.rx_B_dbm - rf.fp_B_dbm)
    levels = (rf.assign(delta_MP_db_meas=mp).groupby(["station", "rf_dir"], as_index=False)
              .delta_MP_db_meas.median())
    if len(rf) != 26291 or len(levels) != 899 or not np.isfinite(levels.delta_MP_db_meas).all():
        raise ValueError("Incomplete frozen stationary MP coverage")
    return levels


def stageb_observations(cache):
    from anchor_rot_open_loop import feature_scenarios, load_cache

    results = {}
    for name, frame in load_cache(cache).items():
        if not name.startswith("dynamic_"):
            continue
        run = name.removeprefix("dynamic_")
        evaluated = feature_scenarios(frame.loc[frame.max_depth.eq(3)].copy())
        for (scenario, angle), obs in evaluated.groupby(["scenario", "alpha_deg"], sort=False):
            obs = obs.sort_values("pose_row").copy()
            if scenario == "Ideal":
                # The ideal channels use the same recorded per-transaction noise draw at all angles.
                rng = np.random.default_rng([20261213, *run.encode("ascii")])
                obs["s"] += rng.normal(0., 0.0906, len(obs))
            results[run, str(scenario), int(angle)] = obs
    return results


STAGE_B_METRICS = ("head_rmse_deg", "xy_rmse_cm", "head_p95_deg", "xy_p95_cm", "mean_nees3")
REPLAY_KEYS = ("scenario", "range_mode", "filter_policy", "alpha_train", "alpha_test", "run", "model")


def stageb_tables(results, out):
    from run_step1_state_obs_extension import _STEP1_GROUPS, _STEP1_STRAIGHT

    nominal, rows, stress_rows = {}, [], []
    for result in results:
        key = tuple(result[name] for name in REPLAY_KEYS)
        summary = {name: result[name] for name in REPLAY_KEYS}
        scores = pd.DataFrame(result["scores"])
        summary.update(n_txn=result["n_txn"], aggregation="recording",
                       route_group="Straight3" if result["run"] in _STEP1_STRAIGHT else "Turning5",
                       mirror_seeds=int(scores.mirror.sum()))
        summary.update({metric: float(scores[metric].median()) for metric in STAGE_B_METRICS})
        summary["nees3"] = summary.pop("mean_nees3")
        if result["zupt"]:
            for sign, split in (("both", scores), ("positive", scores.loc[scores.seed.mod(2).eq(0)]),
                                ("negative", scores.loc[scores.seed.mod(2).eq(1)])):
                magnitude = result["init_err_deg"]
                stress_rows.append(dict(
                    summary, comparison="initial_heading_stress", init_err_deg=-magnitude if sign == "negative" else magnitude,
                    offset_sign=sign, n_seeds=len(split), mirror_seeds=int(split.mirror.sum()),
                    last60_rmse_deg=float(split.last60_rmse_deg.median()), seeds_conv10=int(split.converged10.sum()),
                    flipped_180=int(split.flipped_180.sum()),
                ))
        else:
            rows.append(summary)
            nominal[key] = scores
    frame = pd.DataFrame(rows)
    keys = [key for key in REPLAY_KEYS if key != "run"]
    for group, members in _STEP1_GROUPS.items():
        matching = frame.loc[frame.run.isin(members)]
        for case, subset in matching.groupby(keys, sort=False):
            if set(subset.run) != set(members):
                continue
            rows.append(dict(zip(keys, case), run=group, route_group=group, aggregation="run_equal_mean",
                             n_txn=int(subset.n_txn.sum()), mirror_seeds=int(subset.mirror_seeds.sum()),
                             **{metric: float(subset[metric].mean()) for metric in
                                (*STAGE_B_METRICS[:-1], "nees3")}))

    draws = np.random.default_rng(20261211).integers(0, 20, size=(10000, 20))
    estimates, resampled = {}, {}
    for key, scores in nominal.items():
        values = scores[list(STAGE_B_METRICS)].to_numpy(float)
        estimates[key] = np.median(values, axis=0)
        resampled[key] = np.median(values[draws], axis=1)
    pairs = []
    run_ids = sorted({key[5] for key in nominal})
    arms = dict.fromkeys(key[:5] + key[6:] for key in nominal)
    for scenario, mode, policy, train, test, model in arms:
        if model not in ("M3_global", "M3_radial"):
            continue
        baseline = [(train, test, "M0", "model"), (train, test, "LUT5_shifted", "model"),
                    (-1, -1, "H0", "model")]
        if test == 45:
            baseline.append((train, 0, model, "rotation"))
        specs = (("recording", (run,)) for run in run_ids)
        for scope, members in [*specs, *_STEP1_GROUPS.items()]:
            valid = [(scenario, mode, policy, train, test, member, model) for member in members]
            for b_train, b_test, b_model, comparison in baseline:
                if b_model == "H0":
                    ref = [("DR", "H0", "N/A", -1, -1, member, "H0") for member in members]
                else:
                    ref = [(scenario, mode, policy, b_train, b_test, member, b_model) for member in members]
                if not all(key in nominal for key in [*valid, *ref]):
                    continue
                pairs.append((tuple(valid), tuple(ref), scope, comparison))
    paired = []
    for valid, ref, scope, comparison in dict.fromkeys(pairs):
        point = np.mean([estimates[a] - estimates[b] for a, b in zip(valid, ref)], axis=0)
        sample = np.mean([resampled[a] - resampled[b] for a, b in zip(valid, ref)], axis=0)
        low, high = np.quantile(sample, [.025, .975], axis=0)
        row = dict(zip(REPLAY_KEYS, valid[0]), comparison=comparison, baseline_model=ref[0][-1],
                   baseline_alpha_test=ref[0][4], aggregation="recording" if scope == "recording" else "run_equal_mean",
                   n_recordings=len(valid), draws=len(draws), seed=20261211)
        if scope != "recording":
            row["run"] = scope
        for metric, delta, lo, hi in zip(STAGE_B_METRICS, point, low, high, strict=True):
            row.update({f"{metric}_delta": float(delta), f"{metric}_ci_lo": float(lo), f"{metric}_ci_hi": float(hi)})
        paired.append(row)
    pd.DataFrame(rows).to_csv(out / "exp3_stageB_hybrid_summary.csv", index=False)
    pd.DataFrame([*paired, *stress_rows]).to_csv(out / "exp3_stageB_bootstrap_and_stress.csv", index=False)
    return pd.DataFrame(rows), pd.DataFrame(paired)


def final_gates(out, summary, paired):
    stage_a = pd.read_csv(out / "exp2_stageA_paired_bootstrap.csv")
    a = stage_a.loc[
        stage_a.scenario.eq("HW_NOMINAL") & stage_a.max_depth.eq(3) & stage_a.alpha_train.eq(0)
        & stage_a.alpha_test.isin((45, 90)) & stage_a.k_shot.eq(0) & stage_a.model.eq("M3_global")
        & stage_a.baseline.isin(("M0", "LUT5_shifted")) & stage_a.metric.eq("paired_equal_unit_rmse")
        & stage_a.eval_set.isin(("static_val", "dynamic_8runs"))
    ]
    focus = paired.loc[
        paired.scenario.eq("HW_NOMINAL") & paired.filter_policy.eq("A_Cross") & paired.alpha_train.eq(0)
        & paired.aggregation.eq("run_equal_mean")
    ]
    b = focus.loc[
        focus.model.eq("M3_global") & focus.range_mode.eq("H2") & focus.run.eq("All8")
        & focus.alpha_test.isin((45, 90)) & focus.baseline_model.isin(("M0", "LUT5_shifted"))
    ]
    mirrors = summary.loc[
        summary.scenario.eq("HW_NOMINAL") & summary.filter_policy.eq("A_Cross") & summary.alpha_train.eq(0)
        & summary.range_mode.eq("H2") & summary.aggregation.eq("recording") & summary.model.eq("M3_global")
        & summary.alpha_test.isin((45, 90)), "mirror_seeds"
    ]
    signed = ["head_rmse_deg", "xy_rmse_cm"]
    positive = [f"{metric}_ci_hi" for metric in signed]
    delta = [f"{metric}_delta" for metric in signed]
    if (len(a), len(b), len(mirrors)) != (8, 4, 16):
        raise ValueError(f"Incomplete Gate 2 evidence: {(len(a), len(b), len(mirrors))}")
    passed2 = bool(a.ci_hi.lt(0).all() and b[positive].lt(0).all().all() and mirrors.eq(0).all())
    gate2 = dict(status="PASS" if passed2 else "FAIL",
                 stage_a_pass=bool(a.ci_hi.lt(0).all()), stage_b_pass=bool(b[positive].lt(0).all().all()),
                 n_mirror_seeds=int(mirrors.sum()), n_recordings_per_new_angle=8)
    g3 = focus.loc[focus.model.isin(("M3_global", "M3_radial")) & focus.alpha_test.eq(45)]
    cases = []
    for (mode, model), test in g3.groupby(["range_mode", "model"]):
        r = test.loc[test.comparison.eq("rotation")].set_index("run", verify_integrity=True)
        h0 = test.loc[test.run.eq("Straight3") & test.baseline_model.eq("H0"), delta].to_numpy().ravel()
        passed = bool(r.loc["Straight3", positive].lt(0).all() and np.all(h0 <= 0.)
                      and np.all(r.loc["Turning5", delta].to_numpy(float) <= [.5, 1.5]))
        cases.append(dict(
            range_mode=mode, model=model, passed=passed, straight_ci_hi=r.loc["Straight3", positive].tolist(),
            straight_delta_h0=h0.tolist(), turning_delta=r.loc["Turning5", delta].tolist(),
            all8_delta=r.loc["All8", delta].tolist(), all8_ci_hi=r.loc["All8", positive].tolist(),
        ))
    if len(cases) != 4:
        raise ValueError("Incomplete Gate 3 model/range cross")
    return gate2, dict(status="PASS" if all(case["passed"] for case in cases) else "FAIL", cases=cases)


def hybrid_evaluation(args):
    from anchor_rot_open_loop import feature_scenarios, load_cache, run_open_loop

    args.out = args.out.resolve()
    frozen_roots = (ROOT / "analysis", ROOT / "deliverables", ROOT / "artifacts", RESULTS / "phase1_inputs",
                    RESULTS / "phase2_short_cache", RESULTS / "step1_state_obs_ext", args.step1b_parity.resolve().parent)
    if any(args.out.is_relative_to(root.resolve()) for root in frozen_roots):
        raise ValueError("Hybrid outputs cannot be written into a frozen input directory")
    if (args.out / "sim_rot_parity.json").exists():
        raise FileExistsError("Existing final anchor-rotation results must be preserved")
    args.out.mkdir(parents=True, exist_ok=True)
    static = json.loads((args.rt_cache / "STATIC_PARITY.json").read_bytes())
    if static["status"] != "PASS" or static["static_pose_count"] != 899:
        raise ValueError("Expected passing P0-1 and independent same-detector 3-tap check")
    jacobian = json.loads((PREFLIGHT / "P0_2_ROTATED_FFD_JACOBIAN.json").read_bytes())
    if not jacobian["passed"]:
        raise ValueError("P0-2 did not pass")
    for path in args.bank257:
        frozen._verify_file(path, jacobian["bank257_sha256"][path.name])

    step1b_bytes = args.step1b_parity.read_bytes()
    step1b = json.loads(step1b_bytes)
    decision = step1b.get("freeze_decision") or {}
    nominal = (step1b.get("nominal") or {}).get("nominal_checks", {}).get("M3_global", {}).get("S5_FullCross")
    static_model_dir = args.sweep_3zone_dir or ROOT / "deliverables/AWPL_3ZONE_GITHUB_20261210/payload"
    can_replay = step1b["status"] == "COMPLETED" and decision.get("status") == "GO" \
        and decision.get("selected_variant") == "S5_FullCross"
    if can_replay:
        drives, calibration, contract, replay_hashes = prepare_replay(args)
        measured_rows = [
            rf.loc[rf.ok.eq(True) & rf.t.between(*drive.segments["full"])]
            .assign(run=run, s_meas=rf.s, delta_MP_db_meas=np.fmax(rf.rx_A_dbm - rf.fp_A_dbm,
                                                                   rf.rx_B_dbm - rf.fp_B_dbm))
            [["run", "txn", "s_meas", "delta_MP_db_meas"]]
            for run, drive in drives.items() for rf in (drive.rf,)
        ]
        measured = pd.concat(measured_rows, ignore_index=True)
    else:
        measured = measured_reference_for_open_loop()
        replay_hashes = {}
    forward = RotatedForward(args.bank257)
    step1_path = RESULTS / "step1_state_obs_ext" / "step1_parity.json"
    frozen._verify_file(step1_path, "44eb55807df8041f065ff6d748fa8f5cdc5be8a4949a89a07875f53ace9d57e5")
    step1 = json.loads(step1_path.read_bytes())
    rss0 = step1["stationary_calibration"]["model_cal"]["M0"]["rss0"]
    print("Anchor rotation: P0-3, Exp 1, and Exp 2 Stage A started", flush=True)
    models, gate1, p03 = run_open_loop(args.rt_cache, forward, static_model_dir, args.out,
                                      measured_dynamic=measured, measured_static_mp=measured_static_mp(step1),
                                      rss0=rss0)
    report = {
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213",
        "frequency_center_hz": float(_F.mean()), "P0-1": static, "P0-2": jacobian, "P0-3": p03, "Gate_1": gate1,
        "step1b_status": step1b["status"], "step1b_decision": decision.get("status"),
        "step1b_policy": decision.get("selected_variant"),
        "step1b_primary_a_cross_nominal": nominal,
        "hardware_nominal": dict(tag_imbalance_db=1.5, leakage_db=-18., s_pkt_var=.00820836,
                                 d_pkt_var_db2=1.3799485701631786, seed=20261213),
        "input_sha256": {"step1b_parity.json": hashlib.sha256(step1b_bytes).hexdigest(), **replay_hashes,
                         **{p.name: frozen._sha(p) for p in sorted(args.rt_cache.glob("RT_CACHE_MANIFEST_*.json"))}},
        "Gate_2": {"status": "NOT_EVALUATED"}, "Gate_3": {"status": "NOT_EVALUATED"},
    }
    if not can_replay:
        nominal_failed = nominal is not None and not all(nominal[k] for k in (
            "zero_mirrors", "nees_reduction", "rmse_noninferiority",
        ))
        blocked = nominal_failed or step1b["status"] != "RUNNING"
        status = "BLOCKED_BY_STEP1B" if blocked else "WAITING_FOR_FROZEN_A_CROSS"
        report.update(status=status, go_no_go="NOT_EVALUATED")
        write_json(args.out / "sim_rot_open_loop_parity.json", report)
        print(f"Open-loop analysis complete. {status}.", flush=True)
        return 3

    offset = nominal_power_offset(feature_scenarios(load_cache(args.rt_cache)["static_899"]), calibration)
    report["stageB_power_reference_offset_db"] = offset
    report["stageB_power_reference"] = (
        "One common offset from static 0-degree full RT ideal P_dbm+20log10(distance) median "
        "to the frozen measured P_norm_ref. No dependence on test yaw, arm, rotation, or run."
    )
    cases = build_replay_grid(models)
    observations = stageb_observations(args.rt_cache)
    init = (args.bank257, drives, observations, models, calibration, contract, offset)
    seal = hashlib.sha256(json.dumps({
        "inputs": report["input_sha256"], "models": [(key, models[key]) for key in sorted(models)],
        "source": {name: frozen._sha(ROOT / name) for name in
                   ("run_anchor_rot_hybrid_eval.py", "anchor_rot_open_loop.py", "run_step1b_across_freeze.py")},
    }, sort_keys=True).encode()).hexdigest()
    results, executed = replay_batches(cases, init, args.out / ".hybrid_checkpoints.sqlite3", seal, args.workers)
    summary, paired = stageb_tables(results, args.out)
    report["Gate_2"], report["Gate_3"] = final_gates(args.out, summary, paired)
    report.update(status="COMPLETE", unique_replay_batches=executed, evaluation_cells=len(cases),
                  run_seed_results=len(cases) * 20)
    report["go_no_go"] = "GO" if all(report[f"Gate_{i}"]["status"] == "PASS" for i in (1, 2, 3)) else "NO_GO"
    report["output_sha256"] = {path.name: frozen._sha(path) for path in sorted(args.out.glob("exp*.csv"))}
    write_json(args.out / "sim_rot_parity.json", report)
    return 0


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bank257", nargs=2, type=Path, required=True)
    parser.add_argument("--dynamic-poses", type=Path, default=PREFLIGHT / "DYNAMIC_8RUNS_POSES.csv")
    parser.add_argument("--jacobian-report", type=Path)
    parser.add_argument("--rt-cache", type=Path, default=OUT / "rt_cache")
    parser.add_argument("--step1b-parity", type=Path, default=RESULTS / "step1b_across_freeze/step1b_parity.json")
    parser.add_argument("--runs", default="B,C2,A1_R19B,A2_R19B,A2_R20,S1_R18,S2_R18,C2S_R20")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--workers", type=int, default=8)
    for path in ("short-cache", "prepared-reference", "bc2-root", "analysis-root", "sweep-3zone-dir",
                 "corridor-zip", "phase2b-parity", "eq5-data"):
        parser.add_argument(f"--{path}", type=Path)
    args = parser.parse_args()
    required = {"B", "C2", "A1_R19B", "A2_R19B", "A2_R20", "S1_R18", "S2_R18", "C2S_R20"}
    if set(args.runs.split(",")) != required or len(args.runs.split(",")) != 8 or args.workers < 1:
        parser.error("Require all eight frozen recordings and at least one worker")
    if args.jacobian_report:
        return jacobian_cli(args)
    return hybrid_evaluation(args)


if __name__ == "__main__":
    raise SystemExit(main())
