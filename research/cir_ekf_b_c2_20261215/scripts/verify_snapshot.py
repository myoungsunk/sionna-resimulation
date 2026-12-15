"""Check this snapshot offline. Use --load-inputs only on a trusted clone."""
import argparse
import csv
import hashlib
import json
import sys
import tempfile
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_files():
    records = (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in records:
        expected, name = line.split("  ", 1)
        p = ROOT / name
        if not p.is_file() or digest(p) != expected:
            raise SystemExit(f"Missing or changed file {name}. Check your Git LFS checkout.")
    print(f"SHA-256 verified for {len(records)} files")
    for folder, counts in (("ekf_v3_ablation_out", [156, 750, 6960, 75702]),
                           ("ekf_v3_continuity_out", [36, 648, 5760, 55584])):
        files = sorted((ROOT / "outputs" / folder).glob("*.csv"))
        actual = []
        for p in files:
            with p.open(encoding="utf-8-sig", newline="") as f:
                actual.append(sum(1 for _ in csv.reader(f)) - 1)
        if actual != counts:
            raise SystemExit(f"Unexpected row counts for {folder}: {actual}")
        print(folder, actual)


def check_inputs():
    import numpy as np
    sys.path.insert(0, str(ROOT / "work/cont"))
    import ekf_v3_model_continuity_test as test
    stage = ROOT / "stage"
    v4 = ROOT / "work/v4/ekf_input"
    with tempfile.TemporaryDirectory() as tmp:
        rs = test.init_baseline(stage, Path(tmp))
        _, meta = test.build_instrumented_ekf(rs)
        if not all(meta.values()):
            raise SystemExit("Incomplete filter hooks")
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="indexing past lexsort depth.*")
            policies, _ = test.load_all_policies(v4, rs)
        if len(policies) != 36:
            raise SystemExit("Unexpected model count")
        for run, folder, n, valid in [("B", ROOT / "work/v4b/run", 2700, 2695),
                                      ("C2", v4, 1407, 1407)]:
            u, truth, x, obs = test.load_run_v4_input(run, folder, stage, rs)
            if len(u) == 0 or len(truth) == 0 or obs.shape != (n, 6):
                raise SystemExit(f"{run} input shape mismatch")
            if not np.all(np.isfinite(obs).sum(axis=0) == valid):
                raise SystemExit(f"{run} transaction mismatch")
            print(run, "valid observations per method", valid, "out of", len(x))
    for name, expected in [("R5_sweep", 26090), ("C2", 1407), ("B", 2695)]:
        if name == "B":
            data, diag = ROOT / "outputs/cir_v4_B/inputs/B.npz", ROOT / "outputs/cir_v4_B/inputs/B_diag.npz"
        else:
            data, diag = ROOT / f"work/gemini_full/{name}.npz", ROOT / f"work/diag/full/{name}_diag.npz"
        with np.load(data, allow_pickle=False) as x, np.load(diag, allow_pickle=False) as d:
            for field in ("frame_id", "txn", "begin_us"):
                if field in x and field in d:
                    np.testing.assert_array_equal(x[field], d[field])
            if int(d["primary_used"].sum()) != expected:
                raise SystemExit(f"{name} PRIMARY row count mismatch")
            print(name, "PRIMARY mask", expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--load-inputs", action="store_true", help="Read the pinned EKF inputs including trusted pickle files.")
    args = parser.parse_args()
    check_files()
    if args.load_inputs:
        check_inputs()

