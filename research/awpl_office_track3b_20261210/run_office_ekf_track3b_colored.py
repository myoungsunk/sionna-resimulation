"""Track 3B Office EKF replay with spatially correlated polarization noise."""
import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
import importlib
import math
import multiprocessing
import os
from pathlib import Path
import pickle
import sys
import tempfile

sys.dont_write_bytecode = True
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
import pandas as pd

import run_office_ekf_track3 as legacy


HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "office_track3_ekf_results_m0_full_20261210_v2"
PRIMARY = ("Cor_M3_global_0shot", 0)
POLAR_MODELS = (("M0", 0), ("Cor_LUT5_radial", 0), PRIMARY,
                ("Cor_Off_M3_global_MAP", 1), ("LUTk_2D", 5), ("LUT25_2D", 25))
DR_MODES = ("DR_Legacy", "DR_PostZUPT")
WHITE_R = 0.03 ** 2
RHO_WINDOW = 20
POLICIES = ("C_GM5_default", "A_Bartlett", "B_DistTrig")
ACCURACY_FIELDS = ("xy_rmse_cm", "heading_rmse_deg")


def arm_grid():
    arms = {m: dict(model=m, k=0, policy="N/A", L_c=None) for m in ("DR_only", "Range_only")}
    for model, k in POLAR_MODELS:
        for policy in POLICIES:
            key = legacy.arm_key(model, k, policy)
            arms[key] = dict(model=model, k=k, policy=policy, L_c=1.0 if policy == POLICIES[0] else None)
    for length in (0.5, 2.0):
        model, k = PRIMARY
        key = legacy.arm_key(model, k, f"C_GM5_sensitivity_{length:g}")
        arms[key] = dict(model=model, k=k, policy="C_GM5_sensitivity", L_c=length)
    return arms


def predict(core, online, m7, state, covariance, i, packet, gyro_noise, length, mp_var):
    if length is None:
        return m7.predict_navigation(core, online, state, covariance, i, packet, gyro_noise)
    if i == 0:
        return state, covariance

    ds, gy, dt = (float(packet[key][i]) for key in ("ds", "gy", "dt"))
    # Exactly the native B0 input-process covariance in online.predict.
    q_input = np.diag([2e-5 * abs(ds), math.radians(0.015) ** 2 * dt, 0.0])
    nav, nav_cov, F, _ = core.predict(state[:4], covariance[:4, :4], ds, gy, dt, q_input)
    decay = float(np.linalg.norm(nav[:2] - state[:2])) / length
    phi = math.exp(-decay)

    cov = np.empty_like(covariance)
    cov[:4, :4] = nav_cov
    cov[:4, 4] = phi * (F @ covariance[:4, 4])
    cov[4, :4] = cov[:4, 4]
    cov[4, 4] = phi ** 2 * covariance[4, 4] - mp_var * math.expm1(-2.0 * decay)
    return np.r_[nav, phi * state[4]], cov


def bartlett_variance(history, floor, rho_cap):
    """Use innovations from previous attempts only."""
    if len(history) < 2:
        return floor
    values = np.asarray(history)
    rho = legacy.lag1(values)
    rho = float(np.clip(rho, 0.0, rho_cap)) if np.isfinite(rho) else 0.0
    return (1.0 + rho) / (1.0 - rho) * max(floor, float(np.var(values, ddof=1)))


