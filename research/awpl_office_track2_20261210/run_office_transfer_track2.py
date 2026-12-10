"""Inject shared RF hardware mismatch and replay Corridor-to-Office transfer."""

from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
import scipy
from scipy.optimize import least_squares


HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent / "AWPL_3ZONE_GITHUB_20261210/payload"
sys.dont_write_bytecode = True
sys.path.insert(0, str(FROZEN))
import run_station_transfer as transfer
import run_station_transfer_3zone as three_zone
import office_los_builder as office
import run_office_transfer_track1 as track1


SCENARIOS = {
    "HW_NONE": (0., 0., 0., None),
    "HW_NOMINAL": (7., 1.5, .25, -15.),
    "HW_SEVERE": (12., 3., .50, -10.),
}
PROTOCOLS = ("1A", "1B")
BUDGETS = (0, 1, 3, 5)
PHASES_DEG = (35., -50.)
FC_HZ = 6.5e9
CORRIDOR_MEMBER = "02_simulation/results/"
MATCHED = "02_simulation/F6_RX_COMPARISON_20261207/MATCHED_RX.csv"
PROTECTED_TRACK1 = {"office_los_builder.py": "07c9eb940408acec626c28f678c5d2dde21134d9c8c3e8bfbf7f3bcd86e14672",
                    "run_office_transfer_track1.py": "31d64dfc625566bfa55659c82b0c81b477db977aea2284b96a606dcc01971078"}


def seal_sources():
    hashes = {str(FROZEN / name): digest for name, digest in track1.snapshot(FROZEN).items()}
    for name, expected in PROTECTED_TRACK1.items():
        path = HERE / name
        actual = office.sha(path)
        office.require(actual == expected, f"Frozen Track 1 source changed: {name}")
        hashes[str(path)] = actual
    return hashes


def verify_file(path, expected, hashes):
    path = path.resolve()
    observed = office.sha(path)
    office.require(observed == expected, f"Input SHA-256 differs: {path}")
    hashes[str(path)] = observed
    return path


def load_corridor(path, input_hashes, parity):
    replay = FROZEN / "forward_replay_inputs"
    seal = office.read_json(replay / "manifest.json")
    verify_file(path, seal["source_archive_sha256"]["AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"], input_hashes)
    with ZipFile(path) as package:
        meta = json.loads(package.read(CORRIDOR_MEMBER + "RUN_MANIFEST.json"))
        office.require(meta["data_shape"] == [1106, 257, 2, 2] and meta["ports"] == list(office.PORTS) and
                       meta["channel_axes"] == ["pose", "frequency", "RX", "TX"], "Corridor channel layout changed")
        arrays = {}
        for name in ("H_full.npy", "H_LoS.npy", "frequencies_hz.npy"):
            raw = package.read(CORRIDOR_MEMBER + name)
            office.require(sha256(raw).hexdigest() == meta["outputs_sha256"][name], f"Corridor archive member changed: {name}")
            arrays[name] = np.load(BytesIO(raw), allow_pickle=False)
        with package.open(MATCHED) as raw:
            match = pd.read_csv(raw, float_precision="round_trip").set_index("pose_id", verify_integrity=True)
    full, los, frequencies = (arrays[f] for f in ("H_full.npy", "H_LoS.npy", "frequencies_hz.npy"))
    office.require(full.shape == los.shape == (1106, 257, 2, 2) and full.dtype == los.dtype == np.complex128 and
                   frequencies.shape == (257,), "Unexpected Corridor channel arrays")
    office.require(np.array_equal(np.sort(match.index), np.arange(len(full))), "Incomplete Corridor pose IDs")
    parity["frequency_max_abs_hz"] = float(np.max(abs(frequencies - office.FREQUENCIES)))
    office.require(parity["frequency_max_abs_hz"] <= 1e-5, "Corridor and Office frequency axes differ")
    poses = pd.read_csv(replay / "poses.csv", float_precision="round_trip")
    old_support = pd.read_csv(replay / "los_yaw_support.csv", float_precision="round_trip")
    counts, _ = three_zone.split_poses(poses)
    parity["corridor_split"] = counts.to_dict("index")
    rt_rows = match.loc[poses.pose_id]
    office.require(np.array_equal(rt_rows[["attempt", "rf_dir"]].to_numpy(), poses[["station", "rf_dir"]].to_numpy()) and
                   office.all_close(rt_rows[["x_m", "y_m", "yaw_deg"]], poses[["x_m", "y_m", "psi_deg"]], 1e-12),
                   "Corridor RT pose identity disagrees with the frozen split")
    q = office.fp(los, 0)
    s = office.fp(full, 0)
    near = poses.loc[poses.dx_m.abs().lt(three_zone.DISTANCE_EDGES_M[0]), "pose_id"].to_numpy()
    parity["corridor_near_correlation"] = float(np.corrcoef(q[near], s[near])[0, 1])
    parity["corridor_near_poses"] = len(near)
    parity["corridor_near_abs_dx_lt_m"] = three_zone.DISTANCE_EDGES_M[0]
    office.require(parity["corridor_near_correlation"] >= .85, "Corridor TX0/+ near-correlation gate failed")
    support = match[match.attempt.isin(poses.station)].rename(columns={"attempt": "station"}).copy()
    support["yaw_rad"] = np.deg2rad(support.yaw_deg)
    support["q"] = q[support.index]
    support = support[["station", "yaw_rad", "q"]]
    signed_back = support.assign(q=-support.q).reset_index(drop=True)
    pd.testing.assert_frame_equal(signed_back, old_support, check_exact=False, rtol=0, atol=1e-12)
    office.require(office.all_close(q[poses.pose_id], -poses.q, 1e-12), "Corridor clean q disagrees with trace-index parity")
    poses["q_ffd"] = q[poses.pose_id]
    poses["radial_group"] = poses.zone
    curves, gaps = transfer.periodic_sweeps(support)
    parity["corridor_support"] = {"rows": len(support), "max_yaw_gap_deg": max(gaps.values()),
                                 "legacy_measurement_swap_used_for_parity_only": True}
    # Return no measured-corridor target to the fit path.
    poses = poses.drop(columns=["s_meas", "q", "epoch_n", "epoch_sd"])
    return poses, full, stationary_prior(curves)


