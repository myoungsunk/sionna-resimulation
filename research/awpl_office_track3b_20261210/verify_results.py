"""Check the published Track 3B result files and reproduce the accuracy verdict."""
import csv
import gzip
import hashlib
import io
import json
import math
from collections import defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
METRICS = ("xy_rmse_cm", "heading_rmse_deg")
SCENARIOS = ("HW_NONE", "HW_NOMINAL", "HW_SEVERE")
MODES = ("DR_Legacy", "DR_PostZUPT")
SEEDS = set(range(10, 30))
ROUTES = {"O01", "O02", "O03L", "pooled"}
SUMMARY_KEY = ("scenario", "dr_mode", "arm_key")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def result_data(name):
    path = RESULTS / name
    return path.read_bytes() if path.is_file() else gzip.decompress((RESULTS / (name + ".gz")).read_bytes())


def read_rows(name):
    return list(csv.DictReader(io.StringIO(result_data(name).decode("utf-8"), newline="")))


def key(row, fields):
    return tuple(row[field] for field in fields)


def verify_checksums(parity):
    manifest = read_json(ROOT / "PACKAGE_SHA256.json")
    for name, expected in manifest["files"].items():
        require(sha256((ROOT / name).read_bytes()) == expected, f"Package SHA-256: {name}")
    for name, expected in parity["output_sha256"].items():
        require(sha256(result_data(name)) == expected, f"Original CSV SHA-256: {name}")
    runner = ROOT / "run_office_ekf_track3b_colored.py"
    require(sha256(runner.read_bytes()) == parity["script_sha256"], "Executed runner SHA-256")
    require(parity["passed"] and parity["degenerate_5_to_4"]["passed"]
            and parity["degenerate_5_to_4"]["max_abs_rmse_error"] < 1e-10
            and parity["jacobian"]["passed"] and len(parity["frozen_sha256"]) == 9,
            "Original parity gates")


def verify_result_grid(summary):
    index = {key(row, SUMMARY_KEY): row for row in summary}
    full_grid = list(product(SCENARIOS, MODES))
    require(len(summary) == len(index) == 132, "Expected 132 distinct summary arms")
    require({k[:2] for k in index} == set(full_grid), "Scenario/DR grid")
    require(all(sum(k[:2] == combo for k in index) == 22 for combo in full_grid), "22 arms per condition")

    groups = defaultdict(dict)
    for row in read_rows("track3b_by_route.csv"):
        arm_route = key(row, SUMMARY_KEY + ("route",))
        seed = int(row["seed"])
        require(seed not in groups[arm_route], "Duplicate seed/route row")
        groups[arm_route][seed] = row
    require(set(groups) == {arm + (route,) for arm in index for route in ROUTES}, "Route grid")
    require(all(set(seed_rows) == SEEDS for seed_rows in groups.values()), "Seed grid")
    for arm, row in index.items():
        pooled = groups[arm + ("pooled",)].values()
        for field in METRICS:
            rms = math.sqrt(math.fsum(float(r[field]) ** 2 for r in pooled) / len(SEEDS))
            require(math.isclose(rms, float(row[field]), rel_tol=0, abs_tol=1e-10), f"RMSE recompute: {arm}")
        require(sum(int(r["gross"]) for r in pooled) == int(row["gross"]), f"Gross recompute: {arm}")
    require(len(read_rows("track3b_bootstrap.csv")) == 528, "Bootstrap grid")
    require(len(read_rows("track3b_bs_diagnostics.csv")) == 2928, "Bias diagnostic grid")


def verify_verdict(summary, verdict):
    lookup = {key(row, ("scenario", "dr_mode", "model", "k", "policy")): row for row in summary}
    policy = "C_GM5_default"
    primary = "Cor_M3_global_0shot"

    def row(scenario, mode, model, k, p):
        return lookup[scenario, mode, model, str(k), p]

    def better(main, reference):
        return all(float(main[m]) < float(reference[m]) for m in METRICS)

    nominal = row("HW_NOMINAL", "DR_Legacy", primary, 0, policy)
    references = (("Range_only", 0, "N/A"), ("M0", 0, policy),
                  ("Cor_LUT5_radial", 0, policy), ("LUTk_2D", 5, policy))
    nominal_pass = (float(nominal[METRICS[0]]) < 22.17 and float(nominal[METRICS[1]]) < 2.62
                    and int(nominal["gross"]) == 0
                    and all(better(nominal, row("HW_NOMINAL", "DR_Legacy", *ref)) for ref in references))
    stress = row("HW_NOMINAL", "DR_PostZUPT", primary, 0, policy)
    stress_pass = (float(stress[METRICS[0]]) < 35 and float(stress[METRICS[1]]) < 6 and int(stress["gross"]) == 0)

    severe_pass = {}
    for mode in MODES:
        main = row("HW_SEVERE", mode, primary, 0, policy)
        severe_pass[mode] = (int(main["gross"]) == 0
                             and all(better(main, row("HW_SEVERE", mode, model, k, policy))
                                     for model, k in (("M0", 0), ("LUTk_2D", 5))))
    require(nominal_pass == verdict["HW_NOMINAL_DR_Legacy"]["passed"], "Nominal legacy verdict")
    require(stress_pass == verdict["HW_NOMINAL_DR_PostZUPT"]["passed"], "Nominal PostZUPT verdict")
    require(all(ok == verdict["HW_SEVERE"][mode]["passed"] for mode, ok in severe_pass.items()), "Severe verdict")
    decision = "GO" if nominal_pass and stress_pass and all(severe_pass.values()) else "NO_GO"
    require(decision == verdict["decision"], "Overall accuracy verdict")
    return decision


if __name__ == "__main__":
    parity = read_json(RESULTS / "track3b_parity.json")
    verify_checksums(parity)
    summary = read_rows("track3b_summary.csv")
    verify_result_grid(summary)
    print(f"Verified Track 3B hashes, result grid, RMSE and verdict: {verify_verdict(summary, parity['verdict'])}")
