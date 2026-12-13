"""Assemble the paired finite-recording comparisons for the causal cutoff batch."""
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from run_step1_state_obs_extension import _STEP1_GROUPS, _STEP1_STRESS_RUNS

MODELS = ("M0", "M3_global", "M3_radial", "LUT5", "M5")
S5 = "S5_CAUSAL_DX"
NEUTRAL = "S5_CAUSAL_DX_MP_NEUTRAL"
S1 = "S1_CAUSAL_DX"
BASELINE = "S1_A1b"
POLICIES = (S5, NEUTRAL, S1)
RUNS = tuple(_STEP1_GROUPS["All8"])
SEEDS = tuple(range(10, 30))
METRICS = ("head_rmse_deg", "xy_rmse_cm", "mean_nees3")
STRESS_METRICS = ("last60_rmse_deg", "seeds_conv10", "mirror_seeds", "flipped_180")
GROUPS = {**_STEP1_GROUPS, **{run: (run,) for run in RUNS}}
NOMINAL_KEY = ["run", "model", "policy", "cutoff_m"]
STRESS_KEY = ["run", "model", "policy", "init_err_deg"]
BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 20261211


def require_keys(actual, expected, context):
    if actual != expected:
        raise ValueError(f"{context} different keys: missing={expected - actual}; unexpected={actual - expected}")


def nominal_evidence(nominal):
    candidates = set(product(MODELS, (S5, NEUTRAL), (2.0,)))
    candidates.update(product(("M3_global", "M5"), (S1,), (2.0,)))
    sensitivity = set(product(("M3_global",), (NEUTRAL,), (1.8, 2.2)))
    controls = {(model, BASELINE, None) for model in MODELS} | {("H0", "H0", None)}
    expected = set(product(RUNS, candidates | sensitivity | controls))
    pulls = np.random.default_rng(BOOTSTRAP_SEED).integers(
        0, len(SEEDS), size=(BOOTSTRAP_DRAWS, len(SEEDS)))

    cases = {}
    for (run, model, policy, cutoff), frame in nominal.groupby(NOMINAL_KEY, dropna=False, sort=False):
        ordered = frame.sort_values("seed")
        if tuple(ordered.seed) != SEEDS or not ordered.mirror.isin([0, 1]).all():
            raise ValueError(f"Invalid per-seed evidence: {run}/{model}/{policy}/{cutoff}")
        data = ordered[list(METRICS)].to_numpy(float)
        if not np.isfinite(data).all():
            raise ValueError(f"Nonfinite per-seed evidence: {run}/{model}/{policy}/{cutoff}")
        key = (model, policy, None if pd.isna(cutoff) else float(cutoff))
        cases[run, key] = (np.median(data, axis=0), np.median(data[pulls], axis=1), int(ordered.mirror.sum()))
    require_keys(set(cases), expected, "nominal")
    return cases, candidates, controls


def reference_parity(cases, controls, summary):
    rows = summary.loc[summary.aggregation.eq("recording") & summary.init_err_deg.eq(0)
                       & ~summary.zupt.astype(bool)].set_index(["run", "model", "variant"], verify_integrity=True)
    maximum = 0.0
    for model, policy, cutoff in controls:
        for run in RUNS:
            point, _, mirrors = cases[run, (model, policy, cutoff)]
            frozen = rows.loc[(run, model, "S0_B0" if model == "H0" else policy)]
            expected = frozen[["head_rmse_deg", "xy_rmse_cm", "nees3"]].to_numpy(float)
            if not np.isfinite(expected).all() or int(frozen.mirror_seeds) != mirrors:
                raise ValueError(f"Invalid frozen reference: {run}/{model}/{policy}")
            maximum = max(maximum, float(np.max(np.abs(point - expected))))
    if maximum > 1e-9:
        raise ValueError(f"Frozen H0/S1 nominal aggregate differs by {maximum:.17g}")
    return maximum


