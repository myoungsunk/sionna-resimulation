"""Track 0 T0-2, B151 MB_VAR fixed-prior injection and frozen-mask prefix replay.

Run with a hash-verified REFLECT_ROOT layout (see B151 reflect_model/fetch_inputs.sh,
FETCH_RF=0). The separate alignment root is the preserved POWER_DIAG source/artifact
tree recorded in B151's predecessor why_ds_worse/INPUT_LOCK.json.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PACKAGE = Path("research/DS_MASK_CAUSAL_X1_X2_20261026")
DIAG = PACKAGE / "mbvar_premodel_diag_20261029"
BLOCK_C = Path("results/DRIVE_SIM_20261007/POST_A23_RESULTS_20261010/SUPPLEMENT_01a12449/BLOCK_C")
ARTIFACT = Path("p2_artifacts")
OBS_FILE = ARTIFACT / "prepared/OBSERVATION_FEATURES_LABELS.csv.gz"
PIN_B151 = "06a8a0922e0f4b2fef79316bcfd77035475c2715"
PIN_RUNTIME = "9bcd5da2fbadde626c9ff8cdc9ea940e6c980b13"
SCORE_T_MIN = 30 - 1e-9
TIME_TOL_S = 0.001


def sha256(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def verify_hash(path, expected):
    actual = sha256(path)
    if actual != expected:
        raise ValueError(f"SHA mismatch for {path}: {actual} != {expected}")
    return actual


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def maxdiff(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape or not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError("Invalid paired arrays")
    return float(np.max(np.abs(a - b), initial=0.0))


def exact_ids(a, b):
    if not np.array_equal(a, b):
        raise ValueError("Source pose IDs/order mismatch")


def verify_runtime_inputs(root):
    verified = {}
    lock_path = root / "repo" / DIAG / "INPUT_LOCK.sha256"
    for line in lock_path.read_text().splitlines():
        digest, rel = line.split()
        if "_m45_" not in rel:
            verified[rel] = verify_hash(root / rel, digest)
    if len(verified) != 14:
        raise ValueError("Expected 12 control traces and two FFD banks")
    return verified


def alignment_case(mod, case, alignment_root, observations, lock):
    ref = mod.C.load_control(case, "B0")
    gt_path = Path("p2") / BLOCK_C / "INPUTS" / f"timeline_{case[:2]}_Tnone.csv"
    samples_path = Path("p2") / BLOCK_C / case / "SAMPLES.json"
    p2_dir = ARTIFACT / f"separate-rs-final-replay-{case}-39376076166"

    paths = [gt_path, samples_path] + [
        p2_dir / f"{case}_full_{bias}_TRACE.npz" for bias in ["B0", "L2"]
    ]
    opened = {str(path): verify_hash(alignment_root / path, lock[path.name if "timeline" in path.name else path.as_posix()])
              for path in paths}
    ids = ref["pose_id"]
    timeline = pd.read_csv(alignment_root / gt_path).set_index("pose_id", verify_integrity=True)
    timeline = timeline.loc[ids]
    samples = pd.read_json(alignment_root / samples_path).set_index("pose_id", verify_integrity=True).loc[ids]
    rf = observations.loc[(observations.case == case) & (observations.channel == "full")]
    rf = rf.set_index("pose_id", verify_integrity=True).loc[ids]
    for independent in [timeline, samples, rf]:
        exact_ids(ids, independent.index.to_numpy())

    timeline_gt = timeline[["x", "y", "yaw_body_deg"]].to_numpy()
    timeline_gt[:, 2] = np.radians(timeline_gt[:, 2])
    sample_gt = samples[["x", "y", "yaw_body_deg"]].to_numpy()
    sample_gt[:, 2] = np.radians(sample_gt[:, 2])
    truth = ref["truth_scoring_only"][:, :3]
    rf_gt = rf[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
    z = ref["nu"][:, ref["jb"]] + ref["h"][:, ref["jb"]] + ref["mu"][:, ref["jb"]]
    rf_z = rf[["range_m", "s_fp"]].to_numpy()
    checks = {
        "control_gt_max_abs_pose_error": maxdiff(truth, timeline_gt),
        "rf_table_gt_max_abs_pose_error": maxdiff(rf_gt, timeline_gt),
        "rf_samples_gt_max_abs_pose_error": maxdiff(sample_gt, timeline_gt),
        "rf_table_samples_max_abs_pose_error": maxdiff(rf_gt, sample_gt),
        "rf_packet_reconstruction_max_abs_error": maxdiff(z, rf_z),
    }
    for bias, path in zip(["B0", "L2"], paths[2:]):
        b_ref = mod.C.load_control(case, bias)
        exact_ids(b_ref["pose_id"], ids)
        with np.load(alignment_root / path, allow_pickle=False) as p2:
            exact_ids(p2["pose_id"], ids)
            checks[f"RF_GT_max_abs_s_{bias}"] = maxdiff(p2["t_s"], timeline.t_s.to_numpy())
            checks[f"RF_DR_max_abs_s_{bias}"] = maxdiff(p2["t_s"], b_ref["t_s"])
            checks[f"p2_gt_max_abs_pose_error_{bias}"] = maxdiff(p2["truth_scoring_only"], timeline_gt)
    assert max(checks[k] for k in checks if "_abs_s_" in k) <= TIME_TOL_S, checks
    # The RF feature table and SAMPLES preserve six-decimal RF coordinates.
    rounded_checks = ("rf_samples_gt_max_abs_pose_error", "rf_table_gt_max_abs_pose_error")
    assert max(checks[k] for k in rounded_checks) <= 1e-6, checks
    assert max(checks[k] for k in checks if "_abs_s_" not in k and k not in rounded_checks) <= 1e-10, checks
    return {"frames": len(ids), "checks": checks, "sha256": opened}


def replay(mod, data, model, mask=None):
    if mask is None:
        return mod.run(data, "MB", "var", "self", model=model)
    return mod.run(dict(data, acc=mask), "MB", "var", "fixed", model=model)


def assert_score_matches(reference, case, bias, gate, used, score):
    row = reference.loc[(case, bias, "MB_VAR", gate)]
    assert int(row["n_used"]) == used, (case, bias, gate, used)
    for field in ("head_rmse", "xy_rmse_cm"):
        point = float(row[field])
        # B151 exported with %.6g. Compare at its serialization precision.
        tolerance = 0.51 * 10 ** (int(np.floor(np.log10(abs(point)))) - 5)
        assert abs(score[field] - point) <= tolerance, (case, bias, gate, field, score[field], point)


def baseline(mod, data, model, reference, flips_reference, case, bias):
    stationary_mask = data["acc"].copy()
    fixed_x, fixed_p, fixed_log = replay(mod, data, model, stationary_mask)
    self_x, self_p, self_log = replay(mod, data, model)
    fixed_score = mod.scores(data, fixed_x, fixed_p)
    self_score = mod.scores(data, self_x, self_p)
    exact_ids(fixed_log["used"], stationary_mask)
    assert_score_matches(reference, case, bias, "fixed", int(stationary_mask.sum()), fixed_score)
    assert_score_matches(reference, case, bias, "self", int(self_log["used"].sum()), self_score)

    added = np.flatnonzero(self_log["used"] & ~stationary_mask)
    rejected = np.flatnonzero(~self_log["used"] & stationary_mask)
    row = flips_reference.loc[(case, bias, "MB_VAR")]
    assert len(added) == int(row.n_newly_accepted) and len(rejected) == int(row.n_newly_rejected)
    for field, indices in [("newly_acc_t", added), ("newly_rej_t", rejected)]:
        expected = row[field] if pd.notna(row[field]) else ""
        assert ";".join(f"{t:.1f}" for t in data["t"][indices[:40]]) == expected

    # The exact frozen self mask must reproduce the adaptive self trajectory
    # for identical observations and dynamics, even when both types of flip occur.
    frozen_x, frozen_p, frozen_log = replay(mod, data, model, self_log["used"])
    frozen_parity = max(maxdiff(self_x, frozen_x), maxdiff(self_p, frozen_p))
    assert frozen_parity == 0.0
    exact_ids(self_log["used"], frozen_log["used"])

    aligned = maxdiff(data["t"][0] + np.cumsum(data["dt"]), data["t"])
    assert aligned <= TIME_TOL_S
    trace_parity = {}
    if bias in ("B0", "L2"):
        trace = mod.C.load_control(case, bias)
        exact_ids(trace["acc"][:, trace["jb"]], stationary_mask)
        ds, gy, dt = mod.C.controls_from(trace["x"][:, trace["jb"]], trace["prior"][:, trace["jb"]], trace["t_s"])
        trace_parity = {
            "stored_mask_parity": True,
            "recovered_ds_max_abs_m": maxdiff(data["ds"][1:], ds[1:]),
            "recovered_gyro_max_abs_rad": maxdiff(data["gy"][1:], gy[1:]),
            "recovered_dt_max_abs_s": maxdiff(data["dt"][1:], dt[1:]),
            "initial_state_max_abs": maxdiff(data["x0"], trace["prior"][0, trace["jb"]]),
        }
        assert all(v <= 1e-10 for k, v in trace_parity.items() if k != "stored_mask_parity"), trace_parity

    summary = {
        "case": case, "bias": bias, "n_frames": len(data["t"]),
        "n_eval": int(np.count_nonzero(data["t"] >= SCORE_T_MIN)),
        "fixed_used": int(stationary_mask.sum()), "self_used": int(self_log["used"].sum()),
        "new_used": len(added), "new_reject": len(rejected),
        "fixed_deg": fixed_score["head_rmse"], "self_deg": self_score["head_rmse"],
        "fixed_xy_cm": fixed_score["xy_rmse_cm"], "self_xy_cm": self_score["xy_rmse_cm"],
        "frozen_self_max_abs_x_p": frozen_parity,
        "dr_time_max_abs_s": aligned, "trace_parity": trace_parity,
    }
    return data, model, fixed_x, fixed_p, fixed_log, self_x, self_p, added, summary


def one_step(mod, data, model, log, k):
    prior, covariance, innovation = log["xp"][k], log["Pp"][k], log["nu"][k]
    h, jacobian = model.batch(prior[None], data["spec"])
    H = jacobian[0]
    assert maxdiff(h[0], log["hx"][k]) == 0.0
    applied_s = log["S"][k]
    nominal_s = log["HPH"][k] + data["R"][k]
    nominal_s = 0.5 * (nominal_s + nominal_s.T)
    applied_k = np.linalg.solve(applied_s, H @ covariance).T
    delta = applied_k @ innovation
    updated_yaw = mod.wrap(prior[2] + delta[2])
    error = float(np.degrees(mod.wrap(prior[2] - data["gt"][k, 2])))
    correction = float(np.degrees(mod.wrap(updated_yaw - prior[2])))
    new_error = float(np.degrees(mod.wrap(updated_yaw - data["gt"][k, 2])))
    d2 = new_error**2 - error**2
    if abs(error + correction) < 180.0:
        assert np.isclose(d2, 2 * error * correction + correction**2, atol=1e-10, rtol=1e-12)
    return updated_yaw, {
        "case": data["case"], "bias": data["bias"], "frame_idx": int(k), "t_sec": float(data["t"][k]),
        "e_before_deg": error, "a_step_deg": correction, "delta_e2_deg2": float(d2),
        "delta_abs_e_deg": float(abs(new_error) - abs(error)),
        "nis_nom": float(innovation @ np.linalg.solve(nominal_s, innovation)),
        "nis_mbvar": float(log["nis"][k]),
        "std_pol_err": float(abs(innovation[1]) / np.sqrt(nominal_s[1, 1])),
    }


def replay_tail(mod, data, model, mask, first, old_x, old_p):
    if first == 0:
        x, p, log = replay(mod, data, model, mask)
        exact_ids(mask, log["used"])
        return x, p

    # The prefix before the new flip is unchanged. Reuse its posterior at
    # first-1 and suppress that frame's update inside the suffix harness.
    start = first - 1
    suffix = {key: data[key][start:] for key in ("t", "gt", "R", "ds", "gy", "dt", "hg", "rho_true")}
    suffix.update({key: data[key] for key in ("spec", "anchor", "case", "bias")})
    suffix["x0"], suffix["P0"] = old_x[start], old_p[start]
    suffix["z"] = data["z"][start:].copy()
    suffix["z"][0] = np.nan
    suffix["mu"] = {key: value[start:] for key, value in data["mu"].items()}
    suffix_mask = mask[start:].copy()
    suffix_mask[0] = False
    x, p, log = replay(mod, suffix, model, suffix_mask)
    exact_ids(suffix_mask, log["used"])
    return np.concatenate((old_x[:start], x)), np.concatenate((old_p[:start], p))


def prefix_window(prefix, added, baseline_deg, gap_deg):
    """Largest contiguous <=10-flip incremental RMSE increase on the prefix path."""
    if gap_deg <= 0 or len(added) == 0:
        return None
    seq = np.r_[baseline_deg, prefix]
    change, start, stop = max(
        (float(seq[j] - seq[i]), i, j)
        for i in range(len(added)) for j in range(i + 1, min(i + 10, len(added)) + 1)
    )
    return {"start_ordinal": start, "end_ordinal_exclusive": stop,
            "start_frame_idx": int(added[start]), "end_frame_idx": int(added[stop - 1]),
            "rmse_change_deg": change, "share_of_full_self_rmse_delta": change / gap_deg}


def probe(mod, baseline_result):
    data, model, fixed_x, fixed_p, log, self_x, self_p, added, summary = baseline_result
    active = data["acc"].copy()
    x, P = fixed_x, fixed_p
    rows = []
    prefix = []
    for k in added:
        yaw, row = one_step(mod, data, model, log, k)
        active[k] = True
        x, P = replay_tail(mod, data, model, active, k, x, P)
        # A full replay with the first toggle independently checks the suffix
        # harness and the no-propagation injection at that accepted step.
        if len(prefix) == 0:
            x_check, p_check, _ = replay(mod, data, model, active)
            assert maxdiff(x, x_check) == 0.0 and maxdiff(P, p_check) == 0.0
            assert np.isclose(yaw, x[k, 2], atol=1e-12, rtol=0.0)
        score = mod.scores(data, x, P)["head_rmse"]
        prefix.append(score)
        rows.append(dict(row, prefix_H_rmse_deg=score))
    if summary["new_reject"] == 0:
        assert maxdiff(x, self_x) == 0.0 and maxdiff(P, self_p) == 0.0

    step_d2 = np.array([row["delta_e2_deg2"] for row in rows])
    positive = step_d2[step_d2 > 0.0]
    normalized = np.array([row["std_pol_err"] for row in rows])
    direct_mse = float(np.sum(step_d2[data["t"][added] >= SCORE_T_MIN])) / summary["n_eval"]
    all_added_deg = prefix[-1] if prefix else summary["fixed_deg"]
    gap_deg = summary["self_deg"] - summary["fixed_deg"]
    cross = np.flatnonzero(np.asarray(prefix) >= summary["fixed_deg"] + 0.80 * gap_deg)
    first80 = int(cross[0]) if gap_deg > 0 and cross.size else None
    mse_add = all_added_deg**2 - summary["fixed_deg"]**2
    window = prefix_window(prefix, added, summary["fixed_deg"], gap_deg)
    if window is not None:
        start, stop = window["start_ordinal"], window["end_ordinal_exclusive"]
        window["std_pol_err_min"] = float(normalized[start:stop].min())
        window["passes_70pct_criterion"] = window["share_of_full_self_rmse_delta"] >= 0.70
        if window["passes_70pct_criterion"]:
            only_block = data["acc"].copy()
            only_block[added[start:stop]] = True
            xb, pb = replay_tail(mod, data, model, only_block, added[start], fixed_x, fixed_p)
            gain = mod.scores(data, xb, pb)["head_rmse"] - summary["fixed_deg"]
            window["block_alone_rmse_change_deg"] = gain
            window["block_alone_share_of_full_self_rmse_delta"] = gain / gap_deg

    summary.update({
        "step_worse_count": int(positive.size),
        "step_worse_fraction": float(positive.size / len(rows)) if rows else None,
        "top5_of_positive_loss": float(np.sort(positive)[-5:].sum() / positive.sum()) if positive.size else None,
        "sum_step_delta_e2_deg2": float(step_d2.sum()),
        "std_pol_err_q10_q50_q90_q95": np.quantile(normalized, [0.10, 0.50, 0.90, 0.95]).tolist() if rows else None,
        "all_added_prefix_deg": all_added_deg,
        "direct_step_mse_change_deg2_in_eval": direct_mse,
        "all_added_mse_change_deg2": mse_add,
        "all_added_mse_change_minus_local_step_deg2": mse_add - direct_mse,
        "self_minus_all_added_mse_change_deg2": summary["self_deg"]**2 - all_added_deg**2,
        "first_80pct_frames": [int(added[0]), int(added[first80])] if first80 is not None else None,
        "first_80pct_prefix_len": first80 + 1 if first80 is not None else None,
        "best_le10_prefix_window": window,
    })
    return rows, summary


def source_lock(predecessor_lock_path):
    lock = {}
    doc = json.loads(predecessor_lock_path.read_text(encoding="utf-8"))
    for item in doc["files"]:
        filename = Path(item["path"])
        if "execution_33e9849" in filename.parts:
            rel = Path(*filename.parts[filename.parts.index("execution_33e9849") + 1:])
            key = filename.name if "timeline" in filename.name else rel.as_posix()
            lock[key] = item["sha256"]
    return lock


WORKER = {}


def init_worker(root):
    os.environ["REFLECT_ROOT"] = str(root)
    sys.path.insert(0, str(root / "repo" / DIAG / "code"))
    import diag_mbvar as mod

    reference = pd.read_csv(root / "repo" / DIAG / "results/D2_GATE_SCORES.csv")
    reference = reference.set_index(["case", "bias", "arm", "gate"], verify_integrity=True)
    flips = pd.read_csv(root / "repo" / DIAG / "results/D2_GATE_FLIPS.csv")
    flips = flips.set_index(["case", "bias", "arm"], verify_integrity=True)
    WORKER.update(mod=mod, model=mod.C.base_model(), reference=reference, flips=flips)


def baseline_worker(condition):
    mod, model = WORKER["mod"], WORKER["model"]
    case, bias = condition
    data = mod.load(case, bias, model)
    result = baseline(mod, data, model, WORKER["reference"], WORKER["flips"], case, bias)
    log, added = result[4], result[-2]
    route_rows = []
    for k in added:
        _, step = one_step(mod, data, model, log, k)
        route_rows.append({
            "case": case, "bias": bias, "frame_idx": int(k), "t_sec": float(data["t"][k]),
            "delta_e2_deg2": step["delta_e2_deg2"], "nu_s": float(log["nu"][k, 1]),
            "HPH_ss": float(log["HPH"][k, 1, 1]), "std_pol_err_b151": step["std_pol_err"],
        })
    # Model is process-local. The condition's log and any copied states are
    # baseline evidence passed to a prefix worker after all reference gates pass.
    return (result[0], *result[2:]), route_rows


def prefix_worker(result):
    data, *rest = result
    return probe(WORKER["mod"], (data, WORKER["model"], *rest))


def write_route_only_handoff(out, rows):
    records = pd.DataFrame(rows)
    if len(records) != 500 or records.duplicated(["case", "bias", "frame_idx"]).any():
        raise ValueError("Expected 500 unique one-step additions")
    if not np.isfinite(records.select_dtypes(include=np.number)).all().all():
        raise ValueError("Nonfinite one-step handoff")
    for route in ("R2", "R4", "R5"):
        own = records.loc[records["case"].str.startswith(route)].copy()
        assert not own.empty, route
        own.sort_values(["case", "bias", "frame_idx"]).to_csv(out / f"t0_2_handoff_{route}.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reflect-root", type=Path, required=True)
    parser.add_argument("--alignment-root", type=Path, required=True)
    parser.add_argument("--predecessor-lock", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    root = args.reflect_root.resolve()
    alignment_root = args.alignment_root.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = {
        "command": sys.argv, "python": sys.version, "numpy": np.__version__, "pandas": pd.__version__,
        "utc_start": datetime.now(timezone.utc).isoformat(), "question_id": "T0-2",
        "implementer_script_sha256": sha256(Path(__file__)),
        "source_commit_b151": PIN_B151, "source_commit_runtime": PIN_RUNTIME,
        "governance": {"COMMON_CONTRACT.md": "a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb",
                       "ROLE_IMPLEMENTER.md": "2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da"},
    }
    write_json(out / "t0_2_run_start.json", env)

    os.environ["REFLECT_ROOT"] = str(root)
    sys.path.insert(0, str(root / "repo" / DIAG / "code"))
    import diag_mbvar as mod

    hashes = verify_runtime_inputs(root)
    lock_file = args.predecessor_lock.resolve()
    lock = source_lock(lock_file)
    obs_sha = verify_hash(alignment_root / OBS_FILE, lock[OBS_FILE.as_posix()])
    observations = pd.read_csv(alignment_root / OBS_FILE)
    timing = {}
    for case in mod.CASES:
        timing[case] = alignment_case(mod, case, alignment_root, observations, lock)
    timing_doc = {"status": "PASS", "tolerance_s": TIME_TOL_S, "cases": timing,
                  "rf_observations_sha256": obs_sha, "predecessor_lock_sha256": sha256(lock_file),
                  "method": "P2 RF packet pose IDs and joined original observation values, P2 timeline, independent GT route schedule, and preserved CONTROL/DR timestamps."}
    write_json(out / "t0_2_time_alignment.json", timing_doc)
    print("T0-2 independent RF/GT alignment PASS", flush=True)

    conditions = [("R5_aA_m0", "L2")]
    conditions += [(case, bias) for case in reversed(mod.CASES) for bias in mod.BIASES if (case, bias) not in conditions]
    baselines = []
    route_rows = []
    all_rows = []
    summaries = []
    with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=(root,)) as pool:
        for result, own_rows in pool.map(baseline_worker, conditions):
            baselines.append(result)
            route_rows.extend(own_rows)
            summary = result[-1]
            print(f"baseline {summary['case']} {summary['bias']} {summary['fixed_used']}->{summary['self_used']} "
                  f"{summary['fixed_deg']:.6f}->{summary['self_deg']:.6f} deg", flush=True)
        base_rows = [result[-1].copy() for result in baselines]
        assert len(base_rows) == 24 and sum(row["new_used"] for row in base_rows) == 500
        assert sum(row["new_reject"] for row in base_rows) == 16
        assert (base_rows[0]["fixed_used"], base_rows[0]["self_used"], base_rows[0]["new_used"]) == (1350, 1396, 46)
        write_route_only_handoff(out, route_rows)
        write_json(out / "t0_2_repro_audit.json", {
            "status": "PASS", "method": "Exact mask counts/flips/truncated timestamps and stored B0/L2 BASE masks; XY/heading RMSE at pinned CSV precision; frozen self X/P replay equality.",
            "conditions": base_rows, "input_sha256": hashes,
            "route_separated_flip_inputs": {
                f"t0_2_handoff_{route}.csv": sha256(out / f"t0_2_handoff_{route}.csv") for route in ("R2", "R4", "R5")
            },
        })
        print("T0-2 baseline and route-only one-step handoff PASS", flush=True)
        for rows, summary in pool.map(prefix_worker, baselines):
            all_rows.extend(rows)
            summaries.append(summary)
            print(f"prefix {summary['case']} {summary['bias']} n={len(rows)} "
                  f"last={summary['all_added_prefix_deg']:.6f} deg", flush=True)
    frame = pd.DataFrame(all_rows).sort_values(["case", "bias", "frame_idx"], ignore_index=True)
    assert len(frame) == 500 and not frame.duplicated(["case", "bias", "frame_idx"]).any()
    assert np.isfinite(frame.select_dtypes(include=np.number)).all().all()
    frame.to_csv(out / "t0_2_flip_perturbation.csv", index=False)
    write_json(out / "t0_2_flip_summary.json", {
        "status": "COMPUTATION_PASS", "n_new_accepted": 500, "n_new_rejected": 16,
        "nominal_innovation": "Same fixed MB_VAR prior and MB mean. S_nom uses HPH plus original packet R, without added variance.",
        "prefix_threshold_denominator": "Full self minus fixed heading RMSE on original t>=30 s evaluation. R4-A full self includes additional rejected packets.",
        "step_vs_replay": "Direct step MSE is a no-propagation scoring patch at flip frames. Its difference from all-add recursive MSE is a bookkeeping remainder, including interactions. Self-minus-all-add includes effects of additional rejects under their full prefix.",
        "conditions": sorted(summaries, key=lambda row: (row["case"], row["bias"])),
    })
    env.update({"utc_end": datetime.now(timezone.utc).isoformat(), "run_status": "PASS",
                "output_sha256": {path.name: sha256(path) for path in sorted(out.iterdir()) if path.is_file()}})
    write_json(out / "t0_2_run_receipt.json", env)


if __name__ == "__main__":
    main()
