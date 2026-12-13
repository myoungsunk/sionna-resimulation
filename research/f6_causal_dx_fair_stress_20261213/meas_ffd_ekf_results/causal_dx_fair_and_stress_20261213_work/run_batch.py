"""Run the fixed same-cutoff and heading-stress experiment on frozen local data."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing
from datetime import datetime
import hashlib
import inspect
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

WORK = Path(__file__).resolve().parent
OUT = WORK.with_name("causal_dx_fair_and_stress_20261213")
RESULTS = WORK.parent
CAUSAL_DIR = RESULTS / "sim_anchor_rot_feasibility/attachment_followup_20261213/causal_far_cutoff"
sys.path.insert(0, str(CAUSAL_DIR))
import replay_causal_cutoff as causal
from replay_causal_cutoff import file_hash, frozen, measured_seed_metrics, prior, ref_positions

import numpy as np
import pandas as pd

MODELS = frozen.RF_MODELS
RUNS = frozen.RUNS
STRESS_RUNS = ("A1_R19B", "B", "C2", "C2S_R20", "S1_R18")
CROSS = "S5_CAUSAL_DX"
NEUTRAL = "S5_CAUSAL_DX_MP_NEUTRAL"
S1 = "S1_CAUSAL_DX"
UNCUT = frozen.BASELINE
SEEDS = frozen.MEAS_STAGE_SEEDS
METRICS = ["head_rmse_deg", "xy_rmse_cm", "mean_nees3"]
STRESS_KEYS = ["last60_rmse_deg", "seeds_conv10", "mirror_seeds", "flipped_180"]
GOVERNANCE = Path("C:/Users/Myoungsun Kim/.codex/research-governance")
REPLAY = {}
OUTPUT_FILES = ("CHECK1_FAIR_GROUP_SUMMARY.csv", "CHECK1_CUTOFF_SENSITIVITY.csv", "CHECK2_STRESS_INIT_HEADING.csv")


def now():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat()


def session_inputs():
    args = argparse.Namespace(step1_parity=prior.STAGE1)
    flags = ("short-cache", "prepared-reference", "phase2b-parity", "bc2-root",
             "analysis-root", "eq5-data", "sweep-3zone-dir", "corridor-zip")
    for flag in (*flags, "bank257"):
        setattr(args, flag.replace("-", "_"), None)
    frozen.frozen_defaults(args, flags)
    causal_path = CAUSAL_DIR / "MANIFEST.json"
    causal_manifest = prior.load(causal_path)
    receipt_path = prior.ORIGIN / "step1b_parity.json"
    receipt = prior.load(receipt_path)
    assert receipt["status"] == "COMPLETED" and receipt["freeze_decision"]["status"] == "NO_GO"
    assert causal_manifest["status"] == "POST_HOC_DIAGNOSTIC_COMPLETE"
    assert causal_manifest["strict_cutoff_m"] == 2.
    assert file_hash(Path(frozen.__file__)) == prior.MOD_SOURCE_SHA
    assert list(SEEDS) == receipt["seeds"] == list(range(10, 30))
    assert set(STRESS_RUNS) == set(frozen.step1._STEP1_STRESS_RUNS)
    assert receipt["contract"]["bootstrap_seed"] == 20261211 if "bootstrap_seed" in receipt["contract"] else True
    assert frozen.BOOTSTRAP_SEED == 20261211 and frozen.BOOTSTRAP_DRAWS == 10000
    proven = {str(receipt_path): file_hash(receipt_path), str(causal_path): file_hash(causal_path)}
    for name, sha in receipt["output_sha256"].items():
        path = prior.ORIGIN / name
        assert file_hash(path) == sha, path
        proven[str(path)] = sha
    for name, sha in causal_manifest["sha256"].items():
        path = CAUSAL_DIR / name
        assert file_hash(path) == sha, path
        proven[str(path)] = sha
    assert causal_manifest["input_sha256"][str(receipt_path)] == proven[str(receipt_path)]
    observed = {"input_sha256": {}, "gates": {}}
    _, phase2b = frozen.verify_inputs(args, observed)
    with tempfile.TemporaryDirectory(prefix="input_verify_", dir=WORK) as scratch:
        model, drives, linear = frozen.step1.prepare_baseline(args, Path(scratch), observed, phase2b)
    for path, sha in observed["input_sha256"].items():
        assert receipt["input_sha256"][path] == sha, path
    proven.update(observed["input_sha256"])
    for path in (*args.bank257, args.phase2b_parity, *(prior.ROOT / name for name in
                 ("meas_ffd_forward.py", "run_measured_ffd_ekf.py", "run_step1_state_obs_extension.py"))):
        proven[str(path)] = file_hash(path)
        assert proven[str(path)] == receipt["input_sha256"][str(path)], path
    checkpoint = Path(receipt["checkpoint"]["path"])
    assert checkpoint == prior.ORIGIN / ".checkpoints/replays.sqlite3"
    proven[str(checkpoint)] = file_hash(checkpoint)
    return receipt, proven, (args.bank257, model.fits, drives, linear, receipt["stationary_calibration"],
                             phase2b["blind_contract"])


def neutral_replay():
    """Reuse the accepted causal replay and bypass only alpha_mp's inflation."""
    line = 'alpha[finite] = np.clip(1. + (mp[finite] - calibration["mp_p90_db"]) / 3., 1., 4.)'
    builder_source = prior.take_source(inspect.getsource(causal.make_replay), [
        ("source = inspect.getsource(frozen.replay_split)", "source = neutral_source()"),
    ])
    env = dict(vars(causal), neutral_source=lambda: prior.take_source(
        inspect.getsource(frozen.replay_split), [(line, "alpha[finite] = 1.")]))
    exec(compile(builder_source, "build_neutral_causal_replay", "exec"), env)
    return env["make_replay"]()


