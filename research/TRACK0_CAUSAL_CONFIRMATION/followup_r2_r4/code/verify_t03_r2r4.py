#!/usr/bin/env python3
"""Check and summarize the scoped T0-3 B169 R2/R4 Windows counterfactual replay."""

from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from datetime import datetime, timezone

BASE_CASES = {"R2_aA_m0", "R2_aB_m0", "R2_aA_m45", "R4_aA_m0", "R4_aB_m0"}
BIASES = {"B0", "L2"}
MODES = {"L0", "L1", "L2", "L3"}

def sha(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()

def load_csv(path):
    with path.open(newline="", encoding="utf-8") as src:
        return list(csv.DictReader(src))

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def key(item):
    return item["case"], item["bias"]

def finite(row, ignore):
    for k, v in row.items():
        if k not in ignore:
            assert math.isfinite(float(v)), (k, v, row)

def main():
    run = Path(sys.argv[1])
    src = Path(sys.argv[2])
    out = Path(sys.argv[3])
    receipt_file = run / "t0_3_receipt.json"
    loops_file = run / "t0_3_hgb_loop_decomp.csv"
    effects_file = run / "t0_3_hgb_components.csv"
    receipt = load_json(receipt_file)
    loops = load_csv(loops_file)
    effects = load_csv(effects_file)
    assert receipt["status"] == "PASS" and receipt["new_training"] is False
    assert receipt["parameters_adopted"] is False
    assert receipt["scope"]["routes"] == ["R2", "R4"]
    assert receipt["scope"]["conditions"] == 10
    assert set(receipt["scope"]["cases"]) == BASE_CASES
    assert receipt["scope"]["unrun_cases"] == ["R5_aA_m0", "R5_aB_m0"]
    assert sha(loops_file) == receipt["output_sha256"]
    assert sha(effects_file) == receipt["decomposition"]["components_sha256"]
    assert sha(Path(__file__).with_name("t0_3_hgb_replay_scoped.py")) == receipt["script_sha256"]

    conditions = {(c, b) for c in BASE_CASES for b in BIASES}
    modes = {(*key(row), row["mode"]): row for row in loops}
    assert len(modes) == len(loops) == 40
    assert set(modes) == {(*condition, mode) for condition in conditions for mode in MODES}
    assert len({key(row) for row in effects}) == len(effects) == 10
    assert {key(row) for row in effects} == conditions
    assert set(receipt["alignment"]) == set(receipt["reproduction"]) == {"/".join(c) for c in conditions}

    max_errors = {}
    for arm in ("L0", "L3"):
        max_errors[arm] = {
            "H_rmse_deg": max(abs(v[f"{arm}_rerun_deg"] - v[f"{arm}_published_deg"]) for v in receipt["reproduction"].values()),
            "XY_rmse_m": max(v[f"{arm}_xy_m_abs_error"] for v in receipt["reproduction"].values()),
            "eval_accept_fraction": max(v[f"{arm}_accept_fraction_abs_error"] for v in receipt["reproduction"].values()),
        }
        assert max_errors[arm]["H_rmse_deg"] < 1e-8
        assert max_errors[arm]["XY_rmse_m"] < 1e-8
        assert max_errors[arm]["eval_accept_fraction"] < 1e-12
    assert all(item["L0_mask_exact"] for item in receipt["reproduction"].values())
    max_alignment_s = max(max(v["max_abs_rf_dr_s"], v["max_abs_rf_gt_s"]) for v in receipt["alignment"].values())
    assert max_alignment_s <= 1e-3
    assert all(p["observations_match_raw_RF"] for p in receipt["alignment"].values())

    signs = {}
    headlines = {}
    pair_sums = {}
    components_names = ("direct_mse_deg2", "closed_loop_mse_deg2", "gate_rerouting_mse_deg2")
    for summary in effects:
        finite(summary, {"case", "bias"})
        case, bias = key(summary)
        rows = {m: modes[(case, bias, m)] for m in MODES}
        for m, row in rows.items():
            finite(row, {"case", "bias", "mode"} if m == "L1" else {"case", "bias", "mode", "step_loss_rate", "mean_delta_e2"})
            if m in {"L0", "L1", "L2"}:
                assert int(row["gate_mismatch_cnt"]) == 0
        mses = {mode: float(row["H_rmse_deg"])**2 for mode, row in rows.items()}
        for field, prev, after in zip(components_names, ("L0", "L1", "L2"), ("L1", "L2", "L3")):
            assert abs(float(summary[field]) - (mses[after] - mses[prev])) < 1e-10
        assert abs(float(summary["net_mse_deg2"]) - sum(float(summary[c]) for c in components_names)) < 1e-10
        assert int(summary["added_by_l3"]) + int(summary["dropped_by_l3"]) == int(rows["L3"]["gate_mismatch_cnt"])
        active_ratio = int(summary["accepted_local_frames"]) / int(summary["score_frames"])
        assert abs(float(summary["direct_mse_deg2"]) - float(rows["L1"]["mean_delta_e2"]) * active_ratio) < 1e-10
        condition = "/".join((case, bias))
        signs[condition] = {name: "worse" if float(summary[name]) > 0 else "better" if float(summary[name]) < 0 else "equal"
                            for name in (*components_names, "net_mse_deg2")}
        headlines[condition] = {mode: {k: float(rows[mode][k]) for k in ("H_rmse_deg", "XY_rmse_cm", "final_bg_dps")}
                                for mode in ("L0", "L1", "L2", "L3")}
        pair_sums[condition] = {**{name: float(summary[name]) for name in (*components_names, "net_mse_deg2", "rmse_ratio_l3_l0")},
                               "l1_accepted_mean_delta_e2_deg2": float(rows["L1"]["mean_delta_e2"]),
                               "l1_step_loss_rate": float(rows["L1"]["step_loss_rate"]),
                               "l3_gate_switches_all_frames": int(rows["L3"]["gate_mismatch_cnt"])}

    lineage = {}
    verified = load_json(src / "run02_verify/b169_reproduction_audit.json")
    for case in sorted(BASE_CASES):
        route = case.split("_")[0]
        expected = sorted({"R2", "R4", "R5"} - {route})
        pairs = {}
        for repeat in ("repeat_01", "repeat_02"):
            capture = src / f"run02/{repeat}/{case}_capture.json"
            capture_data = load_json(capture)
            assert capture_data["case"] == case and capture_data["training"]["routes"] == expected
            assert sha(capture) in verified["input_sha256"].values()
            pairs[repeat] = sha(capture)
        lineage[case] = {"train_routes": expected, "capture_sha256": pairs}

    report = {
        "question": "T0-3", "status": "PASS_SCOPED", "evaluation_routes": ["R2", "R4"],
        "replay_scope_conditions": 10, "modes": 40, "closed_14_condition_gate": False,
        "no_new_model_fit": True, "training_lineage": lineage, "adopt_track_A_B_mean_subtraction": False,
        "adoption_reason": "B169's inner held-route fit for each stage still includes R5; held-out route isolation is experiment-specific and does not establish Track A's outer LORO. Restricted effects are descriptive with heterogeneous signs and pre-existing mixed route/bias conditions.",
        "claim_boundary": "Ordered fixed-prior, recursive and gate interventions on preserved traces; terms are path-dependent diagnostics, not unique physical causal shares.",
        "max_historical_baseline_errors": max_errors,
        "time_alignment_max_abs_s": max_alignment_s,
        "count_by_component_and_direction": {component: dict(Counter(v[component] for v in signs.values()))
                                             for component in (*components_names, "net_mse_deg2")},
        "net_H_rmse_strictly_more_than_10pct_worse_conditions": sorted(k for k, v in pair_sums.items() if v["rmse_ratio_l3_l0"] > 1.1),
        "mode_results": headlines, "components": pair_sums,
        "input_sha256": {p.name: sha(p) for p in (receipt_file, effects_file, loops_file)},
        "verification_script_sha256": sha(Path(__file__)),
        "finished_utc": datetime.now(timezone.utc).isoformat(),
    }
    with out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": report["status"], "direction_counts": report["count_by_component_and_direction"],
                      "worse_more_than_10pct": report["net_H_rmse_strictly_more_than_10pct_worse_conditions"]},
                     ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()

