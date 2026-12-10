"""Track 3 Office EKF replay with frozen Track 2 observation models."""

import argparse
import contextlib
from dataclasses import dataclass
import hashlib
import importlib
import io
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import sys
import tarfile
import tempfile

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
import run_office_transfer_track2 as track2
import office_los_builder as office


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
M8_ROOT = ROOT / ("far_kriging_execution_20261119/research/G1_PACKET_EKF_20261114/"
                  "CHAR_002/S2_EKF/INTEGRITY_DIAG_001")
LEGACY = M8_ROOT / "dist_unc_m8/office_transfer"
M7_ROOT = M8_ROOT / "m7_final_model_stage1"
POSE_ROOT = ROOT / "OFFICE_RT_MAP_20261118"
NATIVE = M8_ROOT / "continuation_ks/replay_inputs/R45_sources"
CHANNEL_NAMES = ("O01", "O02", "O03")
ROUTES = ("O01", "O02", "O03L")
ROWS = (192, 207, 136)
SEEDS = tuple(range(10, 30))
LABELS = dict(zip(ROUTES, ("R2", "R4", "R5")))
RELEASE = "https://github.com/myoungsunk/sionna-resimulation/releases/tag/office-m0-rf-20261026-complete"
CHANNEL_SHA = {"O01": "77f257b7a7cc3a043f126a8c5234c6a8eb277f5497f1f6615cff09e724c0bb3f",
               "O02": "5bcab3ee880b0027838f8b91a13cd276bbaf4fedc3ac4e4a57bea4c696a70ebf",
               "O03": "e5ab3a768d3836a056026a6aba7463205237df17462ea58eebb886c2dd166f23"}
RSS_POLICIES = ("P0_Legacy", "P1_Strict_Integrity", "P2_Oracle_Rss")
GATE_NIS = 6.635
MIN_MOTION = .20
ALPHA_RSS = .05


def need(valid, message):
    if not valid:
        raise ValueError(message)


def remember(path, inputs, expected=None):
    path = Path(path).resolve()
    digest = office.sha(path)
    need(expected is None or digest == expected, f"SHA-256 mismatch: {path}")
    inputs[str(path)] = digest
    return path


