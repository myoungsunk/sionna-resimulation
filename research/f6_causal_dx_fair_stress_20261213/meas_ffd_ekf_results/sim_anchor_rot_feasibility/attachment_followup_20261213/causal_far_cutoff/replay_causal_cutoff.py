"""Replay a per-seed longitudinal cutoff on the eight frozen Step 1B recordings."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import inspect
import json
import os
from pathlib import Path
import sys
import tempfile
import time

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / "far_replay"))
import replay as prior
from replay import file_hash, frozen, measured_seed_metrics, ref_positions

import numpy as np
import pandas as pd

CUTOFF = 2.0
BASES = (frozen.BASELINE, frozen.FULL)
PARITY_RUNS = ("A2_R20", "B")
LABELS = {frozen.BASELINE: "S1_CAUSAL_DX", frozen.FULL: "S5_CAUSAL_DX"}
MODEL = prior.MODEL
METRICS = list(prior.METRICS)
REPLAY = None


def split_noise(history, packet_history, full, packet, floor, rho_floor, alpha, use_features):
    rho = np.minimum(rho_floor, .90)
    spatial_var = floor.copy()
    if np.any(full):
        innovations = np.ascontiguousarray(history[:, full])
        previous = innovations[:-1]
        following = innovations[1:]
        left = previous - previous.mean(axis=0)
        right = following - following.mean(axis=0)
        gamma0 = innovations.var(axis=0, ddof=1)
        gamma1 = np.sum(left * right, axis=0) / (len(innovations) - 2)
        white_history = np.ascontiguousarray(packet_history[:, full])
        white = white_history.mean(axis=0) if use_features else white_history[:, 0].mean()
        colored = np.maximum(0., gamma0 - white)
        rho[full] = np.clip(gamma1 / np.maximum(colored, 1e-4), rho[full], .90)
        spatial_var[full] = np.maximum(floor[full], colored)
    kappa = (1. + rho) / (1. - rho)
    return packet + kappa * alpha * spatial_var, rho, kappa


def make_replay():
    source = inspect.getsource(frozen.replay_split)
    start = source.index("            if np.isfinite(s_meas[xi]):")
    end = source.index("            state_trace[xi]", start)
    eligibility = """            cutoff_dx = state[:, 0] - anchor[0]
            numeric["cutoff_dx"][xi] = cutoff_dx
            ids = np.flatnonzero(np.isfinite(s_meas[xi]) & (np.abs(cutoff_dx) < cutoff_m))
            if len(ids):
                active_state, active_cov = state[ids], covariance[ids]
                prediction, dx, dy, dyaw = (np.broadcast_to(np.asarray(v, dtype=float), (len(ids),))
                                            for v in polarization(*active_state[:, :3].T))
                jac = np.column_stack((dx, dy, dyaw))
                if not np.isfinite(prediction).all() or not np.isfinite(jac).all():
                    raise ValueError("Nonfinite polarization observation model")
                h = np.zeros_like(active_state)
                h[:, :3] = jac
                innovation = s_meas[xi] - prediction
                xy = active_state[:, :2] - anchor
                pkt = (packet_variance(power[xi], xy, calibration) if use_features
                       else np.full(len(ids), calibration["s_pkt_var"]))
                floor = _measured_zone_variance(spatial, xy[:, 0])
                motion = (travel - last_travel[ids]) / .20
                if scale_rad is not None:
                    motion = np.hypot(motion, (turn - last_turn[ids]) / scale_rad)
                rho_floor = np.maximum(2. / 3., np.exp(-motion))
                full = n_history[ids] == _MEASURED_WINDOW
                variance, rho, kappa = split_noise(
                    polar_history[:, ids], packet_history[:, ids], full,
                    pkt, floor, rho_floor, alpha[xi], use_features)
                nis, accepted, _ = _measured_joseph(active_state, active_cov, h, innovation, variance, _MEASURED_GATE)
                state[ids], covariance[ids] = active_state, active_cov
                polar_history[:-1, ids] = polar_history[1:, ids]
                packet_history[:-1, ids] = packet_history[1:, ids]
                polar_history[-1, ids], packet_history[-1, ids] = innovation, pkt
                n_history[ids] = np.minimum(n_history[ids] + 1, _MEASURED_WINDOW)
                last_travel[ids], last_turn[ids] = travel, turn
                for key, value in (("nis_s", nis), ("Rss", variance), ("rho_spatial", rho), ("kappa_s", kappa),
                                   ("alpha_mp", alpha[xi]), ("sig_pkt2", pkt)):
                    numeric[key][xi, ids] = value
                flags["eligible_s"][xi, ids], flags["rejected_s"][xi, ids] = True, ~accepted
