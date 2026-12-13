"""Replay the frozen nadir Gate 1 estimator with one factor changed at a time."""
import hashlib
import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from anchor_rot_open_loop import D_VAR, LEAKAGE, SEED_HW, _nadir_gate, _power_features, load_cache

OUT = Path(__file__).resolve().parent
BASE = OUT.parent
CACHE = BASE / "rt_cache"
NADIR = CACHE / "nadir_36"
GOVERNANCE = Path("C:/Users/Myoungsun Kim/.codex/research-governance")
N_NOISE_DRAWS = 40000
NOISE_CHECK_SEED = 2026121301


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    nadir = load_cache(CACHE)["nadir_36"]
    expected_yaw = np.arange(0, 360, 10)
    reference, rule = _nadir_gate(nadir)
    saved = pd.read_csv(BASE / "exp1_nadir_bD_separation.csv", float_precision="round_trip")
    keys = ["max_depth", "bD_true_db", "align_err_deg"]
    values = ["bD_est_db", "abs_err_db", "yaw_std_db"]
    pd.testing.assert_frame_equal(reference[keys], saved[keys], check_dtype=False)
    np.testing.assert_allclose(reference[values], saved[values], atol=1e-12, rtol=0)
    assert np.array_equal(reference.pass_gate1.fillna(-1), saved.pass_gate1.fillna(-1))
    assert rule["status"] == "FAIL"
    noise_std = np.sqrt(D_VAR / 2)
    fixed_noise = np.random.default_rng(SEED_HW).normal(0, noise_std, len(expected_yaw))
    draws = np.random.default_rng(NOISE_CHECK_SEED).normal(0, noise_std, (N_NOISE_DRAWS, len(expected_yaw)))
    cases, per_yaw = [], pd.DataFrame({"yaw_deg": expected_yaw})
    identity_check_max = 0.0
    frozen_factorial_max = 0.0
    for depth in (0, 3):
        angles = [nadir[(nadir.max_depth == depth) & (nadir.alpha_deg == angle)].sort_values("pose_row")
                  for angle in (0, 90)]
        for angle in angles:
            np.testing.assert_array_equal(angle.yaw_deg, expected_yaw)
            assert np.isfinite(angle.D_db_ideal).all()
        raw_d = np.stack([angle.D_db_ideal.to_numpy() for angle in angles])
        pair_raw = raw_d.mean(axis=0)
        per_yaw[f"depth{depth}_d0_db"] = raw_d[0]
        per_yaw[f"depth{depth}_d90_db"] = raw_d[1]
        per_yaw[f"depth{depth}_paired_half_sum_db"] = pair_raw

        for bias in (0.5, 1.5, 2.5):
            for leakage in (0.0, LEAKAGE):
                replay = np.stack([_power_features(angle, bias, leakage)["D_db"] for angle in angles])
                ratio = np.power(10.0, (raw_d + bias) / 10.0)
                d_independent = 10.0 * np.log10((ratio + leakage) / (1.0 + leakage * ratio))
                delta = float(np.max(np.abs(d_independent - replay)))
                identity_check_max = max(identity_check_max, delta)
                assert delta < 1e-12
                paired = replay.mean(axis=0)
                monte_carlo = np.median(paired + draws, axis=1) - bias
                lo, median, hi = np.quantile(monte_carlo, [0.025, 0.5, 0.975])
                for fixed in (False, True):
                    per_case = paired + fixed_noise if fixed else paired
                    estimate = float(np.median(per_case))
                    if leakage and fixed:
                        old = saved[(saved.max_depth == depth) & (saved.bD_true_db == bias)
                                    & (saved.align_err_deg == 0)]
                        assert len(old) == 1
                        frozen_factorial_max = max(frozen_factorial_max, abs(estimate - old.bD_est_db.iloc[0]))
                    cases.append({
                        "max_depth": depth, "bD_true_db": bias, "leakage_power_fraction": leakage,
                        "fixed_packet_noise": fixed, "n_yaw": len(expected_yaw), "bD_est_db": estimate,
                        "signed_error_db": estimate - bias, "yaw_rms_error_db": np.sqrt(np.mean((per_case - bias)**2)),
                        "noise_redraw_median_error_db": median if fixed else None,
                        "noise_redraw_q025_error_db": lo if fixed else None,
                        "noise_redraw_q975_error_db": hi if fixed else None,
                        "noise_redraw_frac_within_0p30": np.mean(abs(monte_carlo) <= 0.30) if fixed else None,
                    })
    assert len(cases) == 24 and frozen_factorial_max < 1e-12
    cases = pd.DataFrame(cases).sort_values(["bD_true_db", "max_depth", "leakage_power_fraction",
                                            "fixed_packet_noise"])
    assert not cases[["max_depth", "bD_true_db", "leakage_power_fraction", "fixed_packet_noise"]].duplicated().any()
    products = {"factorial.csv": cases, "ideal_yaw_pairs.csv": per_yaw}
    for filename, frame in products.items():
        with (OUT / filename).open("x", encoding="utf-8", newline="") as stream:
            frame.to_csv(stream, index=False, lineterminator="\n")
    evidence = {
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213/GATE1_ZERO_ALIGNMENT",
        "role": "IMPLEMENTER",
        "recorded_at": datetime.now().astimezone().isoformat(),
        "command": [sys.executable, "-X", "utf8", str(Path(__file__).resolve())],
        "cwd": os.getcwd(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
        "cache": {"frequency_center_hz": float(np.load(CACHE / "frequencies_hz.npy").mean()),
                  "absolute_mount_angles_deg": [0, 90], "relative_alignment_error_deg": 0,
                  "n_yaw": len(expected_yaw), "power_detector": "frozen 3-tap / TX0_swapped"},
        "fixed_noise": {"seed": SEED_HW, "sd_db": noise_std},
        "noise_sensitivity_only": {"redraws": N_NOISE_DRAWS, "seed": NOISE_CHECK_SEED},
        "checks": {"archived_gate_cases": len(saved), "archived_gate_result": rule["status"],
                   "archived_max_replay_diff_db": float(np.max(np.abs(reference[values] - saved[values]))),
                   "zero_alignment_full_factor_replay_diff_db": float(frozen_factorial_max),
                   "independent_leakage_ratio_check_max_diff_db": identity_check_max,
                   "factorial_cases": len(cases)},
        "input_sha256": {str(p.relative_to(BASE)): sha(p) for p in (
            BASE / "exp1_nadir_bD_separation.csv", CACHE / "RT_CACHE_MANIFEST_DYNAMIC.json",
            CACHE / "frequencies_hz.npy", NADIR / "ALPHAS.json", NADIR / "POSES.csv", NADIR / "FEATURES.csv")},
        "source_sha256": {p.name: sha(p) for p in (
            Path(__file__), ROOT / "anchor_rot_open_loop.py", ROOT / "sim_corridor_anchor_rot_rt.py")},
        "governance_sha256": {name: sha(GOVERNANCE / name)
                              for name in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md")},
        "output_sha256": {name: sha(OUT / name) for name in products},
        "scope": "Post hoc replay on simulated nadir power cache. Original Gate 1 and sources preserved.",
    }
    assert evidence["cache"]["frequency_center_hz"] == 6_500_000_000
    with (OUT / "MANIFEST.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(evidence, indent=2, allow_nan=False) + "\n")
    print(json.dumps(evidence["checks"], indent=2))
    print(cases[["bD_true_db", "max_depth", "leakage_power_fraction", "fixed_packet_noise",
                 "signed_error_db"]].to_string(index=False))


if __name__ == "__main__":
    main()