def read_legacy(inputs):
    sums = {name: digest for digest, name in (line.split(maxsplit=1) for line in
            (LEGACY / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if line)}
    names = ("O3_INPUTS.csv.gz", "O3_INPUTS_INIT.csv", "O3_CAL.csv.gz", "O3_INFO.json",
             "groups_o3.tar.gz", "O3_DECISION.csv", "O3_ROUTE_POOLED.csv", "o3_run.py", "o3_agg.py")
    files = {name: remember(LEGACY / name, inputs, sums[name]) for name in names}
    frames = [pd.read_csv(files[name], float_precision="round_trip") for name in names[:3]]
    rows, initial, cal_frame = frames
    need(not rows.duplicated(["route", "cond", "seed", "i"]).any() and
         not initial.duplicated(["route", "cond", "seed"]).any() and
         not cal_frame.duplicated(["route", "arm", "field", "i"]).any(), "Duplicate Office O3 inputs")
    pose_seal = office.read_json(remember(POSE_ROOT / "MAP_PROVENANCE.json", inputs))["input_sha256"]
    pose_rows = {}
    for route, source, count in zip(ROUTES, CHANNEL_NAMES, ROWS):
        name = f"{source}_RADIO_POSE.csv"
        table = pd.read_csv(remember(POSE_ROOT / "inputs" / name, inputs, pose_seal[name]), float_precision="round_trip")
        need(len(table) == (412 if route == "O03L" else count), f"Unexpected pose count: {source}")
        if route == "O03L":
            table = table.iloc[137:273].copy()
            need(tuple(table.t_s.iloc[[0, -1]]) == (99., 194.), "O03L time window changed")
        need(np.allclose(table.z_m, .45, rtol=0, atol=1e-12) and
             np.allclose(table.yaw_body_deg, table.yaw_antenna_deg, rtol=0, atol=1e-12), "O3 mount or height changed")
        pose_rows[route] = table
    packets, cal = {}, {}
    for (route, cond, seed), group in rows.groupby(["route", "cond", "seed"], sort=True):
        group = group.sort_values("i")
        ref = pose_rows[route]
        step = group.t.to_numpy()
        need(np.array_equal(group.i, np.arange(len(ref))) and np.array_equal(group.pose_id, ref.pose_id) and
             np.array_equal(step, ref.t_s.to_numpy() - ref.t_s.iloc[0]) and
             np.array_equal(group.dt, np.r_[0., np.diff(step)]), f"Legacy pose/time join mismatch: {route}/{cond}/{seed}")
        row, = initial[(initial.route == route) & (initial.cond == cond) & (initial.seed == seed)].itertuples(index=False)
        need(row.P0_offdiag_zero, "Unsupported legacy P0 covariance")
        packets[cond, int(seed), route] = dict(t=step, pose_id=group.pose_id.to_numpy(),
            z=group[["z_range", "z_s"]].to_numpy(), x0=np.array([getattr(row, f"x0_{i}") for i in range(4)]),
            P0=np.diag([getattr(row, f"P0_{i}") for i in range(4)]),
            **{key: group[key].to_numpy() for key in ("ds", "gy", "dt")})
    expected = {(cond, seed, route) for cond in ("B0", "L2_GYRO_ARW") for seed in SEEDS for route in ROUTES}
    need(set(packets) == expected, "Legacy O3 seed grid changed")
    for route in ROUTES:
        cal[route] = {}
        for arm in ("H2", "T0", "T1"):
            group = cal_frame[(cal_frame.route == route) & (cal_frame.arm == arm)]
            cal[route][arm] = {key: group[group.field == key].sort_values("i").v.to_numpy()
                               for key in ("mu_r", "mu_s", "Rrr", "Rss")}
            need(all(len(value) == len(pose_rows[route]) for value in cal[route][arm].values()), "Calibration length mismatch")
    truth = {route: np.column_stack((pose.x_m, pose.y_m, np.deg2rad(pose.yaw_antenna_deg)))
             for route, pose in pose_rows.items()}
    return files, packets, cal, pose_rows, truth


def read_channels(archive_root, pose_rows, packets, inputs, report):
    channels = {}
    route_details = {}
    report["routes"] = route_details
    for route, source in zip(ROUTES, CHANNEL_NAMES):
        archive_path = archive_root / f"{source}_M0.tar.gz"
        if not archive_path.is_file():
            route_details[route] = {"missing": str(archive_path), "asset": f"{source}_M0.tar.gz"}
            continue
        remember(archive_path, inputs, CHANNEL_SHA[source])
        with tarfile.open(archive_path, "r:gz") as archive:
            ends = f"/{source}_O0_M0_FULL/"
            found = {}
            for member in archive:
                if member.isfile() and ends in "/" + member.name and member.name.rsplit("/", 1)[-1] in (
                        "RADIO_POSE.csv", "H_FULL.npy", "LOS_EXISTS.npy", "FREQUENCIES_HZ.npy"):
                    key = member.name.rsplit("/", 1)[-1]
                    need(key not in found, f"Duplicate channel asset member: {member.name}")
                    found[key] = archive.extractfile(member).read()
            need({"RADIO_POSE.csv", "H_FULL.npy", "LOS_EXISTS.npy"} <= found.keys(),
                 f"Missing M0 channel members: {archive_path.name}")
        all_poses = pd.read_csv(io.BytesIO(found["RADIO_POSE.csv"]), float_precision="round_trip")
        h_full = np.load(io.BytesIO(found["H_FULL.npy"]), allow_pickle=False)
        los = np.load(io.BytesIO(found["LOS_EXISTS.npy"]), allow_pickle=False)
        need(h_full.shape == (len(all_poses), 257, 2, 2) and los.shape == (len(all_poses),), f"Bad M0 RF shape: {route}")
        need(np.iscomplexobj(h_full) and np.isfinite(h_full).all(), f"Nonfinite M0 RF data: {route}")
        if "FREQUENCIES_HZ.npy" in found:
            need(np.array_equal(np.load(io.BytesIO(found["FREQUENCIES_HZ.npy"]), allow_pickle=False), office.FREQUENCIES),
                 f"Bad M0 RF frequencies: {route}")
        sl = slice(137, 273) if route == "O03L" else slice(None)
        agree = all_poses.iloc[sl][["pose_id", "x_m", "y_m", "z_m", "yaw_antenna_deg", "t_s"]].to_numpy()
        need(np.array_equal(agree, pose_rows[route][["pose_id", "x_m", "y_m", "z_m", "yaw_antenna_deg", "t_s"]]),
             f"M0 RF pose order differs: {route}")
        need(los[sl].all(), f"M0 RF slice contains NLoS: {route}")
        expected = packets["B0", 10, route]["z"][:, 1]
        delta = float(np.max(abs(track2.injected_fp(h_full[sl], track2.injection(track2.SCENARIOS["HW_NONE"])) - expected)))
        need(delta <= 1e-10, f"Legacy clean s / raw H parity failed: {route} {delta:.3g}")
        channels[route] = h_full[sl].copy()
        route_details[route] = {"observations": len(channels[route]), "clean_s_max_abs_error": delta,
                             "h_full_member_sha256": hashlib.sha256(found["H_FULL.npy"]).hexdigest()}
    report["passed"] = set(channels) == set(ROUTES)
    report["release"] = RELEASE
    return channels


def get_legacy_modules(inputs):
    score_conf = office.read_json(M7_ROOT / "attempt_02/scoring/RUN_CONTRACT.json")
    pins = {entry["path"].replace("\\", "/").rsplit("/", 1)[-1]: entry["sha256"]
            for entry in score_conf["scorer_assets"]["files"]}
    paths = (LEGACY, M7_ROOT, M8_ROOT.parent, M8_ROOT / "continuation_ks")
    sys.path[:0] = [str(path) for path in paths]
    imports = {name: importlib.import_module(name) for name in
               ("o3_run", "m7_replay", "m7_assess", "verify_s2", "ks_diagnostics", "metrics_s2")}
    for name, mod in imports.items():
        expected = pins.get(name + ".py")
        if name == "m7_assess":
            expected = "d570ce4f3c1abe091fd35481c8b75d4d483190c1de4551742e3f167944927d15"
        elif name == "m7_replay":
            expected = "3595ba3cf7bb70d1ddcbc236c254c14520643ddf087219cbbd0531357109638f"
        remember(mod.__file__, inputs, expected)
    return imports


def native_environment(work, modules, inputs):
    native = work / "native"
    for folder in ("src", "research"):
        shutil.copytree(NATIVE / folder, native / folder, ignore=shutil.ignore_patterns("__pycache__"))
    # Track 1 verified Office 257-bin and native O3 use the same complex banks.
    bank_root = ROOT / "OFFICE_GITHUB_UPLOAD_20261118/research/OFFICE_DATA_ALL_20261118/source"
    for name, expected in (("LP_plus45_bank.npz", "b29ae471a64617eacb0cf02ddbbcc3b2db190de171fba85f05dddb9cec0c453b"),
                           ("LP_minus45_bank.npz", "39729fe9f02cf80119a8492be8fcc43e08e2e9e00beebda2909e7c9819c76eb9")):
        path = remember(bank_root / name, inputs, expected)
        try:
            os.link(path, native / name)
        except OSError:
            shutil.copyfile(path, native / name)
    config = work / "base.json"
    config.write_text(json.dumps({"native": str(native)}), encoding="utf-8")
    env = modules["m7_replay"].load_environment(config)
    for relative, digest in env["native_source_hashes"].items():
        remember(NATIVE / relative, inputs, digest)
    env["spec"] = modules["o3_run"].SPEC_O.copy()
    return env


def read_recorded(files, work):
    archived = {}
    with tarfile.open(files["groups_o3.tar.gz"], "r:gz") as archive:
        for cond in ("B0", "L2_GYRO_ARW"):
            for seed in SEEDS:
                name = f"out_o3/{cond}/seed{seed}/GROUP.json"
                data = archive.extractfile(name).read()
                archived[cond, seed] = json.loads(data)
                out = work / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
    # o3_agg.py has import-time I/O. Run the unmodified module with only scratch inputs.
    old = Path.cwd()
    try:
        os.chdir(work)
        with contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(files["o3_agg.py"]))
    finally:
        os.chdir(old)
    for name in ("O3_DECISION.csv", "O3_ROUTE_POOLED.csv"):
        pd.testing.assert_frame_equal(pd.read_csv(work / name), pd.read_csv(files[name]), check_exact=False,
                                      atol=1e-10, rtol=0.)
    return archived


