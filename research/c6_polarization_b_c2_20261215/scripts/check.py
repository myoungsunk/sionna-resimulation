"""Check the published C6 tables and chart without EKF inputs or third-party packages."""
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import median
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def read_csv(name, size):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        data = list(csv.DictReader(f))
    if len(data) != size:
        raise ValueError(f"{name}: expected {size} rows")
    return data


def check(value, expected):
    if not math.isclose(float(value), expected, abs_tol=1e-9, rel_tol=1e-12):
        raise ValueError(f"{value} differs from {expected}")


def key(row):
    return row["run"], row["basis"], row["arm"] + "_" + row["calibration"]


def main():
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, path = line.split("  ", 1)
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {path}")
    names = json.loads((ROOT / "manifest.json").read_text())["reference_metric_order"]
    groups = {}
    for row in read_csv("per_seed.csv", 480):
        g = groups.setdefault(key(row), {})
        seed = int(row["seed"])
        values = [float(row[n]) for n in names]
        if seed in g or not all(math.isfinite(v) and v >= 0 for v in values):
            raise ValueError(f"Invalid or duplicate record: {row}")
        g[seed] = values

    windows = list(itertools.product(("B", "C2"), ("R2", "box")))
    arms = [a + "_" + c for a in ("H0", "H1", "H2") for c in ("CURRENT", "PRIMARY")]
    expected = {(r, b, a) for r, b in windows for a in arms}
    summary = read_csv("summary.csv", 24)
    if set(groups) != expected or {key(r) for r in summary} != expected:
        raise ValueError("Unexpected route, basis or arm")
    for row in summary:
        g = groups[key(row)]
        check(row["n_seeds"], 20)
        if sorted(g) != list(range(10, 30)):
            raise ValueError("Seed mismatch")
        for name, vals in zip(names, zip(*g.values())):
            check(row[name + "_median"], median(vals))
            check(row[name + "_worst"], max(vals))
    for r, b in windows:
        for a in ("H0", "H1"):
            if groups[r, b, a + "_CURRENT"] != groups[r, b, a + "_PRIMARY"]:
                raise ValueError("H0 or H1 depends on the polarization calibration")

    pairs = [("H0_CURRENT", "H1_CURRENT"), ("H1_CURRENT", "H2_CURRENT"),
             ("H1_PRIMARY", "H2_PRIMARY"), ("H2_CURRENT", "H2_PRIMARY")]
    required = {(r, b, a, z) for r, b in windows for a, z in pairs}
    figure = []
    for row in read_csv("paired.csv", 16):
        r, b, a, z = (row[n] for n in ("run", "basis", "baseline", "candidate"))
        required.remove((r, b, a, z))
        g, h = groups[r, b, a], groups[r, b, z]
        check(row["n_seeds"], 20)
        wins = []
        for i, (metric, unit) in enumerate((("heading", "deg"), ("position", "cm"),
                                             ("last60_heading", "deg"))):
            x = [g[s][i] for s in sorted(g)]
            y = [h[s][i] for s in sorted(g)]
            pct = 100 * (1 - median(y) / median(x))
            check(row[metric + "_drop_" + unit], median(x) - median(y))
            check(row[metric + "_drop_pct"], pct)
            if i < 2:
                diff = [v - w for v, w in zip(x, y)]
                winners = {j for j, v in enumerate(diff) if v > 0}
                wins.append(winners)
                check(row[metric + "_wins"], len(winners))
                check(row["median_paired_" + metric + "_drop_" + unit], median(diff))
                if b == "R2" and a.startswith("H1_"):
                    figure.append(pct)
        check(row["both_wins"], len(wins[0] & wins[1]))

    svg = ET.parse(ROOT / "figure.svg")
    labels = [t.text for t in svg.findall(".//{*}text") if t.text.endswith("%") and "." in t.text]
    bars = [float(t.get("width")) for t in svg.findall(".//{*}rect") if t.get("height") == "22"]
    if labels != [f"{x:.1f}%" for x in figure] or bars != [round(4.5*x, 3) for x in figure]:
        raise ValueError("Figure mismatch")
    print("PASS: SHA-256, 480 seed rows, 24 summaries, 16 paired comparisons, 8 bars")


if __name__ == "__main__":
    main()
