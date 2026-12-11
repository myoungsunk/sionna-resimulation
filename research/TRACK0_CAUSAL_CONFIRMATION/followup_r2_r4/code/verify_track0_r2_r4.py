#!/usr/bin/env python3
"""Summarize frozen Track 0 checks and the separate T0-3 R2/R4 result."""

import argparse
import hashlib
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--scoped", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    prior = arguments.package / "results"
    scope = arguments.scoped / "results"
    source_files = {
        "previous_reproduction": prior / "repro_audit.json",
        "previous_time_alignment": prior / "time_alignment_audit.json",
        "previous_loro": prior / "loro_leakage_audit.json",
        "previous_track_a_parameters": prior / "track0_to_tracka_params.json",
        "T0-3_R2_R4": scope / "t0_3_r2r4_scope_validation.json",
    }
    documents = {label: read(path) for label, path in source_files.items()}
    original = documents["previous_reproduction"]
    checked = documents["T0-3_R2_R4"]
    past_tasks = {task: original["tasks"][task]["status"] for task in ("T0-1", "T0-2", "T0-4")}
    timing = documents["previous_time_alignment"]
    loro = documents["previous_loro"]
    params = documents["previous_track_a_parameters"]
    status = all(s == "PASS" for s in past_tasks.values())
    status &= (checked["status"] == "PASS_SCOPED"
               and checked["replay_scope_conditions"] == 10 and checked["modes"] == 40
               and checked["evaluation_routes"] == ["R2", "R4"]
               and checked["no_new_model_fit"] and not checked["closed_14_condition_gate"])
    status &= (timing["status"] == "PASS" and checked["time_alignment_max_abs_s"] <= timing["threshold_s"]
               and loro["status"] == "PASS")
    status &= (not checked["adopt_track_A_B_mean_subtraction"]
               and all(params[f"holdout_{route}"]["use_mean_sub"] is None for route in ("R2", "R4", "R5")))

    summary = {
        "status": "PASS_SCOPED" if status else "FAIL",
        "scope": "T0-3 replay of 10 R2/R4 evaluation conditions. Reused original T0-1, T0-2 and T0-4 receipts.",
        "T0-3": {
            "conditions": checked["replay_scope_conditions"], "modes": checked["modes"],
            "evaluation_routes": checked["evaluation_routes"], "excluded_evaluation_route": "R5",
            "training_routes_by_case": {case: value["train_routes"] for case, value in checked["training_lineage"].items()},
            "max_historical_baseline_errors": checked["max_historical_baseline_errors"],
            "effect_directions": checked["count_by_component_and_direction"],
            "net_over_10pct_worse": checked["net_H_rmse_strictly_more_than_10pct_worse_conditions"],
        },
        "previous_task_gates": past_tasks,
        "max_abs_scoped_time_difference_s": checked["time_alignment_max_abs_s"],
        "previous_LORO_gate": loro["status"],
        "full_track0_adoption_gate": original["status"],
        "use_mean_sub": None,
        "parameter_scope": "R2/R4 counterfactuals are diagnostics. Original HGB donor training is not nested under the outer Track A folds.",
        "input_sha256": {key: sha(value) for key, value in source_files.items()},
    }
    with arguments.out.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(summary["status"])
    return 0 if status else 2


if __name__ == "__main__":
    raise SystemExit(main())