def score_seed(seed, arms, legacy_h2, truth, times, modules):
    m7, o3 = modules["m7_assess"], modules["o3_run"]
    ft = modules["verify_s2"].from_trace
    swb = modules["ks_diagnostics"].scores_with_blocks
    arm_names = tuple(arms[ROUTES[0]])
    rows = {route: {arm: ft(trace, truth[route]) for arm, trace in arms[route].items()} for route in ROUTES}
    book = swb(rows, times, (), blocks=(10,))
    point, b10 = book["point"], book["blocks"]["10"]
    assessed, lower_by_arm = {}, {}
    for arm in arm_names:
        gross = {route: o3.gross(arms[route][arm]["x"], truth[route], times[route]) for route in ROUTES}
        groups, lowers = {}, {}
        for name in (*ROUTES, "pooled"):
            pooled = name == "pooled"
            ci = b10["by_group"][name]
            lower = {key: ci["absolute_ci95"][arm][key][0] for key in m7.COVERAGE}
            groups[LABELS.get(name, name)] = m7.assess_group(point[name][arm], lower, legacy_h2[name], pooled=pooled,
                effective_blocks=min(b10["full_blocks"].values()) if pooled else b10["full_blocks"][name],
                reference_only=bool(ci["reference_only"]), mirror_fail=sum(gross.values()) if pooled else gross[name])
            lowers[name] = lower
        assessed[arm] = m7.assess_seed(seed, groups)
        lower_by_arm[arm] = lowers
    return point, assessed, lower_by_arm


def replay_legacy_baseline(env, modules, packets, cal, truth, archived, parity):
    o3, m7r = modules["o3_run"], modules["m7_replay"]
    metrics = ("xy_rmse_cm", "heading_rmse_deg")
    max_rmse, max_swb = 0., 0.
    by_seed, ni = {}, []
    reference_count = 0
    for seed in SEEDS:
        arms, times = {}, {}
        original = archived["B0", seed]
        ref = {route: metric["H2"] for route, metric in original["point"].items()}
        for route in ROUTES:
            packet = o3.pk(packets["B0", seed, route], cal[route]["H2"])
            times[route] = packet["t"]
            arms[route] = {"H2": m7r.replay(packet, env, "H2", sigma_b=o3.SB, condition="B0",
                                            rref_policy="own", sigma_rad=0.)}
        actual, assessed, lower = score_seed(seed, arms, ref, truth, times, modules)
        ni.append(assessed["H2"]["I_seed"])
        reference_count += int(original["seed_assessments"]["H2"]["I_seed"])
        for route in (*ROUTES, "pooled"):
            max_rmse = max(max_rmse, *(abs(actual[route]["H2"][k] - ref[route][k]) for k in metrics))
            recorded_ci = original["seed_assessments"]["H2"]["groups"][route]["ci10_lower"]
            max_swb = max(max_swb, *(abs(lower["H2"][route][k] - v) for k, v in recorded_ci.items()))
        by_seed[seed] = {route: p["H2"] for route, p in actual.items()}
    parity.update(seeds=len(SEEDS), condition="B0", archive_report_reproduced=True, max_abs_rmse_error=max_rmse,
                  max_abs_swb_10s_lower_error=max_swb, N_I_replay=sum(ni), N_I_archive=reference_count,
                  swb_scope="Legacy SWB scoring of H2. The archived arm list has no separate SWB-O arm.")
    parity["passed"] = bool(max_rmse <= 1e-10 and max_swb <= 1e-10 and sum(ni) == reference_count)
    return by_seed


TRACK3_DERIVATIVE_STEPS = np.array([1e-3, 1e-3, 1e-4])
TRACK3_POLICY_VAL_ROUTES = {"O01": 192, "O02": 207, "O03L": 136}


def _tf_states(states):
    x = np.asarray(states, dtype=float)
    single = x.ndim == 1
    x = np.atleast_2d(x)
    if x.ndim != 2 or x.shape[1] < 3 or not np.isfinite(x[:, :3]).all():
        raise ValueError("Observation states must contain finite x, y, and heading")
    return x[:, :3], single


def _tf_probes(states):
    offsets = np.diag(TRACK3_DERIVATIVE_STEPS)
    offsets = np.concatenate((np.zeros((1, 3)), offsets, -offsets))
    return (states[:, None, :] + offsets[None, :, :]).reshape(-1, 3)


def _tf_central(values):
    f = values.reshape(-1, 7)
    return f[:, 0], (f[:, 1:4] - f[:, 4:7]) / (2.0 * TRACK3_DERIVATIVE_STEPS)


@dataclass(frozen=True)
class Track3Observation:
    """Polarization prediction at the candidate EKF states, with x/y in metres."""

    kind: str
    offset_rad: float
    evaluator: object = None
    family: str = "M0"
    gain: float = 0.0
    shape: float = 0.0
    lut: tuple = ()

    def _untransferred(self, states):
        if self.kind == "ffd":
            return self.evaluator(states[:, 0], states[:, 1], 0.45, states[:, 2] + self.offset_rad)
        yaw = states[:, 2] + self.offset_rad
        positions, coeff = self.lut
        if self.kind == "radial":
            distance = np.linalg.norm(states[:, :2] - track2.office.AX[:2], axis=1)
            radians = np.arctan(distance / (track2.office.AX[2] - 0.45))
            weights = np.column_stack([np.interp(radians, positions, c) for c in coeff.T])
        elif self.kind == "idw":
            distance = np.linalg.norm(states[:, None, :2] - positions, axis=2)
            inverse = np.maximum(distance, 1e-6) ** -2
            weights = (inverse / inverse.sum(axis=1, keepdims=True)) @ coeff
            known, index = np.where(distance <= 1e-6)
            weights[known] = coeff[index]
        else:
            raise ValueError(f"Unsupported Track 3 observation kind: {self.kind}")
        return np.clip(np.sum(weights * track2.transfer.harmonic_design(yaw), axis=1), -1.0, 1.0)

    def _scale(self, q):
        if self.family == "M0":
            return q
        return track2.transfer.transfer(q, self.gain, self.family, self.shape)

    def predict(self, states, case=None):
        states, single = _tf_states(states)
        s = self._scale(self._untransferred(states))
        return float(s[0]) if single else s

    def __call__(self, states, case=None):
        states, single = _tf_states(states)
        q, dq = _tf_central(self._untransferred(_tf_probes(states)))
        s = self._scale(q)
        if self.family == "M3_attenuation":
            m, a = np.exp(-self.shape), np.tanh(self.gain)
            slope = m * (1.0 - a * a) / (1.0 + a * m * q) ** 2
            dq *= slope[:, None]
        elif self.family == "M3_logit":
            bound = 1.0 - track2.transfer.EPS
            qclip = np.clip(q, -bound, bound)
            slope = np.exp(self.shape) * (1.0 - s * s) / (1.0 - qclip * qclip)
            dq *= (slope * (np.abs(q) < bound))[:, None]
        elif self.family != "M0":
            raise ValueError(f"Unsupported Track 3 M3 family: {self.family}")
        return (float(s[0]), dq[0]) if single else (s, dq)


