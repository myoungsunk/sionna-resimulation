"""Run the six published R2 baseline comparisons against verified input caches."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys


CACHES = {
    "mapicp_B.pkl": "89569b18e5f2d17c2889d371ad367297e8b89db16446fee41c0d5830ddebd06b",
    "mapicp_C2.pkl": "5e51ace875f4bd66853ff4dea120f64688dfb74007d55389b0b7d082062edcd6",
    "sweep_txn.pkl": "4be4053f6df1ba290371cdfa211a16657641eb2c579454d9f38f0c31a91461a0",
}


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def check_stage(stage):
    for file, sha in json.loads((stage / "code_pins.json").read_text()).items():
        if git_blob((stage / file).read_bytes()) != sha:
            raise ValueError(f"Baseline source Git blob mismatch: {file}")
    for file, sha in json.loads((stage / "data_pins.json").read_text()).items():
        data = (stage / "inputs" / file).read_bytes()
        calculated = (hashlib.sha256(data).hexdigest() if len(sha) == 64 else
                      git_blob(data.replace(b"\r\n", b"\n") if file.startswith("ekf_export/") else data))
        if calculated != sha:
            raise ValueError(f"Baseline input pin mismatch: {file}")
    points = (stage / "eq5/station_sweep_points.csv").read_bytes()
    if git_blob(points) != "9ec31c8f211960c9b68df158c23dfbbf8ee0af70":
        raise ValueError("Baseline EQ5 point file hash mismatch")


def run_gate(stage, work):
    check_stage(stage)
    (work / "out").mkdir(parents=True, exist_ok=True)
    for file, sha in CACHES.items():
        source = stage / "work" / file
        if hashlib.sha256(source.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Previously verified cache hash mismatch: {file}")
        shutil.copyfile(source, work / file)
    code = stage / "code"
    os.environ.update(BC2_ROOT=str(stage / "inputs"), BC2_WORK=str(work), WORK=str(work),
                      SR_ROOT=str(work / "short_inputs"), SR_WORK=str(work / "short_work"),
                      EQ5_DATA=str(stage / "eq5"), OPENBLAS_NUM_THREADS="1")
    os.environ.pop("TRUTH_DELTA", None)
    sys.path[:0] = [str(code), str(code / "rs")]
    import numpy as np
    import pandas as pd
    from common_rs import arm_rs, bases, load_run, use_run

    reference = pd.read_csv(code / "out/ekf_rs_summary.csv")
    rows = []
    for run in ("B", "C2"):
        use_run(run)
        U, Tr, X = load_run(run)
        start = dict(bases(run, X, Tr))["R2"]
        end = min(X.t.max(), Tr.t.max())
        for arm in ("H0", "H1", "H2"):
            per, _, _, _ = arm_rs(arm, U, X, Tr, start, end)
            if len(per) != 20 or not np.isfinite(per.head_rmse).all():
                raise ValueError(f"Invalid seed result for {run}/{arm}")
            item, = reference.query("run == @run and basis == 'R2' and arm == @arm").to_dict("records")
            measured = float(per.head_rmse.median())
            delta = abs(measured - item["head_rmse_deg"])
            passed = delta <= 0.05 and start == item["t0_mono"]
            row = dict(run=run, basis="R2", arm=arm, seeds=len(per), t0_mono=start, t1_mono=end,
                       reference_rmse_deg=item["head_rmse_deg"], reproduced_rmse_deg=measured,
                       abs_delta_deg=delta, status="pass" if passed else "out_of_tolerance")
            print(json.dumps(row), flush=True)
            rows.append(row)

    target = Path(__file__).resolve().parent / "out/s0_filter_check.csv"
    with target.open("x", newline="", encoding="utf-8") as out:
        pd.DataFrame(rows).to_csv(out, index=False)
    return int(any(row["status"] != "pass" for row in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    raise SystemExit(run_gate(args.stage.resolve(), args.work.resolve()))
