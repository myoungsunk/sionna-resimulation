"""Check the CIR/EKF supplement in place. Does not run the EKF or unpickle data."""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = ROOT / "work" / "coverage"
SEEDS = set(range(10, 30))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_files():
    sums = (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    seen = set()
    for line in sums:
        ref, name = line.split("  ", 1)
        path = ROOT / name
        require(path.resolve().is_relative_to(ROOT) and name not in seen, name)
        seen.add(name)
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        require(actual == ref, f"Digest mismatch at {name}. Check git lfs pull for binary files.")
    print(f"Verified {len(seen)} published file digests.")


def rows(name):
    with (ROOT / "outputs" / name).open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def check_tables(routes):
    counts = {
        "CIR_v6_analysis/EKF_paired_seeds_M5.csv": 6720,
        "cir_v7_proto_out/05_v7_ekf_per_seed.csv": 1920,
        "CIR_v7_alpha/EKF_per_seed.csv": 4480,
        "CIR_coverage95/per_seed.csv": 11920,
        "SIM_coverage95/per_seed.csv": 440,
        "CIR_integrity8/per_seed.csv": 320,
        "CIR_C0_C6/per_seed.csv": 480,
    }
    for name, count in counts.items():
        groups = defaultdict(list)
        for row in rows(name):
            key = tuple(row.get(k) for k in ("run", "method", "basis", "regime", "model", "axis"))
            groups[key].append(int(row["seed"]))
        expected = {"B", "C2"} if name.startswith("SIM_") else set(routes)
        require({key[0] for key in groups} == expected, name)
        require(len(groups) * 20 == count, name)
        require(all(sorted(g) == sorted(SEEDS) for g in groups.values()), name)
    print(f"Verified {len(counts)} seed tables and {sum(counts.values())} rows.")


def check_fixed_covariance(routes):
    import numpy as np

    drive = {(r["run"], r["axis"]): r for r in rows("CIR_C0_C6/by_drive.csv")}
    seed = {(r["run"], r["axis"], int(r["seed"])): r for r in rows("CIR_C0_C6/per_seed.csv")}
    native = {(r["run"], r["method"], int(r["seed"])): r for r in rows("CIR_coverage95/per_seed.csv")
              if r["method"] in {"C0_PRIMARY", "C6_PRIMARY"}}
    require((len(drive), len(seed), len(native)) == (24, 480, 320), "table keys")
    epochs = 0
    checks = 0
    for run in routes:
        data = {}
        for i in (0, 6):
            with np.load(COVERAGE / (run + "-main-1") / f"C{i}_PRIMARY.npz", allow_pickle=False) as z:
                t, e, p = z["t"], z["e"], z["P3"]
            n = len(t)
            require(e.shape == (n, 20, 3) and p.shape == (n, 20, 3, 3), run)
            require(np.all(np.diff(t) > 0) and all(np.isfinite(a).all() for a in (e, p, t)), run)
            data[i] = (t, e, p)
        np.testing.assert_array_equal(data[0][0], data[6][0])
        epochs += n
        for axis, sl, gate in (("yaw", slice(2, 3), 1.96**2), ("xy", slice(2), 5.991464547107979),
                               ("pose", slice(3), 7.814727903251179)):
            ref = drive[run, axis]
            require(int(ref["epochs"]) == n, run)
            for i, j in ((0, 0), (0, 6), (6, 0), (6, 6)):
                err, cov = data[i][1][..., sl], data[j][2][..., sl, sl]
                q = (err * np.linalg.solve(cov, err[..., None])[..., 0]).sum(axis=-1)
                hits = (q <= gate).sum(axis=0)
                key = f"e{i}_P{j}"
                actual = 100 * hits.sum() / (n * 20)
                require(math.isclose(actual, float(ref[key + "_pct"]), abs_tol=1e-9), (run, axis, key))
                for s, total in enumerate(hits, 10):
                    require(int(seed[run, axis, s]["hits_" + key]) == total, (run, axis, s, key))
                    if i == j:
                        require(int(native[run, f"C{i}_PRIMARY", s][axis + "_hits"]) == total, (run, s, axis))
                    checks += 1
    require(epochs == 16710, "time grid")
    print(f"Matched {checks} paired hit counts across {len(routes)} drives and {epochs} epochs per seed.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--numeric", action="store_true", help="Recount fixed-covariance hits using NumPy")
    args = parser.parse_args()
    check_files()
    lock = json.loads((COVERAGE / "lock.json").read_bytes())
    evidence = json.loads((ROOT / "outputs/CIR_coverage95/checks.json").read_bytes())
    require(evidence["contract"] == lock and len(set(lock["routes"])) == 8, "coverage contract")
    check_tables(lock["routes"])
    if args.numeric:
        check_fixed_covariance(lock["routes"])


if __name__ == "__main__":
    main()
