#!/usr/bin/env python3
"""Combine Track 0 execution receipts and enforce all three adoption gates."""

import argparse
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
    with (results / "t0_3_hgb_loop_decomp.csv").open(encoding="utf-8", newline="") as file:
        loop_rows = list(csv.DictReader(file))
    l0_ok = len(t3["reproduction"]) == 14 and abs(t3_r2["L0_rerun_deg"] - 1.20) <= 0.005
    l3_executed = t3["status"] == "PASS" and "L3_rerun_deg" in t3_r2
    t3_status = ("INCOMPLETE" if not l3_executed else
                 gate(abs(t3_r2["L3_rerun_deg"] - 2.08) <= 0.005 and len(loop_rows) == 56))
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
        "T0-3": {"status": t3_status if l0_ok else "FAIL", "R2_B_B0": t3_r2, "L0_14_conditions_pass": l0_ok,
                 "L1_L3_run_with_original_hgb": l3_executed},
        "T0-4": {"status": gate(t4["status"] == "REPRO_SCORE_AND_ALIGNMENT_PASS"
                               and all(t4_mounts[c]["n"] == 829 and abs(t4_mounts[c]["heading_rmse_deg"] - val) <= 5e-6
                                       for c, val in (("R2_aA_m0", 7.74424), ("R2_aA_m45", 0.72776)))),
                 "R2_A_L2": t4_mounts},
    }
    repro_status = "PASS" if all(v["status"] == "PASS" for v in tests.values()) else (
        "FAIL" if any(v["status"] == "FAIL" for v in tests.values()) else "INCOMPLETE")
    write_json(args.out / "repro_audit.json", {"status": repro_status, "tasks": tests, "T0-5": "OPTIONAL_NOT_RUN"})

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
                      "adopted": valid}, indent=2))
    return 0 if valid else 2


if __name__ == "__main__":
    raise SystemExit(main())

