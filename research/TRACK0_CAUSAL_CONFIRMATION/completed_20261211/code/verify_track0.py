#!/usr/bin/env python3
"""Combine Track 0 execution receipts and enforce all three adoption gates."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def gate(ok):
    return "PASS" if ok else "FAIL"


def max_t0_2(time_doc, baseline_rows):
    differences = [
        float(v) for case in time_doc["cases"].values()
        for k, v in case["checks"].items() if "_max_abs_s_" in k
    ]
    for row in baseline_rows:
        for k, v in row.items():
            if ("time" in k or "aligned" in k) and k.endswith("_s") and isinstance(v, (float, int)):
                differences.append(float(v))
    if len(differences) < 24:
        raise ValueError("B151 timestamp evidence is incomplete")
    return max(differences)


def physical_reads(audit, partitions):
    keys = {"R2", "R4", "R5"}
    if set(audit["folds"]) != {f"holdout_{route}" for route in keys}:
        return False
    results = []
    for route in keys:
        fold = audit["folds"][f"holdout_{route}"]
        opens = fold["successful_file_opens"]
        actual = {o["route"] for o in opens}
        results.append(actual == keys - {route} and len(opens) == 2
                       and not fold["holdout_file_opened"] and not fold["blocked_file_opens"])
        for record in opens:
            saved = partitions / f"t0_4_fold_input_{record['route']}.csv"
            with saved.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            path_digest = hashlib.sha256(record["resolved_path"].encode("utf-8")).hexdigest()
            results.append(record["file_sha256"] == digest and record["path_sha256"] == path_digest)
    return all(results)


def verify_t0_3(t3, evidence, results, package):
    def checked_csv(filename, expected_hash):
        path = results / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected_hash
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    expected_points = {"R2_aA_m0": 979, "R2_aA_m45": 979, "R2_aB_m0": 979,
                       "R4_aA_m0": 742, "R4_aB_m0": 742, "R5_aA_m0": 1415, "R5_aB_m0": 1415}
    conditions = {(c, b) for c in expected_points for b in ("B0", "L2")}
    names = {"/".join(c) for c in conditions}
    assert t3["scope"]["conditions"] == 14 and not t3["scope"]["unrun_cases"]
    assert t3["status"] == "PASS" and t3["new_training"] is False
    assert set(t3["reproduction"]) == set(t3["alignment"]) == names
    vec = evidence / "hgb_full_all.csv"
    prov = read_json(evidence / "hgb_vector_provenance.json")
    assert prov == t3["vector_provenance"]
    assert prov["rows"] == sum(expected_points.values()) and not prov["new_training"]
    assert hashlib.sha256(vec.read_bytes()).hexdigest() == prov["vector_sha256"]
    assert hashlib.sha256((package / "code" / "t0_3_hgb_replay.py").read_bytes()).hexdigest() == t3["script_sha256"]

    loop_rows = checked_csv("t0_3_hgb_loop_decomp.csv", t3["output_sha256"])
    by_mode = {(r["case"], r["bias"], r["mode"]): r for r in loop_rows}
    modes = ("L0", "L1", "L2", "L3")
    assert len(loop_rows) == len(by_mode) == 56
    assert set(by_mode) == {(*condition, m) for condition in conditions for m in modes}
    components = checked_csv("t0_3_hgb_components.csv", t3["decomposition"]["components_sha256"])
    assert len(components) == 14 and {(r["case"], r["bias"]) for r in components} == conditions
    trajectory = checked_csv("t0_3_bg_trajectory.csv", t3["decomposition"]["bg_trajectory_sha256"])
    bg_rows = defaultdict(list)
    for row in trajectory:
        values = [float(row[f"{m}_bg_dps"]) for m in modes]
        assert all(math.isfinite(v) for v in values)
        assert abs(float(row["L2_minus_L0_bg_dps"]) - (values[2] - values[0])) < 1e-13
        bg_rows[(row["case"], row["bias"])].append((int(row["pose_id"]), float(row["t_sec"]), values))
    assert set(bg_rows) == conditions

    maxima = Counter()
    directions = defaultdict(Counter)
    h_over_10pct = []
    bg_deltas = {}
    for row in components:
        condition = row["case"], row["bias"]
        key = "/".join(condition)
        source = t3["reproduction"][key]
        assert source["L0_mask_exact"] and source["max_L0_state_error"] < 1e-9 and source["max_L0_cov_error"] < 1e-9
        for mode in ("L0", "L3"):
            error = abs(source[f"{mode}_rerun_deg"] - source[f"{mode}_published_deg"])
            xy_error = source[f"{mode}_xy_m_abs_error"]
            accept_error = source[f"{mode}_accept_fraction_abs_error"]
            assert error < 1e-8 and xy_error < 1e-8 and accept_error < 1e-12
            maxima[f"{mode}_H_rmse_deg"] = max(maxima[f"{mode}_H_rmse_deg"], error)
            maxima[f"{mode}_XY_rmse_m"] = max(maxima[f"{mode}_XY_rmse_m"], xy_error)
            maxima[f"{mode}_accept_fraction"] = max(maxima[f"{mode}_accept_fraction"], accept_error)
        trace = bg_rows[condition]
        assert [r[0] for r in trace] == list(range(expected_points[condition[0]]))
        assert all(b[1] > a[1] for a, b in zip(trace, trace[1:]))
        bg_deltas[key] = max(abs(v[2] - v[0]) for _, _, v in trace)
        rows = [by_mode[(*condition, m)] for m in modes]
        rmses = [float(r["H_rmse_deg"]) for r in rows]
        for i, result in enumerate(rows):
            assert all(math.isfinite(float(result[field])) for field in ("H_rmse_deg", "XY_rmse_cm", "final_bg_dps"))
            assert abs(float(result["final_bg_dps"]) - trace[-1][2][i]) < 1e-13
        assert int(rows[1]["gate_mismatch_cnt"]) == int(rows[2]["gate_mismatch_cnt"]) == 0
        assert int(rows[3]["gate_mismatch_cnt"]) == int(row["added_by_l3"]) + int(row["dropped_by_l3"])
        fields = ("direct_mse_deg2", "closed_loop_mse_deg2", "gate_rerouting_mse_deg2", "net_mse_deg2")
        for field, start, end in zip(fields, (0, 1, 2, 0), (1, 2, 3, 3)):
            value = float(row[field])
            assert abs(value - (rmses[end]**2 - rmses[start]**2)) < 1e-10
            directions[field]["worse" if value > 0 else "better" if value < 0 else "unchanged"] += 1
        l1_mse = float(rows[1]["mean_delta_e2"])
        assert 0 <= float(rows[1]["step_loss_rate"]) <= 1
        assert abs(l1_mse * int(row["accepted_local_frames"]) / int(row["score_frames"]) -
                   float(row["direct_mse_deg2"])) < 1e-10
        if rmses[3] / rmses[0] > 1.1:
            h_over_10pct.append(key)
    return {"status": "PASS", "conditions": 14, "modes": 56,
            "max_historical_errors": dict(maxima), "component_directions": dict(directions),
            "net_over_10pct_worse": sorted(h_over_10pct), "max_abs_L2_minus_L0_bg_dps": bg_deltas,
            "R2_B_B0_modes": {m: by_mode[("R2_aB_m0", "B0", m)] for m in modes},
            "comparison_boundary": "Ordered replay interventions; they are not uniquely identified physical causal contributions."}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    results = args.package / "results"
    evidence = args.package / "evidence"
    t1 = read_json(evidence / "t0_1_receipt.json")
    t2 = read_json(evidence / "t0_2_repro_audit.json")
    t2_times = read_json(evidence / "t0_2_time_alignment.json")
    t3 = read_json(evidence / "t0_3_receipt.json")
    t4 = read_json(evidence / "t0_4_audit.json")
    leakage = read_json(results / "loro_leakage_audit.json")
    t1_r2 = t1["reproduction"]["R2"]
    t2_r5 = next(row for row in t2["conditions"] if (row["case"], row["bias"]) == ("R5_aA_m0", "L2"))
    t3_r2 = t3["reproduction"]["R2_aB_m0/B0"]
    t4_mounts = {case: t4["cases"][case]["score"] for case in ("R2_aA_m0", "R2_aA_m45")}
    n_flips = sum(row["new_used"] for row in t2["conditions"])
    with (results / "t0_2_flip_perturbation.csv").open(encoding="utf-8", newline="") as file:
        flip_rows = list(csv.DictReader(file))
    flip_keys = {(row["case"], row["bias"], row["frame_idx"]) for row in flip_rows}
    t3_check = verify_t0_3(t3, evidence, results, args.package)
    t3_check["R2_B_B0"] = t3_r2
    t3_check["status"] = gate(abs(t3_r2["L0_rerun_deg"] - 1.20) <= 0.005
                              and abs(t3_r2["L3_rerun_deg"] - 2.08) <= 0.005)
    tests = {
        "T0-1": {"status": gate(t1["status"] == "PASS" and abs(t1_r2["final_bg_dps"] - 0.01216) <= 1e-5
                               and t1_r2["cov95_last245"] == 0), "R2_C0": t1_r2},
        "T0-2": {"status": gate(t2["status"] == "PASS" and len(t2["conditions"]) == 24 and n_flips == 500
                               and len(flip_rows) == len(flip_keys) == n_flips
                               and all(math.isfinite(float(row["prefix_H_rmse_deg"])) for row in flip_rows)
                               and (t2_r5["fixed_used"], t2_r5["self_used"], t2_r5["new_used"]) == (1350, 1396, 46)
                               and abs(t2_r5["fixed_deg"] - 4.744) <= 5e-4
                               and abs(t2_r5["self_deg"] - 9.779) <= 5e-4),
                 "R5_A_L2": t2_r5, "new_used": n_flips, "new_reject": sum(r["new_reject"] for r in t2["conditions"])},
        "T0-3": t3_check,
        "T0-4": {"status": gate(t4["status"] == "REPRO_SCORE_AND_ALIGNMENT_PASS"
                               and all(t4_mounts[c]["n"] == 829 and abs(t4_mounts[c]["heading_rmse_deg"] - val) <= 5e-6
                                       for c, val in (("R2_aA_m0", 7.74424), ("R2_aA_m45", 0.72776)))),
                 "R2_A_L2": t4_mounts},
    }
    repro_status = "PASS" if all(v["status"] == "PASS" for v in tests.values()) else (
        "FAIL" if any(v["status"] == "FAIL" for v in tests.values()) else "INCOMPLETE")
    t5_receipt = evidence / "t0_5_receipt.json"
    t5_status = read_json(t5_receipt)["status"] if t5_receipt.is_file() else "OPTIONAL_SEPARATE"
    write_json(args.out / "repro_audit.json", {"status": repro_status, "tasks": tests, "T0-5": t5_status})

    time_max = {
        "T0-1": max(v for row in t1["alignment"].values() for v in row["max_abs_s"].values()),
        "T0-2": max_t0_2(t2_times, t2["conditions"]),
        "T0-3": max(max(v["max_abs_rf_gt_s"], v["max_abs_rf_dr_s"]) for v in t3["alignment"].values()),
        "T0-4": max(offset for row in t4["cases"].values() for offset in (
            *row["max_RF_GT_time_s"].values(),
            row["max_GT_regenerated_DR_time_s"],
            *row["max_RF_regenerated_DR_time_s"].values(),
        )),
    }
    all_aligned = (len(t1["alignment"]) == 3 and len(t2_times["cases"]) == 6 and len(t2["conditions"]) == 24
                   and len(t3["alignment"]) == 14 and len(t4["cases"]) == 7)
    timing = gate(all_aligned and max(time_max.values()) <= 1e-3 and t2_times["status"] == "PASS"
                  and all(0 <= offset <= 1e-3 for offset in time_max.values()))
    write_json(args.out / "time_alignment_audit.json", {"status": timing, "threshold_s": 1e-3,
               "per_task_max_abs_s": time_max, "max_abs_s": max(time_max.values()),
               "scope": "Only loaded archived packets and executed motion inputs, with pose-ID binding and source receipts."})
    loro = (leakage["status"] == "PASS" and leakage["no_holdout_file_opened_by_any_fold"]
            and physical_reads(leakage, evidence / "route_calibration_inputs"))
    valid = repro_status == "PASS" and timing == "PASS" and loro
    print(json.dumps({"reproducibility": repro_status, "time_alignment": timing, "loro_isolation": gate(loro),
                      "required_gates_pass": valid}, indent=2))
    return 0 if valid else 2


if __name__ == "__main__":
    raise SystemExit(main())

