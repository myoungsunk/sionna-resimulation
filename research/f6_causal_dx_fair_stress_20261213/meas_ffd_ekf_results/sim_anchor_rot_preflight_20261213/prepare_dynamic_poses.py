"""Bind the eight frozen RF windows to the corresponding map-ICP poses."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path("D:/SLAM_bot")
RESULTS = ROOT / "meas_ffd_ekf_results"
sys.path.insert(0, str(ROOT))
import meas_ffd_forward as frozen

OUT = Path(__file__).parent
STEP1B = RESULTS / "step1b_across_freeze"
PHASE2B = RESULTS / "phase2b_final_check/phase2b_parity.json"
COUNTS = {
    "B": 2699, "C2": 1406, "A1_R19B": 955, "A2_R19B": 534,
    "A2_R20": 958, "S1_R18": 1517, "S2_R18": 445, "C2S_R20": 968,
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return pd.read_csv(path, float_precision="round_trip")


def main():
    windows = json.loads(PHASE2B.read_bytes())["blind_contract"]["evaluation_windows"]
    entries = [d for d in STEP1B.glob("step1b_reference_*") if (d / "C2_truth.csv").is_file()]
    if len(entries) != 1:
        raise ValueError("Expected one prepared Step 1B B/C2 input directory")
    staging = entries[0]
    rows, manifest = [], {}
    offset = [frozen.REAR0, frozen.LAT0]
    for run, n_expected in COUNTS.items():
        dest = RESULTS / "phase2_short_cache" / run
        if run in {"B", "C2"}:
            rf_path, truth_path = staging / f"{run}_rf.csv", staging / f"{run}_truth.csv"
        else:
            rf_path, truth_path = dest / f"rf_txn_{run}.csv", dest / "truth.csv"
        before = {str(p): sha(p) for p in [rf_path, truth_path]}
        rf = read(rf_path)
        truth = read(truth_path).dropna(subset=["t", "x", "y", "yaw"]).sort_values("t")
        selected = rf.loc[rf.ok.eq(True) & np.isfinite(rf.t) & rf.t.between(*windows[run])]
        selected = selected.sort_values("t", kind="stable")
        if (len(selected) != n_expected or selected.txn.duplicated().any()
                or not np.all(np.diff(selected.t) > 0) or not np.all(np.diff(truth.t) > 0)
                or selected.t.min() < truth.t.min() or selected.t.max() > truth.t.max()):
            raise ValueError(f"{run}: invalid txn counts, time ordering or ICP coverage")
        state = np.column_stack([np.interp(selected.t, truth.t, truth[col]) for col in ("x", "y")])
        xy = state + np.asarray(offset)
        yaw = np.interp(selected.t, truth.t, np.unwrap(truth.yaw))
        if not np.isfinite(np.column_stack((xy, yaw))).all():
            raise ValueError(f"{run}: nonfinite map pose")
        rows.append(pd.DataFrame({
            "run": run,
            "txn": selected.txn.to_numpy(),
            "t_mono_s": selected.t.to_numpy(),
            "x_map_m": xy[:, 0], "y_map_m": xy[:, 1],
            "z_m": frozen.TAG_HEIGHT_M, "yaw_rad": yaw, "yaw_deg": np.rad2deg(yaw),
            "pair_leg": selected.pair_leg.to_numpy(),
        }))
        if before != {str(p): sha(p) for p in [rf_path, truth_path]}:
            raise ValueError(f"{run}: source changed during read")
        manifest[run] = {
            "window_s": windows[run], "n_txn": len(selected),
            "first_txn": int(selected.txn.iloc[0]), "last_txn": int(selected.txn.iloc[-1]),
            "input_sha256": before,
        }
    path = OUT / "DYNAMIC_8RUNS_POSES.csv"
    receipt = OUT / "DYNAMIC_8RUNS_POSE_MANIFEST.json"
    if path.exists() or receipt.exists():
        raise FileExistsError("Dynamic pose export already exists")
    poses = pd.concat(rows, ignore_index=True)
    poses.to_csv(path, index=False, lineterminator="\n", float_format="%.17g")
    roundtrip = read(path)
    if not poses.equals(roundtrip.astype(poses.dtypes.to_dict())):
        raise ValueError("CSV pose round-trip mismatch")
    data = {
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213",
        "scope": "Module 1 input preparation, no RT",
        "source": str(PHASE2B), "source_sha256": sha(PHASE2B),
        "dynamic_anchor_map_xyz_m": frozen.V4_ANCHOR.tolist(),
        "drive_to_map_offset_m": offset, "n_txn": len(poses), "runs": manifest,
        "output_sha256": sha(path),
    }
    receipt.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"n_txn": len(poses), "runs": {run: d["n_txn"] for run, d in manifest.items()},
                      "output_sha256": data["output_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