def init_worker(*args):
    frozen.init_worker(*args)
    REPLAY.update({CROSS: causal.make_replay(), NEUTRAL: neutral_replay()})
    REPLAY[S1] = REPLAY[CROSS]


def case_result(case):
    run, model, policy, cutoff, stress = case
    if policy == UNCUT:
        assert cutoff is None and stress in (10, 30)
        _, _, heading = frozen.run_case((run, model, UNCUT, True, stress))
        return {"heading": {key: heading[key] for key in STRESS_KEYS}}

    drives, callbacks, calibration, contract = frozen.WORKER
    drive = drives[run]
    _, callback, anchor = callbacks[run]
    lo, hi = drive.segments["full"]
    controls = drive.controls.loc[drive.controls.t.between(lo, hi), "t"]
    initial_pose = ref_positions(drive.truth, [controls.iloc[0]])[0]
    variant = frozen.BASELINE if policy == S1 else frozen.FULL
    trace = REPLAY[policy](drive, anchor, initial_pose, callback[model], model, variant, bool(stress),
                           stress, calibration, contract, cutoff_m=cutoff)
    txn = drive.rf.loc[drive.rf.t.between(lo, hi) & drive.rf.ok.eq(True)]
    np.testing.assert_array_equal(trace["t"], txn.t)
    np.testing.assert_array_equal(trace["seed"], SEEDS)
    eligible = trace["eligible_s"]
    dx = trace["cutoff_dx"]
    assert np.isfinite(dx).all()
    np.testing.assert_array_equal(eligible, np.isfinite(txn.s.to_numpy(float))[:, None] & (np.abs(dx) < cutoff))
    range_eligible = txn.pair_leg.eq("A") & txn.range_direct_m.between(.5, 15., inclusive="neither")
    np.testing.assert_array_equal(trace["eligible_r"], np.broadcast_to(range_eligible.to_numpy()[:, None], eligible.shape))
    if policy in (NEUTRAL, S1):
        assert (trace["alpha_mp"][eligible] == 1.).all()
    scores = measured_seed_metrics(trace, drive.truth)
    assert tuple(scores.seed) == SEEDS
    assert np.isfinite(scores[[*METRICS, "last60_rmse_deg"]].to_numpy()).all()
    return {
        "scores": scores[["seed", "mirror", *METRICS]].to_dict("records"),
        "heading": {
            "last60_rmse_deg": float(scores.last60_rmse_deg.median()),
            "seeds_conv10": int(scores.converged10.sum()), "mirror_seeds": int(scores.mirror.sum()),
            "flipped_180": int(scores.flipped_180.sum()),
        },
        "n_txn": len(txn),
        "range_pairs": int(trace["eligible_r"].sum()),
        "eligible_s_seeds_by_txn": eligible.sum(axis=1).tolist() if stress == 0 and model == "M3_global"
                                   and policy == CROSS and run in ("A2_R20", "B") else None,
    }