@dataclass(frozen=True)
class Track3Scenario:
    models: dict
    sigma_cor_val2: float
    office_val: pd.DataFrame


def _tf_one(rows, description):
    track2.office.require(len(rows) == 1, f"Expected one frozen row for {description}, got {len(rows)}")
    return rows.iloc[0]


def load_track3_models(track2_results, input_hashes=None):
    """Load frozen Protocol 1B fits and regenerate deterministic LUT coefficients."""
    track2_results = Path(track2_results).resolve()
    hashes = {} if input_hashes is None else input_hashes
    cache = track2.HERE / "office_track1_cache_replay"
    receipt_path = cache / "step0_parity.json"
    receipt = track2.office.read_json(receipt_path)
    frozen = track2.seal_sources()
    hashes.update(frozen)
    cache_hashes = track2.track1.verified_cache_hashes(cache, receipt)
    track2.office.require(receipt["required_gates_passed"] and receipt["trajectory_yaw_mode"] == "direct_ffd" and
                          receipt["selected_ffd_bank"] == "office257" and (receipt["tx"], receipt["sign"]) == (0, 1)
                          and receipt["builder_sha256"] == track2.PROTECTED_TRACK1["office_los_builder.py"],
                          "No valid frozen Track 1 Office257 evaluator")
    script_path = Path(track2.__file__).resolve()
    script_digest = track2.office.sha(script_path)
    hashes[str(script_path)] = script_digest

    for name, digest in cache_hashes.items():
        track2.verify_file(cache / name, digest, hashes)
    evaluator = track2.office.load_evaluator(cache)
    bank_paths = receipt["direct_candidates"]["office257"]["paths"]
    for p in bank_paths:
        hashes[str(Path(p).resolve())] = receipt["input_sha256"][p]

    stationary_file = (track2.office.STATIONARY / "H_full.npy").resolve()
    track2.verify_file(stationary_file, receipt["input_sha256"][str(stationary_file)], hashes)
    channel = np.load(stationary_file, mmap_mode="r", allow_pickle=False)
    st = track2.track1.load_poses(cache / "stationary.csv", False)
    indices = pd.read_csv(cache / "stationary.csv", usecols=["h_row"]).h_row.to_numpy()
    track2.office.require(channel.shape == (1260, 257, 2, 2) and np.array_equal(indices, np.arange(1260)),
                          "Stationary Office pose order or channel dimensions differ")
    split_path = (track2.HERE / "office_track1_results" / "protocol_1B" / "split_manifest.json").resolve()
    split = track2.office.read_json(split_path)
    sites = pd.DataFrame(split["stations"])
    identity = split.pop("sha256")
    serialized = json.dumps(split, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    track2.office.require(hashlib.sha256(serialized).hexdigest() == identity and sites.station.is_unique and
                          set(st.station) == set(sites.station) and
                          sites.groupby("split").size().to_dict() == {"train": 5, "val": 5, "test": 15, "nlos_diag": 10},
                          "Office Protocol 1B station manifest is invalid")
    st = st.merge(sites[["station", "split", "radial_group"]], on="station", how="left", validate="m:1", sort=False)
    train_sites = sites[sites.split == "train"]
    registry = {}

    for scenario, spec in track2.SCENARIOS.items():
        folder = track2_results / scenario / "protocol_1B"
        run_path = folder / "run_info.json"
        run = track2.office.read_json(run_path)
        hashes[str(run_path)] = track2.office.sha(run_path)
        track2.office.require(run["scenario"] == scenario and run["protocol"] == "1B" and run["exit_code"] == 0 and
                              run["strict_budget_office_validation_sweeps"] == 0 and
                              run["source_sha256"] == script_digest and run["frozen_source_sha256"] == frozen,
                              f"Track 2 receipt provenance mismatch for {scenario}")
        inherited_paths = [stationary_file, *(cache / n for n in cache_hashes), *(Path(p) for p in bank_paths)]
        track2.office.require(all(run["input_sha256"].get(str(p)) == hashes[str(p.resolve())] for p in inherited_paths),
                              f"Track 2 pose input or FFD bank hashes differ for {scenario}")
        track2.verify_file(split_path, run["input_sha256"][str(split_path)], hashes)
        results = {}
        for name in ("fitted_params.csv", "corridor_stage1_fits.csv"):
            p = track2.verify_file(folder / name, run["output_sha256"][name], hashes)
            results[name] = pd.read_csv(p, float_precision="round_trip")
        fits, corridor = (results[n] for n in ("fitted_params.csv", "corridor_stage1_fits.csv"))
        fits = fits[(fits["mode"] == "strict_budget") & (fits["structure"] == "global") &
                    (fits["scenario"] == scenario) & (fits["protocol"] == "1B")]
        stage = _tf_one(corridor[(corridor.model == "Cor_M3_global") & (corridor.record_type == "frozen_fit")],
                        f"{scenario} corridor validation variance")
        sigma_cor_val2 = float(stage.corridor_val_station_rmse ** 2)
        track2.office.require(np.isfinite(sigma_cor_val2) and sigma_cor_val2 > 0,
                              f"Invalid frozen corridor validation variance for {scenario}")
        delta = np.deg2rad(spec[0])
        usable = st.assign(s_meas=track2.injected_fp(channel, track2.injection(spec)),
                           yaw_rad=(st.yaw_rad + delta) % (2 * np.pi) if delta else st.yaw_rad)
        selections, subsets = track2.target_subsets(usable, train_sites)
        track2.office.require({str(k): v for k, v in selections.items()} == run["train_sites_by_k"],
                              f"Office strict-budget station selection changed for {scenario}")
        models = {("M0", 0): Track3Observation("ffd", delta, evaluator)}
        for model, k in (("Cor_M3_global_0shot", 0), ("M0_Off_M3_global", 1), ("M0_Off_M3_global", 3),
                         ("Cor_Off_M3_global_MAP", 1), ("Cor_Off_M3_global_MAP", 3)):
            fit = _tf_one(fits[(fits.model == model) & (fits.k == k)], f"{scenario} {model} k={k}")
            track2.office.require(float(fit.delta_hw_deg) == spec[0] and fit.family in ("M3_attenuation", "M3_logit") and
                                  np.isfinite([fit.delta_hat_deg, fit.g, fit["shape"]]).all(),
                                  f"Invalid or inconsistent M3 fit for {scenario} {model}")
            models[model, k] = Track3Observation("ffd", delta - np.deg2rad(fit.delta_hat_deg), evaluator,
                                                 fit.family, float(fit.g), float(fit["shape"]))

        knots = corridor[corridor.model == "Cor_LUT5_radial"].sort_values("knot")
        track2.office.require(len(knots) == 3 and np.all(np.diff(knots.knot_theta_deg) > 0),
                              f"Invalid corridor radial LUT for {scenario}")
        radial = np.deg2rad(knots.knot_theta_deg.to_numpy()), knots[["c0", "c2", "s2"]].to_numpy()
        models["Cor_LUT5_radial", 0] = Track3Observation("radial", delta, lut=radial)
        for k in (1, 3, 5):
            models["LUTk_2D", k] = Track3Observation("idw", delta, lut=track2.harmonics(subsets[k]))
        models["LUT25_2D", 25] = Track3Observation("idw", delta, lut=track2.harmonics(usable[usable.is_los]))

        # P2 oracle only. The model callables contain no Office validation observations.
        val = st[st.split == "val"][["x_m", "y_m", "yaw_rad"]].copy()
        val["s_obs"] = usable.loc[val.index, "s_meas"]
        registry[scenario] = Track3Scenario(models, sigma_cor_val2, val)
    return registry


def track3_jacobian_parity(registry, truth_by_route):
    """Compare the declared central-step chain with full h_s central differences."""
    track2.office.require({r: len(truth_by_route[r]) for r in TRACK3_POLICY_VAL_ROUTES} == TRACK3_POLICY_VAL_ROUTES,
                          "Jacobian parity requires the 535 declared O3 poses")
    states = np.concatenate([np.asarray(truth_by_route[key])[:, :3] for key in TRACK3_POLICY_VAL_ROUTES])
    labels = [(r, i) for r, n in TRACK3_POLICY_VAL_ROUTES.items() for i in range(n)]
    entries = []
    for scenario, bundle in registry.items():
        for (model, k), fn in bundle.models.items():
            s, J = fn(states)
            _, full_J = _tf_central(fn.predict(_tf_probes(states)))
            error = np.abs(J - full_J)
            finite = np.isfinite(J) & np.isfinite(full_J) & np.isfinite(s[:, None])
            largest = np.where(finite, error, -1)
            i, col = np.unravel_index(largest.argmax(), error.shape)
            entry = dict(scenario=scenario, model=model, k=k, poses=len(states),
                         max_abs=float(largest.max()) if np.any(finite) else None,
                         n_nonfinite=int(np.size(finite) - np.count_nonzero(finite)),
                         n_over_1e3=int(np.count_nonzero(np.abs(J) > 1e3)),
                         n_outside_tolerance=int(np.count_nonzero(finite & (error >= 1e-5))),
                         worst_route=labels[i][0], worst_row=labels[i][1],
                         worst_axis=("x", "y", "psi")[col])
            if fn.kind == "ffd" and entry["n_outside_tolerance"]:
                entry["worst_stencil"] = _tf_gate_stencil(fn, states[i], col)
            entries.append(entry)
    summary = dict(poses=len(states), steps=TRACK3_DERIVATIVE_STEPS.tolist(),
                   tolerance=1e-5, max_abs=max((r["max_abs"] for r in entries if r["max_abs"] is not None), default=None),
                   passed=all(not (r["n_nonfinite"] or r["n_over_1e3"] or r["n_outside_tolerance"]) for r in entries),
                   cases=entries)
    return summary


def _tf_gate_stencil(fn, state, axis):
    """Identify full-channel FP tap switches at the worst declared stencil."""
    xyz = np.repeat(np.r_[state[:2], 0.45][None, :], 3, axis=0)
    yaw = np.repeat(state[2] + fn.offset_rad, 3)
    offsets = TRACK3_DERIVATIVE_STEPS[axis] * np.array([-1., 0., 1.])
    if axis < 2:
        xyz[:, axis] += offsets
    else:
        yaw += offsets
    channel = fn.evaluator.channel(xyz, yaw)[..., fn.evaluator.tx]
    n_freq = channel.shape[1]
    magnitude = np.abs(np.fft.ifft(channel * np.hanning(n_freq)[None, :, None],
                                   n=4 * n_freq, axis=1)) * n_freq
    strongest = magnitude.max(axis=1).argmax(axis=1)
    reference = magnitude[np.arange(len(magnitude)), :, strongest]
    tap = (reference >= 0.30 * reference.max(axis=1)[:, None]).argmax(axis=1)
    q = fn.evaluator(xyz[:, 0], xyz[:, 1], xyz[:, 2], yaw)
    return dict(offsets=offsets.tolist(), strongest_rx=strongest.tolist(), first_fp_tap=tap.tolist(), q=q.tolist())


def lag1(values):
    signal = np.asarray(values, dtype=float)
    if len(signal) < 3 or min(np.std(signal[:-1]), np.std(signal[1:])) == 0.:
        return np.nan
    return float(np.corrcoef(signal[:-1], signal[1:])[0, 1])


def model_values(s_fn, states, route):
    return np.asarray(s_fn(states, route)[0], dtype=float).reshape(len(states))


def oracle_variance(setup, s_fn, truth_residuals):
    val = setup.office_val
    states = val[["x_m", "y_m", "yaw_rad"]].to_numpy()
    residual = val.s_obs.to_numpy() - model_values(s_fn, states, "office_val")
    variance = float(np.var(residual, ddof=1))
    # Keep adjacent residual pairs inside each route.
    before = np.concatenate([r[:-1] for r in truth_residuals.values()])
    after = np.concatenate([r[1:] for r in truth_residuals.values()])
    rho = float(np.corrcoef(before, after)[0, 1])
    need(variance > 0. and np.isfinite(rho) and abs(rho) < 1., "Invalid oracle variance/autocorrelation")
    return variance * (1. + rho) / (1. - rho)


def stress_packet(packet, first_truth, seed):
    offsets = [-20., -10., 10., 20.]
    bias_deg_s = (.02 + .01 * ((seed - 10) % 4)) * (-1. if (seed - 10) % 2 == 0 else 1.)
    offset = offsets[(seed - 10) % len(offsets)]
    x0 = packet["x0"].copy()
    x0[2] = (first_truth[2] + np.deg2rad(offset) + np.pi) % (2 * np.pi) - np.pi
    return dict(packet, x0=x0, gy=packet["gy"] + np.deg2rad(bias_deg_s) * packet["dt"])


def replay_policy(packet, env, modules, route, model, s_fn, policy, variance, distance_bias):
    """Run legacy Q, transition and Joseph update with the Track 3 RF policy."""
    m7r = modules["m7_replay"]
    core, online = env["core"], env["online"]
    _, gyro_noise = m7r.condition_gyro("B0")
    nav, P = packet["x0"].copy(), packet["P0"].copy()
    x_anchor, y_anchor, z_anchor = env["spec"]["anchor"]
    anchor = np.array([x_anchor, y_anchor])
    z_sq = (z_anchor - env["spec"]["robot_z_m"]) ** 2
    floor = rss = float(variance)
    n = len(packet["t"])
    x, cov = np.empty((n, 4)), np.empty((n, 4, 4))
    nu_s, rss_s = np.full(n, np.nan), np.full(n, np.nan)
    eligible, rejected = np.zeros(n, dtype=bool), np.zeros(n, dtype=bool)
    last_attempt_xy = None
    for i, target in enumerate(packet["z"]):
        nav, P = m7r.predict_navigation(core, online, nav, P, i, packet, gyro_noise)
        if model != "DR_only":
            xy = nav[:2] - anchor
            rho = math.sqrt(float(xy @ xy) + z_sq)
            h_r = np.r_[xy / rho, 0., 0.]
            innovation_r = target[0] - (rho + distance_bias) - packet["muMB"][i, 0]
            rrr = float(packet["R"][i, 0, 0])
            if model == "Range_only" or policy == "P1_Strict_Integrity":
                nis_r = innovation_r ** 2 / (float(h_r @ P @ h_r) + rrr)
                nav, P, _, _ = m7r._joseph(core, nav, P, h_r[None, :], np.array([innovation_r]),
                                            np.array([[rrr]]), nis_r <= m7r.GATE_1D)
            if model not in ("Range_only", "DR_only"):
                strict = policy == "P1_Strict_Integrity"
                # Threshold spacings use estimated positions and the last attempted s update.
                go = not strict or last_attempt_xy is None or np.linalg.norm(nav[:2] - last_attempt_xy) >= MIN_MOTION
                if go:
                    predicted, jac = s_fn(nav, route)
                    h_s = np.r_[np.asarray(jac, dtype=float).reshape(3), 0.]
                    innovation_s = float(target[1] - np.asarray(predicted).reshape(-1)[0])
                    eligible[i] = True
                    if policy == "P0_Legacy":
                        rss_now = float(packet["R"][i, 1, 1]) + .005 ** 2
                    else:
                        rss_now = rss
                    nu_s[i], rss_s[i] = innovation_s, rss_now
                    if strict:
                        last_attempt_xy = nav[:2].copy()
                        projected = float(h_s @ P @ h_s)
                        nis_s = innovation_s ** 2 / (projected + rss_now)
                        rejected[i] = nis_s > GATE_NIS
                        nav, P, _, _ = m7r._joseph(core, nav, P, h_s[None, :], np.array([innovation_s]),
                                                    np.array([[rss_now]]), not rejected[i])
                        # Use the current eligible sample for the next variance, even after rejection.
                        # This avoids conditioning the variance estimate on NIS acceptance.
                        rss = max(floor, (1. - ALPHA_RSS) * rss + ALPHA_RSS * max(0., innovation_s ** 2 - projected))
                    else:
                        nav, P, _, _ = online.joseph(nav, P, np.vstack((h_r, h_s)),
                            np.array([innovation_r, innovation_s]), np.diag((rrr, rss_now)), True, 1.)
        x[i], cov[i] = nav, P
    need(np.isfinite(x).all() and np.isfinite(cov).all(), f"Nonfinite EKF trace: {route}/{model}/{policy}")
    return dict(x=x, P=cov, nu_s=nu_s, rss_s=rss_s, eligible=eligible, rejected=rejected)


def arm_key(model, k, policy):
    return f"{model}|{k}|{policy}"


def arm_fields(arm):
    model, k, policy = arm.split("|")
    return dict(model=model, k=int(k), rss_policy=policy)


def simulate(registry, observations, packets, cal, truth, baseline_h2, env, modules):
    o3 = modules["o3_run"]
    distance_bias = float(importlib.import_module("qclean_uwb.fp_sc.e0_baseline").B_OLD)
    by_route, diagnostics, assessed_rows = [], [], {}
    for scenario, setup in registry.items():
        choices = [arm_key(model, k, policy) for model, k in setup.models for policy in RSS_POLICIES]
        choices += [arm_key(model, 0, "N/A") for model in ("DR_only", "Range_only")]
        residual = {(model, k): {route: observations[scenario][route] - model_values(s_fn, truth[route], route)
                                  for route in ROUTES} for (model, k), s_fn in setup.models.items()}
        oracle = {key: oracle_variance(setup, setup.models[key], values) for key, values in residual.items()}
        dr_modes = ["DR_Legacy"] + (["DR_PostZUPT"] if scenario == "HW_NOMINAL" else [])
        for dr_mode in dr_modes:
            for seed in SEEDS:
                arm_data, times = {}, {}
                for route in ROUTES:
                    original = packets["B0", seed, route]
                    if dr_mode == "DR_PostZUPT":
                        original = stress_packet(original, truth[route][0], seed)
                    packet = o3.pk(original, cal[route]["H2"])
                    packet["z"] = np.column_stack((original["z"][:, 0], observations[scenario][route]))
                    times[route] = packet["t"]
                    traces = {}
                    for arm in choices:
                        key = arm_fields(arm)
                        name, k, policy = key["model"], key["k"], key["rss_policy"]
                        vari = oracle[name, k] if policy == "P2_Oracle_Rss" else setup.sigma_cor_val2
                        traces[arm] = replay_policy(packet, env, modules, route, name, setup.models.get((name, k)),
                                                    policy, vari, distance_bias)
                    arm_data[route] = traces
                outcomes, counts, lower = score_seed(seed, arm_data, baseline_h2[seed], truth, times, modules)
                for arm in choices:
                    assessment = counts[arm]
                    assessed_rows.setdefault((scenario, dr_mode, arm), []).append(assessment)
                    arm_meta = dict(scenario=scenario, dr_mode=dr_mode, seed=seed, **arm_fields(arm))
                    for name in (*ROUTES, "pooled"):
                        group = assessment["groups"][LABELS.get(name, name)]
                        selected_routes = ROUTES if name == "pooled" else (name,)
                        xy = np.concatenate([np.linalg.norm(arm_data[r][arm]["x"][:, :2] - truth[r][:, :2], axis=1)
                                             for r in selected_routes]) * 100.
                        hd = np.concatenate([abs(np.rad2deg(o3.wrap(arm_data[r][arm]["x"][:, 2] - truth[r][:, 2])))
                                             for r in selected_routes])
                        traces = [arm_data[r][arm] for r in selected_routes]
                        row = dict(**arm_meta, route=name, **outcomes[name][arm],
                                   **{f"{key}_ci10_lower": val for key, val in lower[arm][name].items()},
                                   xy_p95_cm=float(np.quantile(xy, .95)), heading_p95_deg=float(np.quantile(hd, .95)),
                                   gross=int(group["mirror_fail"]), integrity_pass=group["integrity_pass"],
                                   joint_pass=group["joint_pass"],
                                   eligible_s=sum(int(t["eligible"].sum()) for t in traces),
                                   rejected_s=sum(int(t["rejected"].sum()) for t in traces))
                        by_route.append(row)
                        if name != "pooled" and (row["model"], row["k"]) in residual:
                            trace = traces[0]
                            used = trace["eligible"]
                            e = residual[row["model"], row["k"]][name]
                            mean_rss = np.mean(trace["rss_s"][used]) if used.any() else np.nan
                            diagnostics.append(dict(**arm_meta, route=name, true_residual_rho1=lag1(e),
                                innovation_rho1=lag1(trace["nu_s"][used]), true_residual_variance=np.var(e, ddof=1),
                                mean_Rss=mean_rss, variance_to_Rss=np.var(e, ddof=1) / mean_rss,
                                integrity_failures=";".join(group["integrity_failures"]),
                                eligible_s=row["eligible_s"], rejected_s=row["rejected_s"]))
            print(f"{scenario}/{dr_mode}: 20 seeds complete", flush=True)
    return pd.DataFrame(by_route), pd.DataFrame(diagnostics), assessed_rows


def aggregate_track3(by_route, assessed_rows, modules):
    m7 = modules["m7_assess"]
    summary, boot = [], []
    table = by_route[by_route.route == "pooled"].copy()
    group_keys = ["scenario", "dr_mode", "rss_policy", "model", "k"]
    order = ["xy_rmse_cm", "heading_rmse_deg"]
    resampling = np.random.default_rng(20261115).integers(0, len(SEEDS), size=(10000, len(SEEDS)))
    for key, group in table.groupby(group_keys, sort=True):
        meta = dict(zip(group_keys, key))
        group = group.sort_values("seed")
        need(tuple(group.seed) == SEEDS, f"Incomplete seed grid: {meta}")
        arm = arm_key(meta["model"], meta["k"], meta["rss_policy"])
        counts = m7.summarize_condition(assessed_rows[meta["scenario"], meta["dr_mode"], arm], "B0", "H2")
        count = group.eligible_s.sum()
        row = dict(**meta, **{field: float(np.sqrt(np.mean(group[field] ** 2))) for field in order},
                  **{field: float(group[field].mean()) for field in ("xy_p95_cm", "heading_p95_deg", "mean_nees3", *m7.COVERAGE,
                     *(f"{col}_ci10_lower" for col in m7.COVERAGE))},
                  N_I=counts["N_integrity"], N_J=counts["N_joint"], N_A=counts["N_accuracy"], gross=int(group.gross.sum()),
                  gating_rejection_pct=float(100 * group.rejected_s.sum() / count) if count else np.nan)
        summary.append(row)
        candidates = table[(table.scenario == meta["scenario"]) & (table.dr_mode == meta["dr_mode"])]
        rss = meta["rss_policy"] if meta["rss_policy"] in RSS_POLICIES else "P1_Strict_Integrity"
        same_budget = meta["k"] if meta["k"] in (1, 3, 5) else 5
        own = group[order].to_numpy()
        for alt, k, policy in (("Range_only", 0, "N/A"), ("M0", 0, rss), ("Cor_LUT5_radial", 0, rss),
                               ("LUTk_2D", same_budget, rss), ("LUT25_2D", 25, rss)):
            other = candidates[(candidates.model == alt) & (candidates.k == k) & (candidates.rss_policy == policy)].sort_values("seed")
            need(tuple(other.seed) == SEEDS, f"Missing paired benchmark {alt}/{k}")
            ref = other[order].to_numpy()
            delta = np.sqrt(np.mean(own ** 2, axis=0)) - np.sqrt(np.mean(ref ** 2, axis=0))
            draw = np.sqrt(np.mean(own[resampling] ** 2, axis=1)) - np.sqrt(np.mean(ref[resampling] ** 2, axis=1))
            ci = np.quantile(draw, [.025, .975], axis=0)
            boot.append(dict(**meta, baseline=alt, baseline_k=k, baseline_policy=policy,
                             delta_xy_rmse_cm=delta[0], delta_heading_rmse_deg=delta[1],
                             xy_ci95_lower=ci[0, 0], xy_ci95_upper=ci[1, 0], heading_ci95_lower=ci[0, 1],
                             heading_ci95_upper=ci[1, 1], n_seeds=len(SEEDS)))
    return pd.DataFrame(summary), pd.DataFrame(boot)


def verdict(summary, old_h2_ni):
    rows = summary[(summary.scenario == "HW_NOMINAL") & (summary.dr_mode == "DR_Legacy")]
    def pick(name, k, policy):
        row, = rows[(rows.model == name) & (rows.k == k) & (rows.rss_policy == policy)].to_dict("records")
        return row
    p1 = "P1_Strict_Integrity"
    main = pick("Cor_M3_global_0shot", 0, p1)
    p0 = pick("Cor_M3_global_0shot", 0, "P0_Legacy")
    names = (("Range_only", 0, "N/A"), ("M0", 0, p1), ("Cor_LUT5_radial", 0, p1),
             ("LUTk_2D", 5, p1), ("LUT25_2D", 25, p1))
    checks = []
    for name, k, policy in names:
        row = pick(name, k, policy)
        dx = main["xy_rmse_cm"] - row["xy_rmse_cm"]
        dh = main["heading_rmse_deg"] - row["heading_rmse_deg"]
        checks.append(dict(model=name, k=k, policy=policy, delta_xy_rmse_cm=dx,
                           delta_heading_rmse_deg=dh, passed=dx < 0. and dh < 0.))
    integrity = dict(N_I_pass=main["N_I"] >= 18, N_J_pass=main["N_J"] >= 18, gross_pass=main["gross"] == 0,
                     legacy_H2_N_I_zero=old_h2_ni == 0)
    return dict(decision="GO" if all(item["passed"] for item in checks) and all(integrity.values()) else "NO_GO",
                main=main, same_model_P0=p0, original_H2_N_I=old_h2_ni, comparison=checks, integrity=integrity)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def parity_gate(report, key, fn):
    entry = report[key] = {}
    try:
        return fn(entry)
    except (OSError, ValueError, AssertionError, RuntimeError, KeyError, ImportError) as exc:
        entry.update(passed=False, error=f"{type(exc).__name__}: {exc}")
        return None


def run_main(args, output, work):
    inputs = {}
    parity = dict(passed=False, input_sha256=inputs, script_sha256=office.sha(Path(__file__)),
                  command=[sys.executable, *sys.argv], python=sys.version.split()[0],
                  numpy=np.__version__, pandas=pd.__version__, seeds=list(SEEDS),
                  routes=dict(zip(ROUTES, ROWS)), source_release=RELEASE,
                  strict_integrity=dict(distance_m=MIN_MOTION, alpha=ALPHA_RSS, nis_threshold=GATE_NIS,
                      spacing="Estimated XY displacement since last attempted polarization update",
                      variance="Use the pre-attempt RSS in NIS; then adapt for the next eligible sample, including rejections",
                      floor="Frozen Corridor validation station RMSE squared", range="Frozen O3 H2 range calibration"))
    stamp = pd.Timestamp.now(tz="UTC").isoformat()
    parity["started_utc"] = stamp
    write_json(output / "ekf_parity.json", parity)
    legacy = parity_gate(parity, "legacy_inputs", lambda _: read_legacy(inputs))
    if legacy is not None:
        files, packets, cal, pose_rows, truth = legacy
        parity["legacy_inputs"]["passed"] = True
        channels = parity_gate(parity, "complex_channels", lambda entry: read_channels(args.channel_root, pose_rows, packets, inputs, entry))
        if not parity["complex_channels"].get("passed"):
            print("Original M0 channel gate is incomplete", flush=True)

        def verify_jacobian(entry):
            registry = load_track3_models(args.track2_results, inputs)
            entry.update(track3_jacobian_parity(registry, truth))
            for case in entry["cases"]:
                if "worst_stencil" in case:
                    pose = pose_rows[case["worst_route"]].iloc[case["worst_row"]]
                    case["worst_pose_id"] = int(pose.pose_id)
                    case["worst_t_s"] = float(pose.t_s)
            return registry

        registry = parity_gate(parity, "jacobian", verify_jacobian)
        print(f"Jacobian gate: {parity['jacobian'].get('max_abs', 'unavailable')}", flush=True)
        write_json(output / "ekf_parity.json", parity)

        def verify_replay(entry):
            modules = get_legacy_modules(inputs)
            env = native_environment(work, modules, inputs)
            archived = read_recorded(files, work)
            baseline = replay_legacy_baseline(env, modules, packets, cal, truth, archived, entry)
            return env, modules, baseline

        legacy_replay = parity_gate(parity, "legacy_h2_swb", verify_replay)
        print(f"Legacy H2/SWB gate: {parity['legacy_h2_swb'].get('max_abs_rmse_error', 'unavailable')}", flush=True)
    frozen = parity_gate(parity, "frozen_sources", lambda _: track2.seal_sources())
    if frozen is not None:
        files = {**frozen, str(HERE / "run_office_transfer_track2.py"): "870bff60d45bdf74fb0c16219556e57cfa104a5d2e7a69de8c933e56e0821968"}
        same_pins = all(office.sha(Path(path)) == digest for path, digest in files.items())
        same_input = all(office.sha(Path(path)) == digest for path, digest in inputs.items())
        parity["frozen_sources"].update(passed=same_pins and same_input, hashes=files)
    gates = ("legacy_inputs", "legacy_h2_swb", "complex_channels", "jacobian", "frozen_sources")
    pending = [key for key in gates if not parity.get(key, {}).get("passed")]
    parity.update(passed=not pending, incomplete_gates=pending)
    write_json(output / "ekf_parity.json", parity)
    if pending:
        write_json(output / "ekf_go_no_go.json", dict(decision="NO_GO_PRECONDITION", evaluated=False,
            incomplete_gates=pending, accuracy_comparisons=None, N_I=None, N_J=None, gross=None,
            primary="HW_NOMINAL/DR_Legacy/Cor_M3_global_0shot/k0/P1_Strict_Integrity",
            evidence="ekf_parity.json"))
        return 2
    env, modules, baseline = legacy_replay
    obs = {scenario: {route: track2.injected_fp(h, track2.injection(spec)) for route, h in channels.items()}
           for scenario, spec in track2.SCENARIOS.items()}
    by_route, diagnostics, counts = simulate(registry, obs, packets, cal, truth, baseline, env, modules)
    summary, boot = aggregate_track3(by_route, counts, modules)
    trial = verdict(summary, parity["legacy_h2_swb"]["N_I_archive"])
    for name, frame in (("ekf_o3_summary.csv", summary), ("ekf_o3_by_route.csv", by_route),
                        ("ekf_o3_bootstrap.csv", boot), ("ekf_integrity_diagnostics.csv", diagnostics)):
        frame.to_csv(output / name, index=False)
    write_json(output / "ekf_go_no_go.json", trial)
    need(all(office.sha(Path(path)) == digest for path, digest in inputs.items()), "Frozen inputs changed during EKF")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track2_results", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--channel-root", type=Path, default=HERE / "office_m0_rf_release")
    parser.add_argument("--jacobian-xy-step-mm", type=float, default=1.0,
                        help="Central-difference half-step in millimetres for both x and y")
    parser.add_argument("--jacobian-yaw-step-rad", type=float, default=1e-4,
                        help="Central-difference half-step in radians for heading")
    args = parser.parse_args()
    xy_step = args.jacobian_xy_step_mm * 1e-3
    yaw_step = args.jacobian_yaw_step_rad
    if not all(math.isfinite(step) and step > 0.0 for step in (xy_step, yaw_step)):
        parser.error("Jacobian half-steps must be finite and positive")
    TRACK3_DERIVATIVE_STEPS[:] = (xy_step, xy_step, yaw_step)
    output = args.output.resolve()
    need(not any(output.is_relative_to(root) for root in (args.track2_results.resolve(), args.channel_root.resolve(), M8_ROOT)),
         "Use a new output directory outside of frozen inputs")
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="replay_", dir=output) as work:
        status = run_main(args, output, Path(work))
    info = dict(exit_code=status, completed_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                output_sha256={p.name: office.sha(p) for p in output.iterdir() if p.is_file()})
    write_json(output / "run_info.json", info)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