def replay_colored(packet, env, modules, route, s_fn, spec, floor, distance_bias, p0_limit=False):
    m7 = modules["m7_replay"]
    core, online = env["core"], env["online"]
    _, gyro_noise = m7.condition_gyro("B0")
    state, covariance = packet["x0"].copy(), packet["P0"].copy()
    length = spec["L_c"]
    colored = length is not None
    mp_var = 0.0 if p0_limit else max(0.10 ** 2, floor)
    if colored:
        state = np.r_[state, 0.0]
        covariance = np.pad(covariance, ((0, 1), (0, 1)))
        covariance[4, 4] = mp_var

    x_anchor, y_anchor, z_anchor = env["spec"]["anchor"]
    anchor = np.array([x_anchor, y_anchor])
    z_sq = (z_anchor - env["spec"]["robot_z_m"]) ** 2
    delayed = spec["policy"] == "B_DistTrig"
    last_s_xy = state[:2].copy()
    history = deque(maxlen=RHO_WINDOW)
    n, dims = len(packet["t"]), len(state)
    x, cov = np.empty((n, dims)), np.empty((n, dims, dims))
    nu_s, S_ss, rss_s = (np.full(n, np.nan) for _ in range(3))
    eligible = np.zeros(n, dtype=bool)
    h_r, h_s = np.zeros(dims), np.zeros(dims)
    h_s[-1] = 1.0 if colored else 0.0

    for i, target in enumerate(packet["z"]):
        state, covariance = predict(core, online, m7, state, covariance, i, packet, gyro_noise, length, mp_var)
        xy = state[:2] - anchor
        rho = math.sqrt(float(xy @ xy) + z_sq)
        h_r[:2] = xy / rho
        nu_r = target[0] - (rho + distance_bias) - packet["muMB"][i, 0]
        rrr = float(packet["R"][i, 0, 0])

        if delayed and np.linalg.norm(state[:2] - last_s_xy) < 0.60:
            state, covariance, _, _ = m7._joseph(core, state, covariance, h_r[None, :],
                                                 np.array([nu_r]), np.array([[rrr]]), True)
        else:
            value, jacobian = s_fn(state[:4], route)
            h_s[:3] = jacobian
            innovation = float(target[1] - value - (state[4] if colored else 0.0))
            if colored:
                rss = float(packet["R"][i, 1, 1]) + 0.005 ** 2 if p0_limit else WHITE_R
            else:
                rss = bartlett_variance(history, floor, 0.80 if delayed else 0.90)
                history.append(innovation)
            eligible[i] = True
            nu_s[i], rss_s[i] = innovation, rss
            last_s_xy = state[:2].copy()
            # Frozen-prior joint range and s update, matching the legacy P0 order.
            state, covariance, _, S = m7._joseph(core, state, covariance, np.vstack((h_r, h_s)),
                                               np.array([nu_r, innovation]), np.diag((rrr, rss)), True)
            S_ss[i] = S[1, 1]
        x[i], cov[i] = state, covariance

    legacy.need(np.isfinite(x).all() and np.isfinite(cov).all() and np.all(S_ss[eligible] > 0),
                f"Invalid colored replay: {route}/{spec}")
    return dict(x=x, P=cov, b_s=x[:, 4] if colored else np.full(n, np.nan),
                nu_s=nu_s, S_ss=S_ss, rss_s=rss_s, eligible=eligible, rejected=np.zeros(n, dtype=bool))


def configure_worker(track2_results, base_config, state_path):
    global WORKER
    legacy.TRACK3_DERIVATIVE_STEPS[:] = 1e-6
    modules = legacy.get_legacy_modules({})
    env = modules["m7_replay"].load_environment(base_config)
    env["spec"] = modules["o3_run"].SPEC_O.copy()
    registry = legacy.load_track3_models(track2_results)
    with state_path.open("rb") as stream:
        data = pickle.load(stream)
    distance_bias = float(importlib.import_module("qclean_uwb.fp_sc.e0_baseline").B_OLD)
    WORKER = (modules, env, registry, data, distance_bias)


def prepare_packet(packets, cal, truth, observations, modules, scenario, dr_mode, seed, route):
    original = packets["B0", seed, route]
    if dr_mode == "DR_PostZUPT":
        original = legacy.stress_packet(original, truth[route][0], seed)
    packet = modules["o3_run"].pk(original, cal[route]["H2"])
    packet["z"] = np.column_stack((original["z"][:, 0], observations[scenario][route]))
    return packet