def with_comparisons(cases, cells):
    rows = []
    for group, runs in GROUPS.items():
        grouped = {}
        for key in cells:
            records = [cases[run, key] for run in runs]
            grouped[key] = (np.mean([r[0] for r in records], axis=0),
                            np.mean([r[1] for r in records], axis=0),
                            sum(r[2] for r in records))
        for key in cells:
            model, policy, cutoff = key
            point, draws, mirrors = grouped[key]
            row = dict(group=group, n_recordings=len(runs), seeds_per_recording=len(SEEDS),
                       model=model, policy=policy, cutoff_m=cutoff, mirror_seeds=mirrors,
                       **dict(zip(METRICS, point)))
            references = (("H0", ("H0", "H0", None)),
                          ("M5_same_policy", ("M5", policy, cutoff)),
                          ("uncut_S1_A1b", (model, BASELINE, None)))
            for label, comparator in references:
                if comparator not in grouped:
                    continue
                base_point, base_draws, _ = grouped[comparator]
                bounds = np.quantile(draws - base_draws, [0.025, 0.975], axis=0)
                for metric, delta, low, high in zip(METRICS, point - base_point, *bounds):
                    row[f"{metric}_delta_vs_{label}"] = delta
                    row[f"{metric}_ci_lo_vs_{label}"] = low
                    row[f"{metric}_ci_hi_vs_{label}"] = high
            rows.append(row)
    return pd.DataFrame(rows)


def cutoff_sensitivity(cases):
    rows = []
    for group in ("All8", "Straight3", "Turning5", "B"):
        runs = GROUPS[group]
        reg = {
            cutoff: [cases[run, ("M3_global", NEUTRAL, cutoff)] for run in runs]
            for cutoff in (1.8, 2.0, 2.2)
        }
        base_point = np.mean([item[0] for item in reg[2.0]], axis=0)
        base_boot = np.mean([item[1] for item in reg[2.0]], axis=0)
        for cutoff, records in reg.items():
            point = np.mean([item[0] for item in records], axis=0)
            boot = np.mean([item[1] for item in records], axis=0)
            bounds = np.quantile(boot - base_boot, [0.025, 0.975], axis=0)
            row = dict(group=group, n_recordings=len(runs), seeds_per_recording=len(SEEDS),
                       model="M3_global", policy=NEUTRAL, cutoff_m=cutoff,
                       mirror_seeds=sum(item[2] for item in records), **dict(zip(METRICS, point)))
            for metric, delta, low, high in zip(METRICS, point - base_point, *bounds):
                row[f"{metric}_delta_vs_2m"] = delta
                row[f"{metric}_ci_lo_vs_2m"] = low
                row[f"{metric}_ci_hi_vs_2m"] = high
            rows.append(row)
    return pd.DataFrame(rows)


def stress_comparisons(stress, frozen_stress):
    expected = set(product(_STEP1_STRESS_RUNS, MODELS, POLICIES, (10, 30)))
    index = stress.set_index(STRESS_KEY, verify_integrity=True)
    require_keys(set(index.index), expected, "stress")
    baseline = frozen_stress.loc[frozen_stress.variant.eq(BASELINE) & frozen_stress.zupt.astype(bool),
                                 ["run", "model", "init_err_deg", *STRESS_METRICS]]
    baseline = baseline.rename(columns={c: f"{c}_uncut_S1_A1b" for c in STRESS_METRICS})
    rows = stress.merge(baseline, on=["run", "model", "init_err_deg"], validate="many_to_one", how="left")
    for metric in STRESS_METRICS:
        base = f"{metric}_uncut_S1_A1b"
        if not np.isfinite(rows[[metric, base]].to_numpy(float)).all():
            raise ValueError(f"Nonfinite stress metric or absent uncut reference: {metric}")
        if metric != "last60_rmse_deg":
            for col in (metric, base):
                if not rows[col].isin(range(1 + len(SEEDS))).all():
                    raise ValueError(f"Invalid stress seed counts: {col}")
        rows[f"{metric}_delta_vs_uncut_S1_A1b"] = rows[metric] - rows[base]
    rows["zupt"] = True
    rows["n_seeds"] = len(SEEDS)
    return rows.sort_values(STRESS_KEY).reset_index(drop=True)


