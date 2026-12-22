"""Check the release against the frozen R5, Table I and Fig. 6 artifacts."""
import argparse
import hashlib
import json
import platform
import numpy as np
import pandas as pd
from calibrate import calibrate, read
from ekf import ROOT, CONFIG, SEEDS, run


def integrity():
    count = 0
    for row in (ROOT / "SHA256SUMS").read_text(encoding="utf8").splitlines():
        digest, name = row.split("  ", 1)
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {name}. Check Git LFS checkout.")
        count += 1
    return count


def match(a, b):
    np.testing.assert_allclose(a, b, atol=1e-7, rtol=1e-9, equal_nan=False)


def reference(route, arm, strict):
    result, traces, checks = run(route, arm)
    prefix = "results/series/kr716_" + route + "_" + arm
    expected = read(prefix + ".csv")
    np.testing.assert_array_equal(result.seed, SEEDS)
    match(result[expected.columns], expected)
    with np.load(ROOT / (prefix + ".npz"), allow_pickle=False) as series:
        for k, value in traces.items():
            if strict:
                np.testing.assert_array_equal(value, series[k])
            else:
                match(value, series[k])
    ref = json.loads((ROOT / (prefix + ".json")).read_bytes())
    same = {k: v == ref[k] for k, v in checks.items()}
    for k, agrees in same.items():
        if not agrees and (strict or k in ("rejected", "updates")):
            raise ValueError(f"Mismatch in {route} {arm} {k}")

    figure = read(f"figures/Fig6_{route}.csv")
    seed, = figure.seed.unique()
    match(figure.time_s, traces["t"] - traces["t"][0])
    field = {"H0": "DR", "H1": "DR + range", "H2": "Proposed"}[arm]
    match(figure[field], traces["h"][:, SEEDS.index(seed)])
    pairs = read("results/paired_seeds.csv")
    subset = pairs[(pairs.route == route) & (pairs.arm == arm)].sort_values("seed")
    match(subset[["seed", "kr716_heading_deg", "kr716_position_cm", "kr716_NEES3"]],
          np.c_[result.seed, result.head_rmse, 100*result.xy_rmse, result.nees3])
    h = float(result.head_rmse.median())
    p = float(100*result.xy_rmse.median())
    table = read("results/Table_I_kr716.csv")
    label = CONFIG["filter"]["arms"][arm]
    row = table[(table.Trajectory == route) & (table.Method == label)]
    match(row.iloc[:, 2:].to_numpy(), [[round(h, 2), round(p, 1)]])
    return dict(route=route, arm=arm, seeds=len(result), epochs=len(traces["t"]),
                median_heading_deg=h, median_position_cm=p,
                figure_seed=int(seed), original_checks_equal=same)


def rates(route, stride):
    data = read("results/rate/all_rate_seeds.csv")
    subset = data[(data.route == route) & (data.q == stride)]
    for offset in range(stride):
        baseline = subset[subset.offset == offset].sort_values("seed")
        per, _, _ = run(route, "H2", stride, offset)
        match(np.c_[per.seed, per.head_rmse, 100*per.xy_rmse],
              baseline[["seed", "heading_deg", "position_cm"]])
    return dict(route=route, stride=stride, offsets=stride, seed_cases=len(subset))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true",
                        help="Require exact traces and state, covariance and gate hashes")
    parser.add_argument("--files", action="store_true", help="Only check SHA256SUMS")
    parser.add_argument("--rate", type=int, choices=[1, 2, 4, 7, 10],
                        help="Only check H2 decimation at this stride, for all offsets")
    parser.add_argument("--route", choices=["Loop", "Zigzag"])
    args = parser.parse_args()
    routes = [args.route] if args.route else ["Loop", "Zigzag"]
    if args.files:
        report = dict(files_verified=integrity())
    elif args.rate is not None:
        report = dict(rate_cases=[rates(route, args.rate) for route in routes])
    else:
        report = dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                      strict=args.strict, calibration=calibrate(),
                      runs=[reference(route, arm, args.strict) for route in routes
                            for arm in ("H0", "H1", "H2")])
    print(json.dumps(report, indent=2))