"""
    source = prior.take_source(source, [
        ("calibration, contract):", "calibration, contract, cutoff_m):"),
        ("    polar_history, packet_history = deque(maxlen=_MEASURED_WINDOW), deque(maxlen=_MEASURED_WINDOW)",
         "    polar_history = np.empty((_MEASURED_WINDOW, n))\n"
         "    packet_history = np.empty_like(polar_history)\n"
         "    n_history = np.zeros(n, dtype=int)\n"
         "    last_travel, last_turn = np.zeros(n), np.zeros(n)"),
        ('"alpha_mp", "sig_pkt2")}', '"alpha_mp", "sig_pkt2", "cutoff_dx")}'),
        ("    travel = last_travel = turn = last_turn = 0.", "    travel = turn = 0."),
        (source[start:end], eligibility),
    ])
    env = dict(vars(frozen), split_noise=split_noise)
    exec(compile(source, "frozen_replay_with_causal_cutoff", "exec"), env)
    return env["replay_split"]


def init_worker(*args):
    global REPLAY
    frozen.init_worker(*args)
    REPLAY = make_replay()


def evaluate(case):
    run, variant = case
    drives, callbacks, calibration, contract = frozen.WORKER
    drive = drives[run]
    _, h, anchor = callbacks[run]
    lo, hi = drive.segments["full"]
    first = drive.controls.loc[drive.controls.t.between(lo, hi), "t"].iloc[0]
    start = ref_positions(drive.truth, [first])[0]
    args = (drive, anchor, start, h[MODEL], MODEL, variant, False, 0, calibration, contract)
    parity = None
    if run in PARITY_RUNS:
        origin = frozen.replay_split(*args)
        unlimited = REPLAY(*args, cutoff_m=np.inf)
        parity = {}
        for field, expected in origin.items():
            found = unlimited[field]
            if field in ("state", "P"):
                np.testing.assert_allclose(found, expected, rtol=0, atol=1e-10)
                parity[field] = np.max(np.abs(found - expected)).item()
            elif field in ("t", "seed") or expected.dtype == bool:
                np.testing.assert_array_equal(found, expected)
            else:
                np.testing.assert_allclose(found, expected, rtol=1e-9, atol=1e-10)
        old = measured_seed_metrics(origin, drive.truth)[METRICS]
        new = measured_seed_metrics(unlimited, drive.truth)[METRICS]
        np.testing.assert_allclose(new, old, rtol=1e-9, atol=1e-11)
        parity["metric"] = np.max(np.abs(new.to_numpy() - old.to_numpy())).item()

    trace = REPLAY(*args, cutoff_m=CUTOFF)
    active = drive.rf.t.between(lo, hi) & drive.rf.ok.eq(True)
    txn = drive.rf.loc[active]
    np.testing.assert_array_equal(trace["t"], txn.t)
    finite = np.isfinite(txn.s.to_numpy(float))[:, None]
    dx = trace["cutoff_dx"]
    eligible = trace["eligible_s"]
    assert np.isfinite(dx).all()
    np.testing.assert_array_equal(eligible, finite & (np.abs(dx) < CUTOFF))
    predicted_range = txn.pair_leg.eq("A").to_numpy() & txn.range_direct_m.between(.5, 15., inclusive="neither").to_numpy()
    np.testing.assert_array_equal(trace["eligible_r"], np.broadcast_to(predicted_range[:, None], eligible.shape))

    # Map-ICP is used after replay for scoring and to compare the eligibility masks.
    truth_dx = ref_positions(drive.truth, trace["t"])[:, 0] - anchor[0]
    far = np.abs(truth_dx) >= CUTOFF
    score = measured_seed_metrics(trace, drive.truth)
    assert tuple(score.seed) == frozen.MEAS_STAGE_SEEDS
    assert np.isfinite(score[METRICS]).all(axis=None)
    label = LABELS[variant]
    record = {"run": run, "policy": label, "n_txn": len(txn),
              "range_eligible_seed_txn": int(trace["eligible_r"].sum()),
              "range_rejected_seed_txn": int(trace["rejected_r"].sum()),
              "s_eligible_seed_txn": int(eligible.sum()),
              "s_rejected_seed_txn": int(trace["rejected_s"].sum()),
              "s_eligible_true_far_seed_txn": int(eligible[far].sum()),
              "s_finite_true_far_seed_txn": int(finite[far].sum()) * eligible.shape[1],
              "s_dropped_true_near_mid_seed_txn": int((finite[~far] & ~eligible[~far]).sum()),
              "s_finite_true_near_mid_seed_txn": int(finite[~far].sum()) * eligible.shape[1]}
    masks = pd.DataFrame(dict(run=run, policy=label, txn=txn.txn, t=txn.t, map_icp_dx_m=truth_dx,
                              estimated_dx_min_m=dx.min(axis=1), estimated_dx_max_m=dx.max(axis=1),
                              s_eligible_seeds=eligible.sum(axis=1)))
    return (record, score[["seed", "mirror", *METRICS]].assign(run=run, policy=label), masks, parity)


def write_csv(name, data):
    data.to_csv(OUT / name, mode="x", index=False, lineterminator="\n")


def main():
    started = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    args.step1_parity = prior.STAGE1
    flags = ("short-cache", "prepared-reference", "phase2b-parity", "bc2-root",
             "analysis-root", "eq5-data", "sweep-3zone-dir", "corridor-zip")
    for flag in (*flags, "bank257"):
        setattr(args, flag.replace("-", "_"), None)
    frozen.frozen_defaults(args, flags)
    receipt_path = prior.ORIGIN / "step1b_parity.json"
    receipt = prior.load(receipt_path)
    assert file_hash(Path(frozen.__file__)) == prior.MOD_SOURCE_SHA and receipt["status"] == "COMPLETED"
    assert receipt["freeze_decision"]["status"] == "NO_GO"
    hashes = {str(receipt_path): file_hash(receipt_path),
              str(prior.OUT / "MANIFEST.json"): file_hash(prior.OUT / "MANIFEST.json")}
    for name, digest in receipt["output_sha256"].items():
        assert file_hash(prior.ORIGIN / name) == digest

    observed = {"input_sha256": {}, "gates": {}}
    _, phase2b = frozen.verify_inputs(args, observed)
    with tempfile.TemporaryDirectory(prefix="causal_replay_", dir=OUT) as scratch:
        model, drives, linear = frozen.step1.prepare_baseline(args, Path(scratch), observed, phase2b)
    for path, digest in observed["input_sha256"].items():
        assert digest == receipt["input_sha256"][path], path
    for path in (*args.bank257, args.phase2b_parity, *(prior.ROOT / name for name in
                 ("meas_ffd_forward.py", "run_measured_ffd_ekf.py", "run_step1_state_obs_extension.py"))):
        hashes[str(path)] = file_hash(path)
        assert hashes[str(path)] == receipt["input_sha256"][str(path)], path
    for name in ("REPLAY_SEEDS.csv", "REPLAY_RECORDING.csv"):
        path = prior.OUT / name
        hashes[str(path)] = file_hash(path)
        assert hashes[str(path)] == prior.load(prior.OUT / "MANIFEST.json")["sha256"][name]

    make_replay()
    boundary = np.array([-CUTOFF, np.nextafter(-CUTOFF, 0.), np.nextafter(CUTOFF, 0.), CUTOFF])
    np.testing.assert_array_equal(np.abs(boundary) < CUTOFF, [False, True, True, False])
    print("Frozen inputs and strict cutoff verified. Running the eight recordings.", flush=True)
    cases = [(run, variant) for run in frozen.RUNS for variant in BASES]
    setup = args.bank257, model.fits, drives, linear, receipt["stationary_calibration"], phase2b["blind_contract"]
    checks, records, seeds, masks = {}, [], [], []
    with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=setup) as pool:
        jobs = {pool.submit(evaluate, case): case for case in cases}
        for job in as_completed(jobs):
            record, seed, mask, parity = job.result()
            records.append(record)
            seeds.append(seed)
            masks.append(mask)
            if parity is not None:
                checks["/".join(jobs[job])] = parity
            print(f"{len(records)}/{len(cases)} {jobs[job]}", flush=True)
    diag = pd.DataFrame(records).sort_values(["run", "policy"])
    seed_data = pd.concat(seeds, ignore_index=True).sort_values(["run", "policy", "seed"])
    assert len(seed_data) == len(cases) * 20
    assert not seed_data[["run", "policy", "seed"]].duplicated().any()
    assert diag.groupby("policy").n_txn.sum().eq(9482).all()
    old = pd.read_csv(prior.OUT / "REPLAY_SEEDS.csv", float_precision="round_trip")
    past = old.loc[old.policy.isin([*BASES, "S5_FAR_S_OFF"]), seed_data.columns]
    all_seeds = pd.concat([seed_data, past], ignore_index=True)
    assert not all_seeds[["run", "policy", "seed"]].duplicated().any()
    past_records = pd.read_csv(prior.OUT / "REPLAY_RECORDING.csv").set_index(["run", "policy"])
    for row in diag.itertuples(index=False):
        base_variant = next(base for base, label in LABELS.items() if label == row.policy)
        assert row.range_eligible_seed_txn == past_records.loc[(row.run, base_variant), "ns_r"]

    picks = np.random.default_rng(20261211).integers(0, 20, (10000, 20))
    metrics = ("head_rmse_deg", "xy_rmse_cm", "mean_nees3")
    group_members = {key: prior._STEP1_GROUPS[key] for key in ("All8", "Straight3", "Turning5")}
    group_members.update({run: (run,) for run in frozen.RUNS})
    policies = {policy: {} for policy in all_seeds.policy.unique()}
    for (policy, run), part in all_seeds.groupby(["policy", "run"]):
        raw = part.sort_values("seed")[list(metrics)].to_numpy()
        assert len(raw) == 20
        policies[policy][run] = (np.median(raw, axis=0), np.median(raw[picks], axis=1), int(part.mirror.sum()))
    summary = []
    for group, runs in group_members.items():
        for policy, by_run in policies.items():
            group_point = np.mean([by_run[run][0] for run in runs], axis=0)
            row = dict(group=group, policy=policy, recordings=len(runs),
                       mirror_seeds=sum(by_run[run][2] for run in runs))
            row.update(dict(zip(metrics, group_point)))
            if policy in LABELS.values():
                for reference in (*BASES, "S5_FAR_S_OFF"):
                    boot = np.mean([by_run[run][1] - policies[reference][run][1] for run in runs], axis=0)
                    delta = group_point - np.mean([policies[reference][run][0] for run in runs], axis=0)
                    for j, name in enumerate(metrics):
                        low, high = np.quantile(boot[:, j], [.025, .975])
                        row.update({f"{name}_delta_{reference}": delta[j],
                                    f"{name}_p025_{reference}": low, f"{name}_p975_{reference}": high})
            summary.append(row)
    summary = pd.DataFrame(summary)
    write_csv("REPLAY_GROUP_SUMMARY.csv", summary)
    write_csv("REPLAY_RECORDING_GATE_COUNTS.csv", diag)
    write_csv("REPLAY_CAUSAL_SEEDS.csv", seed_data)
    write_csv("REPLAY_ELIGIBILITY_BY_TXN.csv", pd.concat(masks, ignore_index=True).sort_values(["run", "policy", "t"]))
    payload = dict(question_id="F6_ANCHOR_ROT_FEASIBILITY_20261213/CAUSAL_FAR_CUTOFF",
                   status="POST_HOC_DIAGNOSTIC_COMPLETE", command=[sys.executable, *sys.argv],
                   recorded_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat(),
                   seconds=time.perf_counter() - started, new_replay_cases=len(cases),
                   new_seed_results=len(seed_data), strict_cutoff_m=CUTOFF, uncut_parity=checks,
                   gate="Absolute longitudinal drive-frame x difference from the existing anchor, after the range update and before the polarization update, separately for each seed.",
                   noise_history="Eligible attempts retain the frozen behavior of including NIS rejects. Each seed's last 20 eligible attempts are kept. Motion since its last attempt feeds the motion floor.",
                   truth_use="Frozen initial condition, scoring, and retrospective mask evaluation only. The cutoff is fixed and map-ICP is not read by the gate.",
                   comparison="Fixed eight recordings. Paired seed resampling measures initialization sensitivity within the recordings.",
                   frozen_adoption_decision=receipt["freeze_decision"]["status"],
                   input_sha256={**observed["input_sha256"], **hashes},
                   sha256={p.name: file_hash(p) for p in OUT.iterdir() if p.is_file()})
    with (OUT / "MANIFEST.json").open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=2, allow_nan=False)
    print(summary.loc[summary.group.isin([*group_members.keys()][:3] + ["A2_R20"]),
                      ["group", "policy", *metrics]].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