def load_office(cache, previous, hashes, parity):
    receipt_path = cache / "step0_parity.json"
    receipt = office.read_json(receipt_path)
    office.require(receipt["required_gates_passed"] and receipt["trajectory_yaw_mode"] == "direct_ffd" and
                   receipt["selected_ffd_bank"] == "office257" and (receipt["tx"], receipt["sign"]) == (0, 1) and
                   receipt["builder_sha256"] == PROTECTED_TRACK1["office_los_builder.py"], "No valid frozen Track 1 Office cache")
    cache_hashes = track1.verified_cache_hashes(cache, receipt)
    hashes.update({str(cache / name): h for name, h in cache_hashes.items()})
    evaluator = office.load_evaluator(cache)
    source_hashes = receipt["input_sha256"]
    for name in receipt["direct_candidates"]["office257"]["paths"]:
        hashes[name] = source_hashes[name]

    def verified_input(path):
        path = path.resolve()
        return verify_file(path, source_hashes[str(path)], hashes)

    st = track1.load_poses(cache / "stationary.csv", False)
    meta = pd.read_csv(cache / "stationary.csv", usecols=["h_row"])
    office.require(np.array_equal(meta.h_row, np.arange(1260)), "Office cache is not ordered by stationary h_row")
    st_full = np.load(verified_input(office.STATIONARY / "H_full.npy"), mmap_mode="r", allow_pickle=False)
    direct_st = np.load(cache / "H_LoS_office.npy", mmap_mode="r", allow_pickle=False)
    office.require(st_full.shape == (1260, 257, 2, 2) and direct_st.shape == (900, 257, 2, 2), "Stationary channel shape changed")
    office.require(office.all_close(office.fp(direct_st, 0), st.loc[st.is_los, "q_ffd"], 1e-12), "Stationary LoS FP parity failed")

    route = track1.load_poses(cache / "trajectory.csv", True)
    ids = pd.read_csv(cache / "trajectory.csv", usecols=["pose_id"])
    route_full = []
    for key in office.ROUTES:
        folder = office.TRAJECTORY / key
        group = route[route.route == key]
        trajectory = pd.read_csv(verified_input(folder / "RADIO_POSE.csv"), float_precision="round_trip")
        office.require(np.array_equal(ids.loc[group.index, "pose_id"], trajectory.pose_id) and
                       office.all_close(group[["x_m", "y_m", "z_m"]], trajectory[["x_m", "y_m", "z_m"]]) and
                       office.all_close(group.yaw_rad, np.deg2rad(trajectory.yaw_antenna_deg), 1e-14),
                       f"Trajectory pose indexing changed: {key}")
        hz = np.load(verified_input(folder / "FREQUENCIES_HZ.npy"), allow_pickle=False)
        office.require(np.array_equal(hz, office.FREQUENCIES), f"Office frequency mismatch: {key}")
        channel = np.load(verified_input(folder / "H_FULL.npy"), mmap_mode="r", allow_pickle=False)
        direct = np.load(verified_input(folder / "H_DIRECT_LOS.npy"), mmap_mode="r", allow_pickle=False)
        office.require(channel.shape == direct.shape == (len(group), 257, 2, 2) and group.is_los.all() and
                       office.all_close(office.fp(direct, 0), group.q_ffd, 1e-12), f"Trajectory LoS parity failed: {key}")
        route_full.append(channel)
    office.require(route.route.tolist() == [k for k in office.ROUTES for _ in range(sum(route.route == k))],
                   "Office trajectory order changed")
    protocols = {}
    for protocol in PROTOCOLS:
        folder = previous / f"protocol_{protocol}"
        run = office.read_json(folder / "run_info.json")
        hashes[str(folder / "run_info.json")] = office.sha(folder / "run_info.json")
        office.require(run["input_sha256"] == cache_hashes and
                       run["source_sha256"] == PROTECTED_TRACK1["run_office_transfer_track1.py"],
                       f"Track 1 provenance mismatch: {protocol}")
        split = office.read_json(verify_file(folder / "split_manifest.json", run["output_sha256"]["split_manifest.json"], hashes))
        split_hash = split.pop("sha256")
        raw = json.dumps(split, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        office.require(sha256(raw).hexdigest() == split_hash, f"Track 1 split hash mismatch: {protocol}")
        sites = pd.DataFrame(split["stations"])
        office.require(sites.station.is_unique and set(st.station) == set(sites.station) and
                       sites.groupby("split").size().to_dict() == {"train": 5, "val": 5, "test": 15, "nlos_diag": 10} and
                       sites.is_los.eq(sites.split.ne("nlos_diag")).all(), f"Invalid Office split: {protocol}")
        aligned = st.merge(sites[["station", "split", "radial_group", "phi_sector"]], on="station", how="left", validate="m:1")
        train_sites = sites[sites.split == "train"]
        ref = pd.read_csv(verify_file(folder / "metrics.csv", run["output_sha256"]["metrics.csv"], hashes), float_precision="round_trip")
        protocols[protocol] = (aligned, track1.mark_sectors(route.copy(), train_sites), train_sites, ref, run["ideal_sign"])
    parity["office_trajectory_poses"] = {k: int(sum(route.route == k)) for k in office.ROUTES}
    parity["track1_direct_ffd"] = {k: receipt["direct_candidates"]["office257"][k] for k in ("stationary_los", "trajectory_los")}
    return protocols, st_full, route_full, evaluator


def injection(spec):
    yaw, gain_db, delay_ns, leakage_db = spec
    coupling = 0. if leakage_db is None else 10. ** (leakage_db / 20.)
    c12, c21 = coupling * np.exp(1j * np.deg2rad(PHASES_DEG))
    balanced = np.array([1., -1.])
    phases = -2j * np.pi * (office.FREQUENCIES[:, None] - FC_HZ) * (delay_ns * 1e-9 / 2) * balanced
    diagonal = 10. ** (gain_db / 40 * balanced) * np.exp(phases)
    return diagonal[:, :, None] * np.array([[1., c12], [c21, 1.]], dtype=complex)


def injected_fp(channel, matrix):
    result = []
    for offset in range(0, len(channel), 128):
        tx0 = channel[offset:offset + 128, ..., 0]
        h = np.einsum("fij,nfj->nfi", matrix, tx0)
        result.append(transfer.fp_proxy(h[..., None], 0))
    y = np.concatenate(result)
    office.require(np.isfinite(y).all() and np.max(abs(y)) <= 1 + 1e-12, "Injected FP is invalid")
    return y


def stationary_prior(curves):
    def q_at(frame, yaw):
        angles = np.broadcast_to(yaw, (len(frame),))
        out = np.empty(len(frame))
        for station, index in frame.groupby("station", sort=False).indices.items():
            out[index] = curves[station](angles[index] % (2 * np.pi))
        return out
    return q_at


def target_subsets(st, sites):
    ordered = sites.sort_values(["theta_deg", "station"])
    groups = {g: list(ordered[ordered.radial_group == g].station) for g in three_zone.ZONES}
    office.require(tuple(map(len, groups.values())) == (1, 2, 2), "Expected 1/2/2 sealed Office training sites")
    selections = {0: [], 1: groups["Near"], 3: [members[0] for members in groups.values()], 5: list(ordered.station)}
    train = st.loc[st.split == "train"].copy()
    frames = {k: train.loc[train.station.isin(names)].copy() for k, names in selections.items()}
    for k, frame in frames.items():
        office.require(len(frame) == 36 * k and frame.station.nunique() == k and frame.is_los.all() and
                       frame.split.eq("train").all(), f"Calibration budget violation at k={k}")
    return selections, frames


def harmonics(train):
    return track1.harmonic_coefficients(train, "station", ["x_m", "y_m"], transfer)


def office_regression(protocols, st_full, route_full, parity):
    matrix = injection(SCENARIOS["HW_NONE"])
    s = injected_fp(st_full, matrix)
    t = np.concatenate([injected_fp(c, matrix) for c in route_full])
    details = []
    for key, (stationary, trajectory, sites, reference, _) in protocols.items():
        office.require(office.all_close(s, stationary.s_meas, 1e-12) and office.all_close(t, trajectory.s_meas, 1e-12),
                       f"HW_NONE injected FP differs from Track 1: {key}")
        stationary = stationary.assign(s_meas=s)
        subsets = target_subsets(stationary, sites)[1]
        lut5, lut25 = harmonics(subsets[5]), harmonics(stationary[stationary.is_los])
        for split, frame in (("test", stationary[stationary.split == "test"]),
                             ("traj_T1_T4_los", trajectory.assign(s_meas=t))):
            predictions = {"M0": frame.q_ffd, "LUT5_2D": track1.lut_2d(lut5, frame, transfer),
                           "LUT25_2D": track1.lut_2d(lut25, frame, transfer)}
            for model, prediction in predictions.items():
                row = reference[(reference.model == model) & (reference.split == split)].iloc[0]
                error = abs(prediction - frame.s_meas)
                values = {"station_rmse": transfer.block_rmse(frame, prediction), "pose_rmse": np.sqrt(np.mean(error ** 2))}
                for metric, observed in values.items():
                    details.append(dict(protocol=key, split=split, model=model, metric=metric,
                                        track1=float(row[metric]), track2=float(observed), max_abs=float(abs(observed - row[metric]))))
    parity["hw_none_track1_comparisons"] = details
    parity["hw_none_track1_max_abs"] = max(row["max_abs"] for row in details)
    office.require(parity["hw_none_track1_max_abs"] <= 1e-12, "HW_NONE Track 1 metric regression failed")
    return s, t


TRACK2_M3_FAMILIES = ("M3_attenuation", "M3_logit")
TRACK2_RADIAL_GROUPS = ("Near", "Mid", "Far")
TRACK2_VAL_RIDGES = (0., .005, .02, .05, .20, 1., 5.)
TRACK2_OFFICE_MAP_MODELS = {
    "global": "Cor_Off_M3_global_MAP",
    "shared_delta": "Cor_Off_M3_shared_delta_MAP",
    "radial": "Cor_Off_M3_radial_MAP",
}


@dataclass(frozen=True)
class M3Fit:
    family: str
    structure: str
    ridge: float
    knots: np.ndarray
    params: np.ndarray
    center: np.ndarray
    names: tuple
    active_bounds: tuple


def track2_radial_knots(train):
    by_station = train.groupby("station")
    if by_station.radial_group.nunique().ne(1).any():
        raise ValueError("A training station has conflicting radial-group labels")
    theta = by_station.theta_rad.median()
    groups = by_station.radial_group.first()
    if set(groups) != set(TRACK2_RADIAL_GROUPS):
        raise ValueError("Radial fitting requires training stations in Near, Mid and Far")
    knots = np.array([theta[groups.eq(name)].mean() for name in TRACK2_RADIAL_GROUPS])
    if not np.isfinite(knots).all() or np.any(np.diff(knots) <= 0):
        raise ValueError("Radial calibration knots must be finite and strictly increasing")
    return knots


def fit_track2_m3(train, q_at, family, structure, ridge, prior=None):
    if train.empty or not train.split.eq("train").all():
        raise ValueError("M3 fitting accepts only labeled, nonempty training sweeps")
    if family not in TRACK2_M3_FAMILIES or structure not in TRACK2_OFFICE_MAP_MODELS:
        raise ValueError(f"Unsupported M3 family/structure: {family}/{structure}")
    if not np.isfinite(ridge) or ridge < 0:
        raise ValueError("The prior penalty must be finite and nonnegative")
    shape_name, = transfer.FAMILIES[family]
    per_knot = ("delta_rad", "g", shape_name)
    if structure == "global":
        knots = np.array([0.])
        bounds_keys = names = per_knot
        delta_pos = (0,)
    else:
        knots = track2_radial_knots(train)
        if structure == "shared_delta":
            bounds_keys = ("delta_rad", *(per_knot[1:] * 3))
            names = ("delta_rad", *(f"{name}_{i}" for i in range(3) for name in per_knot[1:]))
            delta_pos = (0,)
        else:
            bounds_keys = per_knot * 3
            names = tuple(f"{name}_{i}" for i in range(3) for name in per_knot)
            delta_pos = (0, 3, 6)
    lower, upper = map(np.array, zip(*(transfer.BOUNDS[name] for name in bounds_keys)))
    scale = np.maximum(abs(lower), abs(upper))
    center_tuple = np.zeros(3) if prior is None else np.asarray(prior, dtype=float)
    if center_tuple.shape != (3,) or not np.isfinite(center_tuple).all():
        raise ValueError("M3 prior must give one finite (delta_rad, g, shape) triplet")
    center = dict(zip(per_knot, center_tuple))
    center_vec = np.array([center[name] for name in bounds_keys])
    if np.any((center_vec < lower) | (center_vec > upper)):
        raise ValueError("M3 prior violates the frozen bounds")

    def unpack(values):
        if structure == "shared_delta":
            return np.column_stack((np.full(3, values[0]), values[1:].reshape(3, 2)))
        return values.reshape(len(knots), 3)

    # Evaluate the interpolation at the actual training incidences.
    theta = np.zeros(len(train)) if structure == "global" else train.theta_rad.to_numpy()
    basis = np.column_stack([np.interp(theta, knots, weights) for weights in np.eye(len(knots))])
    yaw = train.yaw_rad.to_numpy()
    observed = train.s_meas.to_numpy()
    if not np.isfinite(observed).all():
        raise ValueError("Training contains non-finite observations")
    normalization = np.sqrt(len(train))
    regularization = np.sqrt(ridge) / scale

    def residual(values):
        delta, gain, shape = (basis @ unpack(values)).T
        predictions = transfer.transfer(q_at(train, yaw - delta), gain, family, shape)
        error = (predictions - observed) / normalization
        return np.r_[error, regularization * (values - center_vec)]

    offsets = (-20, -10, 0, 10, 20) if structure == "shared_delta" else (-40, -20, 0, 20, 40)
    fits = []
    for offset in offsets:
        start = center_vec.copy()
        start[list(delta_pos)] += np.deg2rad(offset)
        result = least_squares(residual, np.clip(start, lower, upper), bounds=(lower, upper),
                               x_scale=scale, max_nfev=500)
        if result.success and np.isfinite(result.cost):
            fits.append(result)
    if not fits:
        raise ArithmeticError(f"No successful M3 fit for {family}/{structure} at lambda={ridge:g}")
    values = min(fits, key=lambda item: item.cost).x
    hits = np.isclose(values, lower, atol=1e-5) | np.isclose(values, upper, atol=1e-5)
    return M3Fit(family, structure, float(ridge), knots, unpack(values),
                 np.tile(center_tuple, (len(knots), 1)), names,
                 tuple(name for name, hit in zip(names, hits) if hit))


def predict_track2_m3(fit, data, q_at):
    theta = np.zeros(len(data)) if fit.structure == "global" else data.theta_rad.to_numpy()
    delta, gain, shape = (np.interp(theta, fit.knots, coefficients) for coefficients in fit.params.T)
    q = q_at(data, data.yaw_rad.to_numpy() - delta)
    return transfer.transfer(q, gain, fit.family, shape)


def fit_track2_radial_lut(train):
    if train.empty or not train.split.eq("train").all():
        raise ValueError("Corridor LUT accepts only training sweeps")
    knots = track2_radial_knots(train)
    grouped_coefficients = {name: [] for name in TRACK2_RADIAL_GROUPS}
    for _, group in train.groupby("station"):
        grouped_coefficients[group.radial_group.iloc[0]].append(transfer.fit_harmonics(group, "s_meas"))
    # Pool the fifteen fitted station coefficients into nine interpolated values.
    pooled = np.stack([np.mean(grouped_coefficients[name], axis=0) for name in TRACK2_RADIAL_GROUPS])
    return knots, pooled


def predict_track2_radial_lut(lut, data):
    knots, coefficients = lut
    interpolated = np.column_stack([np.interp(data.theta_rad, knots, values) for values in coefficients.T])
    return np.clip((interpolated * transfer.harmonic_design(data.yaw_rad)).sum(axis=1), -1., 1.)


def track2_fit_rows(model, fit, delta_hw_deg=None):
    shape_name, = transfer.FAMILIES[fit.family]
    rows = []
    for knot, ((delta, gain, shape), prior) in enumerate(zip(fit.params, fit.center)):
        angle = float(np.rad2deg(delta))
        row = dict(
            model=model, family=fit.family, structure=fit.structure, lambda_prior=fit.ridge,
            n_parameters=len(fit.names), knot=knot,
            knot_theta_deg=np.nan if fit.structure == "global" else float(np.rad2deg(fit.knots[knot])),
            delta_deg=angle, g=float(gain),
            kappa=float(shape) if shape_name == "kappa" else np.nan,
            beta=float(shape) if shape_name == "beta" else np.nan,
            prior_delta_deg=float(np.rad2deg(prior[0])), prior_g=float(prior[1]), prior_shape=float(prior[2]),
            active_bounds=";".join(fit.active_bounds),
        )
        if delta_hw_deg is not None:
            row.update(delta_hw_deg=float(delta_hw_deg), delta_abs_error_deg=abs(angle - delta_hw_deg))
        rows.append(row)
    return rows


def track2_require_disjoint(train, *others):
    frames = (train, *others)
    for i, frame in enumerate(frames):
        for previously_seen in frames[:i]:
            if set(frame.station) & set(previously_seen.station):
                raise ValueError("A station crosses Track 2 partitions")
            if set(frame.physical_block) & set(previously_seen.physical_block):
                raise ValueError("A physical block crosses Track 2 partitions")


def fit_track2_corridor(train, val, test, q_at):
    track2_require_disjoint(train, val, test)
    if val.empty or test.empty or not val.split.eq("val").all() or not test.split.eq("test").all():
        raise ValueError("Invalid Corridor validation or diagnostic test")
    trials = []
    for family in TRACK2_M3_FAMILIES:
        for ridge in transfer.RIDGES:
            fit = fit_track2_m3(train, q_at, family, "global", ridge)
            score = transfer.block_rmse(val, predict_track2_m3(fit, val, q_at))
            trials.append((score, fit))
    best_score, best = min(trials, key=lambda trial: trial[0])
    rows = [dict(row, record_type="candidate", selected=fit is best, corridor_val_station_rmse=score)
            for score, fit in trials for row in track2_fit_rows("Cor_M3_global", fit)]
    # Freeze the global model's Corridor-selected family and ridge for the radial diagnostic.
    radial = fit_track2_m3(train, q_at, best.family, "radial", best.ridge)
    lut = fit_track2_radial_lut(train)
    for model, fit, validation_score in (
        ("Cor_M3_global", best, best_score),
        ("Cor_M3_radial", radial, transfer.block_rmse(val, predict_track2_m3(radial, val, q_at))),
    ):
        diagnostic = transfer.block_rmse(test, predict_track2_m3(fit, test, q_at))
        rows.extend(dict(row, record_type="frozen_fit", selected=True,
                         corridor_val_station_rmse=validation_score, corridor_test_station_rmse=diagnostic)
                    for row in track2_fit_rows(model, fit))
    rows.append(dict(model="M0", record_type="diagnostic",
                     corridor_val_station_rmse=transfer.block_rmse(val, val.q_ffd),
                     corridor_test_station_rmse=transfer.block_rmse(test, test.q_ffd)))
    diagnostic = transfer.block_rmse(test, predict_track2_radial_lut(lut, test))
    for i, (knot, (c0, c2, s2)) in enumerate(zip(*lut)):
        rows.append(dict(model="Cor_LUT5_radial", record_type="diagnostic", knot=i,
                         knot_theta_deg=float(np.rad2deg(knot)), station_harmonic_coefficients=15,
                         effective_lut_coefficients=9, c0=c0, c2=c2, s2=s2,
                         corridor_test_station_rmse=diagnostic))
    return best, radial, lut, rows


def fit_track2_office(train, q_at, cor_global, matched_controls=True):
    k = train.station.nunique()
    if k not in (1, 3, 5) or not train.groupby("station").size().eq(36).all():
        raise ValueError("Office adaptation requires 36 observations at each of 1, 3 or 5 training sites")
    fits = {}
    structures = ("global",) if k == 1 else tuple(TRACK2_OFFICE_MAP_MODELS)
    for structure in structures:
        fits[f"M0_Off_M3_{structure}"] = fit_track2_m3(train, q_at, cor_global.family, structure, .01)
        name = TRACK2_OFFICE_MAP_MODELS[structure]
        fits[name] = fit_track2_m3(train, q_at, cor_global.family, structure, .05, cor_global.params[0])
        fits[f"{name}_lambda_0p20"] = fit_track2_m3(train, q_at, cor_global.family, structure, .20, cor_global.params[0])
        if matched_controls:
            name = f"M0_Off_M3_{structure}_lambda_0p05"
            fits[name] = fit_track2_m3(train, q_at, cor_global.family, structure, .05)
    return fits


def track2_val_ablation(train, val, q_at, cor_global):
    track2_require_disjoint(train, val)
    if val.empty or not val.split.eq("val").all():
        raise ValueError("Oracle tuning accepts only the explicit validation split")
    k = train.station.nunique()
    if k not in (1, 3, 5) or not train.groupby("station").size().eq(36).all():
        raise ValueError("Invalid Office training budget for the oracle diagnostic")
    rows, best, strong = [], {}, {}
    structures = ("global",) if k == 1 else tuple(TRACK2_OFFICE_MAP_MODELS)
    for structure in structures:
        name = TRACK2_OFFICE_MAP_MODELS[structure]
        trials = []
        for lam in TRACK2_VAL_RIDGES:
            fit = fit_track2_m3(train, q_at, cor_global.family, structure, lam, cor_global.params[0])
            score = transfer.block_rmse(val, predict_track2_m3(fit, val, q_at))
            trials.append((score, fit))
            if lam == .20:
                strong[name] = fit
        _, best[name] = min(trials, key=lambda trial: trial[0])
        rows.extend(dict(model=name, family=fit.family, structure=fit.structure, lambda_prior=fit.ridge,
                         val_station_rmse=score, selected=fit is best[name],
                         office_train_stations=k, office_validation_stations=val.station.nunique())
                    for score, fit in trials)
    return rows, best, strong


TRACK2_BOOTSTRAP_DRAWS = 10_000
TRACK2_BOOTSTRAP_SEED = 20261209
TRACK2_FIXED_MODELS = {
    "Ideal", "M0", "Cor_LUT5_radial", "Cor_M3_radial_0shot", "Cor_M3_global_0shot", "LUT25_2D"
}
TRACK2_EVALUATION_SPLITS = ("test", "nlos_diag", "traj_T1_T4_los")
TRACK2_SECTORS = ("In-sector", "Off-sector")


def _track2_spatial_squares(errors, blocks, routes):
    squared = errors.pow(2)
    if routes is None:
        return squared.groupby(blocks, sort=True).mean()
    return squared.groupby([routes, blocks], sort=True).mean()


def _track2_direct_comparator(model, available):
    if "shared_delta" in model:
        if "M0_Off_M3_shared_delta" in available:
            return "M0_Off_M3_shared_delta", "same_structure"
        return "M0_Off_M3_radial", "different_structure"
    if "M3_radial" in model:
        return "M0_Off_M3_radial", "same_structure"
    if "M3_global" in model:
        return "M0_Off_M3_global", "same_structure"
    return "M0_Off_M3_global", "different_structure"


def _track2_metric_rows(errors, spatial, models, meta):
    rmse_by_site = np.sqrt(spatial.mean())
    rmse_by_pose = np.sqrt(errors.pow(2).mean())
    bias = errors.mean()
    tail = errors.abs().quantile(.90)
    rows = []
    for model in models:
        row = dict(meta, model=model, poses=len(errors), positions=len(spatial),
                   station_rmse=float(rmse_by_site[model]), pose_rmse=float(rmse_by_pose[model]),
                   bias=float(bias[model]), abs_error_p90=float(tail[model]),
                   status="ok" if len(errors) else "empty")
        if model == "LUT25_2D":
            row.update(k=25, mode="reference", overlaps_test_fit=meta["split"] == "test")
        rows.append(row)
    return rows


def _track2_bootstrap_rows(spatial, models, is_route, poses, meta):
    if is_route:
        grouped = spatial.groupby(level=0, sort=True)
        sums, weights = grouped.sum().to_numpy(), grouped.size().to_numpy()
    else:
        sums, weights = spatial.to_numpy(), np.ones(len(spatial))
    count = len(sums)
    observed = np.sqrt(sums.sum(axis=0) / weights.sum()) if count else None
    resampled = None
    if count >= 2:
        draws = np.random.default_rng(TRACK2_BOOTSTRAP_SEED).integers(
            count, size=(TRACK2_BOOTSTRAP_DRAWS, count)
        )
        resampled = np.sqrt(sums[draws].sum(axis=1) / weights[draws].sum(axis=1)[:, None])

    rows = []
    columns = {model: i for i, model in enumerate(spatial)}
    for model in models:
        if model == "LUT25_2D":
            continue
        direct, direct_match = _track2_direct_comparator(model, columns)
        matched = ""
        if model.startswith("Cor_Off_") and model.endswith("_MAP"):
            structure = model.removeprefix("Cor_Off_").removesuffix("_MAP")
            matched = f"M0_Off_{structure}_lambda_0p05"
        baselines = {"M0": "M0", "M0_Off_same_k": direct, "LUTk_2D": "LUTk_2D",
                     "Cor_LUT5_radial": "Cor_LUT5_radial", "M0_Off_matched_lambda": matched}
        row = dict(meta, model=model, poses=poses, positions=len(spatial),
                   bootstrap_units=count, unit="route" if is_route else "station",
                   inference_scope="exploratory_route" if is_route else "station_block",
                   bootstrap_seed=TRACK2_BOOTSTRAP_SEED, bootstrap_draws=TRACK2_BOOTSTRAP_DRAWS,
                   baseline_M0_Off_same_k=direct if direct in columns else "",
                   same_k_comparison=direct_match if direct in columns else "unavailable",
                   baseline_M0_Off_matched_lambda=matched if matched in columns else "")
        for label, baseline in baselines.items():
            delta = low = high = np.nan
            if observed is not None and baseline in columns:
                a, b = columns[model], columns[baseline]
                delta = observed[a] - observed[b]
                if resampled is not None:
                    low, high = np.quantile(resampled[:, a] - resampled[:, b], [.025, .975])
            row.update({f"delta_vs_{label}": float(delta), f"ci95_lo_vs_{label}": float(low),
                        f"ci95_hi_vs_{label}": float(high)})
        rows.append(row)
    return rows


def score_predictions(data, predictions, scenario, protocol, k, mode="strict_budget"):
    """Score aligned pose predictions using equal station or route-cell weighting."""
    data = data.reset_index(drop=True)
    observed = data.s_meas.to_numpy(dtype=float)
    if not np.isfinite(observed).all() or np.any(abs(observed) > 1 + 1e-12):
        raise ValueError("Track 2 scoring received non-finite or out-of-range observations")
    if data.physical_block.isna().any() or not data.split.isin(TRACK2_EVALUATION_SPLITS).all():
        raise ValueError("Track 2 scoring requires known splits and physical blocks")
    reported = data.split.isin(("test", "traj_T1_T4_los"))
    if not data.loc[reported, "phi_sector"].isin(TRACK2_SECTORS).all():
        raise ValueError("Track 2 scoring requires valid test and trajectory sectors")
    if data.loc[data.split.eq("traj_T1_T4_los"), "route"].isna().any():
        raise ValueError("Track 2 scoring requires a route for each trajectory pose")
    errors = {}
    for model, values in predictions.items():
        values = np.asarray(values, dtype=float)
        if values.shape != observed.shape or not np.isfinite(values).all() or np.any(abs(values) > 1 + 1e-12):
            raise ValueError(f"Track 2 scoring received invalid predictions for {model}")
        errors[model] = values - observed
    errors = pd.DataFrame(errors, index=data.index)
    models = [model for model in predictions if k == 0 or model not in TRACK2_FIXED_MODELS]
    metrics, sectors, intervals = [], [], []
    for split in TRACK2_EVALUATION_SPLITS:
        is_route = split == "traj_T1_T4_los"
        meta = dict(scenario=scenario, protocol=protocol, k=k, mode=mode, split=split)
        selection = data.split.eq(split)
        rows = data.loc[selection]
        split_errors = errors.loc[selection]
        spatial = _track2_spatial_squares(split_errors, rows.physical_block, rows.route if is_route else None)
        metrics.extend(_track2_metric_rows(split_errors, spatial, models, meta))
        if split == "nlos_diag":
            continue
        intervals.extend(_track2_bootstrap_rows(spatial, models, is_route, len(rows), dict(meta, phi_sector="All")))
        for sector in TRACK2_SECTORS:
            sector_rows = rows[rows.phi_sector.eq(sector)]
            subset_errors = errors.loc[sector_rows.index]
            subset_spatial = _track2_spatial_squares(
                subset_errors, sector_rows.physical_block, sector_rows.route if is_route else None
            )
            sector_meta = dict(meta, phi_sector=sector)
            sectors.extend(_track2_metric_rows(subset_errors, subset_spatial, models, sector_meta))
            intervals.extend(_track2_bootstrap_rows(subset_spatial, models, is_route, len(sector_rows), sector_meta))
    return metrics, sectors, intervals


def parameter_rows(fit, scenario, protocol, k, model, delta_hw, mode="strict_budget"):
    rows = []
    for index, (knot, params, center) in enumerate(zip(fit.knots, fit.params, fit.center)):
        delta, gain, shape = params
        rows.append(dict(scenario=scenario, protocol=protocol, k=k, mode=mode, model=model, family=fit.family,
                         structure=fit.structure, free_parameters=len(fit.names), lambda_prior=fit.ridge,
                         knot_index=index, knot_theta_deg=np.rad2deg(knot) if fit.structure != "global" else None,
                         delta_hat_deg=np.rad2deg(delta), g=gain, shape=shape, shape_name=fit.names[-1].split("_")[0],
                         prior_delta_deg=np.rad2deg(center[0]), prior_g=center[1], prior_shape=center[2],
                         delta_hw_deg=delta_hw, abs_delta_error_deg=abs(np.rad2deg(delta) - delta_hw),
                         active_bounds=";".join(fit.active_bounds)))
    return rows


def score_trial(protocol, scenario, spec, frame, route, sites, s, t, ideal_sign, evaluator, cor):
    delta_hw = spec[0]
    offset = np.deg2rad(delta_hw)
    frame = frame.assign(s_meas=s, yaw_rad=(frame.yaw_rad + offset) % (2 * np.pi) if offset else frame.yaw_rad)
    route = route.assign(s_meas=t, yaw_rad=(route.yaw_rad + offset) % (2 * np.pi) if offset else route.yaw_rad,
                         split="traj_T1_T4_los")
    selections, subsets = target_subsets(frame, sites)
    # Simulation-only LoS support for arbitrary angles, with no target observations.
    support = frame[["station", "yaw_rad", "q_ffd"]].rename(columns={"q_ffd": "q"}).copy()
    support["yaw_rad"] -= offset
    curves, _ = transfer.periodic_sweeps(support)
    fixed_prior = stationary_prior(curves)
    station_names = frozenset(frame.station)
    coordinates = route[["x_m", "y_m", "z_m"]].to_numpy().T
    route_yaws = {}

    def q_at(data, yaw):
        simulated = data.station.isin(station_names).to_numpy()
        if simulated.all():
            return fixed_prior(data, yaw)
        office.require(len(data) - int(simulated.sum()) == len(route), "Expected full trajectory for direct evaluation")
        value = np.empty(len(data))
        value[simulated] = fixed_prior(data.loc[simulated], yaw[simulated])
        a = np.ascontiguousarray(yaw[~simulated])
        key = a.tobytes()
        if key not in route_yaws:
            if not offset and np.array_equal(a, route.yaw_rad.to_numpy()):
                # Track 1 zero-offset reference is directly archived at these exact poses.
                route_yaws[key] = route.q_ffd.to_numpy()
            else:
                route_yaws[key] = evaluator(*coordinates, a)
        value[~simulated] = route_yaws[key]
        return value

    test = pd.concat([frame[frame.split.isin(("test", "nlos_diag"))], route], ignore_index=True)
    val = frame[frame.split == "val"].copy()
    office.require(not set(val.station) & set(subsets[5].station) and
                   not set(test.station) & set(subsets[5].station), "Target calibration and evaluation overlap")
    cor_global, cor_radial, cor_lut = cor
    yaw = test.yaw_rad.to_numpy()
    q0 = q_at(test, yaw) if offset else test.q_ffd.to_numpy()
    errors = [np.max(abs(transfer.transfer(q0, 0., f, 0.) - q0)) for f in ("M3_attenuation", "M3_logit")]
    office.require(max(errors) < transfer.EPS, "Zero-parameter transfer is not M0")
    base = {"Ideal": ideal_sign * np.cos(2 * yaw), "M0": q0, "Cor_LUT5_radial": predict_track2_radial_lut(cor_lut, test),
            "Cor_M3_radial_0shot": predict_track2_m3(cor_radial, test, q_at),
            "Cor_M3_global_0shot": predict_track2_m3(cor_global, test, q_at)}
    rows, sector_rows, interval_rows, fit_rows, val_rows = [], [], [], [], []
    for name, fit in (("Cor_M3_global_0shot", cor_global), ("Cor_M3_radial_0shot", cor_radial)):
        fit_rows.extend(parameter_rows(fit, scenario, protocol, 0, name, delta_hw))
    for k in BUDGETS:
        predictions = base.copy()
        if k:
            train = subsets[k]
            strict = fit_track2_office(train, fixed_prior, cor_global, matched_controls=True)
            predictions["LUTk_2D"] = track1.lut_2d(harmonics(train), test, transfer)
            for name, fit in strict.items():
                predictions[name] = predict_track2_m3(fit, test, q_at)
                fit_rows.extend(parameter_rows(fit, scenario, protocol, k, name, delta_hw))
        rr, ss, bb = score_predictions(test, predictions, scenario, protocol, k)
        rows.extend(rr)
        sector_rows.extend(ss)
        interval_rows.extend(bb)

    # The all-station LUT is an explicitly in-sample reference for stationary Test.
    lut25 = track1.lut_2d(harmonics(frame[frame.is_los]), test, transfer)
    rr, ss, _ = score_predictions(test, {"LUT25_2D": lut25}, scenario, protocol, 0)
    rows.extend(rr)
    sector_rows.extend(ss)

    # Execute the optional validation experiment after every strict-budget fit and metric.
    for k in BUDGETS[1:]:
        trials, oracle, _ = track2_val_ablation(subsets[k], val, fixed_prior, cor_global)
        val_rows.extend(dict(scenario=scenario, protocol=protocol, k=k, mode="val_tuned_oracle", **row) for row in trials)
        for name, fit in oracle.items():
            pred = predict_track2_m3(fit, test, q_at)
            for label, inds in test.groupby("split").indices.items():
                part = test.iloc[inds]
                val_rows.append(dict(scenario=scenario, protocol=protocol, k=k, mode="val_tuned_oracle", model=name,
                                     split=label, lambda_prior=fit.ridge, selected=True,
                                     station_rmse=transfer.block_rmse(part, pred[inds])))
            fit_rows.extend(parameter_rows(fit, scenario, protocol, k, name, delta_hw, mode="val_tuned_oracle"))

    outputs = {"learning_curve_metrics.csv": rows, "sector_metrics.csv": sector_rows,
               "test_bootstrap.csv": interval_rows, "fitted_params.csv": fit_rows, "val_ablation.csv": val_rows}
    return outputs, selections, float(max(errors))


def matrix_record(matrix):
    return {"axes": ["frequency", "RX output", "RX input", "real_imag"],
            "frequency_hz": office.FREQUENCIES.tolist(), "real_imag": np.stack((matrix.real, matrix.imag), axis=-1).tolist()}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--corridor-zip", type=Path, required=True)
    parser.add_argument("--track1-results", type=Path, default=HERE / "office_track1_results")
    args = parser.parse_args()
    cache, output, previous = (p.resolve() for p in (args.cache, args.output, args.track1_results))
    office.require(all(not output.is_relative_to(p) for p in (cache, previous, FROZEN)), "Output must be outside frozen data")
    output.mkdir(parents=True, exist_ok=False)
    start_seal = seal_sources()
    input_hashes = {}
    parity = {"passed": False, "tx": 0, "sign": 1, "frozen_sha256": start_seal,
              "source_sha256": office.sha(Path(__file__)), "input_sha256": input_hashes}
    try:
        cor_rows, cor_full, cor_prior = load_corridor(args.corridor_zip.resolve(), input_hashes, parity)
        protocols, st_full, routes, evaluator = load_office(cache, previous, input_hashes, parity)
        none_s, none_t = office_regression(protocols, st_full, routes, parity)
    except Exception as exc:
        parity.update(error=str(exc), exit_code=1)
        office.write_json(output / "track2_parity.json", parity)
        raise
    parity.update(passed=True, exit_code=0)
    office.write_json(output / "track2_parity.json", parity)
    print(f"Step 0 PASS: Corridor near r={parity['corridor_near_correlation']:.8f}; "
          f"HW_NONE max RMSE delta={parity['hw_none_track1_max_abs']:.3g}", flush=True)

    for scenario, spec in SCENARIOS.items():
        matrix = injection(spec)
        simulated_cor = injected_fp(cor_full, matrix)
        c = cor_rows.assign(s_meas=simulated_cor[cor_rows.pose_id], yaw_rad=(cor_rows.yaw_rad + np.deg2rad(spec[0])) % (2 * np.pi))
        c["q_ffd"] = cor_prior(c, c.yaw_rad.to_numpy())
        global_fit, radial_fit, lut, stage_rows = fit_track2_corridor(
            c[c.split == "train"], c[c.split == "val"], c[c.split == "test"], cor_prior)
        st_target, route_target = (none_s, none_t) if scenario == "HW_NONE" else (
            injected_fp(st_full, matrix), np.concatenate([injected_fp(channel, matrix) for channel in routes]))
        print(f"{scenario}: Corridor {global_fit.family}; delta={np.rad2deg(global_fit.params[0, 0]):.4f} deg", flush=True)
        for protocol, (stationary, trajectory, sites, _, ideal_sign) in protocols.items():
            reports, sites_per_k, zero_error = score_trial(protocol, scenario, spec, stationary, trajectory, sites, st_target,
                                                          route_target, ideal_sign, evaluator, (global_fit, radial_fit, lut))
            report = output / scenario / f"protocol_{protocol}"
            report.mkdir(parents=True, exist_ok=False)
            (report / "track2_parity.json").write_bytes((output / "track2_parity.json").read_bytes())
            reports["corridor_stage1_fits.csv"] = [dict(**row, scenario=scenario, delta_hw_deg=spec[0]) for row in stage_rows]
            for name, rows in reports.items():
                pd.DataFrame(rows).to_csv(report / name, index=False)
            receipt = dict(scenario=scenario, protocol=protocol, command=[sys.executable, *sys.argv], exit_code=0,
                           created_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(),
                           versions=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__, scipy=scipy.__version__),
                           source_sha256=parity["source_sha256"], input_sha256=input_hashes, frozen_source_sha256=start_seal,
                           output_sha256={p.name: office.sha(p) for p in sorted(report.iterdir())},
                           hw=dict(delta_deg=spec[0], gain_db=spec[1], delay_ns=spec[2], leakage_db=spec[3],
                                   leakage_phase_deg=PHASES_DEG, center_frequency_hz=FC_HZ, response=matrix_record(matrix)),
                           train_sites_by_k=sites_per_k, max_transfer_identity_error=zero_error,
                           strict_budget_office_validation_sweeps=0, oracle_office_validation_sweeps=5,
                           k3_selection="lowest theta then station ID in each frozen radial group",
                           trajectory_yaw_mode="office257 direct; exact recorded yaw in HW_NONE uses frozen direct channel q",
                           stationary_yaw_mode="periodic PCHIP on frozen clean FFD support; H_full never yaw-interpolated",
                           scope="Common synthetic hardware transform across one Corridor and one Office simulation; four route clusters",
                           lut25_scope="All 25 stationary LoS sweeps; includes the stationary test sites and no route labels")
            office.write_json(report / "run_info.json", receipt)
            print(f"{scenario} / {protocol} completed", flush=True)
    office.require(start_seal == seal_sources() and all(office.sha(Path(p)) == h for p, h in input_hashes.items()),
                   "Frozen inputs changed during Track 2")
    parity["completed_protocol_runs"] = len(SCENARIOS) * len(PROTOCOLS)
    office.write_json(output / "track2_parity.json", parity)


if __name__ == "__main__":
    main()