def degenerate_batch(seeds):
    modules, env, registry, data, distance_bias = WORKER
    observations, packets, cal, truth, _, archived = data
    setup = registry["HW_NOMINAL"]
    errors, points = [], []
    trace_errors = []
    for seed in seeds:
        actual_xy, actual_heading = [], []
        for route in legacy.ROUTES:
            packet = prepare_packet(packets, cal, truth, observations, modules, "HW_NOMINAL", "DR_Legacy", seed, route)
            trace = replay_colored(packet, env, modules, route, setup.models[PRIMARY],
                                   {"L_c": 1.0, "policy": POLICIES[0]}, setup.sigma_cor_val2, distance_bias, True)
            x = trace["x"]
            xy = np.linalg.norm(x[:, :2] - truth[route][:, :2], axis=1) * 100.0
            hd = np.rad2deg(modules["o3_run"].wrap(x[:, 2] - truth[route][:, 2]))
            actual_xy.extend(xy)
            actual_heading.extend(hd)
            point = (float(np.sqrt(np.mean(xy ** 2))), float(np.sqrt(np.mean(hd ** 2))))
            errors.extend(abs(a - b) for a, b in zip(point, archived[seed, route]))
            legacy.need(not np.any(x[:, 4]) and not np.any(trace["P"][:, :, 4]),
                        "Zero-variance spatial bias gained a nonzero state or covariance")
            if seed == legacy.SEEDS[0]:
                ref = legacy.replay_policy(packet, env, modules, route, PRIMARY[0], setup.models[PRIMARY],
                                           "P0_Legacy", setup.sigma_cor_val2, distance_bias)
                trace_errors.append(dict(route=route, state=float(np.max(abs(x[:, :4] - ref["x"]))),
                                         covariance=float(np.max(abs(trace["P"][:, :4, :4] - ref["P"])))))
        point = np.array([np.sqrt(np.mean(np.square(actual_xy))), np.sqrt(np.mean(np.square(actual_heading)))])
        errors.extend(abs(a - b) for a, b in zip(point, archived[seed, "pooled"]))
        points.append(point)
    return errors, points, trace_errors


def simulate_batch(scenario, dr_mode, seeds):
    modules, env, registry, data, distance_bias = WORKER
    observations, packets, cal, truth, baseline_h2, _ = data
    setup = registry[scenario]
    arms = arm_grid()
    actual_s = observations[scenario]
    residual = {key: {route: actual_s[route] - setup.models[key].predict(truth[route], route)
                      for route in legacy.ROUTES} for key in POLAR_MODELS}
    rows, diagnostics, grid = [], [], {}
    for seed in seeds:
        arm_data, times = {}, {}
        for route in legacy.ROUTES:
            packet = prepare_packet(packets, cal, truth, observations, modules, scenario, dr_mode, seed, route)
            times[route] = packet["t"]
            traces = {}
            for arm, spec in arms.items():
                model = spec["model"]
                if spec["policy"] == "N/A":
                    traces[arm] = legacy.replay_policy(packet, env, modules, route, model, None, "N/A",
                                                       setup.sigma_cor_val2, distance_bias)
                else:
                    traces[arm] = replay_colored(packet, env, modules, route, setup.models[model, spec["k"]],
                                                 spec, setup.sigma_cor_val2, distance_bias)
            arm_data[route] = traces
        by_route, bs, assessments = scored_rows(scenario, dr_mode, seed, arm_data, truth, times,
                                                baseline_h2[seed], modules, arms, residual)
        rows.extend(by_route)
        diagnostics.extend(bs)
        for arm, value in assessments.items():
            grid.setdefault((scenario, dr_mode, arm), []).append(value)
    print(f"{scenario}/{dr_mode} seeds {seeds[0]}-{seeds[-1]} complete", flush=True)
    return rows, diagnostics, grid



TRACK3B_METRICS = ("xy_rmse_cm", "heading_rmse_deg")
TRACK3B_GROUPS = ("scenario", "dr_mode", "policy", "L_c", "k", "model", "arm_key")
TRACK3B_BOOTSTRAP_SEED = 20261115
TRACK3B_BOOTSTRAP_REPLICATES = 10_000