def execute_cases(pool, archive, seal, cases, label):
    results, missing = {}, {}
    for case in cases:
        key = json.dumps(case, separators=(",", ":"))
        reuse = archive.execute("SELECT result FROM replay WHERE seal=? AND case_key=?", (seal, key)).fetchone()
        if reuse is None:
            missing[pool.submit(case_result, case)] = (case, key)
        else:
            results[case] = json.loads(reuse[0])
    print(f"{label}: {len(results)} cached, {len(missing)} to run", flush=True)
    for job in as_completed(missing):
        case, key = missing[job]
        result = job.result()
        with archive:
            archive.execute("INSERT INTO replay VALUES (?, ?, ?)", (seal, key, json.dumps(result, allow_nan=False)))
        results[case] = result
        if len(results) % 10 == 0 or len(results) == len(cases):
            print(f"{label}: {len(results)}/{len(cases)}", flush=True)
    assert set(results) == set(cases)
    return results


def exact_parity(results, frozen_stress):
    seeds = pd.read_csv(CAUSAL_DIR / "REPLAY_CAUSAL_SEEDS.csv", float_precision="round_trip")
    masks = pd.read_csv(CAUSAL_DIR / "REPLAY_ELIGIBILITY_BY_TXN.csv")
    recorded = pd.read_csv(CAUSAL_DIR / "REPLAY_RECORDING_GATE_COUNTS.csv")
    checks = []
    for case, result in results.items():
        run, model, policy, cutoff, stress = case
        fields = {}
        if stress == 0:
            expected = seeds.loc[seeds.run.eq(run) & seeds.policy.eq(policy)].set_index("seed", verify_integrity=True)
            actual = pd.DataFrame(result["scores"]).set_index("seed", verify_integrity=True)
            assert tuple(expected.index) == tuple(actual.index) == SEEDS
            for key in [*METRICS, "mirror"]:
                fields[key] = float(np.abs(actual[key].astype(float) - expected[key].astype(float)).max())
            truth_mask_counts = masks.loc[masks.run.eq(run) & masks.policy.eq(policy), "s_eligible_seeds"].to_numpy()
            actual_counts = np.asarray(result["eligible_s_seeds_by_txn"])
            assert truth_mask_counts.shape == actual_counts.shape
            fields["eligible_s_seeds_by_txn"] = int(np.max(np.abs(truth_mask_counts - actual_counts)))
            reference = recorded.loc[recorded.run.eq(run) & recorded.policy.eq(policy)].iloc[0]
            fields["n_txn"] = abs(result["n_txn"] - int(reference.n_txn))
            fields["range_eligible_seed_txn"] = abs(result["range_pairs"] - int(reference.range_eligible_seed_txn))
        else:
            expected = frozen_stress.set_index(["run", "model", "variant", "init_err_deg"], verify_integrity=True)
            reference = expected.loc[(run, model, policy, stress)]
            for key in STRESS_KEYS:
                fields[key] = abs(result["heading"][key] - float(reference[key]))
        max_abs = max(fields.values())
        checks.append(dict(run=run, model=model, policy=policy, cutoff_m=cutoff, init_err_deg=stress,
                           field_max_abs_diff=fields, max_abs_diff=max_abs, passed=max_abs == 0.))
    return checks


