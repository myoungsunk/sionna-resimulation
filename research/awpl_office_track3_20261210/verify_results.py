"""Verify Track 3 package contents and recompute the published point verdict."""
from pathlib import Path
import csv
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_files():
    package = read_json("PACKAGE_SHA256.json")
    receipt = read_json("results/run_info.json")["output_sha256"]
    for name, expected in package["files"].items():
        assert sha256((ROOT / name).read_bytes()) == expected, name
    for name, expected in receipt.items():
        if name == "ekf_parity.json":
            continue  # The public copy has path aliases.
        path = ROOT / "results" / name
        data = path.read_bytes() if path.is_file() else gzip.decompress(path.with_suffix(path.suffix + ".gz").read_bytes())
        assert sha256(data) == expected, name
    assert sha256((ROOT / "run_office_ekf_track3.py").read_bytes()) == read_json("results/ekf_parity.json")["script_sha256"]
    assert sha256((ROOT / "_track3_parallel_20261210/replay_seed_batches.py").read_bytes()) == read_json("results/run_info.json")["execution_wrapper_sha256"]


def verify_verdict():
    parity = read_json("results/ekf_parity.json")
    verdict = read_json("results/ekf_go_no_go.json")
    assert parity["passed"] and not parity["incomplete_gates"]
    with (ROOT / "results/ekf_o3_summary.csv").open(newline="", encoding="utf-8") as stream:
        rows = {(row["model"], int(row["k"]), row["rss_policy"]): row for row in csv.DictReader(stream)
                if row["scenario"] == "HW_NOMINAL" and row["dr_mode"] == "DR_Legacy"}
    main = rows["Cor_M3_global_0shot", 0, "P1_Strict_Integrity"]
    comparisons = []
    for item in verdict["comparison"]:
        other = rows[item["model"], item["k"], item["policy"]]
        deltas = [float(main[key]) - float(other[key]) for key in ("xy_rmse_cm", "heading_rmse_deg")]
        assert max(abs(a - b) for a, b in zip(deltas, (item["delta_xy_rmse_cm"], item["delta_heading_rmse_deg"]))) < 1e-12
        comparisons.append(all(delta < 0 for delta in deltas))
        assert comparisons[-1] == item["passed"]
    integrity = int(main["N_I"]) >= 18 and int(main["N_J"]) >= 18 and int(main["gross"]) == 0
    legacy_ni = parity["legacy_h2_swb"]["N_I_archive"]
    decision = "GO" if all(comparisons) and integrity and legacy_ni == 0 else "NO_GO"
    assert decision == verdict["decision"]
    print(f"Verified Track 3 output hashes and verdict: {decision}")


if __name__ == "__main__":
    verify_files()
    verify_verdict()
