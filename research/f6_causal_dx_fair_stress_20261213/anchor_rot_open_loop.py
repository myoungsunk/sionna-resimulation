"""Open-loop observability, nadir, and cross-orientation calibration for F6."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares


ANGLES = (0, 45, 90)
ZONES = ("Near", "Mid", "Far")
STATIC_ANCHOR = np.array([5.3564, 0.0, 1.8])
DYNAMIC_ANCHOR = np.array([5.3586, 0.0156, 1.8])
HEIGHT = 1.568
STRAIGHT = {"A1_R19B", "A2_R19B", "A2_R20"}
TRAIN = {
    "R5/campaign_p012/P001", "R5/campaign/P008", "R5/campaign_p013/P004",
    "R5/campaign/P002", "R5/campaign_p019/P004",
}
VAL = {
    "R5/campaign/P010", "R5/campaign_p013/P002", "R5/campaign/P006",
    "R5/campaign_p013/P006", "R5/campaign/P004", "R5/campaign_p013/P008",
    "R5/campaign_p019/P002",
}
MODELS = ("M0", "M3_global", "M3_radial", "LUT5_shifted", "M5_shifted", "Target_Oracle")
SEED_HW = 20261213
SEED_BOOT = 20261211
S_VAR = 0.00820836
D_VAR = 1.3799485701631786
LEAKAGE = 10 ** (-18 / 10)
RSS0_M0 = (0.091631, 0.068863, 0.151611)
LO = np.array([-np.pi / 4, -1.5, 0.])
HI = np.array([np.pi / 4, 1.5, np.log(10)])
SCALE = np.maximum(abs(LO), abs(HI))


def _write_once(path, data):
    try:
        with path.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError(f"Existing output differs from deterministic replay: {path}")


def _write_csv(path, frame):
    _write_once(path, frame.to_csv(index=False, lineterminator="\n").encode("utf-8"))


def _zone(dx):
    return np.select([abs(dx) < 0.8, abs(dx) < 2.0], ZONES[:2], default=ZONES[2])


def load_cache(cache):
    """Check transferred CSVs against the RT-2 manifests and join by pose_row."""
    cache = Path(cache)
    sets = {}
    for stage in ("STATIC", "DYNAMIC"):
        path = cache / f"RT_CACHE_MANIFEST_{stage}.json"
        if not path.exists():
            continue
        manifest = json.loads(path.read_bytes())
        if manifest["status"] != "COMPLETE":
            raise ValueError(f"Incomplete RT-2 {stage} cache")
        for name, receipt in manifest["sets"].items():
            for file in ("POSES.csv", "FEATURES.csv", "ALPHAS.json"):
                with (cache / name / file).open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != receipt["files_sha256"][file]:
                        raise ValueError(f"RT-2 output SHA mismatch: {name}/{file}")
            poses = pd.read_csv(cache / name / "POSES.csv", float_precision="round_trip")
            features = pd.read_csv(cache / name / "FEATURES.csv", float_precision="round_trip")
            alpha = json.loads((cache / name / "ALPHAS.json").read_bytes())["axis"]
            n = receipt["pose_count"]
            if (len(poses) != n or len(features) != n * len(alpha) * 2
                    or features[["pose_row", "alpha_deg", "max_depth"]].duplicated().any()
                    or set(features.pose_row) != set(range(n))
                    or set(features.alpha_deg) != set(alpha) or set(features.max_depth) != {0, 3}):
                raise ValueError(f"RT-2 pose, alpha or depth coverage mismatch: {name}")
            rows = features.join(poses, on="pose_row", validate="many_to_one")
            rows["dataset"] = name if not name.startswith("dynamic_") else "dynamic_8runs"
            anchor = DYNAMIC_ANCHOR if name.startswith("dynamic_") else STATIC_ANCHOR
            rows["dx_m"] = rows.get("dx_m", rows.x_map_m - anchor[0])
            rows["zone"] = _zone(rows.dx_m)
            if "run" in rows:
                rows["route_group"] = np.where(rows.run.isin(STRAIGHT), "Straight3", "Turning5")
            sets[name] = rows
    return sets


def _power_features(rows, b_db, leakage):
    fp = rows[["fp_A_linear_ideal", "fp_B_linear_ideal"]].to_numpy()
    rx = rows[["rx_A_linear_ideal", "rx_B_linear_ideal"]].to_numpy()
    gain = 10 ** (np.array([b_db, -b_db]) / 20)
    fp = fp * gain + leakage * fp[:, ::-1] * gain[::-1]
    rx = rx * gain + leakage * rx[:, ::-1] * gain[::-1]
    fdb, rdb = 30 + 10 * np.log10(fp), 30 + 10 * np.log10(rx)
    return {
        "fp_A_dbm": fdb[:, 0], "fp_B_dbm": fdb[:, 1],
        "rx_A_dbm": rdb[:, 0], "rx_B_dbm": rdb[:, 1],
        "D_db": fdb[:, 0] - fdb[:, 1], "P_dbm": 30 + 10 * np.log10(fp.mean(axis=1)),
        "s": (fp[:, 0] - fp[:, 1]) / fp.sum(axis=1),
        "delta_MP_db": (rdb - fdb).max(axis=1),
    }


def _packet_draws(rows):
    identity = str(rows.run.iloc[0]) if "run" in rows else str(rows.dataset.iloc[0])
    token = int.from_bytes(hashlib.sha256(identity.encode()).digest()[:4], "little")
    rng = np.random.default_rng(np.random.SeedSequence([SEED_HW, token]))
    p = rows.pose_row.to_numpy(int)
    return rng.standard_normal((p.max() + 1, 2))[p] * np.sqrt([S_VAR, D_VAR])


def feature_scenarios(table):
    """Preserve row order in each arm and pair packet draws by pose across angles/depths."""
    ideal = table.assign(scenario="Ideal", **_power_features(table, 0., 0.))
    hardware = table.assign(scenario="HW_NOMINAL", **_power_features(table, 1.5, LEAKAGE))
    hardware[["s", "D_db"]] += _packet_draws(table)
    return pd.concat((ideal, hardware), ignore_index=True)


def _slopes(coordinate, knots, values):
    levels = np.stack([np.interp(coordinate, knots, col) for col in values.T], axis=1)
    interior = np.diff(values, axis=0) / np.diff(knots)[:, None]
    slopes = np.vstack((np.zeros(values.shape[1]), interior, np.zeros(values.shape[1])))
    lo = np.searchsorted(knots, coordinate, side="left")
    hi = np.searchsorted(knots, coordinate, side="right")
    return levels, (slopes[lo] + slopes[hi]) / 2


def model_predict(params, states_xy_yaw, anchor_xyz, alpha_test, forward, jacobian=False):
    """Predict from serializable model parameters, retaining the chain-rule Jacobian."""
    states = np.asarray(states_xy_yaw, dtype=float)
    anchor = np.asarray(anchor_xyz, dtype=float)
    family = params["family"]
    if "target_gain" in params:
        base = {key: value for key, value in params.items() if key != "target_gain"}
        evaluated = model_predict(base, states, anchor, alpha_test, forward, jacobian)
        q = evaluated[0] if jacobian else evaluated
        t = np.tanh(params["target_gain"])
        value = (q + t) / (1 + q * t)
        return (value, evaluated[1] * ((1 - t * t) / (1 + q * t) ** 2)[:, None]) if jacobian else value
    if family == "M0":
        return (forward.predict_and_jacobian(states, anchor, alpha_test) if jacobian
                else forward.evaluate(states, anchor, alpha_test))
    xy = states[:, :2] - anchor[:2]
    knots = np.asarray(params["knots"])
    values = np.asarray(params["values"])
    if family == "lut":
        p, slope = _slopes(xy[:, 0], knots, values)
        yaw = states[:, 2] - np.deg2rad(params["phase_deg"])
        basis = np.column_stack((np.ones(len(yaw)), np.cos(2 * yaw), np.sin(2 * yaw)))
        value = np.sum(p * basis, axis=1)
        if jacobian:
            jy = 2 * (-p[:, 1] * basis[:, 2] + p[:, 2] * basis[:, 1])
            jac = np.column_stack((np.sum(slope * basis, axis=1), np.zeros(len(yaw)), jy))
            return np.clip(value, -1, 1), jac * (abs(value) < 1)[:, None]
        return np.clip(value, -1, 1)
    axis = params["axis"]
    radius = np.linalg.norm(xy, axis=1)
    coordinate = np.arctan(radius / HEIGHT) if axis == "theta_rad" else np.zeros(len(xy))
    p, slope = _slopes(coordinate, knots, values)
    delta, gain, shape = p.T
    shifted = states.copy()
    shifted[:, 2] -= delta
    if jacobian:
        q, jq = forward.predict_and_jacobian(shifted, anchor, alpha_test)
    else:
        q = forward.evaluate(shifted, anchor, alpha_test)
    attenuation = np.exp(-shape)
    t = np.tanh(gain)
    u = q * attenuation
    value = (u + t) / (1 + u * t)
    if not jacobian:
        return value
    dsdu = (1 - t * t) / (1 + u * t) ** 2
    dqd = dsdu * attenuation
    jac = dqd[:, None] * jq
    if axis == "theta_rad":
        radial_derivative = np.divide(xy, radius[:, None], out=np.zeros_like(xy), where=radius[:, None] > 0)
        radial_derivative *= (HEIGHT / (HEIGHT ** 2 + radius ** 2))[:, None]
        dsdc = np.sum(slope * np.column_stack((-dqd * jq[:, 2], 1 - value * value, -dsdu * u)), axis=1)
        jac[:, :2] += radial_derivative * dsdc[:, None]
    return value, jac


def _curves(rows):
    curves = {}
    for station, group in rows.groupby("station"):
        values = group.groupby(group.yaw_rad % (2 * np.pi)).s_ideal.mean()
        yaw = values.index.to_numpy()
        curves[station] = PchipInterpolator(np.r_[yaw - 2 * np.pi, yaw, yaw + 2 * np.pi],
                                            np.tile(values.to_numpy(), 3))
    return curves


def _cal_values(group, curves, delta):
    out = np.empty(len(group))
    yaw = group.yaw_rad.to_numpy()
    for station, idx in group.groupby("station").indices.items():
        out[idx] = curves[station]((yaw[idx] - delta[idx]) % (2 * np.pi))
    return out


def _fit_m3(group, curves, ridge):
    observed = group.s.to_numpy()

    def residual(params):
        delta, gain, shape = params
        u = _cal_values(group, curves, np.full(len(group), delta)) * np.exp(-shape)
        t = np.tanh(gain)
        return np.r_[((u + t) / (1 + u * t) - observed) / np.sqrt(len(group)),
                     np.sqrt(ridge) * params / SCALE]

    fits = [least_squares(residual, [np.deg2rad(start), 0., 0.], bounds=(LO, HI),
                          x_scale=SCALE, max_nfev=500) for start in (-40, -20, 0, 20, 40)]
    return min((fit for fit in fits if fit.success), key=lambda fit: fit.cost).x


def _fit_source(rows, model, ridge):
    axis = "theta_rad" if model == "M3_radial" else "global"
    direct = rows[rows.max_depth == 0]
    group = rows[(rows.split_frozen == "train") & (rows.max_depth == rows.depth_to_fit.iloc[0])]
    groups = [group[group.zone == zone] for zone in ZONES] if axis == "theta_rad" else [group]
    curves = _curves(direct)
    knots = [float(np.arctan(abs(g.groupby("station").dx_m.median()) / HEIGHT).mean())
             for g in groups] if axis == "theta_rad" else [0.]
    return {"family": "M3_attenuation", "axis": axis, "knots": knots, "ridge": ridge,
            "values": np.array([_fit_m3(g, curves, ridge) for g in groups]).tolist()}


def _lut(rows, phase_deg=0.):
    station = []
    for _, g in rows.groupby("station"):
        yaw = g.yaw_rad.to_numpy()
        basis = np.column_stack((np.ones(len(yaw)), np.cos(2 * yaw), np.sin(2 * yaw)))
        station.append((float(g.dx_m.median()), np.linalg.lstsq(basis, g.s, rcond=None)[0]))
    knots, indices = np.unique([item[0] for item in station], return_inverse=True)
    values = [np.mean([item[1] for i, item in zip(indices, station) if i == k], axis=0)
              for k in range(len(knots))]
    return {"family": "lut", "knots": knots.tolist(), "values": np.array(values).tolist(),
            "phase_deg": float(phase_deg)}


def _states(rows):
    return rows[["x_map_m", "y_map_m", "yaw_rad"]].to_numpy(float)


def _rho(rows, residual):
    frame = rows.assign(residual=residual)
    key = "run" if "run" in rows else "station"
    residual_pairs = []
    for _, group in frame.groupby(key, sort=False):
        values = group.sort_values("t_mono_s" if key == "run" else "yaw_rad").residual.to_numpy()
        if len(values) > 1:
            residual_pairs.append((values[:-1], values[1:]))
    if not residual_pairs:
        return np.nan
    a, b = map(np.concatenate, zip(*residual_pairs))
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 1 and min(a.std(), b.std()) > 0 else np.nan


def _error_summary(rows, residual):
    return {"n_txn": len(rows), "s_rmse": np.sqrt(np.mean(residual ** 2)),
            "s_p90": np.quantile(abs(residual), 0.9), "bias": residual.mean(),
            "resid_rho1": _rho(rows, residual)}


def _stage_a(static, dynamic, forward, fits_path):
    fitted = pd.read_csv(fits_path)
    models, summaries, boot = {}, [], []
    for model in ("M3_global", "M3_radial"):
        source = fitted[fitted.model == model]
        if set(source.family) != {"M3_attenuation"} or source.ridge.nunique() != 1:
            raise ValueError(f"Unexpected frozen family/ridge: {model}")
    ridges = {model: float(fitted[fitted.model == model].ridge.iloc[0])
              for model in ("M3_global", "M3_radial")}
    for (scenario, depth), _ in static.groupby(["scenario", "max_depth"], sort=False):
        family = static[static.scenario == scenario].assign(depth_to_fit=depth)
        targets = {angle: family[(family.max_depth == depth) & (family.alpha_deg == angle)] for angle in ANGLES}
        source_models = {angle: {model: _fit_source(family[family.alpha_deg == angle], model, ridge)
                                 for model, ridge in ridges.items()} for angle in ANGLES}
        for test in ANGLES:
            target = targets[test]
            support = target[target.split_frozen == "train"]
            station_order = support.groupby("station").dx_m.median().sort_values().index.to_numpy()
            eval_rows = {
                "static_val": (target[target.split_frozen == "val"].reset_index(drop=True), STATIC_ANCHOR),
                "static_test": (target[target.split_frozen == "test"].reset_index(drop=True), STATIC_ANCHOR),
                "dynamic_8runs": (dynamic[(dynamic.scenario == scenario) &
                                            (dynamic.max_depth == depth) &
                                            (dynamic.alpha_deg == test)].reset_index(drop=True), DYNAMIC_ANCHOR),
            }
            for train in ANGLES:
                source = targets[train]
                params = {
                    "M0": {"family": "M0"}, **source_models[train],
                    "LUT5_shifted": _lut(source[source.split_frozen == "train"], test - train),
                    "M5_shifted": _lut(source, test - train),
                    "Target_Oracle": _lut(target),
                }
                predictions = {name: {model: model_predict(p, _states(rows), anchor, test, forward)
                                      for model, p in params.items()}
                               for name, (rows, anchor) in eval_rows.items()}
                support_pred = {model: model_predict(p, _states(support), STATIC_ANCHOR, test, forward)
                                for model, p in params.items() if model != "Target_Oracle"}
                for k in (0, 1, 3, 5):
                    arm = dict(scenario=scenario, max_depth=int(depth), alpha_train=train, alpha_test=test, k_shot=k)
                    window = [2] if k == 1 else list(np.round(np.linspace(0, 4, k)).astype(int))
                    mask = support.station.isin(station_order[window]).to_numpy()
                    for model, p in params.items():
                        if k and model != "Target_Oracle":
                            q = support_pred[model][mask]
                            y = support.s.to_numpy()[mask]

                            def residual(g):
                                t = np.tanh(g[0])
                                return (q + t) / (1 + q * t) - y

                            fit = least_squares(residual, [0.], bounds=(-1.5, 1.5))
                            if not fit.success:
                                raise ArithmeticError("Few-shot gain fit failed")
                            p = {**p, "target_gain": float(fit.x[0]), "target_stations": station_order[window].tolist()}
                        models[scenario, int(depth), train, test, k, model] = p
                    for set_name, (rows, _) in eval_rows.items():
                        q_series = {}
                        for model, q in predictions[set_name].items():
                            p = models[scenario, int(depth), train, test, k, model]
                            t = np.tanh(p.get("target_gain", 0.))
                            residual = (q + t) / (1 + q * t) - rows.s.to_numpy()
                            q_series[model] = residual
                            for zone in (*ZONES, "All"):
                                use = rows.zone.to_numpy() == zone if zone != "All" else np.ones(len(rows), bool)
                                if use.any():
                                    summaries.append(dict(**arm, eval_set=set_name, model=model, zone=zone,
                                                          **_error_summary(rows[use], residual[use])))
                        if scenario == "HW_NOMINAL" and depth == 3 and train == 0 and test in (45, 90) and k == 0:
                            if set_name in {"static_val", "dynamic_8runs"}:
                                boot.extend(_bootstrap_stage_a(arm, set_name, rows, q_series))
    return models, pd.DataFrame(summaries), pd.DataFrame(boot)


def _bootstrap_stage_a(arm, name, rows, residual):
    unit = "run" if name == "dynamic_8runs" else "physical_block"
    squared = pd.DataFrame({key: err ** 2 for key, err in residual.items()}).groupby(rows[unit]).mean()
    indices = np.random.default_rng(SEED_BOOT).integers(len(squared), size=(10_000, len(squared)))
    boot = []
    for baseline in ("M0", "LUT5_shifted"):
        a, b = squared[["M3_global", baseline]].to_numpy().T
        delta = np.sqrt(a.mean()) - np.sqrt(b.mean())
        draws = np.sqrt(a[indices].mean(axis=1)) - np.sqrt(b[indices].mean(axis=1))
        lo, hi = np.quantile(draws, [0.025, 0.975])
        boot.append(dict(**arm, eval_set=name, model="M3_global", baseline=baseline,
                         n_units=len(a), metric="paired_equal_unit_rmse", delta=delta, ci_lo=lo, ci_hi=hi))
    return boot


def _nadir_gate(nadir):
    records = []
    for depth in (0, 3):
        by_angle = {alpha: part.sort_values("pose_row")
                    for alpha, part in nadir[nadir.max_depth == depth].groupby("alpha_deg")}
        for b_true in (0.5, 1.5, 2.5):
            first = _power_features(by_angle[0], b_true, LEAKAGE)["D_db"]
            for error in (-5, -2, 0, 2, 5):
                second = _power_features(by_angle[90 + error], b_true, LEAKAGE)["D_db"]
                # Rotation comparison has separate packet draws but a shared seed across sensitivity arms.
                noise = np.random.default_rng(SEED_HW).normal(0., np.sqrt(D_VAR / 2), len(first))
                per_yaw = (first + second) / 2 + noise
                estimate = float(np.median(per_yaw))
                abs_err = abs(estimate - b_true)
                threshold = (0.3 if error == 0 else 0.5) if abs(error) <= 2 and depth == 3 else None
                records.append(dict(max_depth=depth, bD_true_db=b_true, align_err_deg=error,
                                    bD_est_db=estimate, abs_err_db=abs_err, yaw_std_db=float(per_yaw.std()),
                                    pass_gate1=abs_err <= threshold if threshold is not None else None))
    frame = pd.DataFrame(records)
    assessed = frame[frame.pass_gate1.notna()]
    passed = bool(assessed.pass_gate1.all())
    return frame, {"status": "PASS" if passed else "FAIL", "passed": passed,
                   "assessed_cases": len(assessed), "total_cases": len(frame),
                   "max_abs_error_db": float(assessed.abs_err_db.max())}


def _exp1(ideal, forward, rss0):
    output = []
    static = ideal[ideal.dataset == "static_899"]
    dynamic = ideal[ideal.dataset == "dynamic_8runs"]
    scopes = [("static_899", "static_899", "", static, STATIC_ANCHOR)]
    scopes += [("dynamic_8runs", run, group.route_group.iloc[0], group, DYNAMIC_ANCHOR)
               for run, group in dynamic.groupby("run")]
    scopes += [("dynamic_8runs", name, name, group, DYNAMIC_ANCHOR)
               for name, group in dynamic.groupby("route_group")]
    scopes.append(("dynamic_8runs", "All8", "All8", dynamic, DYNAMIC_ANCHOR))
    variances = dict(zip(ZONES, rss0, strict=True))
    for name, run, route_group, table, anchor in scopes:
        at_zero = table[table.alpha_deg == 0]
        for a, group in table.groupby("alpha_deg"):
            g0 = group[group.max_depth == 0]
            _, jac = forward.predict_and_jacobian(_states(g0), anchor, a)
            gradient = abs(jac[:, 2])
            f = gradient ** 2 / g0.zone.map(variances).to_numpy()
            for depth, g in group.groupby("max_depth"):
                contrast = g.s.to_numpy() - g0.s.to_numpy()
                reference = at_zero[at_zero.max_depth == depth]
                if not g.pose_row.reset_index(drop=True).equals(reference.pose_row.reset_index(drop=True)):
                    raise ValueError(f"Rotation contrast pose order differs: {name}/{run}")
                rotation_ds = g.s.to_numpy() - reference.s.to_numpy()
                rotation_dmp = g.delta_MP_db.to_numpy() - reference.delta_MP_db.to_numpy()
                for zone in (*ZONES, "All"):
                    idx = g.zone.to_numpy() == zone if zone != "All" else np.ones(len(g), bool)
                    if not idx.any():
                        continue
                    percentiles = np.quantile(gradient[idx], [0.1, 0.5, 0.9])
                    far = idx & (g.zone == "Far").to_numpy()
                    p50, p95 = np.quantile(g.delta_MP_db.to_numpy()[idx], [0.5, 0.95])
                    fim = f[idx]
                    crlb = np.full(len(fim), np.inf)
                    np.divide(180 / np.pi, np.sqrt(fim), out=crlb, where=fim > 0)
                    c10, c50, c90 = np.quantile(crlb, [0.1, 0.5, 0.9], method="inverted_cdf")
                    dmp50, dmp95 = np.quantile(rotation_dmp[idx], [0.5, 0.95])
                    output.append(dict(dataset=name, run=run, route_group=route_group, alpha_deg=a,
                                       max_depth=depth, zone=zone, n_txn=int(idx.sum()),
                                       gpsi_p10=percentiles[0], gpsi_p50=percentiles[1], gpsi_p90=percentiles[2],
                                       blind_frac_lt_0p4=np.mean(gradient[idx] < 0.4),
                                       fisher_p10=np.quantile(fim, 0.1), fisher_p50=np.median(fim),
                                       fisher_p90=np.quantile(fim, 0.9),
                                       crlb_deg_p10=c10, crlb_deg_p50=c50, crlb_deg_p90=c90,
                                       s_rmse=np.sqrt(np.mean(contrast[idx] ** 2)), bias=np.mean(contrast[idx]),
                                       far_s_rmse=np.sqrt(np.mean(contrast[far] ** 2)) if far.any() else np.nan,
                                       delta_mp_p50=p50, delta_mp_p95=p95,
                                       s_change_vs_alpha0_rmse=np.sqrt(np.mean(rotation_ds[idx] ** 2)),
                                       s_change_vs_alpha0_bias=np.mean(rotation_ds[idx]),
                                       delta_mp_change_vs_alpha0_p50=dmp50, delta_mp_change_vs_alpha0_p95=dmp95))
    return pd.DataFrame(output)


def _realism(static, dynamic, measured_dynamic, measured_static_mp=None):
    if measured_static_mp is not None:
        keys = ["station", "rf_dir"]
        measurement = measured_static_mp[[*keys, "delta_MP_db_meas"]].copy()
        expected = static[keys].drop_duplicates()
        if len(expected) != 899 or len(measurement) != len(expected):
            raise ValueError("P0-3 expected 899 measured static multipath poses")
        reference = expected.merge(measurement, on=keys, how="left", validate="one_to_one")
        if not np.isfinite(reference.delta_MP_db_meas).all():
            raise ValueError("P0-3 static multipath keys or values differ from frozen poses")
        static = static.merge(reference, on=keys, validate="many_to_one")
    subsets = [("static_899", static)]
    if measured_dynamic is None:
        raise ValueError("P0-3 requires the frozen dynamic measured RF")
    measured = measured_dynamic.copy()
    expected = dynamic[["run", "txn"]].drop_duplicates()
    rows = expected.merge(measured, on=["run", "txn"], how="left", validate="one_to_one")
    if len(rows) != 9482 or not np.isfinite(rows["s_meas"]).all():
        raise ValueError("P0-3 measured dynamic RF keys or values differ from frozen pose coverage")
    joined = dynamic.merge(rows, on=["run", "txn"], validate="many_to_one")
    subsets.extend((name, group) for name, group in joined.groupby("run"))
    subsets.append(("All8", joined))
    audit = []
    for name, rows in subsets:
        source = rows[(rows.scenario == "HW_NOMINAL") & (rows.alpha_deg == 0)]
        direct = source[source.max_depth == 0].reset_index(drop=True)
        full = source[source.max_depth == 3].reset_index(drop=True)
        for zone in ZONES:
            use = full.zone == zone
            g = full[use]
            if g.empty:
                continue
            q = direct.s_ideal[use].to_numpy()
            mp_meas = g.get("delta_MP_db_meas", pd.Series(dtype=float)).dropna()
            mp_p50, mp_p95 = (np.quantile(mp_meas, [0.5, 0.95]).tolist() if len(mp_meas) else [None, None])
            measured = _error_summary(g, g.s_meas.to_numpy() - q)
            simulated = _error_summary(g, g.s.to_numpy() - q)
            audit.append(dict(dataset=name, zone=zone, n_txn=len(g), measured_s_rmse=measured["s_rmse"],
                              simulated_s_rmse=simulated["s_rmse"], measured_rho1=measured["resid_rho1"],
                              simulated_rho1=simulated["resid_rho1"], measured_mp_p50=mp_p50,
                              measured_mp_p95=mp_p95, simulated_mp_p50=g.delta_MP_db.quantile(0.5),
                              simulated_mp_p95=g.delta_MP_db.quantile(0.95),
                              simulated_over_measured_rmse=simulated["s_rmse"] / measured["s_rmse"]
                              if measured["s_rmse"] else np.nan))
    return pd.DataFrame(audit)


def run_open_loop(cache, forward, sweep_3zone_dir, out, *, measured_dynamic=None, measured_static_mp=None,
                  rss0=RSS0_M0):
    """Run the complete non-EKF lane and return models, Gate 1, and P0-3 receipts."""
    out = Path(out)
    sets = load_cache(cache)
    static = feature_scenarios(sets["static_899"])
    static["split_frozen"] = np.select([static.station.isin(TRAIN), static.station.isin(VAL)],
                                        ["train", "val"], default="test")
    split = static[(static.scenario == "Ideal") & (static.alpha_deg == 0) & (static.max_depth == 0)]
    actual = split.groupby("split_frozen").agg(poses=("pose_row", "size"), stations=("station", "nunique"),
                                                blocks=("physical_block", "nunique"))
    if actual.to_dict("index") != {
        "train": dict(poses=170, stations=5, blocks=5), "val": dict(poses=246, stations=7, blocks=6),
        "test": dict(poses=483, stations=14, blocks=11),
    }:
        raise ValueError("Frozen 5/7/14 station split differs")
    dynamic = pd.concat([feature_scenarios(rows) for name, rows in sets.items() if name.startswith("dynamic_")],
                        ignore_index=True)
    if len(dynamic) != 9482 * 2 * 2 * 3:
        raise ValueError("Incomplete dynamic scenario, angle, or depth coverage")
    out.mkdir(parents=True, exist_ok=True)
    audit = _realism(static, dynamic, measured_dynamic, measured_static_mp)
    _write_csv(out / "p03_realism_audit.csv", audit)
    p03 = {"status": "AUDIT_ONLY", "rows": len(audit), "rho1_target_range": [0.70, 0.95],
           "measured_mp_covered_rows": int(audit.measured_mp_p50.notna().sum()),
           "far_amplification": [
               {"dataset": name, "measured_far_over_near": m.loc["Far", "measured_s_rmse"] / m.loc["Near", "measured_s_rmse"],
                "simulated_far_over_near": m.loc["Far", "simulated_s_rmse"] / m.loc["Near", "simulated_s_rmse"]}
               for name, group in audit.groupby("dataset") for m in [group.set_index("zone")]
               if {"Near", "Far"} <= set(m.index)
           ]}
    ideal = pd.concat([rows[rows.scenario == "Ideal"] for rows in (static, dynamic)], ignore_index=True)
    _write_csv(out / "exp1_observability_summary.csv", _exp1(ideal, forward, rss0))
    nadir, gate1 = _nadir_gate(sets["nadir_36"])
    _write_csv(out / "exp1_nadir_bD_separation.csv", nadir)
    fits_path = Path(sweep_3zone_dir) / "results" / "fitted_knots.csv"
    models, matrix, boot = _stage_a(static, dynamic, forward, fits_path)
    _write_csv(out / "exp2_stageA_transfer_matrix.csv", matrix)
    _write_csv(out / "exp2_stageA_paired_bootstrap.csv", boot)
    serial = [dict(scenario=s, max_depth=d, alpha_train=a, alpha_test=b, k_shot=k, model=m, params=p)
              for (s, d, a, b, k, m), p in models.items()]
    metadata = {"training_split": "frozen 5/7/14 station split", "few_shot": "target train stations, gain-only",
                "source_m5": "source orientation all 26 points, in-sample at train=test",
                "target_oracle": "target orientation all 26 points, in-sample on static",
                "rss0_M0_variance": list(rss0), "fisher": "fixed scalar R by distance zone",
                "hw_noise": "independent draws in s and D_db after power effects, paired across angles/depths",
                "hw_leakage": "incoherent cross-port power coupling after the receiver gain imbalance",
                "model_grid": serial}
    _write_once(out / "OPEN_LOOP_MODELS.json", (json.dumps(metadata, indent=2, allow_nan=False) + "\n").encode())
    return models, gate1, p03