def scored_rows(scenario, dr_mode, seed, arm_data, truth, times, baseline_h2,
                modules, arm_specs, true_residual):
    """Keep Track 3's route/gross/coverage scoring, marginalizing augmented bias."""
    marginals = {
        route: {arm: {"x": trace["x"][:, :4], "P": trace["P"][:, :4, :4]}
                for arm, trace in traces.items()}
        for route, traces in arm_data.items()
    }
    outcomes, assessments, lower = legacy.score_seed(seed, marginals, baseline_h2, truth, times, modules)
    wrap = modules["o3_run"].wrap
    rows, diagnostics = [], []
    for arm, spec in arm_specs.items():
        meta = dict(scenario=scenario, dr_mode=dr_mode, seed=seed, arm_key=arm, **spec)
        assessment = assessments[arm]["groups"]
        xy = {route: np.linalg.norm(marginals[route][arm]["x"][:, :2] - truth[route][:, :2], axis=1) * 100.
              for route in legacy.ROUTES}
        heading = {route: np.abs(np.rad2deg(wrap(marginals[route][arm]["x"][:, 2] - truth[route][:, 2])))
                   for route in legacy.ROUTES}
        for name in (*legacy.ROUTES, "pooled"):
            selected = legacy.ROUTES if name == "pooled" else (name,)
            traces = [arm_data[route][arm] for route in selected]
            group = assessment[legacy.LABELS.get(name, name)]
            rows.append(dict(
                **meta, route=name, **outcomes[name][arm],
                **{f"{key}_ci10_lower": value for key, value in lower[arm][name].items()},
                xy_p95_cm=float(np.quantile(np.concatenate([xy[route] for route in selected]), .95)),
                heading_p95_deg=float(np.quantile(np.concatenate([heading[route] for route in selected]), .95)),
                gross=int(group["mirror_fail"]), integrity_pass=group["integrity_pass"],
                joint_pass=group["joint_pass"],
                eligible_s=sum(int(trace["eligible"].sum()) for trace in traces),
                rejected_s=sum(int(trace["rejected"].sum()) for trace in traces),
            ))
        if spec["policy"] in ("C_GM5_default", "C_GM5_sensitivity"):
            residual_by_route = true_residual[spec["model"], spec["k"]]
            for route in legacy.ROUTES:
                trace = arm_data[route][arm]
                residual = np.asarray(residual_by_route[route], dtype=float)
                bias = np.asarray(trace["b_s"], dtype=float)
                legacy.need(bias.shape == residual.shape, f"Bias/reference dimensions differ: {arm}/{route}")
                finite = np.isfinite(bias) & np.isfinite(residual)
                corr = np.nan
                if finite.sum() >= 3 and min(np.std(bias[finite]), np.std(residual[finite])) > 0:
                    corr = float(np.corrcoef(bias[finite], residual[finite])[0, 1])
                attempted = np.asarray(trace["eligible"], dtype=bool)
                variance = np.asarray(trace["S_ss"], dtype=float)[attempted]
                raw = np.asarray(trace["nu_s"], dtype=float)[attempted]
                legacy.need(np.all(np.isfinite(variance) & (variance > 0.) & np.isfinite(raw)),
                            f"Invalid innovation normalization: {arm}/{route}")
                standardized = raw / np.sqrt(variance)
                diagnostics.append(dict(
                    **meta, route=route, n_bias_pairs=int(finite.sum()),
                    eligible_s=int(attempted.sum()), rejected_s=int(trace["rejected"].sum()),
                    corr_bs_true_residual=corr, residual_rho1=legacy.lag1(residual),
                    raw_innovation_rho1=legacy.lag1(raw), rho_nu1=legacy.lag1(standardized),
                ))
    return rows, diagnostics, assessments


def _track3b_rms(values, axis=0):
    return np.sqrt(np.mean(np.square(values), axis=axis))


def _track3b_scalar_rows(frame, scenario, dr_mode, model, k, policy):
    return frame[(frame.scenario == scenario) & (frame.dr_mode == dr_mode)
                 & (frame.model == model) & (frame.k == k) & (frame.policy == policy)]