def comparison_gates(fair, initial):
    index = fair.set_index(["group", "model", "policy", "cutoff_m"], verify_integrity=True)
    checks = {}
    for policy in POLICIES:
        gaps = {}
        for group in ("All8", "Straight3", "Turning5"):
            row = index.loc[group, "M3_global", policy, 2.0]
            m5 = index.loc[group, "M5", policy, 2.0]
            head = float(row["head_rmse_deg_delta_vs_M5_same_policy"])
            xy = float(row["xy_rmse_cm_delta_vs_M5_same_policy"])
            gaps[group] = dict(m3_minus_m5_head_deg=head, m3_minus_m5_xy_cm=xy,
                               m5_head_rmse_deg=float(m5.head_rmse_deg),
                               within_half_degree_and_1cm=bool(abs(head) <= .5 and abs(xy) <= 1.0),
                               within_half_degree_and_2cm=bool(abs(head) <= .5 and abs(xy) <= 2.0),
                               m5_head_below_3deg_and_ahead_by_over_point8=bool(
                                   m5.head_rmse_deg < 3.0 and head > .8))
        checks[policy] = gaps

    stress = {}
    for (model, policy), part in initial.groupby(["model", "policy"], sort=False):
        ten = part.loc[part.init_err_deg.eq(10)]
        thirty = part.loc[part.init_err_deg.eq(30)]
        stress[f"{model}/{policy}"] = dict(
            frozen_10deg_convergence_non_degradation=bool(ten.seeds_conv10_delta_vs_uncut_S1_A1b.ge(0).all()),
            all_five_10deg_converged_20_of_20_and_zero_mirrors=bool(
                ten.seeds_conv10.eq(len(SEEDS)).all() and ten.mirror_seeds.eq(0).all()),
            ten_deg_failures=[
                dict(run=r.run, seeds_conv10=int(r.seeds_conv10), mirror_seeds=int(r.mirror_seeds))
                for r in ten.itertuples() if r.seeds_conv10 != len(SEEDS) or r.mirror_seeds != 0],
            thirty_deg_flip_by_run={
                r.run: dict(candidate=int(r.flipped_180), uncut_s1=int(r.flipped_180_uncut_S1_A1b),
                            delta=int(r.flipped_180_delta_vs_uncut_S1_A1b))
                for r in thirty.itertuples()},
        )
    nominal = {}
    for (model, policy), part in fair.loc[fair.cutoff_m.eq(2.0)].groupby(["model", "policy"]):
        all8, turns = (part.loc[part.group.eq(group)].iloc[0] for group in ("All8", "Turning5"))
        nominal[f"{model}/{policy}"] = dict(
            zero_mirrors=bool(all8.mirror_seeds == 0),
            nees_reduction_vs_frozen_s1=bool(all8.mean_nees3_ci_hi_vs_uncut_S1_A1b < 0),
            rmse_noninferiority_vs_frozen_s1=bool(all(
                row.head_rmse_deg_delta_vs_uncut_S1_A1b <= .2 and row.xy_rmse_cm_delta_vs_uncut_S1_A1b <= .5
                for row in (all8, turns))),
        )
    return dict(m3_m5_descriptive=checks, stress=stress, frozen_nominal_analogue=nominal)


def aggregate(nominal, stress, frozen_summary, frozen_stress, out):
    """Write the three reports after ensuring complete, correctly paired matrices."""
    cases, candidates, controls = nominal_evidence(nominal)
    nominal_parity = reference_parity(cases, controls, frozen_summary)
    fair = with_comparisons(cases, sorted(candidates | controls))
    sensitivity = cutoff_sensitivity(cases)
    initial = stress_comparisons(stress, frozen_stress)
    gates = comparison_gates(fair, initial)
    frames = {
        "CHECK1_FAIR_GROUP_SUMMARY.csv": fair,
        "CHECK1_CUTOFF_SENSITIVITY.csv": sensitivity,
        "CHECK2_STRESS_INIT_HEADING.csv": initial,
    }
    for name, frame in frames.items():
        frame.to_csv(Path(out) / name, index=False, mode="x", lineterminator="\n")
    return dict(nominal_cases=len(cases), nominal_seed_rows=len(nominal), stress_cases=len(initial),
                nominal_reference_max_abs_diff=nominal_parity,
                output_rows={name: len(frame) for name, frame in frames.items()},
                bootstrap=dict(draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED,
                               paired_by="seed within each fixed recording",
                               aggregate="recording seed median, then equal-recording mean",
                               ci_scope="initialization sensitivity on fixed recordings"),
                **gates)