def records_from_frozen(receipt, frozen_summary):
    """Read exact seed values from the checkpoint bound by the frozen receipt."""
    path = Path(receipt["checkpoint"]["path"])
    seal = receipt["checkpoint"]["input_seal"]
    saved = frozen_summary.loc[frozen_summary.aggregation.eq("recording") & ~frozen_summary.zupt
                               & frozen_summary.init_err_deg.eq(0)].set_index(
                                   ["run", "model", "variant"], verify_integrity=True)
    rows = []
    max_abs = 0.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as database:
        for run in RUNS:
            for model in ("H0", *MODELS):
                variant = "S0_B0" if model == "H0" else UNCUT
                key = json.dumps([run, model, variant, False, 0], separators=(",", ":"))
                row, values, _ = json.loads(database.execute(
                    "SELECT result FROM replay WHERE seal=? AND case_key=?", (seal, key)).fetchone()[0])
                assert (row["run"], row["model"], row["variant"]) == (run, model, variant)
                metrics = np.asarray(values, dtype=float)
                assert metrics.shape == (len(SEEDS), len(METRICS)) and np.isfinite(metrics).all()
                reference = saved.loc[(run, model, variant)]
                assert row["mirror_seeds"] == reference.mirror_seeds == 0
                previous = reference[["head_rmse_deg", "xy_rmse_cm", "nees3"]].to_numpy(float)
                max_abs = max(max_abs, float(np.max(np.abs(np.median(metrics, axis=0) - previous))))
                for seed, values in zip(SEEDS, metrics, strict=True):
                    rows.append(dict(run=run, model=model, policy="H0" if model == "H0" else UNCUT,
                                     cutoff_m=None, seed=seed, mirror=False,
                                     **dict(zip(METRICS, map(float, values), strict=True))))
    assert max_abs == 0., max_abs
    return rows, max_abs