def aggregate_track3b(by_route, assessment_grid, modules):
    """Use seed-paired resampling of pooled RMSE and the legacy integrity counts."""
    m7 = modules["m7_assess"]
    table = by_route[by_route.route == "pooled"]
    metrics = list(TRACK3B_METRICS)
    summary, bootstrap = [], []
    n = len(legacy.SEEDS)
    draws = np.random.default_rng(TRACK3B_BOOTSTRAP_SEED).integers(0, n, size=(TRACK3B_BOOTSTRAP_REPLICATES, n))
    metrics_to_average = ("xy_p95_cm", "heading_p95_deg", "mean_nees3", *m7.COVERAGE,
                          *(f"{name}_ci10_lower" for name in m7.COVERAGE))
    references = (("Range_only", 0, "Range_only"), ("M0", 0, "M0"),
                  ("LUTk_2D", 5, "LUT5_2D"), ("LUT25_2D", 25, "LUT25_2D"))
    for key, group in table.groupby(list(TRACK3B_GROUPS), sort=True, dropna=False):
        meta = dict(zip(TRACK3B_GROUPS, key))
        group = group.sort_values("seed")
        legacy.need(tuple(group.seed) == legacy.SEEDS, f"Incomplete seed grid: {meta}")
        scenario, dr_mode, policy, _, _, _, arm = key
        counts = m7.summarize_condition(assessment_grid[scenario, dr_mode, arm], "B0", "H2")
        own = group[metrics].to_numpy()
        eligible = group.eligible_s.sum()
        summary.append(dict(
            **meta, **dict(zip(metrics, _track3b_rms(own))),
            **{field: float(group[field].mean()) for field in metrics_to_average},
            N_I=counts["N_integrity"], gross=int(group.gross.sum()),
            gating_rejection_pct=float(100 * group.rejected_s.sum() / eligible) if eligible else np.nan,
        ))
        own_samples = _track3b_rms(own[draws], axis=1)
        for model, k, label in references:
            ref_policy = policy if policy in ("A_Bartlett", "B_DistTrig") else "C_GM5_default"
            if model == "Range_only":
                ref_policy = "N/A"
            ref = _track3b_scalar_rows(table, scenario, dr_mode, model, k, ref_policy).sort_values("seed")
            legacy.need(tuple(ref.seed) == legacy.SEEDS, f"Missing paired benchmark: {meta}/{model}/{ref_policy}")
            values = ref[metrics].to_numpy()
            delta = _track3b_rms(own) - _track3b_rms(values)
            interval = np.quantile(own_samples - _track3b_rms(values[draws], axis=1), [.025, .975], axis=0)
            bootstrap.append(dict(
                **meta, contrast=f"delta_vs_{label}", baseline_model=model, baseline_k=k,
                baseline_policy=ref_policy, baseline_L_c=ref.L_c.iloc[0], n_seeds=n,
                bootstrap_replicates=TRACK3B_BOOTSTRAP_REPLICATES, bootstrap_seed=TRACK3B_BOOTSTRAP_SEED,
                delta_xy_rmse_cm=float(delta[0]), delta_heading_rmse_deg=float(delta[1]),
                xy_ci95_lower=float(interval[0, 0]), xy_ci95_upper=float(interval[1, 0]),
                heading_ci95_lower=float(interval[0, 1]), heading_ci95_upper=float(interval[1, 1]),
            ))
    return pd.DataFrame(summary), pd.DataFrame(bootstrap)


def track3b_bs_diagnostics(diagnostics, summary):
    """Include route-level correlations and a combined accuracy/sensitivity view."""
    source = pd.DataFrame(diagnostics)
    groups = list(TRACK3B_GROUPS)
    parameters = source.groupby(groups, dropna=False, sort=True).agg(
        corr_bs_true_residual=("corr_bs_true_residual", "mean"),
        residual_rho1=("residual_rho1", "mean"),
        raw_innovation_rho1=("raw_innovation_rho1", "mean"),
        rho_nu1=("rho_nu1", "mean"),
        seed_count=("seed", "nunique"), n_route_records=("seed", "size"),
        eligible_s=("eligible_s", "sum"), rejected_s=("rejected_s", "sum"),
        n_bias_pairs=("n_bias_pairs", "sum"),
    ).reset_index()
    parameters = parameters.merge(summary[groups + [*TRACK3B_METRICS, "gross", "N_I"]],
                                  on=groups, how="left", validate="one_to_one")
    return pd.concat([source.assign(record_type="seed_route"),
                      parameters.assign(record_type="sensitivity_summary", route="pooled")],
                     ignore_index=True)


