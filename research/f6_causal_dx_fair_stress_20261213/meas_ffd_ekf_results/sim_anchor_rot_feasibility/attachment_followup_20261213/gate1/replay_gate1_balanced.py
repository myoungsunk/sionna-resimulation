"""Post-hoc balanced-yaw and intrinsic-pattern Gate 1 replay."""
import hashlib
import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
BASE = OUT.parents[1]
ROOT = OUT.parents[3]
sys.path.insert(0, str(ROOT))
from anchor_rot_open_loop import D_VAR, LEAKAGE, SEED_HW, _nadir_gate, _power_features, load_cache

REFERENCE = BASE / "exp1_nadir_bD_separation.csv"
CACHE = BASE / "rt_cache"
APPROX_PATTERN_OFFSET_DB = -0.30
MAX_ABS_S = 0.3
KEYS = ["max_depth", "bD_true_db", "align_err_deg"]
ERRORS = (-5, -2, 0, 2, 5)
TRUE_BIASES = (0.5, 1.5, 2.5)
GOVERNANCE = Path("C:/Users/Myoungsun Kim/.codex/research-governance")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    started = datetime.now().astimezone()
    raw = pd.read_csv(REFERENCE, float_precision="round_trip")
    nadir = load_cache(CACHE)["nadir_36"]
    frozen, gate = _nadir_gate(nadir)
    pd.testing.assert_frame_equal(raw, frozen, check_exact=True)
    assert gate["status"] == "FAIL" and gate["assessed_cases"] == 9 and len(frozen) == 30
    by_angle = {(d, a): rows.sort_values("pose_row")
                for (d, a), rows in nadir.groupby(["max_depth", "alpha_deg"])}
    yaw = np.arange(0, 360, 10)
    for rows in by_angle.values():
        np.testing.assert_array_equal(rows.yaw_deg, yaw)
        assert np.all(np.isfinite(rows[["s_ideal", "D_db_ideal"]]))
    clean_zero = by_angle[0, 0]
    noise = np.random.default_rng(SEED_HW).normal(0, np.sqrt(D_VAR / 2), len(yaw))
    coverage = {}
    reports = []
    baseline_difference = 0.
    for error in ERRORS:
        alpha = 90 + error
        clean_rotated = by_angle[0, alpha]
        mask = (np.abs(clean_zero.s_ideal.to_numpy()) < MAX_ABS_S) & (
            np.abs(clean_rotated.s_ideal.to_numpy()) < MAX_ABS_S)
        assert np.any(mask) and np.all(mask == np.roll(mask, 18))
        # The offset is evaluated using the same two clean LoS mount angles at each yaw.
        offset = (clean_zero.D_db_ideal.to_numpy() + clean_rotated.D_db_ideal.to_numpy()) / 2
        coverage[error] = {"n_selected": int(mask.sum()), "yaw_deg": yaw[mask].tolist(),
                           "los_offset_db_median_all_yaw": float(np.median(offset)),
                           "los_offset_db_median_selected_yaw": float(np.median(offset[mask]))}
        for depth in (0, 3):
            for b_true in TRUE_BIASES:
                d_zero = _power_features(by_angle[depth, 0], b_true, LEAKAGE)["D_db"]
                d_rotated = _power_features(by_angle[depth, alpha], b_true, LEAKAGE)["D_db"]
                pair = (d_zero + d_rotated) / 2 + noise
                estimates = {
                    "baseline": float(np.median(pair)),
                    "mask_only": float(np.median(pair[mask])),
                    "scalar_offset_only": float(np.median(pair - APPROX_PATTERN_OFFSET_DB)),
                    "scalar_offset_mask": float(np.median(pair[mask] - APPROX_PATTERN_OFFSET_DB)),
                    "matched_offset_only": float(np.median(pair - offset)),
                    "matched_offset_mask": float(np.median((pair - offset)[mask])),
                }
                saved = raw[(raw.max_depth == depth) & (raw.align_err_deg == error) &
                            (raw.bD_true_db == b_true)].squeeze()
                baseline_difference = max(baseline_difference, abs(estimates["baseline"] - saved.bD_est_db))
                threshold = (0.3 if error == 0 else 0.5) if depth == 3 and abs(error) <= 2 else None
                report = {
                    "max_depth": depth, "bD_true_db": b_true, "align_err_deg": error,
                    "n_yaw_all": len(yaw), "n_yaw_mask": int(mask.sum()), "threshold_db": threshold,
                }
                for arm, estimate in estimates.items():
                    signed = estimate - b_true
                    assert np.isfinite(signed)
                    report[f"{arm}_est_db"] = estimate
                    report[f"{arm}_signed_error_db"] = signed
                    report[f"{arm}_within_frozen_limit"] = abs(signed) <= threshold if threshold else None
                assert report["baseline_within_frozen_limit"] == saved.pass_gate1 or (
                    report["baseline_within_frozen_limit"] is None and pd.isna(saved.pass_gate1))
                reports.append(report)
    assert baseline_difference == 0.
    rows = pd.DataFrame(reports).sort_values(KEYS)
    assessed = rows[rows.threshold_db.notna()]
    assert len(rows) == 30 and len(assessed) == 9 and not rows[KEYS].duplicated().any()
    csv_path = OUT / "GATE1_BALANCED_REPLAY.csv"
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        rows.to_csv(stream, index=False, lineterminator="\n")
    input_paths = [REFERENCE, CACHE / "RT_CACHE_MANIFEST_DYNAMIC.json", CACHE / "frequencies_hz.npy"]
    input_paths.extend(CACHE / "nadir_36" / name for name in ("FEATURES.csv", "POSES.csv", "ALPHAS.json"))
    center_hz = float(np.load(CACHE / "frequencies_hz.npy").mean())
    assert center_hz == 6_500_000_000
    summary = {
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213/GATE1_BALANCED_LOS_FOLLOWUP",
        "role": "IMPLEMENTER",
        "status": "COMPLETE_POST_HOC_DIAGNOSTIC",
        "git_context": "Source files in D:/SLAM_bot; no Git checkout at that root",
        "started_at": started.isoformat(),
        "completed_at": datetime.now().astimezone().isoformat(),
        "cwd": os.getcwd(),
        "command": [sys.executable, "-X", "utf8", str(Path(__file__).resolve())],
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
        "frequency_center_hz": center_hz,
        "paired_noise": {"std_db": float(np.sqrt(D_VAR / 2)), "seed": SEED_HW},
        "leakage_power": LEAKAGE,
        "mask": "Strict abs(s_ideal)<0.3 at both 0 and 90+error degrees in clean LoS, before gain/leakage/noise.",
        "matched_estimator": "Median over selected yaw of measured pair half-sum minus same-yaw clean LoS pair half-sum.",
        "scalar_offset_db_from_request": APPROX_PATTERN_OFFSET_DB,
        "coverage_by_alignment_error": coverage,
        "replay_cases": len(rows), "official_baseline": gate, "baseline_max_difference_db": baseline_difference,
        "assessed_diagnostic_rows": {
            arm: {"within_original_limits": int(assessed[f"{arm}_within_frozen_limit"].sum()),
                  "count": len(assessed),
                  "max_absolute_error_db": float(assessed[f"{arm}_signed_error_db"].abs().max())}
            for arm in estimates
        },
        "input_sha256": {str(p.relative_to(BASE)): digest(p) for p in input_paths},
        "source_sha256": {p.name: digest(p) for p in [Path(__file__), ROOT / "anchor_rot_open_loop.py"]},
        "governance_sha256": {name: digest(GOVERNANCE / name)
                              for name in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md")},
        "output_sha256": {csv_path.name: digest(csv_path)},
        "claim_boundary": "One simulated location and original noise seed; matched LoS reference from the same simulation. No change to the formally assessed result or claim of field calibration.",
    }
    manifest = OUT / "MANIFEST.json"
    with manifest.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    np.testing.assert_array_equal(pd.read_csv(csv_path)[KEYS], rows[KEYS])
    assert json.loads(manifest.read_bytes())["output_sha256"][csv_path.name] == digest(csv_path)
    print(json.dumps(summary["assessed_diagnostic_rows"], indent=2))


if __name__ == "__main__":
    main()