def grid():
    parity = [(run, "M3_global", CROSS, 2., 0) for run in ("A2_R20", "B")]
    parity.extend((run, "M3_global", UNCUT, None, deg) for run in ("A1_R19B", "C2S_R20") for deg in (10, 30))
    nominal = [(run, model, policy, 2., 0) for run in RUNS for model in MODELS for policy in (CROSS, NEUTRAL)]
    nominal.extend((run, model, S1, 2., 0) for run in RUNS for model in ("M3_global", "M5"))
    nominal.extend((run, "M3_global", NEUTRAL, cutoff, 0) for run in RUNS for cutoff in (1.8, 2.2))
    stress = [(run, model, policy, 2., deg) for run in STRESS_RUNS for model in MODELS
              for policy in (CROSS, NEUTRAL, S1) for deg in (10, 30)]
    assert len(set(parity)) == 6 and len(set(nominal)) == 112 and len(set(stress)) == 150
    return parity, nominal, stress


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=14)
    args = parser.parse_args()
    assert args.workers > 0 and not OUT.exists()
    started = time.perf_counter()
    start_time = now()
    receipt, proven, setup = session_inputs()
    frozen_summary = pd.read_csv(prior.ORIGIN / "step1b_stageB_summary.csv", float_precision="round_trip")
    frozen_stress = pd.read_csv(prior.ORIGIN / "step1b_init_heading.csv", float_precision="round_trip")
    old_rows, archive_diff = records_from_frozen(receipt, frozen_summary)
    parity_cases, nominal_cases, stress_cases = grid()
    governance_paths = [GOVERNANCE / name for name in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md")]
    governance = {str(path): file_hash(path) for path in governance_paths}
    run_id = os.environ["MANAGED_PROCESS_RUN_ID"]
    runtime = dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
                   platform=platform.platform(), workers=args.workers,
                   single_thread_env={name: os.environ[name] for name in
                                      ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")})
    code_hash = file_hash(Path(__file__))
    seal = hashlib.sha256(json.dumps(dict(inputs=proven, code=code_hash, platform=runtime),
                                      sort_keys=True).encode()).hexdigest()
    checkpoint_path = WORK / "replays.sqlite3"
    with closing(sqlite3.connect(checkpoint_path, timeout=30.)) as archive:
        archive.execute("CREATE TABLE IF NOT EXISTS replay (seal TEXT, case_key TEXT, result TEXT, "
                        "PRIMARY KEY (seal, case_key))")
        with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=setup) as pool:
            parity_results = execute_cases(pool, archive, seal, parity_cases, "Parity")
            parity = exact_parity(parity_results, frozen_stress)
            evidence = WORK / f"PARITY_{run_id}.json"
            with evidence.open("x", encoding="utf-8") as stream:
                json.dump(parity, stream, indent=2, allow_nan=False)
            if not all(row["passed"] for row in parity):
                raise ValueError(f"Parity must be exact before execution: {evidence}")
            print("Parity passed. All six checks have zero maximum difference.", flush=True)
            results_nominal = execute_cases(pool, archive, seal, nominal_cases, "Check 1")
            results_stress = execute_cases(pool, archive, seal, stress_cases, "Check 2")

    nominal_rows, stress_rows = list(old_rows), []
    for (run, model, policy, cutoff, _), row in results_nominal.items():
        nominal_rows.extend(dict(run=run, model=model, policy=policy, cutoff_m=cutoff, **value)
                            for value in row["scores"])
    for (run, model, policy, cutoff, deg), row in results_stress.items():
        stress_rows.append(dict(run=run, model=model, policy=policy, cutoff_m=cutoff, init_err_deg=deg,
                                zupt=True, **row["heading"]))
    from aggregate import aggregate
    staging = WORK / f"deliverables_{run_id}"
    staging.mkdir()
    checks = aggregate(pd.DataFrame(nominal_rows), pd.DataFrame(stress_rows), frozen_summary, frozen_stress, staging)
    assert {p.name for p in staging.iterdir()} == set(OUTPUT_FILES)
    complete = dict(
        status="COMPLETED", role="IMPLEMENTER", question_id="F6_CAUSAL_DX_FAIR_AND_STRESS_20261213",
        source_repository=dict(workspace=str(prior.ROOT), git_status="No local Git checkout at workspace root",
                               identity="SHA-256 of frozen source and calibrated assets"),
        started_at=start_time, completed_at=now(), elapsed_s=time.perf_counter() - started, exit_code=0,
        command=[sys.executable, *sys.argv], run_id=run_id, runtime=runtime,
        governance_sha256=governance, sha256={str(Path(__file__)): code_hash,
                                            str(WORK / "aggregate.py"): file_hash(WORK / "aggregate.py")},
        input_sha256=proven, parity=dict(status="PASS", max_abs_diff=0., cases=parity,
                                       frozen_nominal_archive_max_abs_diff=archive_diff),
        contract=dict(seeds=list(SEEDS), n_bootstrap=10000, bootstrap_seed=20261211,
                      aggregation="Per-recording median across seeds, then equal-recording mean",
                      bootstrap_scope="Paired initialization seed sensitivity for the fixed recordings",
                      cutoff="Strict longitudinal |x_hat - anchor_x| after the range update and before the s update",
                      truth="Original initial condition and scoring only. The eligibility decision uses filter state.",
                      neutral="Only alpha_mp is fixed at one. S5 packet power variance and all other settings are retained.",
                      nominal_zup=False, stress_zupt=True, stress_sign="Even seeds positive, odd seeds negative",
                      sensitivity="Fixed 1.8, 2.0 and 2.2 m for M3_global/S5_CAUSAL_DX_MP_NEUTRAL",
                      stress_thresholds={"primary_10deg": {"all_5_runs_converged_seeds": 20, "mirror_seeds": 0}}),
        n_replays=dict(nominal=len(results_nominal), stress=len(results_stress),
                       nominal_references_from_frozen_checkpoint=len(old_rows)//len(SEEDS)),
        gates=checks, frozen_step1b_decision=receipt["freeze_decision"]["status"],
        scope="Post-hoc software checks on the same eight recordings. Scenario adoption and field decisions are separate.",
        output_sha256={name: file_hash(staging / name) for name in OUTPUT_FILES})
    with (staging / "MANIFEST.json").open("x", encoding="utf-8") as stream:
        json.dump(complete, stream, indent=2, allow_nan=False)
    assert not OUT.exists()
    staging.rename(OUT)
    print(f"Verified four deliverables at {OUT}", flush=True)


if __name__ == "__main__":
    main()