def verdict_track3b(summary):
    """Evaluate the prespecified accuracy and gross gates, independently of N_I."""
    policy = "C_GM5_default"

    def pick(scenario, dr_mode, name, k, arm_policy=policy):
        rows = _track3b_scalar_rows(summary, scenario, dr_mode, name, k, arm_policy)
        row, = rows.to_dict("records")
        return dict(model=name, k=k, policy=arm_policy,
                    **{field: float(row[field]) for field in TRACK3B_METRICS},
                    gross=int(row["gross"]), N_I=int(row["N_I"]))

    def compare(main, reference):
        xy, heading = (main[field] - reference[field] for field in TRACK3B_METRICS)
        return dict(reference=reference, delta_xy_rmse_cm=xy, delta_heading_rmse_deg=heading,
                    passed=xy < 0. and heading < 0.)

    def thresholds(main, xy_max, heading_max):
        return dict(xy_upper_cm=xy_max, heading_upper_deg=heading_max,
                    xy_pass=main["xy_rmse_cm"] < xy_max,
                    heading_pass=main["heading_rmse_deg"] < heading_max)

    nominal, legacy_mode, stress_mode = "HW_NOMINAL", "DR_Legacy", "DR_PostZUPT"
    model = "Cor_M3_global_0shot"
    main = pick(nominal, legacy_mode, model, 0)
    nominal_thresholds = thresholds(main, 22.17, 2.62)
    nominal_references = [compare(main, pick(nominal, legacy_mode, name, k, arm_policy))
                          for name, k, arm_policy in (("Range_only", 0, "N/A"), ("M0", 0, policy),
                                                       ("Cor_LUT5_radial", 0, policy), ("LUTk_2D", 5, policy))]
    nominal_pass = (nominal_thresholds["xy_pass"] and nominal_thresholds["heading_pass"]
                    and main["gross"] == 0 and all(item["passed"] for item in nominal_references))
    stress = pick(nominal, stress_mode, model, 0)
    stress_thresholds = thresholds(stress, 35., 6.)
    stress_pass = stress_thresholds["xy_pass"] and stress_thresholds["heading_pass"] and stress["gross"] == 0
    severe = {}
    for mode in (legacy_mode, stress_mode):
        result = pick("HW_SEVERE", mode, model, 0)
        comparisons = [compare(result, pick("HW_SEVERE", mode, name, k)) for name, k in (("M0", 0), ("LUTk_2D", 5))]
        severe[mode] = dict(primary=result, comparisons=comparisons,
                            passed=result["gross"] == 0 and all(item["passed"] for item in comparisons))
    passed = nominal_pass and stress_pass and all(item["passed"] for item in severe.values())
    return dict(decision="GO" if passed else "NO_GO",
                HW_NOMINAL_DR_Legacy=dict(primary=main, thresholds=nominal_thresholds,
                                          comparisons=nominal_references, passed=nominal_pass),
                HW_NOMINAL_DR_PostZUPT=dict(primary=stress, thresholds=stress_thresholds, passed=stress_pass),
                HW_SEVERE=severe)

def track3_reference(root, inputs, report):
    receipt = legacy.office.read_json(legacy.remember(root / "run_info.json", inputs))
    legacy.need(receipt["exit_code"] == 0, "Track 3 reference run did not complete")
    archived_parity = legacy.remember(root / "ekf_parity.json", inputs, receipt["output_sha256"]["ekf_parity.json"])
    parity = legacy.office.read_json(archived_parity)
    legacy.need(parity["passed"] and parity["jacobian"]["steps"] == [1e-6] * 3,
                "Reference Track 3 parity or Jacobian steps differ")
    legacy.remember(legacy.__file__, inputs, parity["script_sha256"])
    pins = parity["frozen_sources"]["hashes"]
    legacy.need(len(pins) == 9, "Reference Track 3 must pin nine frozen files")
    for path, expected in pins.items():
        legacy.remember(path, inputs, expected)
    table = pd.read_csv(legacy.remember(root / "ekf_o3_by_route.csv", inputs,
                                       receipt["output_sha256"]["ekf_o3_by_route.csv"]), float_precision="round_trip")
    p0 = table[(table.scenario == "HW_NOMINAL") & (table.dr_mode == "DR_Legacy") &
               (table.model == PRIMARY[0]) & (table.k == PRIMARY[1]) & (table.rss_policy == "P0_Legacy")]
    rows = {(r.seed, r.route): (r.xy_rmse_cm, r.heading_rmse_deg) for r in p0.itertuples()}
    legacy.need(len(rows) == len(p0) == len(legacy.SEEDS) * (len(legacy.ROUTES) + 1), "Incomplete archived P0 rows")
    report["frozen_sha256"] = pins
    report["track3_script_sha256"] = parity["script_sha256"]
    return rows, parity["input_sha256"]


