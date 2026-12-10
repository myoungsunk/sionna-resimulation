"""Validate the Office trace replay and build a read-only input cache for Track 1."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FROZEN = HERE.parent / "AWPL_3ZONE_GITHUB_20261210/payload"
sys.path.insert(0, str(FROZEN))
import run_station_transfer as transfer


STATIONARY = ROOT / "OFFICE_RT_360_20261118/retrieved/OFFICE_RT_360_20261118_100030"
FEATURES = ROOT / ("far_kriging_execution_20261119/research/G1_PACKET_EKF_20261114/"
                   "CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/office_transfer/"
                   "OFFICE_SWEEP_FEATURES.csv.gz")
TRAJECTORY = ROOT / "OFFICE_T1_T4_M0_257_PRODUCTION_20261124/results/SNOWBALL_FINAL_6QrVzGCp/MERGED"
OFFICE_SOURCE = ROOT / "OFFICE_GITHUB_UPLOAD_20261118/research/OFFICE_DATA_ALL_20261118/source"
BANK_MANIFEST = "results/SIONNA_G2_FFD_NOFLIP_20260924_01a0d30b/bank/BANK_MANIFEST.json"
AWPL_BANKS = [HERE.parent / f"AWPL_0{i}_FFD_{port}45_20261210.zip" for i, port in ((1, "PLUS"), (2, "MINUS"))]
PORTS = ("LP_plus45", "LP_minus45")
ROUTES = ("T1", "T2", "T3", "T4")
AX = np.array([5.0, 2.2, 2.7 - 0.05])
ANCHOR_ROTATION = np.diag([1., -1., -1.])
FREQUENCIES = 6_250_400_000. + 1_950_000. * np.arange(257)
C0 = 299_792_458.


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def all_close(a, b, atol=0):
    return np.allclose(a, b, rtol=0, atol=atol)


def fp(channel, tx, sign=1):
    # Bound FFT workspace for the 4,310-pose trajectory.
    output = np.concatenate([sign * transfer.fp_proxy(channel[i:i + 128], tx)
                             for i in range(0, len(channel), 128)])
    require(np.isfinite(output).all() and (np.abs(output) <= 1 + 1e-12).all(), "Invalid FP output")
    return output


def error_stats(actual, reference):
    diff = actual - reference
    return {"max_abs": float(np.max(np.abs(diff))), "rmse": float(np.sqrt(np.mean(np.abs(diff) ** 2)))}


def pose_table(root, features_path):
    poses = pd.DataFrame(read_json(root / "rf_poses.json")).sort_values("h_row").reset_index(drop=True)
    samples = pd.DataFrame(read_json(root / "SAMPLES.json"))
    indexed = samples.loc[~samples.endpoint_alias].sort_values("h_row").reset_index(drop=True)
    aliases = samples.loc[samples.endpoint_alias]
    require(len(poses) == 1260 and np.array_equal(poses.h_row, np.arange(1260)), "Invalid h_row indexing")
    require(indexed[["h_row", "station_id", "pose_id", "yaw_deg"]].equals(
        poses[["h_row", "station_id", "pose_id", "yaw_deg"]]), "SAMPLES and RF poses disagree")
    require(len(aliases) == 35 and np.all(aliases.yaw_deg == 180) and
            set(aliases.h_row) == set(poses.loc[poses.yaw_deg == -180, "h_row"]), "Invalid endpoint aliases")
    poses = poses.rename(columns={"station_id": "station", "x": "x_m", "y": "y_m"})
    require(poses.station.nunique() == 35 and (poses.groupby("station").size() == 36).all(), "Expected 35 × 36 poses")
    features = pd.read_csv(features_path, float_precision="round_trip")
    require(len(features) == len(poses), "Features count differs")
    # The archived table has no h_row column. Join by documented station and yaw.
    aligned = poses.merge(features[["station", "yaw_deg", "x_eval", "y_eval", "s_fp", "e_s", "los", "valid"]],
                          on=["station", "yaw_deg"], how="left", sort=False, validate="one_to_one")
    require(aligned.valid.eq(True).all() and all_close(aligned.x_m, aligned.x_eval) and
            all_close(aligned.y_m, aligned.y_eval) and all_close(aligned.z_m, 0.45) and
            np.isfinite(aligned[["s_fp", "e_s"]]).all().all(), "Features do not align to verified h_row")
    aligned["yaw_rad"] = np.deg2rad(aligned.yaw_deg)
    return aligned


def recompose(archive, rows):
    """Match the original bin-major sweep loop and its float32 phase argument."""
    yaw = archive["yaw_deg"]
    counts = archive["path_counts"]
    offsets = archive["offsets"]
    require(str(archive["H_layout"]) == "[yaw, bin, rx_port(+45,-45), tx_port(+45,-45)]; "
            "offsets index flattened (bin-major, yaw-minor)", "Unhandled trace layout")
    require(np.array_equal(archive["ports"], PORTS) and np.array_equal(archive["freqs_hz"], FREQUENCIES)
            and np.array_equal(archive["bin_index"], np.arange(257)), "Unexpected trace ports or frequency grid")
    require(all_close(archive["anchor_m"], AX) and np.all(rows[["x_m", "y_m", "z_m"]].to_numpy() ==
            archive["robot_antenna_m"]) and np.array_equal(yaw[rows.local_yaw_index], rows.yaw_deg),
            "Trace geometry or local yaw indexing differs")
    coeff = archive["a_cat"]
    tau = archive["tau_cat"]
    interactions = archive["interactions_cat"]
    lengths = np.diff(offsets)
    require(np.array_equal(lengths, counts.T.ravel()) and offsets[0] == 0 and offsets[-1] == len(tau)
            and coeff.shape == (2, 2, len(tau)) and interactions.shape[-1] == len(tau)
            and np.isfinite(coeff).all() and np.isfinite(tau).all() and (tau >= 0).all()
            and tau.dtype == np.float32 and coeff.dtype == np.complex64, "Invalid trace path arrays")
    direct = (interactions == 0).all(axis=0)
    # Evaluate exp in double and round once to complex64. This reproduces the
    # source scalar sin/cos rounding across the Linux producer and Windows replay.
    phase_coef = np.repeat(np.float32(-2 * np.pi * np.repeat(FREQUENCIES, len(yaw))), lengths)
    phase = np.exp(1j * (phase_coef * tau).astype(np.float64)).astype(np.complex64)
    contributions = coeff * phase
    full = np.empty((len(lengths), 2, 2), dtype=np.complex64)
    los = np.zeros_like(full)
    has_los = np.empty(len(lengths), dtype=bool)
    for i, (start, stop) in enumerate(zip(offsets[:-1], offsets[1:])):
        full[i] = contributions[:, :, start:stop].sum(axis=-1)
        selected = np.flatnonzero(direct[start:stop])
        require(len(selected) <= 1, "More than one direct path in a pose/bin")
        has_los[i] = bool(len(selected))
        if len(selected):
            los[i] = contributions[:, :, start + selected[0]]
    shape = (257, len(yaw), 2, 2)
    return full.reshape(shape).swapaxes(0, 1), los.reshape(shape).swapaxes(0, 1), has_los.reshape(257, len(yaw)).T


class DirectFFD:
    """Free-space Cartesian FFD contraction from the frozen Office production source."""

    def __init__(self, paths, kind, tx, sign):
        self.tx, self.sign = tx, sign
        self.banks = []
        for port, path in zip(PORTS, paths):
            if kind == "awpl41":
                with ZipFile(path) as archive:
                    manifest = json.loads(archive.read("MANIFEST.json"))
                    require(manifest["port"] == port, "AWPL FFD port mismatch")
                    def load(name):
                        return np.load(BytesIO(archive.read(name + ".npy")), allow_pickle=False)
                    th, ph, freq = load("theta_deg"), load("phi_deg"), load("frequency_hz")
                    fields = load("field_rows_f64")
                    require(fields.shape == (41, 181 * 361, 4) and fields.dtype == np.dtype("<f8") and
                            hashlib.sha256(fields).hexdigest() == manifest["field_value_sha256"],
                            "Unexpected AWPL 41-bin FFD grid or content")
                    fields = fields.reshape(41, 181, 361, 4)
                    components = (fields[..., 0] + 1j * fields[..., 1], fields[..., 2] + 1j * fields[..., 3])
            else:
                with np.load(path, allow_pickle=False) as archive:
                    th, ph, freq = (archive[k] for k in ("theta_deg", "phi_deg", "freqs_hz"))
                    components = (archive["e_theta"], archive["e_phi"])
            require(np.array_equal(th, np.arange(181)) and np.array_equal(ph, np.arange(-180, 181)),
                    "Unexpected antenna angle grid")
            require(np.array_equal(freq, 6e9 + 25e6 * np.arange(41)) if kind == "awpl41"
                    else np.array_equal(freq, FREQUENCIES), "Unexpected antenna frequency grid")
            self.banks.append(components)
        self.interpolate_frequency = kind == "awpl41"
        self.lower = np.floor((FREQUENCIES - 6e9) / 25e6).astype(int)
        self.weight = ((FREQUENCIES - 6e9) / 25e6 - self.lower)[None, :]

    def fields(self, direction, rotation):
        local = np.einsum("ni,nij->nj", direction, rotation)
        theta = np.arccos(np.clip(local[:, 2], -1, 1))
        phi = np.arctan2(local[:, 1], local[:, 0])
        th = np.rad2deg(theta)
        ph = (np.rad2deg(phi) + 180) % 360
        ti = np.minimum(th.astype(int), 179)
        pi = np.minimum(ph.astype(int), 359)
        wt = (th - ti)[:, None]
        wp = (ph - pi)[:, None]
        et = np.stack((np.cos(theta) * np.cos(phi), np.cos(theta) * np.sin(phi), -np.sin(theta)), axis=1)
        ep = np.stack((-np.sin(phi), np.cos(phi), np.zeros_like(phi)), axis=1)
        et = np.einsum("nij,nj->ni", rotation, et)
        ep = np.einsum("nij,nj->ni", rotation, ep)
        result = []
        for bank in self.banks:
            interpolated = []
            for data in bank:
                v = ((1 - wt) * ((1 - wp) * data[:, ti, pi].T + wp * data[:, ti, pi + 1].T) +
                     wt * ((1 - wp) * data[:, ti + 1, pi].T + wp * data[:, ti + 1, pi + 1].T))
                if self.interpolate_frequency:
                    v = (1 - self.weight) * v[:, self.lower] + self.weight * v[:, self.lower + 1]
                interpolated.append(v)
            result.append(interpolated[0][..., None] * et[:, None, :] + interpolated[1][..., None] * ep[:, None, :])
        return np.stack(result, axis=2) * np.sqrt(2 * np.pi / 376.730313668)

    def channel(self, xyz, yaw):
        delta = xyz - AX
        distance = np.linalg.norm(delta, axis=1)
        require((distance > 0).all(), "Free-space prediction is undefined at the anchor")
        direction = delta / distance[:, None]
        rotation = np.broadcast_to(np.eye(3), (len(yaw), 3, 3)).copy()
        rotation[:, 0, 0] = rotation[:, 1, 1] = np.cos(yaw)
        rotation[:, 1, 0] = np.sin(yaw)
        rotation[:, 0, 1] = -rotation[:, 1, 0]
        tx = self.fields(direction, np.broadcast_to(ANCHOR_ROTATION, rotation.shape))
        rx = self.fields(-direction, rotation)
        channel = np.einsum("nfri,nfti->nfrt", rx, tx)
        scale = (C0 / FREQUENCIES[None, :] / (4 * np.pi * distance[:, None]) *
                 np.exp(-2j * np.pi * FREQUENCIES[None, :] * distance[:, None] / C0))
        return channel * scale[..., None, None]

    def __call__(self, x, y, z, yaw_rad):
        x, y, z, yaw = np.broadcast_arrays(x, y, z, yaw_rad)
        xyz = np.stack((x.ravel(), y.ravel(), z.ravel()), axis=1)
        result = [fp(self.channel(xyz[i:i + 128], yaw.ravel()[i:i + 128]), self.tx, self.sign)
                  for i in range(0, len(xyz), 128)]
        return (np.concatenate(result) if result else np.empty(0)).reshape(x.shape)


def load_evaluator(cache):
    ledger = read_json(Path(cache) / "step0_parity.json")
    require(ledger["required_gates_passed"] and ledger["trajectory_yaw_mode"] == "direct_ffd",
            "Direct evaluator has not passed parity")
    bank = ledger["selected_ffd_bank"]
    paths = [Path(p) for p in ledger["direct_candidates"][bank]["paths"]]
    for path in paths:
        require(sha(path) == ledger["input_sha256"][str(path)], f"FFD bank changed: {path}")
    return DirectFFD(paths, bank, ledger["tx"], ledger["sign"])


def evaluate_on(evaluator, rows):
    return evaluator(*(rows[k].to_numpy() for k in ("x_m", "y_m", "z_m", "yaw_rad")))


def trajectory_table(root, tx, sign, hashes):
    frames = []
    for route, n in zip(ROUTES, (1031, 733, 1185, 1361)):
        folder = root / route
        files = [folder / name for name in ("RADIO_POSE.csv", "FREQUENCIES_HZ.npy", "H_FULL.npy",
                                            "H_DIRECT_LOS.npy", "LOS_EXISTS.npy")]
        hashes.update((str(p), sha(p)) for p in files)
        rows = pd.read_csv(files[0], float_precision="round_trip")
        frequency, h_full, h_direct, los = (np.load(p, mmap_mode="r", allow_pickle=False) for p in files[1:])
        require(np.array_equal(frequency, FREQUENCIES) and len(rows) == n and
                h_full.shape == h_direct.shape == (n, 257, 2, 2) and h_full.dtype == h_direct.dtype == np.complex128,
                f"Trajectory layout differs: {route}")
        require(rows.pose_id.is_unique and rows.route_id.eq(route).all() and rows.rf_sample.eq(1).all()
                and all_close(rows.z_m, 0.45) and all_close(rows.yaw_antenna_deg, rows.yaw_body_deg, 1e-6),
                f"Trajectory geometry/index differs: {route}")
        direct_mask = np.any(h_direct != 0, axis=(1, 2, 3))
        require(np.array_equal(los, direct_mask), f"Saved trajectory LoS flags disagree: {route}")
        rows["route"] = route
        rows["station"] = route
        rows["yaw_rad"] = np.deg2rad(rows.yaw_antenna_deg)
        rows["is_los"] = direct_mask
        rows["s_meas"] = fp(h_full, tx, sign)
        rows["q_ffd"] = np.nan
        rows.loc[direct_mask, "q_ffd"] = fp(h_direct[direct_mask], tx, sign)
        frames.append(rows)
    return pd.concat(frames, ignore_index=True)


def build(args, info):
    root = args.stationary.resolve()
    features = args.features.resolve()
    official = args.office_source.resolve()
    route_root = args.trajectory.resolve()
    hashes = info["input_sha256"]
    source_manifest = official / BANK_MANIFEST
    source_seal = root / "SOURCE_MANIFEST.json"
    inputs = [features, source_manifest, source_seal, *(root / i for i in ("rf_poses.json", "SAMPLES.json", "H_full.npy"))]
    hashes.update((str(p), sha(p)) for p in inputs)
    manifest = read_json(FROZEN / "PACKAGE_SHA256.json")["file_sha256"]
    frozen = {name: sha(FROZEN / name) for name in ("run_station_transfer.py", "run_forward_replay.py", "run_station_transfer_3zone.py")}
    require(all(manifest[name] == digest for name, digest in frozen.items()), "Frozen transfer source hash mismatch")
    info["frozen_sha256"] = frozen

    poses = pose_table(root, features)
    h = np.load(root / "H_full.npy", mmap_mode="r", allow_pickle=False)
    require(h.shape == (1260, 257, 2, 2) and h.dtype == np.complex128, "Stationary channel shape/dtype differs")
    h_los = np.zeros_like(h)
    seen = np.zeros(len(poses), dtype=bool)
    is_los = np.zeros(len(poses), dtype=bool)
    max_abs = squared_error = squared_reference = trace_h_max = 0.
    groups = poses.groupby("raw_trace_path", sort=True)
    require(groups.ngroups == 70, "Expected 70 trace chunks")
    for name, rows in groups:
        trace = (root / name).resolve()
        require(trace.is_relative_to(root) and trace.name.endswith("_sweep.npz"), "Invalid trace path")
        hashes[str(trace)] = sha(trace)
        with np.load(trace, allow_pickle=False) as archive:
            full, direct, direct_mask = recompose(archive, rows)
            yi, hi = rows.local_yaw_index.to_numpy(), rows.h_row.to_numpy()
            require(len(yi) == 18 and np.array_equal(np.sort(yi), np.arange(18)) and not seen[hi].any(),
                    "Missing/duplicate trace yaws")
            require(np.all(direct_mask == direct_mask[:, :1]), "Partial-band stationary visibility")
            seen[hi] = True
            stored = h[hi]
            difference = np.abs(full[yi] - stored)
            max_abs = max(max_abs, float(np.max(difference)))
            trace_h_max = max(trace_h_max, float(np.max(np.abs(archive["H"][yi] - stored))))
            squared_error += float(np.sum(difference ** 2))
            squared_reference += float(np.sum(np.abs(stored) ** 2))
            h_los[hi] = direct[yi]
            is_los[hi] = direct_mask[yi, 0]
    relative_l2 = np.sqrt(squared_error / squared_reference)
    info["h_full_recomposition"] = {"max_abs": max_abs, "relative_l2": float(relative_l2),
        "trace_H_vs_stored_max_abs": trace_h_max, "threshold": 1e-10, "poses": int(seen.sum()),
        "traces": groups.ngroups, "phase": "absolute carrier Hz, delay seconds, float32 phase argument, complex64 product and path sum"}
    require(seen.all() and trace_h_max == 0. and (max_abs < 1e-10 or relative_l2 < 1e-10),
            "Stationary H_full reconstruction gate failed")
    require(is_los.sum() == 900 and np.array_equal(is_los, poses.los.to_numpy()), "Stationary direct-path labels differ")
    require(poses.assign(is_los=is_los).groupby("station").is_los.nunique().eq(1).all(), "Mixed stationary visibility")
    poses["is_los"] = is_los
    info["stationary_counts"] = {"los_poses": 900, "nlos_poses": 360, "los_stations": 25, "nlos_stations": 10}

    candidates = {f"tx{tx}_sign{sign:+}": error_stats(fp(h, tx, sign), poses.s_fp.to_numpy())
                  for tx in (0, 1) for sign in (1, -1)}
    info["fp_proxy_vs_s_fp"] = candidates
    matched = [(tx, sign) for tx in (0, 1) for sign in (1, -1)
               if candidates[f"tx{tx}_sign{sign:+}"]["max_abs"] < 1e-12]
    require(len(matched) == 1, "FP proxy gate did not identify one TX/sign mapping")
    tx, sign = matched[0]
    info.update(tx=tx, sign=sign)
    poses["s_meas"] = poses.s_fp
    poses["q_ffd"] = np.nan
    poses.loc[is_los, "q_ffd"] = fp(h_los[is_los], tx, sign)
    near = poses.loc[is_los]
    info["trace_q_vs_s_fp_minus_e_s"] = error_stats(near.q_ffd.to_numpy(), (near.s_fp - near.e_s).to_numpy())
    traj = trajectory_table(route_root, tx, sign, hashes)
    info["trajectory_counts"] = {route: {"los": int(g.is_los.sum()), "nlos": int((~g.is_los).sum())}
                                 for route, g in traj.groupby("route", sort=True)}
    info["trajectory_counts"]["all"] = {"los": int(traj.is_los.sum()), "nlos": int((~traj.is_los).sum())}

    bank_paths = {"awpl41": [p.resolve() for p in args.awpl_banks],
                  "office257": [(official / f"{p}_bank.npz").resolve() for p in PORTS]}
    info["direct_candidates"] = {}
    expected = read_json(source_manifest)["npz_sha256"]
    office_seal = read_json(source_seal)["files"]
    for kind, paths in bank_paths.items():
        candidate = {"paths": [str(p) for p in paths], "threshold": 1e-4, "passed": False}
        info["direct_candidates"][kind] = candidate
        if not all(path.is_file() for path in paths):
            candidate["unavailable"] = "Missing FFD bank files"
            continue
        hashes.update((str(p), sha(p)) for p in paths)
        if kind == "office257":
            require(all(hashes[str(p)] == expected[p.name] == office_seal[p.name]["sha256"] for p in paths),
                    "Office bank does not match production provenance")
        evaluator = DirectFFD(paths, kind, tx, sign)
        for label, records in (("stationary_los", near), ("trajectory_los", traj.loc[traj.is_los])):
            candidate[label] = {**error_stats(evaluate_on(evaluator, records), records.q_ffd.to_numpy()),
                                "poses": len(records)}
        candidate["passed"] = bool(max(candidate[k]["max_abs"] for k in ("stationary_los", "trajectory_los")) < 1e-4)
        del evaluator
    selected = next((k for k, v in info["direct_candidates"].items() if v["passed"]), None)
    info["selected_ffd_bank"] = selected
    info["trajectory_yaw_mode"] = "direct_ffd" if selected else "nophase_only"
    if selected:
        evaluator = DirectFFD(bank_paths[selected], selected, tx, sign)
        for frame in (poses, traj):
            frame.loc[~frame.is_los, "q_ffd"] = evaluate_on(evaluator, frame.loc[~frame.is_los])

    require(all(sha(FROZEN / name) == digest for name, digest in frozen.items()), "Frozen source changed during build")
    args.cache.mkdir(parents=True, exist_ok=True)
    columns = ["station", "x_m", "y_m", "z_m", "yaw_rad", "s_meas", "q_ffd", "is_los"]
    poses[columns + ["h_row", "yaw_deg"]].to_csv(args.cache / "stationary.csv", index=False)
    traj[columns + ["route", "pose_id", "t_s", "phase"]].to_csv(args.cache / "trajectory.csv", index=False)
    np.save(args.cache / "H_LoS_office.npy", h_los[is_los], allow_pickle=False)
    info["cache_sha256"] = {name: sha(args.cache / name) for name in ("stationary.csv", "trajectory.csv", "H_LoS_office.npy")}
    info["required_gates_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="new cache directory")
    parser.add_argument("--stationary", type=Path, default=STATIONARY)
    parser.add_argument("--features", type=Path, default=FEATURES)
    parser.add_argument("--trajectory", type=Path, default=TRAJECTORY)
    parser.add_argument("--office-source", type=Path, default=OFFICE_SOURCE)
    parser.add_argument("--awpl-banks", nargs=2, type=Path, default=AWPL_BANKS)
    args = parser.parse_args()
    args.cache = args.cache.resolve()
    args.cache.mkdir(parents=True, exist_ok=False)
    info = {"command": [sys.executable, *sys.argv], "python": platform.python_version(), "numpy": np.__version__,
            "pandas": pd.__version__, "builder_sha256": sha(Path(__file__)), "required_gates_passed": False,
            "input_sha256": {}, "frequencies_hz": [float(FREQUENCIES[0]), float(FREQUENCIES[-1]), 257],
            "proxy_target": "Office ray-tracing full-channel FP; T1–T4 are simulated observations"}
    try:
        build(args, info)
    except Exception as exc:
        info.update(error=str(exc), exit_code=1)
        write_json(args.cache / "step0_parity.json", info)
        raise
    info["exit_code"] = 0
    write_json(args.cache / "step0_parity.json", info)
    print(f"Step 0 completed with {info['trajectory_yaw_mode']}: {args.cache}", flush=True)


if __name__ == "__main__":
    main()
