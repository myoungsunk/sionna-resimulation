"""Build a partial Track A parameter handoff from development-only route partitions."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

ROUTES = ("R2", "R4", "R5")
PATH_TEMPLATE = "t0_4_fold_input_{route}.csv"
CANDIDATE_GAMMA = [3.8415, 6.6349]
CANDIDATE_DELTA = [1.5, 2.0]
PROJECTION_THRESHOLD_DEG = 3.0
MAX_LOS_LOSS = 0.10
EVAL_START_S = 30.0


def ensure(condition, message):
    if not condition:
        raise RuntimeError(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_dump(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.write("\n")


def load_development_inputs(input_dir, holdout):
    routes = tuple(route for route in ROUTES if route != holdout)
    input_dir = input_dir.resolve(strict=True)
    route_files = {route: input_dir / PATH_TEMPLATE.format(route=route) for route in routes}
    allowed = {os.path.normcase(str(path)): route for route, path in route_files.items()}
    audit = {
        "holdout_route": holdout,
        "development_routes": list(routes),
        "process_pid": os.getpid(),
        "unguarded_import_phase": "Standard-library and NumPy imports only, before any calibration input is processed.",
        "successful_file_opens": [],
        "blocked_file_opens": [],
        "attempted_input_routes": [],
    }

    def read_guard(event, args):
        if event != "open":
            return
        incoming, _, flags = args
        if not isinstance(incoming, (str, bytes, os.PathLike)):
            return
        path = os.path.abspath(os.fsdecode(incoming))
        route = allowed.get(os.path.normcase(path))
        if route is None or flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            audit["blocked_file_opens"].append(path)
            raise PermissionError(f"unapproved file access during {holdout} fold: {path}")
        audit["attempted_input_routes"].append(route)

    sys.addaudithook(read_guard)
    data = []
    for route, path in route_files.items():
        ensure(not path.is_symlink() and path.resolve(strict=True) == path, f"unexpected alias for {path}")
        with path.open("rb") as handle:
            source = handle.read()
        audit["successful_file_opens"].append({
            "route": route, "resolved_path": str(path),
            "path_sha256": digest(str(path).encode("utf-8")),
            "file_sha256": digest(source), "bytes": len(source),
        })
        rows = list(csv.DictReader(io.StringIO(source.decode("utf-8"), newline="")))
        ensure(rows, f"empty route partition {route}")
        keys = set()
        for row in rows:
            case = row["case"]
            key = (case, int(row["frame_idx"]))
            ensure(case.startswith(route + "_") and key not in keys, f"bad route/key {route}: {key}")
            keys.add(key)
            time = float(row["t_sec"])
            j = float(row["abs_J_theta"])
            proj = float(row["proj_err_deg"])
            residual = float(row["native_los_residual_s"])
            accepted = row["accepted_native_los_J4"]
            ensure(np.isfinite([time, j, proj, residual]).all() and time >= EVAL_START_S and j >= 0 and proj >= 0
                   and accepted in ("True", "False"), f"invalid development frame {route}: {key}")
            data.append((j, proj, residual, accepted == "True", case))
        audit["successful_file_opens"][-1]["rows"] = len(rows)

    opened_routes = [x["route"] for x in audit["successful_file_opens"]]
    ensure(opened_routes == audit["attempted_input_routes"] == list(routes), "unexpected fold file-open sequence")
    ensure(holdout not in opened_routes and not audit["blocked_file_opens"], "leakage guard violation")
    audit["status"] = "PASS"
    audit["holdout_file_opened"] = False
    return data, audit


def choose_guard(j, proj, accepted):
    edges = np.quantile(j, np.linspace(0.0, 1.0, 11))
    bins = np.searchsorted(edges[1:-1], j, side="left")
    stats = []
    for k in range(9, -1, -1):
        select = bins == k
        if select.any():
            stats.append({"decile": k + 1, "n": int(select.sum()),
                          "lower_s_per_rad": float(edges[k]), "upper_s_per_rad": float(edges[k + 1]),
                          "mean_projected_deg": float(proj[select].mean())})
    above = [row["mean_projected_deg"] > PROJECTION_THRESHOLD_DEG for row in stats]
    transitions = [i for i in range(1, len(above)) if above[i] != above[i - 1]]
    admitted = int(accepted.sum())
    ensure(admitted > 0, "no Native LoS baseline acceptances")

    result = {
        "status": "NOT_IDENTIFIED",
        "candidate_s_per_rad": None,
        "native_los_baseline_acceptances": admitted,
        "loss_fraction": None,
        "threshold_deg": PROJECTION_THRESHOLD_DEG,
        "max_los_loss_fraction": MAX_LOS_LOSS,
        "pooled_deciles_high_to_low": stats,
        "transition_count": len(transitions),
    }
    if len(transitions) != 1 or above[0]:
        result["reason"] = (
            "Re-crossing of the 3-degree mean projection threshold."
            if len(transitions) > 1 else
            "Mean projection already exceeds 3 degrees in the highest occupied decile."
            if above[0] else
            "No interior 3-degree mean projection crossing."
        )
        return None, result

    i = transitions[0]
    candidate = stats[i]["upper_s_per_rad"]
    removed = int(np.count_nonzero(accepted & (j < candidate)))
    loss = removed / admitted
    result.update({"candidate_s_per_rad": candidate, "native_los_acceptances_removed": removed,
                   "loss_fraction": loss, "crossing_into_decile": stats[i]["decile"]})
    if loss > MAX_LOS_LOSS:
        result["reason"] = "The 3-degree crossing would remove more than 10% of Native LoS baseline acceptances."
        return None, result
    result.update({"status": "DEVELOPMENT_CANDIDATE", "reason": "Unique interior crossing within LoS retention bound."})
    return candidate, result


def derive(input_dir, holdout):
    rows, audit = load_development_inputs(input_dir, holdout)
    j, proj, residual, accepted, cases = zip(*rows)
    j_min, guard = choose_guard(np.array(j), np.array(proj), np.array(accepted))
    nominal = float(np.var(residual, ddof=1))
    ensure(nominal > 0 and np.isfinite(nominal), "invalid Native LoS residual variance")
    return {
        "holdout_route": holdout,
        "development_routes": audit["development_routes"],
        "J_min": j_min,
        "R_s_nom": nominal,
        "alpha_corr": None,
        "gamma_s": None,
        "delta_s": None,
        "use_mean_sub": None,
        "bg_coupling_mode": "reference_unattenuated",
        "decision_basis": {
            "J_min": guard,
            "R_s_nom": {
                "status": "DEVELOPMENT_ESTIMATE",
                "units": "s squared (dimensionless)",
                "estimator": "Centered, pooled empirical sample variance (ddof=1) of Native LoS s - h_s(truth), "
                             "all archived frames with t >= 30 s; frame weighted across available cases.",
                "n": len(residual),
                "sample_mean_s": float(np.mean(residual)),
                "case_counts": dict(Counter(cases)),
            },
            "alpha_corr_and_bg_coupling": {
                "status": "REFERENCE_MODE_ONLY",
                "reason": "T0-1 C2 did not meet the eta >= 0.30 trigger on any route; "
                          "no attenuation or correlation inflation adopted from Track 0.",
            },
            "gamma_s_and_delta_s": {
                "status": "BLOCKED_B151_DONOR_LINEAGE_AND_PENDING_COMMON_PRIOR_VALIDATION",
                "gamma_s_candidates_chi_square_1d": CANDIDATE_GAMMA,
                "delta_s_candidates_standardized_residual": CANDIDATE_DELTA,
                "reason": "Matching post-range priors, s innovations, and harmful-flip labels are required "
                          "for the gate and weight checks. B213 truth-state LoS residuals calibrate R_s_nom "
                          "but do not supply those priors. B151 fixed joint-filter priors alone do not establish "
                          "Track A's post-range normal and harmful packet distributions. "
                          "B151's prefitted P2 mu_B/mu_M/R donor for each development route was trained "
                          "on both other routes, including this outer holdout's Full ground truth. "
                          "All B151 development partitions are excluded from parameter estimation.",
                "B151_donor_lineage": {
                    "basis": ["P2 TRAIN_FOLD_RECEIPTS.json", "P2 experiment.py:125–127"],
                    "outer_holdout_indirectly_exposed": holdout,
                    "outer_holdout_was_used_in_B151_donors_for_development_routes": audit["development_routes"],
                    "used_for_track_a_calibration": False,
                },
            },
            "use_mean_sub": {
                "status": "T0_3_COMPLETE_NOT_IDENTIFIED_UNDER_OUTER_LORO",
                "reason": "The regenerated B169 predictions use the original inner held-route fits. "
                          "For each development route, the donor used both other routes, including "
                          "this outer holdout. Therefore B169 results are excluded from parameter selection.",
            },
        },
    }, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partitions", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--worker-holdout", choices=ROUTES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker_holdout:
        fold, audit = derive(args.partitions, args.worker_holdout)
        print(json.dumps({"fold": fold, "audit": audit}, allow_nan=False))
        return

    ensure(args.out is not None, "--out is required")
    started = utc_now()
    script_path = Path(__file__).resolve()
    results = {}
    receipts = {}
    for holdout in ROUTES:
        fold_key = f"holdout_{holdout}"
        proc = subprocess.run([sys.executable, "-B", str(script_path), "--partitions", str(args.partitions),
                               "--worker-holdout", holdout], check=True, capture_output=True, text=True)
        item = json.loads(proc.stdout)
        results[fold_key] = item["fold"]
        receipts[fold_key] = item["audit"]

    ensure(len({item["process_pid"] for item in receipts.values()}) == len(ROUTES), "fold PID reuse")
    args.out.mkdir(parents=True, exist_ok=False)
    json_dump(args.out / "track0_to_tracka_params.json", {
        "status": "PARTIAL_NOT_ADOPTED",
        "calibration_source": "B213 per-route files from frozen RF, fixed antenna observer and development-route truth. "
                              "The antenna LUT was not fitted on evaluation-route data.",
        "global_claim_boundary": "Handoff estimates and unresolved fields. No online policy adoption.",
        **results,
    })
    json_dump(args.out / "loro_leakage_audit.json", {
        "status": "PASS",
        "scope": "Path and content isolation for file-backed fold calibration only; other Track 0 gates are separate.",
        "gate_method": "Fresh process per fold, CPython open auditing, strict resolved-path allowlist, code and data hashes.",
        "worker_imports_from_partitions": False,
        "start_utc": started, "finish_utc": utc_now(), "argv": sys.argv,
        "implementation_sha256": digest(script_path.read_bytes()),
        "no_holdout_file_opened_by_any_fold": True,
        "excluded_input_lineage": {
            "B151": "Excluded because each development-route P2 donor used both other routes' Full ground truth, "
                    "including the outer fold holdout.",
            "B169": "Excluded because both inner HGB donor models for development routes used this outer holdout.",
            "B213": "Frozen antenna observer is not trained on held-out evaluation route data. Per-route statistics were "
                    "calculated only from the two allowlisted development partitions."
        },
        "folds": receipts,
    })
    print(json.dumps({key: {"R_s_nom": fold["R_s_nom"], "J_min": fold["J_min"],
                            "J_min_status": fold["decision_basis"]["J_min"]["reason"]}
                      for key, fold in results.items()}, allow_nan=False))


if __name__ == "__main__":
    main()