def run(args, output, work):
    inputs = {}
    report = dict(passed=False, input_sha256=inputs, script_sha256=legacy.office.sha(Path(__file__)),
                  command=[sys.executable, *sys.argv], started_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                  python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                  routes=dict(zip(legacy.ROUTES, legacy.ROWS)), seeds=list(legacy.SEEDS),
                  conditions=dict(scenarios=list(legacy.track2.SCENARIOS), dr_modes=list(DR_MODES)),
                  policies=dict(
                      C_GM5_default=dict(L_c_m=1.0, sigma_mp_floor=0.10, sigma_white=0.03, polarization_gate=None,
                                         displacement="Predicted XY minus previous posterior XY",
                                         fusion="Joint frozen-prior Joseph range and polarization update"),
                      C_GM5_sensitivity=dict(L_c_m=[0.5, 2.0], model=PRIMARY[0]),
                      A_Bartlett=dict(window=RHO_WINDOW, rho_cap=0.90),
                      B_DistTrig=dict(window=RHO_WINDOW, rho_cap=0.80, trigger_m=0.60)),
                  diagnostics=dict(true_residual="Observed s minus frozen model at reference pose; evaluation only",
                                   innovation="Pre-fit s innovation divided by sqrt of marginal predicted S_ss)",
                                   p95="Mean across seeds of each seed's pooled empirical p95",
                                   baseline="Range/DR exactly Track 3; RF comparisons use matched policy"))
    parity_path = output / "track3b_parity.json"
    legacy.write_json(parity_path, report)
    try:
        archived, archived_inputs = track3_reference(args.track3_reference, inputs, report)
        files, packets, cal, pose_rows, truth = legacy.read_legacy(inputs)
        channels = legacy.read_channels(args.channel_root, pose_rows, packets, inputs, report.setdefault("complex_channels", {}))
        legacy.need(report["complex_channels"]["passed"], "All three original M0 channels are required")
        legacy.TRACK3_DERIVATIVE_STEPS[:] = 1e-6
        registry = legacy.load_track3_models(args.track2_results, inputs)
        report["jacobian"] = legacy.track3_jacobian_parity(registry, truth)
        legacy.need(report["jacobian"]["passed"], "Track 3B Jacobian parity failed")
        del registry
        modules = legacy.get_legacy_modules(inputs)
        env = legacy.native_environment(work, modules, inputs)
        archive = legacy.read_recorded(files, work)
        report["legacy_h2_swb"] = {}
        baseline = legacy.replay_legacy_baseline(env, modules, packets, cal, truth, archive, report["legacy_h2_swb"])
        legacy.need(report["legacy_h2_swb"]["passed"], "Legacy O3 parity failed")
        del env
        for path, expected in archived_inputs.items():
            # The M0 archives may be supplied at a different path, so their original pinned
            # archive digests and pose join are checked separately by read_channels.
            if Path(path).name not in {f"{name}_M0.tar.gz" for name in legacy.CHANNEL_NAMES}:
                legacy.need(inputs.get(path) == expected, f"Track 3 input differs: {path}")

        observations = {scenario: {route: legacy.track2.injected_fp(h, legacy.track2.injection(spec))
                                   for route, h in channels.items()} for scenario, spec in legacy.track2.SCENARIOS.items()}
        state_path = work / "worker_inputs.pkl"
        with state_path.open("xb") as stream:
            pickle.dump((observations, packets, cal, truth, baseline, archived), stream, protocol=pickle.HIGHEST_PROTOCOL)
        del channels
        legacy.write_json(parity_path, report)
        print("Input seals, channel join, Jacobian and legacy H2/SWB parity passed", flush=True)

        # Use independent contiguous seed batches. Final row order is independent of completion order.
        batches = [legacy.SEEDS[i:i + 2] for i in range(0, len(legacy.SEEDS), 2)]
        with ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                 initializer=configure_worker, initargs=(args.track2_results, work / "base.json", state_path)) as pool:
            gate_futures = [pool.submit(degenerate_batch, batch) for batch in batches]
            gate = [task.result() for task in gate_futures]
            errors, points, traces = ([item for batch in gate for item in batch[i]] for i in range(3))
            p0_xy, p0_heading = np.sqrt(np.mean(np.square(points), axis=0))
            max_error = max(errors)
            max_trace_error = max(max(item["state"], item["covariance"]) for item in traces)
            report["degenerate_5_to_4"] = dict(
                passed=max(max_error, max_trace_error) < 1e-10, max_abs_rmse_error=max_error,
                max_abs_trace_error_seed10=max_trace_error, trace_errors_seed10=traces,
                seed_route_rmse_pairs=len(errors) // 2, xy_rmse_cm=float(p0_xy), heading_rmse_deg=float(p0_heading),
                limit=1e-10, legacy_policy="P0_Legacy",
                configuration="zero multipath state/process variance; time-varying P0 polarization variance")
            legacy.need(report["degenerate_5_to_4"]["passed"], f"5-to-4 P0 mismatch: {max_error:.3g} / trace {max_trace_error:.3g}")
            report["passed"] = True
            legacy.write_json(parity_path, report)
            print(f"5-to-4 P0 parity passed: max RMSE difference {max_error:.3g}, seed-10 trace {max_trace_error:.3g}", flush=True)

            # Nominal is first for progress visibility. Gates and comparisons are unchanged.
            scenarios = ("HW_NOMINAL", "HW_SEVERE", "HW_NONE")
            tasks = [(scenario, flow, batch) for scenario in scenarios for flow in DR_MODES for batch in batches]
            pending = {pool.submit(simulate_batch, *task): task for task in tasks}
            completed = {pending[future]: future.result() for future in as_completed(pending)}

        source, diagnostic, assessments = [], [], {}
        for task in tasks:
            rows, diag, arm_scores = completed[task]
            source.extend(rows)
            diagnostic.extend(diag)
            for key, vals in arm_scores.items():
                assessments.setdefault(key, []).extend(vals)
        by_route = pd.DataFrame(source)
        legacy.need(len(by_route) == len(scenarios) * len(DR_MODES) * len(legacy.SEEDS) * len(arm_grid()) * 4,
                    "Incomplete Track 3B result grid")
        legacy.need(not by_route.duplicated(["scenario", "dr_mode", "seed", "arm_key", "route"]).any(),
                    "Duplicate Track 3B results")
        summary, bootstrap = aggregate_track3b(by_route, assessments, modules)
        diagnostics = track3b_bs_diagnostics(diagnostic, summary)
        report["verdict"] = verdict_track3b(summary)
        legacy.need(all(legacy.office.sha(Path(path)) == digest for path, digest in inputs.items()),
                    "Frozen input changed during Track 3B")
        for name, frame in (("track3b_summary.csv", summary), ("track3b_by_route.csv", by_route),
                            ("track3b_bootstrap.csv", bootstrap), ("track3b_bs_diagnostics.csv", diagnostics)):
            frame.to_csv(output / name, index=False)
        report.update(completed_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                      output_sha256={p.name: legacy.office.sha(p) for p in output.glob("track3b_*.csv")})
    except Exception as exc:
        report.update(passed=False, error=f"{type(exc).__name__}: {exc}")
        legacy.write_json(parity_path, report)
        raise
    legacy.write_json(parity_path, report)
    print(report["verdict"]["decision"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track2_results", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--channel-root", type=Path, default=HERE / "office_m0_rf_release")
    parser.add_argument("--track3-reference", type=Path, default=REFERENCE)
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    legacy.need(1 <= args.workers <= len(legacy.SEEDS), "Invalid process worker count")
    args.track2_results = args.track2_results.resolve()
    args.track3_reference = args.track3_reference.resolve()
    args.channel_root = args.channel_root.resolve()
    output = args.output.resolve()
    legacy.need(not any(output.is_relative_to(p) for p in (args.track2_results, args.track3_reference, args.channel_root, legacy.M8_ROOT)),
                "Choose a fresh output outside frozen inputs")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="replay_", dir=output) as path:
        run(args, output, Path(path))


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()

