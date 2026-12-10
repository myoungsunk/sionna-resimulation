"""Score the two Office Track 1 protocols after the Step 0 parity gates."""

from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
from hashlib import file_digest, sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import scipy


ANCHOR_XY = (5.0, 2.2)
HEIGHT_M = 2.20
AXIS_BAND_M = 0.35
SECTOR_EDGE_DEG = 25.0
ROUTE_CELL_M = 0.50
BOOTSTRAP_SEED = 20261209
BOOTSTRAP_DRAWS = 10_000
ZONES = ("Near", "Mid", "Far")
SECTORS = ("In-sector", "Off-sector")
ROUTES = ("T1", "T2", "T3", "T4")
SPLITS = ("train", "val", "test", "nlos_diag", "traj_T1_T4_los", "traj_T1_T4_nlos", "traj_T1_T4_all")
FAMILIES = {"M3_attenuation": "kappa", "M3_logit": "beta"}
FFD_MODELS = {"M3_global": (True, True), "M3_radial_nophase": (False, False), "M3_radial": (False, True)}
MODELS = ("Ideal", "M0", *FFD_MODELS, "LUT5_1D", "LUT5_2D", "LUT25_2D")
BASELINES = ("M0", "LUT5_1D", "LUT5_2D")
FROZEN_ROOT = Path(__file__).resolve().parent.parent / "AWPL_3ZONE_GITHUB_20261210" / "payload"
FROZEN_SHA256 = {
    "run_station_transfer.py": "7590cf69f2bb68ecc426f2ac5f47c4bec5a0da4738d76052544e9c3fb546b948",
    "run_forward_replay.py": "68ef3ccdb0d9d50a0cc6b18f67e27743bb35a2abbea8e34de265a9b07131b6dc",
    "run_station_transfer_3zone.py": "e0d894916d6eeea8a160c28da89c506b6ec67568f0675b41262b8357b909a268",
    "forward_replay_inputs/manifest.json": "fda1011069fb0fe4bb038984360108a1d44d500151bd7c72b5ccf2298882e6c7",
    "forward_replay_inputs/los_yaw_support.csv": "18e6d10501bfd938dbfb509adcc55b57ab266e977444e595fed7e1e63644248a",
    "forward_replay_inputs/poses.csv": "7bc2948f43337eecb79c10b2db6923ccb23c5a6e9d8c749f7cc40d06f6d4b5a8",
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def snapshot(root):
    observed = {name: digest(root / name) for name in FROZEN_SHA256}
    if observed != FROZEN_SHA256:
        raise ValueError(f"Frozen SHA-256 mismatch: {[n for n in observed if observed[n] != FROZEN_SHA256[n]]}")
    return observed


def verified_cache_hashes(cache, parity):
    expected = parity.get("cache_sha256")
    if not isinstance(expected, dict) or not {"stationary.csv", "trajectory.csv"} <= expected.keys():
        raise ValueError("Step 0 receipt must identify both pose caches")
    if any(Path(name).name != name or name in (".", "..", "step0_parity.json") for name in expected):
        raise ValueError("Invalid Step 0 cache member path")
    observed = {name: digest(cache / name) for name in expected}
    if observed != expected:
        raise ValueError(f"Step 0 cache SHA-256 mismatch: {[n for n in observed if observed[n] != expected[n]]}")
    return {**observed, "step0_parity.json": digest(cache / "step0_parity.json")}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def add_geometry(frame):
    dx = frame.x_m - ANCHOR_XY[0]
    dy = frame.y_m - ANCHOR_XY[1]
    frame["r_xy"] = np.hypot(dx, dy)
    frame["theta_rad"] = np.arctan2(frame.r_xy, HEIGHT_M)
    frame["theta_deg"] = np.rad2deg(frame.theta_rad)
    frame["phi_deg"] = np.rad2deg(np.arctan2(dy, dx))
    frame["zone"] = pd.cut(frame.theta_deg, [-np.inf, 30., 50., np.inf], right=False, labels=ZONES)
    return frame


def load_poses(path, is_trajectory):
    columns = ("station", "x_m", "y_m", "z_m", "yaw_rad", "s_meas", "q_ffd", "is_los")
    if is_trajectory:
        columns += ("route",)
    frame = pd.read_csv(path, usecols=columns, dtype={"station": str, "is_los": "boolean"}, float_precision="round_trip")
    fixed = ["x_m", "y_m", "z_m", "yaw_rad", "s_meas"]
    if frame[["station", "is_los"]].isna().any().any() or not np.isfinite(frame[fixed]).all().all():
        raise ValueError(f"Missing or non-finite poses: {path.name}")
    if frame.s_meas.abs().gt(1 + 1e-12).any() or frame.q_ffd.abs().gt(1 + 1e-12).any():
        raise ValueError(f"Out-of-range polarization response: {path.name}")
    if not np.isfinite(frame.loc[frame.is_los, "q_ffd"]).all():
        raise ValueError(f"Missing LoS prior: {path.name}")
    frame["is_los"] = frame.is_los.astype(bool)
    if is_trajectory:
        if len(frame) != 4310 or set(frame.route) != set(ROUTES):
            raise ValueError("Expected 4,310 observations from T1–T4")
        cell = np.floor(frame[["x_m", "y_m"]] / ROUTE_CELL_M).astype(int).astype(str)
        frame["physical_block"] = frame.route + "/" + cell.x_m + "/" + cell.y_m
    else:
        grouped = frame.groupby("station")
        if len(frame) != 1260 or len(grouped) != 35 or (grouped.size() != 36).any():
            raise ValueError("Expected 35 stationary sweeps of 36 distinct poses")
        if (grouped[["x_m", "y_m", "z_m", "is_los", "yaw_rad"]].nunique() != [1, 1, 1, 1, 36]).any().any():
            raise ValueError("Stationary coordinates, LoS status, or yaw are inconsistent")
        if grouped[["x_m", "y_m"]].first().duplicated().any() or frame.loc[frame.is_los, "station"].nunique() != 25:
            raise ValueError("Expected 25 independent LoS and 10 NLoS station positions")
        angles = np.rad2deg(frame.yaw_rad) % 360
        if np.max(np.abs(angles / 10 - np.rint(angles / 10))) > 1e-7 or frame.assign(angle_bin=np.rint(angles / 10).astype(int) % 36).duplicated(["station", "angle_bin"]).any():
            raise ValueError("Stationary yaw grid must contain 36 distinct 10 degree bins")
        frame["physical_block"] = frame.station
    return add_geometry(frame)


def angular_distance(phi, refs):
    return abs((np.asarray(phi)[:, None] - np.asarray(refs) + 180.) % 360. - 180.)


def select_axis(los):
    candidates = []
    for fixed, moving, reference in (("y_m", "x_m", ANCHOR_XY[1]), ("x_m", "y_m", ANCHOR_XY[0])):
        for level in sorted(los[fixed].unique()):
            band = los[(los[fixed] - level).abs() <= AXIS_BAND_M]
            candidates.append((-len(band), abs(level - reference), fixed, level, moving))
    count, _, fixed, level, moving = min(candidates)
    band = los[(los[fixed] - level).abs() <= AXIS_BAND_M].sort_values([moving, "station"]).reset_index(drop=True)
    if -count < 5 or band[moving].duplicated().any():
        raise ValueError("Dominant axis must contain five or more distinct axial coordinates")
    closest = min(range(1, len(band) - 1), key=lambda i: (band.iloc[i].r_xy, band.iloc[i].station))
    interior = [i for i in range(1, len(band) - 1) if i != closest]
    quartiles = np.array([.25, .75]) * (len(band) - 1)
    anchor_moving = ANCHOR_XY[0 if moving == "x_m" else 1]
    pair = min(combinations(interior, 2), key=lambda pair: (
        abs(np.array(pair) - quartiles).sum(),
        abs(band.loc[list(pair), moving].sum() - 2 * anchor_moving),
        tuple(band.loc[list(pair), "station"]),
    ))
    train = set(band.loc[[0, *pair, closest, len(band) - 1], "station"])
    rule = dict(fixed_column=fixed, fixed_m=float(level), along_column=moving, along_anchor_m=anchor_moving,
                tolerance_m=AXIS_BAND_M, eligible_stations=list(band.station),
                tie_break="most LoS positions, perpendicular distance to anchor, coordinate name and value")
    return train, rule


def widest_pair(pool, target_theta):
    candidates = []
    for a, b in combinations(pool.itertuples(index=False), 2):
        sep = angular_distance([a.phi_deg], [b.phi_deg])[0, 0]
        cost = abs(a.theta_deg - target_theta) + abs(b.theta_deg - target_theta)
        candidates.append((-sep, cost, a.station, b.station))
    _, _, first, second = min(candidates)
    return {first, second}


def radial_protocol(los):
    # These ranks allocate calibration groups; the reported physical zones use fixed degree edges.
    near, mid, far = los.iloc[:5], los.iloc[5:15], los.iloc[15:]
    mid_center = mid.theta_deg.median()
    mid_pool = mid.assign(gap=abs(mid.theta_deg - mid_center)).sort_values(["gap", "station"]).head(5)
    far_pool = far.tail(5)
    groups = [{near.station.iloc[0]}, widest_pair(mid_pool, mid_center), widest_pair(far_pool, far_pool.theta_deg.median())]
    train = set.union(*groups)
    remaining_near = near[~near.station.isin(train)]
    chosen_near = remaining_near.assign(gap=abs(remaining_near.theta_deg - remaining_near.theta_deg.median()))
    val = {chosen_near.sort_values(["gap", "station"]).station.iloc[0]}
    for part in (mid, far):
        pool = part[~part.station.isin(train)]
        low, high = pool.theta_deg.quantile([.25, .75])
        candidates = []
        for a, b in combinations(pool.itertuples(index=False), 2):
            phi_ref = los.loc[los.station.isin(train | val), "phi_deg"]
            coverage_gap = angular_distance([a.phi_deg, b.phi_deg], phi_ref).min(axis=1)
            theta_cost = abs(a.theta_deg - low) + abs(b.theta_deg - high)
            # Weight the theta interval and azimuth coverage on dimensionless scales.
            score = theta_cost / max(pool.theta_deg.max() - pool.theta_deg.min(), 1.) - coverage_gap.sum() / 360.
            candidates.append((score, theta_cost, a.station, b.station))
        _, _, first, second = min(candidates)
        val.update((first, second))
    detail = dict(mid_train_pool=list(mid_pool.station), far_train_pool=list(far_pool.station),
                  radial_candidate_bands={zone: list(part.station) for zone, part in zip(ZONES, (near, mid, far))})
    return train, val, groups, detail


def make_split(stationary, protocol):
    fields = ["station", "x_m", "y_m", "z_m", "r_xy", "theta_rad", "theta_deg", "phi_deg", "is_los", "zone"]
    locations = stationary[fields].drop_duplicates("station").sort_values("station").reset_index(drop=True)
    los = locations[locations.is_los].sort_values(["theta_deg", "station"], ignore_index=True)
    if protocol == "1A":
        train, rule = select_axis(los)
        rest = los[~los.station.isin(train)]
        val = set(rest.iloc[[2, 6, 10, 14, 18]].station)
        radial = los.loc[los.station.isin(train), "station"].tolist()
        groups = [set(radial[:1]), set(radial[1:3]), set(radial[3:])]
    else:
        train, val, groups, rule = radial_protocol(los)
    test = set(los.station) - (train | val)
    if (len(train), len(val), len(test)) != (5, 5, 15) or train & val or not (train | val) <= set(los.station):
        raise ValueError("Invalid 5/5/15 LoS split")
    locations["split"] = np.select(
        [locations.station.isin(train), locations.station.isin(val), locations.station.isin(test)],
        ["train", "val", "test"], default="nlos_diag",
    )
    locations["radial_group"] = locations.station.map({s: zone for zone, group in zip(ZONES, groups) for s in group})
    locations["radial_group"] = locations.radial_group.fillna("")
    return locations, rule


def mark_sectors(frame, train_sites):
    frame["phi_distance_to_train_deg"] = angular_distance(frame.phi_deg, train_sites.phi_deg).min(axis=1)
    frame["phi_sector"] = np.where(frame.phi_distance_to_train_deg <= SECTOR_EDGE_DEG, SECTORS[0], SECTORS[1])
    return frame


def shift_prior(data, delta, curves, evaluator, stationary):
    q = data.q_ffd.to_numpy(copy=True)
    changed = delta != 0
    if stationary:
        yaw = data.yaw_rad.to_numpy()
        for name, pos in data.groupby("station").indices.items():
            shifted = pos[changed[pos]]
            if shifted.size and name in curves:
                q[shifted] = curves[name]((yaw[shifted] - delta[shifted]) % (2 * np.pi))
                changed[shifted] = False
    if changed.any() and evaluator is None:
        q[changed] = np.nan
    elif changed.any():
        shifted = data.loc[changed]
        q[changed] = evaluator(shifted.x_m.to_numpy(), shifted.y_m.to_numpy(), shifted.z_m.to_numpy(),
                               shifted.yaw_rad.to_numpy() - delta[changed])
    return q


def transfer_predict(data, curves, evaluator, stationary, model, knots, params, family, transfer):
    global_fit, use_phase = FFD_MODELS[model]
    x = np.zeros(len(data)) if global_fit else data.theta_rad.to_numpy()
    delta, gain, shape = (np.interp(x, knots, values) for values in params.T)
    q = shift_prior(data, delta, curves, evaluator, stationary) if use_phase else data.q_ffd
    return transfer.transfer(q, gain, family, shape)


def tune(train, val, curves, transfer, three_zone):
    trial_rows, selected, knot_rows = [], {}, []
    for model, (global_fit, use_phase) in FFD_MODELS.items():
        groups = [train] if global_fit else [train[train.radial_group == zone] for zone in ZONES]
        knots = np.array([0.]) if global_fit else np.array([g.groupby("station").theta_rad.first().mean() for g in groups])
        if np.any(np.diff(knots) <= 0):
            raise ValueError("Training groups must provide strictly increasing radial knots")
        best = None
        for family, shape_name in FAMILIES.items():
            for ridge in transfer.RIDGES:
                fits = [three_zone.fit_knot_params(g, curves, family, shape_name, use_phase, ridge) for g in groups]
                params = np.stack([params for params, _ in fits])
                pred = transfer_predict(val, curves, None, True, model, knots, params, family, transfer)
                score = transfer.block_rmse(val, pred)
                trial = dict(model=model, family=family, ridge=ridge, val_station_rmse=score, selected=False)
                trial_rows.append(trial)
                if best is None or score < best[0]["val_station_rmse"]:
                    best = trial, params, [bounds for _, bounds in fits]
        trial, params, bounds = best
        trial["selected"] = True
        selected[model] = (knots, params, trial["family"])
        for knot, (delta, gain, shape), active, group in zip(knots, params, bounds, groups):
            knot_rows.append(dict(model=model, family=trial["family"], ridge=trial["ridge"],
                                  knot_theta_deg=np.nan if global_fit else np.rad2deg(knot),
                                  delta_deg=np.rad2deg(delta), g=gain,
                                  kappa=shape if trial["family"] == "M3_attenuation" else np.nan,
                                  beta=shape if trial["family"] == "M3_logit" else np.nan, active_bounds=active,
                                  train_stations=";".join(sorted(group.station.unique()))))
    return selected, pd.DataFrame(knot_rows), pd.DataFrame(trial_rows)


def harmonic_coefficients(data, key, coord_columns, transfer):
    coords, coeffs = [], []
    for _, group in data.groupby(key):
        coords.append(group[coord_columns].mean().to_numpy())
        coeffs.append(transfer.fit_harmonics(group, "s_meas"))
    return np.array(coords), np.array(coeffs)


def lut_1d(trained, data, coordinate, transfer):
    coords, coeffs = trained
    order = np.argsort(coords[:, 0])
    coeff = np.column_stack([np.interp(data[coordinate], coords[order, 0], c[order]) for c in coeffs.T])
    return np.clip(np.sum(coeff * transfer.harmonic_design(data.yaw_rad), axis=1), -1., 1.)


def lut_2d(trained, data, transfer):
    coords, coeffs = trained
    delta = data[["x_m", "y_m"]].to_numpy()[:, None, :] - coords
    dist = np.linalg.norm(delta, axis=2)
    inverse = np.maximum(dist, 1e-6) ** -2
    coeff = (inverse / inverse.sum(axis=1, keepdims=True)) @ coeffs
    # Interpolate exactly at a calibration position.
    known, index = np.where(dist <= 1e-6)
    coeff[known] = coeffs[index]
    return np.clip(np.sum(coeff * transfer.harmonic_design(data.yaw_rad), axis=1), -1., 1.)


def predict(data, fits, curves, evaluator, stationary, ideal_sign, luts, transfer):
    data["Ideal"] = ideal_sign * np.cos(2. * data.yaw_rad)
    data["M0"] = data.q_ffd
    for model, (knots, params, family) in fits.items():
        if evaluator is None and not stationary and FFD_MODELS[model][1]:
            data[model] = np.nan
        else:
            data[model] = transfer_predict(data, curves, evaluator, stationary, model, knots, params, family, transfer)
    coord, one_d, two_d, ref = luts
    data["LUT5_1D"] = lut_1d(one_d, data, coord, transfer)
    data["LUT5_2D"] = lut_2d(two_d, data, transfer)
    data["LUT25_2D"] = lut_2d(ref, data, transfer)
    for model in MODELS:
        missing_allowed = np.zeros(len(data), dtype=bool)
        if evaluator is None and model in ("M0", *FFD_MODELS):
            missing_allowed = ~data.is_los.to_numpy()
            if not stationary and FFD_MODELS.get(model, (False, False))[1]:
                missing_allowed = np.ones(len(data), dtype=bool)
        pred = data[model].to_numpy()
        if np.any(np.isinf(pred) | (abs(pred) > 1 + 1e-12)) or np.any(np.isnan(pred) & ~missing_allowed):
            raise ValueError(f"Non-finite or out-of-range {model} prediction")


def metrics(data, transfer, **meta):
    rows = []
    for model in MODELS:
        coverage = int(data[model].notna().sum())
        valid = len(data) > 0 and coverage == len(data)
        row = dict(**meta, model=model, poses=len(data), positions=data.physical_block.nunique(),
                   available_poses=coverage, status="ok" if valid else ("empty" if data.empty else "unavailable"),
                   station_rmse=np.nan, pose_rmse=np.nan, bias=np.nan, abs_error_p90=np.nan)
        if valid:
            err = data[model] - data.s_meas
            row.update(station_rmse=transfer.block_rmse(data, data[model]), pose_rmse=np.sqrt(np.mean(err ** 2)),
                       bias=err.mean(), abs_error_p90=np.quantile(abs(err), .9))
        rows.append(row)
    return rows


def paired_intervals(data, split, sector, by_route):
    models = [m for m in MODELS if m != "LUT25_2D" and data[m].notna().all()]
    terms = data[models].sub(data.s_meas, axis=0).pow(2)
    if by_route:
        physical = terms.groupby([data.route, data.physical_block]).mean()
        grouped = physical.groupby(level=0)
        sums, weights = grouped.sum().to_numpy(), grouped.size().to_numpy()
    else:
        sums = terms.groupby(data.physical_block).mean().to_numpy()
        weights = np.ones(len(sums))
    n = len(sums)
    estimate = np.sqrt(sums.sum(axis=0) / weights.sum()) if n else np.full(len(models), np.nan)
    if n >= 2:
        draws = np.random.default_rng(BOOTSTRAP_SEED).integers(n, size=(BOOTSTRAP_DRAWS, n))
        bootstrap = np.sqrt(sums[draws].sum(axis=1) / weights[draws].sum(axis=1)[:, None])
    rows = []
    for model in MODELS[:-1]:
        row = dict(split=split, phi_sector=sector, model=model, bootstrap_units=n,
                   unit="route" if by_route else "station", poses=len(data))
        for baseline in BASELINES:
            observed = low = high = np.nan
            if n and model in models and baseline in models:
                a, b = models.index(model), models.index(baseline)
                observed = estimate[a] - estimate[b]
                if n >= 2:
                    low, high = np.quantile(bootstrap[:, a] - bootstrap[:, b], [.025, .975])
            row.update({f"delta_vs_{baseline}": observed, f"ci95_lo_vs_{baseline}": low, f"ci95_hi_vs_{baseline}": high})
        rows.append(row)
    return rows


def evaluate_protocol(stationary, trajectory, protocol, parity, evaluator, transfer, three_zone):
    locations, rule = make_split(stationary, protocol)
    stationary = stationary.merge(locations[["station", "split", "radial_group"]], on="station", validate="m:1")
    train = stationary[stationary.split == "train"]
    val = stationary[stationary.split == "val"]
    if (len(train), len(val), (stationary.split == "test").sum()) != (180, 180, 540):
        raise ValueError("Expected 180/180/540 LoS poses")
    train_sites = locations[locations.split == "train"]
    trajectory = mark_sectors(trajectory.copy(), train_sites)
    stationary = mark_sectors(stationary, train_sites)
    locations = mark_sectors(locations, train_sites)
    curves, gaps = transfer.periodic_sweeps(
        stationary.loc[stationary.is_los, ["station", "yaw_rad", "q_ffd"]].rename(columns={"q_ffd": "q"})
    )
    if max(gaps.values()) > 10.00001:
        raise ValueError("The stationary prior must cover every 10-degree yaw bin")
    los_samples = stationary[stationary.is_los].assign(q=stationary.loc[stationary.is_los, "q_ffd"])
    np.testing.assert_allclose(transfer.shifted(los_samples, curves, 0.), los_samples.q, rtol=0., atol=1e-12)
    max_identity_error = {}
    all_q = pd.concat([stationary.q_ffd.dropna(), trajectory.q_ffd.dropna()]).to_numpy()
    for family in FAMILIES:
        error = float(np.max(abs(transfer.transfer(all_q, 0., family, 0.) - all_q)))
        if error >= transfer.EPS:
            raise ValueError(f"Identity gate failed for {family}: {error:.12g}")
        max_identity_error[family] = error
    fits, knots, trials = tune(train, val, curves, transfer, three_zone)
    closest = sorted(train_sites.itertuples(index=False), key=lambda s: (s.theta_deg, s.station))[0]
    cosine = transfer.fit_harmonics(train[train.station == closest.station], "q_ffd")[1]
    if abs(cosine) <= 1e-12:
        raise ValueError("Ideal phase sign cannot be resolved from the Near training prior")
    ideal_sign = int(np.sign(cosine))
    if protocol == "1A":
        coord = rule["along_column"]
        one_d = harmonic_coefficients(train, "station", [coord], transfer)
    else:
        coord = "r_xy"
        one_d = harmonic_coefficients(train, "radial_group", [coord], transfer)
    two_d = harmonic_coefficients(train, "station", ["x_m", "y_m"], transfer)
    ref = harmonic_coefficients(stationary[stationary.is_los], "station", ["x_m", "y_m"], transfer)
    for frame, stationary_frame in ((stationary, True), (trajectory, False)):
        predict(frame, fits, curves, evaluator, stationary_frame, ideal_sign, (coord, one_d, two_d, ref), transfer)
    rows, zones, sectors, routes, intervals = [], [], [], [], []
    test = stationary[stationary.split == "test"]
    traj_los = trajectory[trajectory.is_los]
    groups = {split: stationary[stationary.split == split] for split in SPLITS[:4]}
    groups.update(dict(traj_T1_T4_los=traj_los, traj_T1_T4_nlos=trajectory[~trajectory.is_los], traj_T1_T4_all=trajectory))
    for split, frame in groups.items():
        rows.extend(metrics(frame, transfer, split=split))
    for split, frame, by_route in (("test", test, False), ("traj_T1_T4_los", traj_los, True)):
        for zone in (*ZONES, "All"):
            zones.extend(metrics(frame if zone == "All" else frame[frame.zone == zone], transfer, split=split, zone=zone))
        for sector in (*SECTORS, "All"):
            subset = frame if sector == "All" else frame[frame.phi_sector == sector]
            sectors.extend(metrics(subset, transfer, split=split, phi_sector=sector))
            intervals.extend(paired_intervals(subset, split, sector, by_route))
    for route in ROUTES:
        for kind, frame in (("LoS", traj_los), ("All", trajectory)):
            routes.extend(metrics(frame[frame.route == route], transfer, route=route, subset=kind))
    tables = dict(metrics=pd.DataFrame(rows), zone_metrics=pd.DataFrame(zones), sector_metrics=pd.DataFrame(sectors),
                  trajectory_by_route=pd.DataFrame(routes), test_bootstrap=pd.DataFrame(intervals),
                  fitted_knots=knots, validation_trials=trials)
    split = dict(protocol=protocol, selection_rule=rule, stations=locations.drop(columns=["theta_rad"]).to_dict("records"))
    serialized = json.dumps(split, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    split["sha256"] = sha256(serialized.encode("utf-8")).hexdigest()
    decisions = dict(ideal_sign=ideal_sign, ideal_sign_prior_station=closest.station, max_identity_error=max_identity_error,
                     max_yaw_gap_deg=max(gaps.values()), trajectory_yaw_mode=parity["trajectory_yaw_mode"],
                     LUT5_1D_coefficients=15 if protocol == "1A" else 9,
                     zone_reference_tertiles_deg=(
                         locations.loc[locations.is_los, "theta_deg"].quantile([1 / 3, 2 / 3]).tolist()
                         if locations.loc[locations.is_los, "theta_deg"].max() < 55. else []
                     ))
    return tables, split, decisions


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--frozen-root", type=Path, default=FROZEN_ROOT)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("The output folder must be new")
    parity_path = args.cache / "step0_parity.json"
    parity = json.loads(parity_path.read_text(encoding="utf-8"))
    mode = parity.get("trajectory_yaw_mode")
    if parity.get("required_gates_passed") is not True or mode not in ("direct_ffd", "nophase_only"):
        raise ValueError("Step 0 parity did not authorize evaluation; inspect step0_parity.json")
    root = args.frozen_root.resolve()
    frozen = snapshot(root)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    import run_station_transfer as transfer
    import run_station_transfer_3zone as three_zone

    for module in (transfer, three_zone):
        if Path(module.__file__).resolve() != root / (module.__name__ + ".py"):
            raise ValueError(f"Unexpected frozen module: {module.__name__}")
    input_hashes = verified_cache_hashes(args.cache, parity)
    if mode == "direct_ffd":
        from office_los_builder import load_evaluator

        evaluator = load_evaluator(args.cache)
    else:
        evaluator = None
    stationary = load_poses(args.cache / "stationary.csv", is_trajectory=False)
    trajectory = load_poses(args.cache / "trajectory.csv", is_trajectory=True)
    if mode == "direct_ffd" and any(f.q_ffd.isna().any() for f in (stationary, trajectory)):
        raise ValueError("Direct FFD mode requires finite reference predictions on all observations")
    reports = {
        protocol: evaluate_protocol(stationary, trajectory, protocol, parity, evaluator, transfer, three_zone)
        for protocol in ("1A", "1B")
    }
    if frozen != snapshot(root) or input_hashes != verified_cache_hashes(args.cache, parity):
        raise ValueError("Frozen source or cache changed during evaluation")
    args.out.mkdir(parents=True, exist_ok=False)
    for protocol, (tables, split, decisions) in reports.items():
        report = args.out / f"protocol_{protocol}"
        report.mkdir()
        for name, frame in tables.items():
            frame.to_csv(report / f"{name}.csv", index=False)
        (report / parity_path.name).write_bytes(parity_path.read_bytes())
        write_json(report / "split_manifest.json", split)
        write_json(report / "run_info.json", dict(
            protocol=protocol, command=[sys.executable, *sys.argv], exit_code=0,
            created_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(),
            versions=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__),
            input_sha256=input_hashes, source_sha256=digest(Path(__file__)), frozen_sha256=frozen,
            output_sha256={f.name: digest(f) for f in sorted(report.iterdir())},
            bootstrap=dict(seed=BOOTSTRAP_SEED, draws=BOOTSTRAP_DRAWS, test_unit="paired station",
                           trajectory_unit="paired whole route; 4 routes, exploratory intervals within one scene"),
            trajectory_position_weighting=f"Equal weight per {ROUTE_CELL_M} m XY cell within each route.",
            evidence_scope="Simulated polarization predictions within one Office scene, without model selection on trajectory.",
            reference_scope="LUT25_2D uses every stationary LoS target and serves only as a reference.",
            missing_policy="Report unavailable for a split or slice if any prediction for that model is unavailable.",
            sector_threshold_deg=SECTOR_EDGE_DEG, zone_edges_deg=[30., 50.], **decisions,
        ))
    print(f"Scored both protocols using {mode}.")


if __name__ == "__main__":
    main()
