"""Offline integrity and summary verification for the follow-up archive. Python 3.11+."""
import csv
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
SEEDS = set(range(10, 30))
METRICS = {
    "head_rmse_deg": "head_rmse_med_deg",
    "xy_rmse_cm": "xy_rmse_med_cm",
    "last60_rmse_deg": "last60_rmse_med_deg",
    "nees3": "nees3_med",
}


def check_hashes():
    rows = (ROOT / "SHA256SUMS").read_text(encoding="utf8").splitlines()
    for line in rows:
        expected, name = line.split("  ", 1)
        with (ROOT / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Hash mismatch for {name}. Check your Git LFS checkout.")
    print("Verified SHA-256 for", len(rows), "files")


def rows_for(folder, prefix):
    path, = (ROOT / "outputs" / folder).glob(prefix + "*.csv")
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def compare(folder, seed_prefix, summary_prefix, expected, extra="regime"):
    keys = ["run", "basis", "model", "method"] + ([extra] if extra else [])
    groups = defaultdict(dict)
    for row in rows_for(folder, seed_prefix):
        key = tuple(row[k] for k in keys)
        seed = int(row["seed"])
        if seed in groups[key]:
            raise ValueError((folder, key, seed))
        groups[key][seed] = row
    if len(groups) != expected or any(set(group) != SEEDS for group in groups.values()):
        raise ValueError(f"Incomplete seed grid in {folder}")
    seen = set()
    for row in rows_for(folder, summary_prefix):
        if row.get("segment", "full") != "full" or (extra == "regime" and row["model"] != "M5"):
            continue
        key = tuple(row[k] for k in keys)
        if key in seen or key not in groups:
            raise ValueError((folder, key))
        seen.add(key)
        for name, field in METRICS.items():
            values = [float(s[name]) for s in groups[key].values()]
            saved = float(row[field if extra else name])
            if not all(map(math.isfinite, values)) or not math.isclose(
                median(values), saved, abs_tol=1e-9, rel_tol=0
            ):
                raise ValueError((folder, key, name))
    if seen != set(groups):
        raise ValueError(f"Missing summaries in {folder}")
    print(folder, len(groups), "full-window summaries checked against 20 seeds each")


if __name__ == "__main__":
    check_hashes()
    compare("cir_v5_out", "05_", "04_", 56)
    compare("CIR_v5_kappa", "02_", "01_", 56, extra=None)
    compare("r30_blind_v5_out", "04_", "03_", 168)
    compare("R30_kappa_s", "04_", "03_", 336, extra="arm")
    compare("cir_v6_out", "05_", "04_", 336)

