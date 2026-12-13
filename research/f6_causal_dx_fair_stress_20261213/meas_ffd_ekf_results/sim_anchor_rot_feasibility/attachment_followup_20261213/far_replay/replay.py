"""Post-hoc Step 1B replay and signed residual diagnostics on the frozen eight runs."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
import inspect
import json
import os
from pathlib import Path
import sys
import tempfile
import time

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
sys.path.insert(0, str(ROOT))
import run_step1b_across_freeze as frozen
from run_measured_ffd_ekf import AX_MAP, AY_MAP, file_hash, measured_seed_metrics, ref_positions
from run_step1_state_obs_extension import _STEP1_GROUPS

RESULTS = ROOT / "meas_ffd_ekf_results"
STAGE1 = RESULTS / "step1_state_obs_ext" / "step1_parity.json"
ORIGIN = RESULTS / "step1b_across_freeze"
POSE_SOURCE = RESULTS / "sim_anchor_rot_preflight_20261213" / "DYNAMIC_8RUNS_POSES.csv"
RT_CACHE = OUT.parent.parent / "rt_cache"
MODEL = "M3_global"
BASELINES = (frozen.BASELINE, frozen.FULL)
POLICIES = (*BASELINES, "S5_MP_NEUTRAL", "S5_FAR_S_OFF", "S5_BASELINE_NIS", "S5_UNCAPPED_BASELINE_NIS")
METRICS = ("head_rmse_deg", "xy_rmse_cm", "head_p95_deg", "xy_p95_cm", "mean_nees3")
MOD_SOURCE_SHA = "c457fc6f1e8ecb1838288f2c81e90fbaaf71f5a895130759eb1282e4497adecd"
CONTEXT = None


def load(name):
    return json.loads(Path(name).read_bytes())


def take_source(source, replacements):
    for old, new in replacements:
        if source.count(old) != 1:
            raise ValueError(f"Frozen intervention source mismatch: {old}")
        source = source.replace(old, new)
    return source


def split_replay(policy):
    if policy in BASELINES or policy == "S5_FAR_S_OFF":
        return frozen.replay_split
    namespace = vars(frozen).copy()
    source = inspect.getsource(frozen.replay_split)
    if policy == "S5_MP_NEUTRAL":
        source = take_source(source, [
            ('        alpha[finite] = np.clip(1. + (mp[finite] - calibration["mp_p90_db"]) / 3., 1., 4.)',
             "        alpha[finite] = 1.")])
    else:
        source = take_source(source, [
            ("    rrr = _measured_noise_spec(contract", 
             '    baseline_rss = _measured_noise_spec(calibration["baseline_rss0"][model], "baseline Rss")\n'
             "    rrr = _measured_noise_spec(contract"),
            ("                nis, accepted, _ = _measured_joseph(state, covariance, h, innovation, variance, _MEASURED_GATE)\n"
             "                polar_history.append(innovation)",
             "                nis, accepted = joseph_with_baseline_gate(\n"
             "                    state, covariance, h, innovation, variance,\n"
             "                    _measured_zone_variance(baseline_rss, xy[:, 0]), _MEASURED_GATE)\n"
             "                polar_history.append(innovation)")])
        namespace["joseph_with_baseline_gate"] = joseph_with_baseline_gate
        if policy == "S5_UNCAPPED_BASELINE_NIS":
            noise = take_source(inspect.getsource(frozen.split_noise_per_seed), [
                ("    rho = min(rho_floor, .90)", "    rho = rho_floor"),
                ("colored, 1e-4), rho, .90)", "colored, 1e-4), rho, np.nextafter(1., 0.))")])
            exec(compile(noise, "<uncapped RF covariance>", "exec"), namespace)
    exec(compile(source, f"<{policy} replay>", "exec"), namespace)
    return namespace["replay_split"]


def joseph_with_baseline_gate(state, covariance, h, innovation, update_variance, baseline_rss, gate):
    projected = np.einsum("si,sij,sj->s", h, covariance, h)
    gate_variance = projected + baseline_rss
    if not np.all(np.isfinite(gate_variance) & (gate_variance > 0.)):
        raise ValueError("Invalid baseline NIS denominator")
    nis = np.square(innovation) / gate_variance
    accepted = nis <= gate
    # The NIS screen uses frozen baseline R. Accepted rows update with adaptive R.
    if accepted.any():
        x = state[accepted].copy()
        p = covariance[accepted].copy()
        frozen._measured_joseph(x, p, h[accepted], innovation[accepted], update_variance[accepted], np.inf)
        state[accepted], covariance[accepted] = x, p
    return nis, accepted


def init_worker(bank, fits, drives, linear, calibration, contract):
    global CONTEXT
    frozen.init_worker(bank, fits, drives, linear, calibration, contract)
    CONTEXT = (drives, frozen.WORKER[1], calibration, contract)


def evaluate(case):
    run, policy = case
    drives, callbacks, calibration, contract = CONTEXT
    drive = drives[run]
    _, h, anchor = callbacks[run]
    lo, hi = drive.segments["full"]
    first = drive.controls.loc[drive.controls.t.between(lo, hi), "t"].iloc[0]
    start = ref_positions(drive.truth, [first])[0]
    rf_times = drive.rf.t.to_numpy(float)
    truth = ref_positions(drive.truth, rf_times)
    # A fixed offline mask isolates the causal contribution of the selected observations.
    far = np.abs(truth[:, 0] - anchor[0]) >= 2.
    if policy == "S5_FAR_S_OFF":
        rf = drive.rf.copy()
        rf.loc[far, "s"] = np.nan
        drive = replace(drive, rf=rf)
    variant = policy if policy in BASELINES else frozen.FULL
    trace = split_replay(policy)(drive, anchor, start, h[MODEL], MODEL, variant, False, 0, calibration, contract)
    active = drive.rf.t.between(lo, hi) & drive.rf.ok.eq(True)
    np.testing.assert_array_equal(trace["t"], rf_times[active])
    far = far[active]
    if policy == "S5_FAR_S_OFF":
        assert not trace["eligible_s"][far].any() and trace["eligible_s"][~far].all()
    scores = measured_seed_metrics(trace, drive.truth)
    assert tuple(scores.seed) == frozen.MEAS_STAGE_SEEDS
    assert np.isfinite(scores[list(METRICS)]).all(axis=None)
    seeds = scores[["seed", "mirror", *METRICS]].assign(run=run, policy=policy)
    overview = dict(run=run, policy=policy, n_txn=len(far), n_far=int(far.sum()),
                    mirror_seeds=int(scores.mirror.sum()),
                    **{metric: scores[metric].median() for metric in METRICS})
    overview["nees3"] = overview.pop("mean_nees3")
    for leg in ("r", "s"):
        eligible = trace["eligible_" + leg]
        overview["ns_" + leg] = int(eligible.sum())
        overview["nis_" + leg] = float(np.nanmean(trace["nis_" + leg])) if eligible.any() else np.nan
        overview["rej_" + leg] = trace["rejected_" + leg].sum() / max(eligible.sum(), 1)
    for field, key in (("mean_rho_spatial","rho_spatial"), ("mean_kappa_s","kappa_s"),
                       ("mean_kappa_r","kappa_r"), ("mean_alpha_mp","alpha_mp"),
                       ("mean_sig_pkt2","sig_pkt2"), ("mean_Rss_eff","Rss")):
        overview[field] = float(np.nanmean(trace[key])) if np.isfinite(trace[key]).any() else np.nan
    for name, condition in (("kappa_s_at_cap_pct", np.isclose(trace["kappa_s"], 19., atol=1e-12, rtol=0.)),
                            ("rho_near_one_pct", trace["rho_spatial"] > 1. - 1e-10)):
        overview[name] = 100. * condition.sum() / max(overview["ns_s"], 1)
    for zone, select in (("far", far), ("near_mid", ~far)):
        n = trace["eligible_s"][select].sum()
        overview["eligible_s_" + zone] = int(n)
        overview["rej_s_" + zone] = trace["rejected_s"][select].sum() / max(n, 1)
    return overview, seeds


def write_csv(name, data):
    data.to_csv(OUT / name, index=False, mode="x", lineterminator="\n")


def residuals(poses, drives, model):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from anchor_rot_open_loop import load_cache

    static = pd.read_csv(RT_CACHE / "static_899" / "POSES.csv", float_precision="round_trip")
    bound = static.x_map_m.agg(["min", "max"]).to_numpy() - AX_MAP
    sets = load_cache(RT_CACHE)
    rows = []
    for run, drive in drives.items():
        p = poses.loc[poses.run.eq(run)].reset_index(drop=True)
        selected = drive.rf.loc[drive.rf.ok.eq(True) & drive.rf.t.between(*drive.segments["full"])].reset_index(drop=True)
        np.testing.assert_array_equal(p.txn, selected.txn)
        np.testing.assert_array_equal(p.t_mono_s, selected.t)
        states = p[["x_map_m", "y_map_m", "yaw_rad"]].to_numpy(float)
        truth = ref_positions(drive.truth, selected.t.to_numpy(float))
        np.testing.assert_allclose(states[:, :2], truth[:, :2] + drive.offset, atol=1e-10, rtol=0)
        np.testing.assert_allclose(np.exp(1j * states[:, 2]), np.exp(1j * truth[:, 2]), atol=1e-10, rtol=0)
        pred = np.concatenate([model.predict_and_jacobian(block, MODEL)[0]
                               for block in np.array_split(states, max(1, len(states)//128))])
        table = sets[f"dynamic_{run}"]
        rt = table.loc[table.alpha_deg.eq(0) & table.max_depth.eq(0)].sort_values("pose_row")
        np.testing.assert_array_equal(rt.txn, selected.txn)
        np.testing.assert_array_equal(rt.t_mono_s, selected.t)
        d = states[:, 0] - AX_MAP
        z = np.select([d <= -2., d >= 2., np.abs(d) < .8], ["Far-x", "Far+x", "Near"], default="Mid")
        rows.append(p.assign(dx_m=d, zone=z, outside_static_sweep=(d < bound[0]) | (d > bound[1]),
            s_meas=selected.s, s_m3_global=pred, s_rt_los=rt.s_ideal.to_numpy(),
            residual_m3=selected.s-pred, residual_rt_los=selected.s-rt.s_ideal.to_numpy(),
            fp_A_dbm=selected.fp_A_dbm, fp_B_dbm=selected.fp_B_dbm,
            rx_A_dbm=selected.rx_A_dbm, rx_B_dbm=selected.rx_B_dbm))
    data = pd.concat(rows, ignore_index=True)
    assert len(data) == 9482 and not data[["run","txn"]].duplicated().any()
    assert np.isfinite(data[["s_meas", "s_m3_global", "s_rt_los"]]).all(axis=None)
    write_csv("SIGNED_RESIDUALS.csv", data)
    groups = []
    for (run, zone), part in data.groupby(["run","zone"], sort=True):
        residual = part.residual_m3.to_numpy()
        groups.append(dict(run=run, zone=zone, n_txn=len(part),
            dx_min_m=part.dx_m.min(), dx_max_m=part.dx_m.max(),
            outside_sweep_n=int(part.outside_static_sweep.sum()),
            s_meas_median=part.s_meas.median(), s_m3_median=part.s_m3_global.median(),
            residual_m3_mean=residual.mean(), residual_m3_std=residual.std(),
            residual_m3_rmse=np.sqrt(np.mean(residual**2)),
            residual_rt_los_rmse=np.sqrt(np.mean(part.residual_rt_los**2)),
            s_flipped_m3_rmse=np.sqrt(np.mean((part.s_meas+part.s_m3_global)**2))))
    write_csv("SIGNED_RESIDUAL_SUMMARY.csv", pd.DataFrame(groups))

    figure, axes = plt.subplots(4, 2, figsize=(11, 10), sharex=True, sharey=True, layout="constrained")
    for ax, run in zip(axes.flat, frozen.RUNS):
        part = data.loc[data.run.eq(run)]
        ax.axvspan(*bound, alpha=.1, color="#6c7e54")
        ax.axvline(-2, color="0.55", lw=.8, ls="--")
        ax.axvline(2, color="0.55", lw=.8, ls="--")
        ax.axhline(0, color="0.42", lw=.8)
        ax.scatter(part.dx_m, part.residual_m3, s=5, alpha=.35, color="#174f80", linewidths=0)
        ax.set_title(run)
    figure.suptitle("Measured minus M3_global polarization at map-ICP poses\n"
                    "Shading shows static sweep extent. Dashed lines mark the Far boundaries.")
    figure.supxlabel("Along-corridor distance from anchor (m)")
    figure.supylabel("Signed residual in s")
    figure.savefig(OUT / "SIGNED_RESIDUALS_BY_RUN.png", dpi=150)
    plt.close(figure)
    return bound.tolist()


def main():
    started = time.perf_counter()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    args.step1_parity = STAGE1
    paths = ("short-cache", "prepared-reference", "phase2b-parity", "bc2-root",
             "analysis-root", "eq5-data", "sweep-3zone-dir", "corridor-zip")
    for flag in (*paths, "bank257"):
        setattr(args, flag.replace("-", "_"), None)
    frozen.frozen_defaults(args, paths)
    receipt_file = ORIGIN / "step1b_parity.json"
    receipt = load(receipt_file)
    assert file_hash(Path(frozen.__file__)) == MOD_SOURCE_SHA and receipt["status"] == "COMPLETED"
    assert receipt["freeze_decision"]["status"] == "NO_GO"
    for name,digest in receipt["output_sha256"].items():
        assert file_hash(ORIGIN / name) == digest
    observed_hashes = {"input_sha256": {}, "gates": {}}
    _, phase2b = frozen.verify_inputs(args, observed_hashes)
    with tempfile.TemporaryDirectory(prefix="measured_replay_", dir=OUT) as scratch:
        model, drives, linear = frozen.step1.prepare_baseline(args, Path(scratch), observed_hashes, phase2b)
    for path, digest in observed_hashes["input_sha256"].items():
        assert digest == receipt["input_sha256"][path], path
    manifest = load(POSE_SOURCE.with_name("DYNAMIC_8RUNS_POSE_MANIFEST.json"))
    assert file_hash(POSE_SOURCE) == manifest["output_sha256"]
    for path in [*args.bank257, args.phase2b_parity, ROOT / "meas_ffd_forward.py",
                 ROOT / "run_measured_ffd_ekf.py", ROOT / "run_step1_state_obs_extension.py"]:
        assert file_hash(path) == receipt["input_sha256"][str(path)], path
    for policy in POLICIES:
        split_replay(policy)
    print("Frozen sources verified. Starting eight-recording replay.", flush=True)

    calibration = receipt["stationary_calibration"]
    contract = phase2b["blind_contract"]
    cases = [(run, policy) for run in frozen.RUNS for policy in POLICIES]
    initializer = (args.bank257, model.fits, drives, linear, calibration, contract)
    all_rows, all_seeds = [], []
    with ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker, initargs=initializer) as pool:
        tasks = {pool.submit(evaluate, case): case for case in cases}
        bounds = residuals(pd.read_csv(POSE_SOURCE, float_precision="round_trip"), drives, model)
        print("Signed residual plot and tables generated.", flush=True)
        for future in as_completed(tasks):
            row, seeds = future.result()
            all_rows.append(row)
            all_seeds.append(seeds)
            if len(all_rows) % 4 == 0 or len(all_rows) == len(cases):
                print(f"Replays completed {len(all_rows)}/{len(cases)}", flush=True)
    overview = pd.DataFrame(all_rows).sort_values(["run", "policy"])
    seeds = pd.concat(all_seeds).sort_values(["run", "policy", "seed"])
    assert len(overview) == len(cases) and len(seeds) == 20 * len(cases)
    assert not seeds[["run","policy","seed"]].duplicated().any()
    assert overview.groupby("run").ns_r.nunique().eq(1).all()
    assert overview.loc[overview.policy.ne("S5_FAR_S_OFF"), "ns_s"].eq(
        20 * overview.loc[overview.policy.ne("S5_FAR_S_OFF"), "n_txn"]).all()

    old = pd.read_csv(ORIGIN / "step1b_stageB_summary.csv", float_precision="round_trip")
    old = old.loc[old.aggregation.eq("recording") & old.model.eq(MODEL) & old.variant.isin(BASELINES)
                  & ~old.zupt & old.init_err_deg.eq(0)].set_index(["run","variant"], verify_integrity=True)
    got = overview.loc[overview.policy.isin(BASELINES)].set_index(["run","policy"], verify_integrity=True)
    columns = list(set(old.columns) & set(got.columns))
    diffs = np.abs(got[columns].to_numpy(float) - old.loc[got.index, columns].to_numpy(float))
    max_err = float(np.max(diffs))
    assert np.isfinite(max_err) and max_err < 1e-9, max_err

    picks = np.random.default_rng(20261211).integers(0,20,(10000,20))
    cols = ["head_rmse_deg", "xy_rmse_cm", "mean_nees3"]
    records = {}
    for (policy,run),vals in seeds.groupby(["policy","run"]):
        raw = vals[cols].to_numpy()
        records[policy,run] = (np.median(raw, axis=0), np.median(raw[picks], axis=1))
    groups = {**_STEP1_GROUPS, **{run: (run,) for run in frozen.RUNS}}
    summary = []
    for policy in POLICIES:
        for group, runs in groups.items():
            point = np.mean([records[policy,run][0] for run in runs], axis=0)
            row = dict(group=group, policy=policy, recordings=len(runs),
                       mirror_seeds=int(overview.loc[overview.policy.eq(policy)&overview.run.isin(runs), "mirror_seeds"].sum()))
            for i,key in enumerate(("head_rmse_deg","xy_rmse_cm","nees3")):
                row[key] = point[i]
                for comparator, label in ((frozen.BASELINE, "S1"), (frozen.FULL,"S5")):
                    base = np.mean([records[comparator,run][0] for run in runs], axis=0)
                    contrast = np.mean([records[policy,run][1]-records[comparator,run][1] for run in runs], axis=0)
                    lo,hi = np.quantile(contrast[:,i],[.025,.975])
                    row.update({f"{key}_delta_vs_{label}":point[i]-base[i],f"{key}_ci_lo_vs_{label}":lo,f"{key}_ci_hi_vs_{label}":hi})
            summary.append(row)
    write_csv("REPLAY_RECORDING.csv", overview)
    write_csv("REPLAY_SEEDS.csv", seeds)
    summary = pd.DataFrame(summary)
    write_csv("REPLAY_GROUP_SUMMARY.csv", summary)
    result = dict(question_id="F6_ANCHOR_ROT_FEASIBILITY_20261213/FAR_ABLATIONS", role="IMPLEMENTER",
        status="POST_HOC_COMPLETE", command=[sys.executable,*sys.argv],
        started_run_id=os.environ.get("MANAGED_PROCESS_RUN_ID"), seconds=time.perf_counter()-started,
        recorded_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat(), n_cases=len(cases), n_seed_results=len(seeds),
        baseline_max_metric_diff=max_err, static_sweep_dx_bounds_m=bounds, variants=list(POLICIES),
        scope="All 8 real recordings, M3_global, original nominal 20 seeds and range/DR. Gate cutoff uses offline map-ICP delta x.",
        uncapped="Original dynamic rho ceiling 0.90 removed; rho may approach machine 1 from below. NIS uses JPJ^T plus positional baseline Rss0; update uses adaptive R.",
        boot="Paired within-recording seed sensitivity and equal-recording mean, not independent RF replicates.",
        sha256={p.name:file_hash(p) for p in sorted(OUT.iterdir()) if p.is_file()},
        input_sha256={**observed_hashes["input_sha256"], str(receipt_file):file_hash(receipt_file),
                      str(POSE_SOURCE):file_hash(POSE_SOURCE)},
        governance_sha256=receipt["governance_sha256"])
    with (OUT / "MANIFEST.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(summary.loc[summary.group.isin(["Straight3","All8","A2_R20"]),
                      ["group","policy","head_rmse_deg","xy_rmse_cm","nees3"]].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
