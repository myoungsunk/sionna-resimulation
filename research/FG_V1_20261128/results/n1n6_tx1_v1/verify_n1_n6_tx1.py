"""Verify and summarize the paired TX0/TX1 V1 result files."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import statistics
from pathlib import Path

ROUTES = tuple(f"N{i}" for i in range(1, 7))
CONDITIONS = ("B0", "L2_GYRO_ARW")
SEEDS = (*range(10, 30), *range(70, 90))
ARMS = ("H0", "H1S", "H2S-SWB", "H2S-SWB-U0", "H2")
METRICS = ("head", "xy", "nees3", "pose95", "xy95", "head95", "mirror", "hbias")
EXPECTED = set(itertools.product(CONDITIONS, SEEDS, ROUTES, ARMS))
COUNTS = dict(zip(ROUTES, [953, 941, 1341, 1274, 918, 962]))
TX0_SHA256 = "7e2858d67dc2b04ce6dbb62fe3e6fef7b898721f732842130c18ba74bca614d1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(data, output, indent=2, allow_nan=False)
        output.write("\n")


def checked_csv(path):
    values = {}
    with path.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            key = (row["condition"], int(row["seed"]), row["route"], row["arm"])
            if key in values:
                raise ValueError(f"Duplicate result: {key}")
            record = {name: float(row[name]) for name in METRICS}
            if not all(math.isfinite(value) for value in record.values()):
                raise ValueError(f"Invalid metric: {key}")
            if any(not 0 <= record[name] <= 1 for name in ("pose95", "xy95", "head95")):
                raise ValueError(f"Invalid coverage: {key}")
            values[key] = record
    if values.keys() != EXPECTED:
        raise ValueError(f"Missing {len(EXPECTED - values.keys())} or unexpected "
                         f"{len(values.keys() - EXPECTED)} results in {path}")
    return values


def verify(root, baseline):
    tx0_sha = sha(baseline)
    if tx0_sha != TX0_SHA256:
        raise ValueError("Original +45 degree result checksum mismatch")
    csv_path = root / "V1_PERSEED.csv"
    replay_path = root / "V1_REPLAY_REPORT.json"
    report = read(replay_path)
    if (report["status"] != "PASS" or report["replays"] != len(EXPECTED)
            or report["perseed_sha256"] != sha(csv_path)
            or report["provenance"]["tx_port_index"] != 1
            or report["preflight_sha256"] != sha(root / "V1_TX1_PREFLIGHT.json")
            or report["cir_report_sha256"] != sha(root / "CIR_FEATURES_REPORT.json")
            or report["provenance"]["tx1_cal_report_sha256"] != sha(root / "CAL_TX1_REPORT.json")
            or report["provenance"]["tx1_h2_report_sha256"] != sha(root / "H2_PACKET_REPORT.json")):
        raise ValueError("V1 replay report identity mismatch")
    cir = read(root / "CIR_FEATURES_REPORT.json")
    cir_path = root / "OBSERVATION_FEATURES.csv.gz"
    if (cir["status"] != "PASS" or cir["rows"] != sum(COUNTS.values())
            or cir["features_sha256"] != sha(cir_path) or cir["tx_port_index"] != 1):
        raise ValueError("TX1 CIR report identity mismatch")
    counts = dict.fromkeys(ROUTES, 0)
    with gzip.open(cir_path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            route = row["route"]
            if int(row["pose_id"]) != counts[route] or row["valid"].lower() != "true":
                raise ValueError(f"CIR pose identity/valid check failed: {route}")
            counts[route] += 1
    if counts != COUNTS:
        raise ValueError("Incomplete TX1 CIR pose coverage")

    tx0 = checked_csv(baseline)
    tx1 = checked_csv(csv_path)
    groups = {}
    scope = sorted(EXPECTED)
    for condition, arm in itertools.product(CONDITIONS, ARMS):
        keys = [key for key in scope if key[0] == condition and key[3] == arm]
        stats = dict(paired_cells=len(keys))
        for metric in METRICS:
            a = statistics.mean(tx0[key][metric] for key in keys)
            b = statistics.mean(tx1[key][metric] for key in keys)
            stats[metric] = dict(tx0=a, tx1=b, paired_mean_delta=b-a)
        groups.setdefault(condition, {})[arm] = stats
    h0 = [abs(tx0[key][name] - tx1[key][name]) for key in scope if key[3] == "H0" for name in METRICS]
    if max(h0) > 1e-9:
        raise ValueError(f"Odometry-only H0 differed across ports: {max(h0)}")
    write(root / "V1_TX1_PAIRED_SUMMARY.json", dict(
        status="PASS", tx0_sha256=tx0_sha, tx1_sha256=sha(csv_path),
        paired_cells=len(scope), routes=counts, missing=0, duplicate=0,
        h0_max_metric_abs_delta=max(h0), replay_wall_s=report["wall_s"],
        aggregation="Unweighted mean of each metric across route and seed cells; no independence assumption.",
        groups=groups))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("baseline_tx0_csv", type=Path)
    args = parser.parse_args()
    verify(args.result_dir, args.baseline_tx0_csv)

