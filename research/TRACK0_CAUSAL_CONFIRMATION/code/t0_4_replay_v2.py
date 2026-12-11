"""T0-4 diagnostic replay on the archived B213 RF observations and frozen LUT."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import sys
import zipfile

import numpy as np
from scipy import __version__ as scipy_version
from scipy.stats import spearmanr

PIN = "87f980e18fbdb231642833770b162c20c61a76f0"
P0 = "research/EKF3_INDEPENDENT_20261013/P0_INPUT_MANIFEST.json"
N2 = "research/R5_N0_N3_20261015"
EPS_J = 1e-6
EXPECTED = {"R2_aA_m0": 7.74424, "R2_aA_m45": 0.72776}
EXPECTED_FRAME_COUNT = 829
EXPECTED_CASES = {
    "R2_aA_m0", "R2_aA_m45", "R2_aB_m0", "R4_aA_m0",
    "R4_aB_m0", "R5_aA_m0", "R5_aB_m0",
}
MISSING_MOUNT_45 = ["R2_aB_m45", "R4_aA_m45", "R4_aB_m45", "R5_aA_m45", "R5_aB_m45"]
GOVERNANCE = {
    "COMMON_CONTRACT.md": "a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb",
    "ROLE_IMPLEMENTER.md": "2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da",
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def csv_dump(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def verify_sources(root, locked):
    unlocked = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py")
    } - locked.keys()
    check(not unlocked, f"unlocked executable source: {sorted(unlocked)}")
    for rel, expected in locked.items():
        data = (root / rel).read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        check(blob == expected, f"pinned Git blob mismatch: {rel}")


def read_timeline(root, route, manifest):
    asset = next(x for x in manifest["assets"] if x["path"].endswith(f"/timeline_{route}_Tnone.csv"))
    path = root / asset["path"]
    check(sha(path) == asset["sha256"], f"{route}: timeline SHA-256 mismatch")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    time = np.array([float(r["t_s"]) for r in rows])
    pose_id = np.array([int(r["pose_id"]) for r in rows])
    truth = np.array([[float(r["x"]), float(r["y"]), math.radians(float(r["yaw_body_deg"]))] for r in rows])
    check(len(np.unique(pose_id)) == len(pose_id) and np.all(np.diff(time) > 0), f"{route}: timeline keys")
    return time, pose_id, truth, {"path": str(path), "sha256": asset["sha256"]}


def read_archived_observations(zip_file, entries, case, channel):
    entry = entries[(case, channel)]
    data = zip_file.read("P2_OUT/" + entry["trace_file"])
    digest = hashlib.sha256(data).hexdigest()
    check(digest == entry["trace_sha256"], f"{case}/{channel}: trace SHA-256 mismatch")
    with np.load(io.BytesIO(data), allow_pickle=False) as trace:
        keys = ("t_s", "pose_id", "truth_for_offline_scoring_only", "z_s", "z_r_m", "detected")
        arrays = {k: trace[k] for k in keys}
    check(np.isfinite(arrays["z_s"]).all() and np.isfinite(arrays["z_r_m"]).all(), f"{case}/{channel}: nonfinite RF")
    check(np.all(arrays["detected"]), f"{case}/{channel}: missing RF observation")
    return arrays, digest


def replay_record_gains(n2, t, controls, x0, obs, case, lut, common_mask):
    from core import gaussian_update
    from p3_rf_adapter4 import R0
    from r2_bias_replay import BIAS_PRIOR_STD, INITIAL_POSE_STD, predict_one

    x = np.r_[x0, 0.0]
    P = np.diag([*(INITIAL_POSE_STD**2), BIAS_PRIOR_STD**2])
    estimate = np.empty((len(t), 4))
    cov = np.empty((len(t), 4, 4))
    gain = np.zeros(len(t))
    for k in range(len(t)):
        if k:
            x, P = predict_one(x, P, controls["ds_odom"][k], controls["dtheta_gyro"][k], controls["dt_s"][k])
        if common_mask[k]:
            x, P, diag = gaussian_update(x, P, obs[k], lambda q: lut.model(q, case), R0)
            gain[k] = diag["K"][2, 1]
        estimate[k], cov[k] = x, P
    reference = n2.simulate(np, t, controls, x0, obs, case, lut, "J4", "recursive", "common", common_mask=common_mask)
    state_diff = float(np.max(np.abs(estimate - reference["estimate"])))
    cov_diff = float(np.max(np.abs(cov - reference["covariance"])))
    check(max(state_diff, cov_diff) <= 1e-12, f"{case['id']}: gain instrumentation changed the trajectory")
    check(np.array_equal(common_mask, reference["accepted"]), f"{case['id']}: gain instrumentation changed the mask")
    return reference, gain, {"state_max_abs": state_diff, "cov_max_abs": cov_diff, "mask_mismatches": 0}


def truth_sensitivity(lut, case, truth):
    obs = np.empty(len(truth))
    jac = np.empty(len(truth))
    finite_difference_error = np.empty(len(truth))
    central_crosses_knot = np.zeros(len(truth), dtype=bool)
    h_rad = 1e-5
    for k, pose in enumerate(truth):
        prediction, H = lut.model(pose, case)
        obs[k] = prediction[1]
        jac[k] = H[1, 2]
        dx, dy = pose[:2] - np.array(case["anchor"][:2])
        phi = (np.degrees(np.arctan2(-dy, -dx)) - np.degrees(pose[2]) - case["mount_deg"] + 180.0) % 360.0
        cell = phi % lut.dp
        h_deg = np.degrees(h_rad)
        crossing = min(cell, lut.dp - cell) <= h_deg
        central_crosses_knot[k] = crossing
        offset = np.array([0.0, 0.0, h_rad])
        if crossing:
            # Positive yaw decreases the receive azimuth. Use the side in the current LUT cell.
            offset *= -1.0 if cell <= h_deg else 1.0
            finite_diff = (lut.model(pose + offset, case)[0][1] - obs[k]) / offset[2]
        else:
            finite_diff = (lut.model(pose + offset, case)[0][1] - lut.model(pose - offset, case)[0][1]) / (2.0 * h_rad)
        finite_difference_error[k] = abs(finite_diff - jac[k])
    check(np.isfinite(jac).all(), f"{case['id']}: nonfinite Jacobian")
    check(float(finite_difference_error.max()) <= 1e-7, f"{case['id']}: LUT Jacobian FD mismatch")
    largest = np.argsort(finite_difference_error)[-3:][::-1]
    return obs, jac, {
        "frames": len(truth),
        "central_step_rad": h_rad,
        "one_sided_lut_knot_frames": int(central_crosses_knot.sum()),
        "max_abs_error_s_per_rad": float(finite_difference_error.max()),
        "largest_error_frames": [{"frame": int(k), "abs_error": float(finite_difference_error[k])} for k in largest],
        "nonfinite_jacobian_frames": int((~np.isfinite(jac)).sum()),
    }


def rms(v):
    return float(np.sqrt(np.mean(v**2)))


def describe_case(jac_abs, signed_ds, proj, kalman, err):
    q = np.quantile(jac_abs, np.linspace(0, 1, 11))
    # Equal Jacobian values keep the same bin, even when that leaves some bins empty.
    decile = np.searchsorted(q[1:-1], jac_abs, side="left") + 1
    bins = []
    for d in range(1, 11):
        use = decile == d
        bins.append({
            "decile": d, "n": int(use.sum()), "lower_s_per_rad": float(q[d - 1]), "upper_s_per_rad": float(q[d]),
            "mean_projected_deg": float(proj[use].mean()) if np.any(use) else None,
            "mean_heading_error_deg": float(err[use].mean()) if np.any(use) else None,
            "projected_over_3_share": float((proj[use] > 3.0).mean()) if np.any(use) else None,
        })
    # Adjacent bin changes are descriptive and depend on decile boundary placement.
    nonempty = [b for b in reversed(bins) if b["n"]]
    first_over = next((b for b in nonempty if b["mean_projected_deg"] > 3.0), None)
    jumps = [
        {"from_higher_J_decile": a["decile"], "to_lower_J_decile": b["decile"],
         "border_s_per_rad": a["lower_s_per_rad"],
         "increase_in_actual_error_deg": b["mean_heading_error_deg"] - a["mean_heading_error_deg"]}
        for a, b in zip(nonempty, nonempty[1:])
    ]
    largest_jump = max(jumps, key=lambda x: x["increase_in_actual_error_deg"], default=None)
    first_over_is_interior = first_over is not None and first_over is not nonempty[0]
    summary = {
        "abs_delta_s": {"median": float(np.median(np.abs(signed_ds))),
                        "q90": float(np.quantile(np.abs(signed_ds), 0.90)),
                        "q95": float(np.quantile(np.abs(signed_ds), 0.95)), "rms": rms(signed_ds)},
        "abs_J_theta_s_per_rad": {"min": float(jac_abs.min()), "q05": float(np.quantile(jac_abs, 0.05)),
                                  "q10": float(q[1]), "q20": float(q[2])},
        "projected_deg": {"median": float(np.median(proj)), "rms": rms(proj), "q95": float(np.quantile(proj, 0.95))},
        "kalman_deg": {"rms": rms(kalman), "q95": float(np.quantile(kalman, 0.95))},
        "actual_heading_rmse_deg": rms(err),
        "J_floor_rows": int((jac_abs <= EPS_J).sum()),
        "spearman_descriptive": {},
        "J_deciles": bins,
        "first_mean_projection_gt_3_deg_high_to_low": first_over,
        "interior_projection_threshold_crossing": first_over_is_interior,
        "largest_adjacent_actual_heading_error_increase_toward_lower_J": largest_jump,
    }
    for name, metric in (("abs_delta_s", abs(signed_ds)), ("inverse_abs_J", 1 / np.maximum(jac_abs, EPS_J)),
                         ("projected_error", proj), ("applied_K_times_delta_s", kalman)):
        summary["spearman_descriptive"][name] = float(spearmanr(metric, err).statistic)
    return decile, summary


def crossed_projection(primary):
    grid = {}
    for s_mount in (0, 45):
        for j_mount in (0, 45):
            ds = primary[s_mount][0]
            jac = primary[j_mount][1]
            grid[s_mount, j_mount] = rms(np.degrees(ds / np.maximum(jac, EPS_J))) ** 2
    a, b, c, d = (grid[k] for k in ((0, 0), (0, 45), (45, 0), (45, 45)))
    s_factor = ((a - c) + (b - d)) / 2.0
    j_factor = ((a - b) + (c - d)) / 2.0
    check(np.isclose(s_factor + j_factor, a - d, rtol=1e-12), "crossed projection MSE closure")
    return {
        "mse_deg2": {f"delta_mount_{s}_J_mount_{j}": g for (s, j), g in grid.items()},
        "factor_averaged_MSE_difference_deg2": {"delta_s": s_factor, "inverse_J": j_factor,
                                                "total_observed_projection_change": a - d},
        "interpretation": "Pose-matched two-factor arithmetic on projected error only. Does not allocate recursive EKF MSE.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pinned", type=Path, required=True)
    parser.add_argument("--blob-lock", type=Path, required=True)
    parser.add_argument("--rf", type=Path, required=True)
    parser.add_argument("--timeline-root", type=Path, required=True)
    parser.add_argument("--r2-reference-zip", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    locked = json.loads(args.blob_lock.read_text(encoding="utf-8-sig"))
    verify_sources(args.pinned, locked)
    sys.path.insert(0, str((args.pinned / N2).resolve()))
    import n2_factorial as n2
    from contextlib import nullcontext

    n2.setup()
    from p3_rf_adapter4 import FrozenLut
    from r2_bias_replay import build_positive_bias_controls

    lut = FrozenLut(args.pinned)
    manifest = json.loads((args.pinned / P0).read_text(encoding="utf-8"))
    cases = {x["id"]: x for x in manifest["cases"]}
    check(set(cases) == EXPECTED_CASES, "frozen seven-case contract mismatch")
    timelines = {route: read_timeline(args.timeline_root, route, manifest) for route in ("R2", "R4", "R5")}
    metadata = {}
    arguments = []
    refs = n2.verified_zip(args.r2_reference_zip, n2.R2_SHA) if args.r2_reference_zip else nullcontext()
    with n2.verified_zip(args.rf, n2.RF_SHA) as z, refs as r2_zip:
        archive = json.loads(z.read("P2_OUT/P2_ONE_STEP_SUMMARY.json"))
        entries = {(x["case"], x["channel"]): x for x in archive["per_case"]}
        check(len(entries) == 2 * len(cases) == len(archive["per_case"]), "P2 archive cohort mismatch")
        for case_id, case in cases.items():
            route = case["route"]
            t, pose_id, truth, gt = timelines[route]
            rf = {}
            hashes = {}
            max_rf_gt_delta = {}
            for channel in ("los", "full"):
                rf[channel], hashes[channel] = read_archived_observations(z, entries, case_id, channel)
                rf_trace = rf[channel]
                check(np.array_equal(rf_trace["pose_id"], pose_id), f"{case_id}/{channel}: RF pose_id mismatch")
                check(np.array_equal(rf_trace["truth_for_offline_scoring_only"], truth), f"{case_id}/{channel}: RF GT binding")
                delta = float(np.max(np.abs(rf_trace["t_s"] - t)))
                check(delta <= 1e-3, f"{case_id}/{channel}: RF/GT alignment {delta}s")
                max_rf_gt_delta[channel] = delta
            controls, x0 = build_positive_bias_controls(t, truth, "L2", seed=0)
            max_gt_dr = float(np.max(np.abs(t - controls["t_s"])))
            max_rf_dr = {
                channel: float(np.max(np.abs(rf[channel]["t_s"] - controls["t_s"])))
                for channel in ("los", "full")
            }
            check(max_gt_dr <= 1e-3 and max(max_rf_dr.values()) <= 1e-3, f"{case_id}: replay input alignment")
            e00 = np.column_stack((rf["los"]["z_r_m"], rf["los"]["z_s"]))
            native = n2.simulate(np, t, controls, x0, e00, case, lut, "J4", "recursive", "natural")
            e01 = np.column_stack((rf["los"]["z_r_m"], rf["full"]["z_s"]))
            e11 = np.column_stack((rf["full"]["z_r_m"], rf["full"]["z_s"]))
            natural = n2.simulate(np, t, controls, x0, e11, case, lut, "J4", "recursive", "natural")
            common_mask = natural["accepted"]
            e11_fixed = n2.simulate(np, t, controls, x0, e11, case, lut, "J4", "recursive", "common", common_mask=common_mask)
            fixed_parity = {
                "state_max_abs": float(np.max(np.abs(e11_fixed["estimate"] - natural["estimate"]))),
                "cov_max_abs": float(np.max(np.abs(e11_fixed["covariance"] - natural["covariance"]))),
                "mask_mismatches": int((e11_fixed["accepted"] != common_mask).sum()),
            }
            check(max(fixed_parity.values()) <= 1e-10, f"{case_id}: E11 fixed/self parity")
            archived_e11 = None
            if r2_zip and case_id in EXPECTED:
                ref_name = f"{case_id}_full_L2_seed0_recursive.npz"
                with np.load(io.BytesIO(r2_zip.read(n2.member(r2_zip, ref_name))), allow_pickle=False) as ref:
                    j = ref["names"].tolist().index("J4")
                    difference = natural["estimate"] - ref["estimate"][:, j, :]
                    difference[:, 2] = n2._anglewrap(difference[:, 2])
                    archived_e11 = {
                        "state_max_abs": float(np.max(np.abs(difference))),
                        "cov_max_abs": float(np.max(np.abs(natural["covariance"] - ref["covariance"][:, j]))),
                        "mask_mismatches": int((common_mask != (ref["status"][:, j] == "APPLIED")).sum()),
                    }
                    check(archived_e11["mask_mismatches"] == 0 and max(archived_e11.values()) <= 1e-6,
                          f"{case_id}: archived E11 parity")
            replay, gain, instrumented = replay_record_gains(n2, t, controls, x0, e01, case, lut, common_mask)
            score = n2.score(np, t, truth, 0.20, replay)
            if case_id in EXPECTED:
                check(score["n"] == EXPECTED_FRAME_COUNT and abs(score["heading_rmse_deg"] - EXPECTED[case_id]) <= 5e-6,
                      f"{case_id}: B213 baseline score differs: {score}")
            metadata[case_id] = {
                "score": score, "all_frames": len(t), "E11_common_acceptances": int(common_mask.sum()),
                "E00_native_LoS_acceptances_eval": int(native["accepted"][t >= 30.0].sum()),
                "E11_natural_fixed_parity": fixed_parity, "E11_original_archive_parity": archived_e11,
                "E01_gain_trace_parity": instrumented, "gt_input": gt, "trace_sha256": hashes,
                "max_RF_GT_time_s": max_rf_gt_delta, "max_GT_regenerated_DR_time_s": max_gt_dr,
                "max_RF_regenerated_DR_time_s": max_rf_dr,
            }
            arguments.append((case_id, case, t, pose_id, truth, rf, gain, replay, native["accepted"]))

    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    folds = {route: [] for route in timelines}
    primary = {}
    for case_id, case, t, pose_id, truth, rf, gain, replay, native_mask in arguments:
        keep = t >= 30.0
        model_s, jac, derivative_check = truth_sensitivity(lut, case, truth)
        ds = rf["full"]["z_s"] - rf["los"]["z_s"]
        j_abs = np.abs(jac)
        projected_deg = np.degrees(abs(ds) / np.maximum(j_abs, EPS_J))
        kalman_deg = np.degrees(abs(gain * ds))
        err = np.abs(np.degrees(n2._anglewrap(replay["estimate"][:, 2] - truth[:, 2])))
        decile, summary = describe_case(j_abs[keep], ds[keep], projected_deg[keep], kalman_deg[keep], err[keep])
        metadata[case_id].update({"classified_metrics": summary, "Jacobian_check": derivative_check})
        mount = int(case["mount_deg"])
        if case_id in EXPECTED:
            primary[mount] = (ds[keep], j_abs[keep], t[keep], pose_id[keep])
        for i, dec in zip(np.flatnonzero(keep), decile):
            row = {
                "case": case_id, "mount_deg": mount, "frame_idx": int(i), "t_sec": float(t[i]),
                "abs_delta_s": float(abs(ds[i])), "abs_J_theta": float(j_abs[i]),
                "proj_err_deg": float(projected_deg[i]), "kalman_err_deg": float(kalman_deg[i]),
                "actual_H_err_deg": float(err[i]), "J_decile": int(dec),
            }
            rows.append(row)
            folds[case["route"]].append({
                **row, "pose_id": int(pose_id[i]), "signed_delta_s": float(ds[i]),
                "s_model_at_truth": float(model_s[i]),
                "native_los_residual_s": float(rf["los"]["z_s"][i] - model_s[i]),
                "full_residual_s": float(rf["full"]["z_s"][i] - model_s[i]),
                "accepted_common_E11": bool(replay["accepted"][i]),
                "accepted_native_los_J4": bool(native_mask[i]),
            })
    check(np.array_equal(primary[0][2], primary[45][2]) and np.array_equal(primary[0][3], primary[45][3]),
          "primary mounts cannot be crossed by pose and time")
    csv_path = args.out / "t0_4_jacobian_singularity.csv"
    csv_dump(csv_path, rows)
    for route, subset in folds.items():
        csv_dump(args.out / f"t0_4_fold_input_{route}.csv", subset)
    primary_ratio = {}
    for field in ("abs_delta_s", "projected_deg", "kalman_deg"):
        a = metadata["R2_aA_m0"]["classified_metrics"][field]["rms"]
        b = metadata["R2_aA_m45"]["classified_metrics"][field]["rms"]
        primary_ratio[field] = a / b
    for key, value in metadata.items():
        check(sum(row["case"] == key for row in rows) == value["score"]["n"], f"{key}: output cohort mismatch")
    audit = {
        "stage": "T0-4", "role": "IMPLEMENTER", "source_commit": PIN, "source_blobs": locked,
        "governance_sha256": GOVERNANCE, "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy_version,
        "start_utc": started, "finish_utc": datetime.now(timezone.utc).isoformat(), "argv": sys.argv,
        "status": "REPRO_SCORE_AND_ALIGNMENT_PASS", "score_printed_precision_abs_tolerance_deg": 5e-6,
        "expected_H_rmse_deg": EXPECTED, "archived_R2_E11_reference_checked": args.r2_reference_zip is not None,
        "archive_expected_R2_E11_sha256": n2.R2_SHA, "archive_rf": str(args.rf), "archive_rf_sha256": n2.RF_SHA,
        "outputs_sha256": {p.name: sha(p) for p in args.out.glob("*.csv")},
        "rows": len(rows), "frame_idx_base": 0, "jacobian_units": "s per radian", "jacobian_denominator_floor": EPS_J,
        "coverage": "B213 primary R2-A m0/m45; L2 seed 0 extension on five other archived P0 m0 cases.",
        "missing_mount_45": MISSING_MOUNT_45,
        "native_LoS_acceptance_definition": "E00 with its own natural J4 gate on the archived LoS range and s.",
        "implementation_sha256": sha(Path(__file__)),
        "gain_definition": "E01 recursive J4 prior and common E11 gate; applied K_theta,s is zero when gate rejects.",
        "time_alignment_basis": "Archive RF pose_id and time checked against separate hashed original GT timeline; DR controls deterministically regenerated with pinned Sensor-v2 on verified timeline.",
        "diagnostic_limits": "Jacobian ratios represent a local single-channel inverse. Correlations and crossed proxy factors cannot establish the full nonlinear EKF or wall-reflection mechanism.",
        "cases": metadata, "primary_rms_ratio_mount0_over_mount45": primary_ratio,
        "primary_crossed_projection": crossed_projection(primary),
    }
    json_dump(args.out / "t0_4_audit.json", audit)
    print(json.dumps({"status": audit["status"], "rows": len(rows), "primary": {
        case: metadata[case]["score"]["heading_rmse_deg"] for case in EXPECTED}, "ratios": primary_ratio}))


if __name__ == "__main__":
    main()

