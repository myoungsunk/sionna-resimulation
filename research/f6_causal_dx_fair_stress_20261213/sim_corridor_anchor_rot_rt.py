"""Project the frozen F6 path caches into rotated full and direct RF tensors.

Run in the frozen Sionna image with /ref/src on PYTHONPATH. Stage static checks
the original 899 poses against their archived 0-degree reference. Stage dynamic
uses the aligned RT-1 results for the eight recordings and a nadir trace made
with the static anchor. No PathSolver calls are performed in this program.
"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import argparse
import csv
import hashlib
from importlib.metadata import version
import json
import multiprocessing
from pathlib import Path
import time

import numpy as np
from scipy.fft import ifft

from qclean_uwb.drivesim import pattern_apply as patterns
from qclean_uwb.drivesim.rf_store import load_banks, load_trace
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION, rot_z
from sionna.rt.constants import InteractionType

RUN_COUNTS = {
    "B": 2699, "C2": 1406, "A1_R19B": 955, "A2_R19B": 534,
    "A2_R20": 958, "S1_R18": 1517, "S2_R18": 445, "C2S_R20": 968,
}
STATIC_ANCHOR = np.array([5.3564, 0.0, 1.8])
DYNAMIC_ANCHOR = np.array([5.3586, 0.0156, 1.8])
Z_TAG = 0.232
FREQUENCIES = 6.5e9 + 1.95e6 * np.arange(-128, 129)
WINDOW = np.hanning(len(FREQUENCIES))
NFFT = 2048
C0 = 299_792_458.0
NONE = int(InteractionType.NONE)
ALPHAS = (0, 45, 90)
NADIR_ALPHAS = (0, 45, 85, 88, 90, 92, 95)
STATIC_POSE_SHA256 = "7bc2948f43337eecb79c10b2db6923ccb23c5a6e9d8c749f7cc40d06f6d4b5a8"
P0_TOL = 1e-4
GOVERNANCE_SHA256 = {
    "COMMON_CONTRACT.md": "a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb",
    "ROLE_IMPLEMENTER.md": "2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da",
}
PORTS = ("LP_plus45", "LP_minus45")
_BANKS = None


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def table(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def direct_index(interactions):
    direct = np.flatnonzero(np.all(interactions == NONE, axis=1))
    if len(direct) != 1:
        raise ValueError("Expected one direct path")
    return int(direct[0])


def trace_blocks(path, receipt):
    """Yield one interpolation block or exact-bin blocks with shared geometry."""
    if sha(path) != receipt["sha256"]:
        raise ValueError(f"Trace SHA-256 mismatch: {path}")
    if not receipt["fallback"]:
        trace = load_trace(path)
        if trace["status"] != "OK":
            raise ValueError(f"Invalid trace status: {trace['status']}")
        index = direct_index(trace["interactions"])
        if not trace["present"][:, index].all():
            raise ValueError(f"Direct path missing at an interpolation node: {path}")
        jones = patterns.interp_jones(trace["jones"], trace["node_freq_hz"], FREQUENCIES,
                                       present=trace["present"])
        yield None, trace["tau"], trace["ang"], jones, index
        return

    with np.load(path, allow_pickle=False) as exact:
        np.testing.assert_array_equal(exact["node_freq_hz"], FREQUENCIES)
        offsets = exact["bin_path_offsets"][1:-1]
        taus, angles, events, matrices = [
            np.split(exact[name], offsets) for name in ("tau", "ang", "interactions", "jones")]
    groups = defaultdict(list)
    for k, (tau, ang, event) in enumerate(zip(taus, angles, events)):
        index = direct_index(event)
        groups[(tau.tobytes(), ang.T.tobytes(), index)].append(k)
    for indices in groups.values():
        bins = np.asarray(indices)
        k = bins[0]
        yield bins, taus[k], angles[k].T, np.stack([matrices[b] for b in bins]), direct_index(events[k])


def project_group(task):
    path, receipt, yaws, alphas, geometric_tau = task
    shape = (len(alphas), len(yaws), len(FREQUENCIES), 2, 2)
    full, los = np.empty(shape, complex), np.empty(shape, complex)
    rotations = [rot_z(alpha) @ ANCHOR_ROTATION for alpha in alphas]
    receiver_rotations = [rot_z(yaw) for yaw in yaws]
    max_distance_error_m = 0.0
    covered = np.zeros(len(FREQUENCIES), bool)
    for bins, tau, angle, jones, i in trace_blocks(path, receipt):
        freq = FREQUENCIES if bins is None else FREQUENCIES[bins]
        selector = slice(None) if bins is None else bins
        if covered[selector].any() or not np.isfinite(tau).all() or (tau < 0).any():
            raise ValueError(f"Overlapping bins or invalid delays: {path}")
        covered[selector] = True
        max_distance_error_m = max(max_distance_error_m, abs(float(tau[i]) - geometric_tau) * C0)
        tx = [np.stack([patterns.field_world(b, r, angle[0], angle[1], bins) for b in _BANKS])
              for r in rotations]
        for p, r in enumerate(receiver_rotations):
            rx = np.stack([patterns.field_world(b, r, angle[2], angle[3], bins) for b in _BANKS])
            for k, tx_fields in enumerate(tx):
                full[k, p, selector] = patterns.channel_from_jones(jones, tau, freq, rx, tx_fields)
                los[k, p, selector] = patterns.channel_from_jones(
                    jones[:, i:i+1], tau[i:i+1], freq, rx[:, :, i:i+1], tx_fields[:, :, i:i+1])
    if not covered.all() or not np.isfinite(full).all() or not np.isfinite(los).all():
        raise ValueError(f"Incomplete or nonfinite channel: {path}")
    if max_distance_error_m > 1e-3:
        raise ValueError(f"Direct path position or anchor mismatch at {path}: {max_distance_error_m} m")
    return full, los, max_distance_error_m


def power_to_s(power):
    return (power[..., 0] - power[..., 1]) / power.sum(axis=-1)


def native_1tap_s(channel):
    """Match the frozen measurement forward model's common threshold tap."""
    cir = ifft(channel * WINDOW[None, :, None], n=4 * len(WINDOW), axis=1, workers=1) * len(WINDOW)
    magnitude = abs(cir)
    rows = np.arange(len(channel))
    largest_port = magnitude.max(axis=1).argmax(axis=1)
    trace = magnitude[rows, :, largest_port]
    first = (trace >= 0.30 * trace.max(axis=1)[:, None]).argmax(axis=1)
    return power_to_s(abs(cir[rows, first, ::-1])**2)


def powers_3tap(channel, tau_s):
    """A=RX1, B=RX0, TX0. Exact fractional samples of the padded inverse DFT."""
    weighted = channel[:, :, ::-1] * (WINDOW / WINDOW.sum())[None, :, None]
    times_s = tau_s[:, None] + 1e-9 * np.arange(3)[None, :]
    kernel = np.exp(2j * np.pi * times_s[..., None] * (FREQUENCIES - FREQUENCIES[0]))
    sample = np.einsum("ntf,nfp->ntp", kernel, weighted)
    # Parseval for the same 2048-bin padded inverse DFT, normalized by Hann peak gain.
    return (abs(sample)**2).sum(axis=1), NFFT * (abs(weighted)**2).sum(axis=1)


def features(pfp, prx):
    if not np.isfinite(pfp).all() or (pfp <= 0).any() or (prx <= 0).any():
        raise ValueError("Nonfinite or nonpositive powers")
    fp_dbm, rx_dbm = 30 + 10 * np.log10(pfp), 30 + 10 * np.log10(prx)
    return {
        "fp_A_linear_ideal": pfp[:, 0], "fp_B_linear_ideal": pfp[:, 1],
        "rx_A_linear_ideal": prx[:, 0], "rx_B_linear_ideal": prx[:, 1],
        "fp_A_dbm_ideal": fp_dbm[:, 0], "fp_B_dbm_ideal": fp_dbm[:, 1],
        "rx_A_dbm_ideal": rx_dbm[:, 0], "rx_B_dbm_ideal": rx_dbm[:, 1],
        "s_ideal": power_to_s(pfp), "D_db_ideal": fp_dbm[:, 0] - fp_dbm[:, 1],
        "P_dbm_ideal": 30 + 10 * np.log10(pfp.mean(axis=1)),
        "delta_MP_db_ideal": (rx_dbm - fp_dbm).max(axis=1),
    }


def receipts(root, dataset=None):
    path = root / "RUN_MANIFEST.json"
    manifest = json.loads(path.read_bytes())
    selected = [r for r in manifest["receipts"] if dataset is None or r["dataset"] == dataset]
    records = {(float(r["x_m"]), float(r["y_m"])): r for r in selected}
    if not records or len(records) != len(selected):
        raise ValueError(f"Duplicate positions in {path}")
    return manifest, records


def geometric_tau(poses, anchor):
    xyz = np.array([[float(p[key]) for key in ("x_map_m", "y_map_m", "z_m")] for p in poses])
    if not np.isfinite(xyz).all() or not (xyz[:, 2] == Z_TAG).all():
        raise ValueError("Nonfinite pose or changed antenna height")
    return np.linalg.norm(xyz - anchor, axis=1) / C0


def project_set(poses, trace_root, by_xy, alphas, anchor, out, pool):
    delays = geometric_tau(poses, anchor)
    by_position = defaultdict(list)
    for i, p in enumerate(poses):
        by_position[(float(p["x_map_m"]), float(p["y_map_m"]))].append(i)
    groups = []
    for xy, rows in by_position.items():
        receipt = by_xy[xy]
        trace = trace_root / receipt["path"]
        yaws = [float(poses[i]["yaw_deg"]) for i in rows]
        if not np.isfinite(yaws).all():
            raise ValueError("Nonfinite antenna yaw")
        groups.append((rows, (trace, receipt, yaws, alphas, delays[rows[0]])))

    out.mkdir(exist_ok=False)
    shape = (len(alphas), len(poses), len(FREQUENCIES), 2, 2)
    full = np.lib.format.open_memmap(out / "H_full.npy", mode="w+", dtype=np.complex128, shape=shape)
    direct = np.lib.format.open_memmap(out / "H_LoS.npy", mode="w+", dtype=np.complex128, shape=shape)
    tasks = (task for _, task in groups)
    result = pool.map(project_group, tasks, chunksize=2) if pool else map(project_group, tasks)
    max_error = 0.0
    for (rows, _), (h, los, distance_error) in zip(groups, result, strict=True):
        full[:, rows], direct[:, rows] = h, los
        max_error = max(max_error, distance_error)
    full.flush()
    direct.flush()
    write_csv(out / "POSES.csv", poses)
    np.save(out / "tau_los_s.npy", delays, allow_pickle=False)
    write_json(out / "ALPHAS.json", {"axis": list(alphas), "rotation": "Rz_world(alpha) @ ANCHOR_ROTATION"})

    for alpha_idx, alpha in enumerate(alphas):
        rows = []
        for depth, array in ((0, direct), (3, full)):
            for first in range(0, len(poses), 128):
                last = min(len(poses), first + 128)
                pfp, prx = powers_3tap(array[alpha_idx, first:last, :, :, 0], delays[first:last])
                fv = features(pfp, prx)
                for offset in range(last - first):
                    rows.append({"pose_row": first + offset, "alpha_deg": alpha, "max_depth": depth,
                                 **{key: value[offset] for key, value in fv.items()}})
        feature_path = out / "FEATURES.csv"
        with feature_path.open("x" if alpha_idx == 0 else "a", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            if alpha_idx == 0:
                writer.writeheader()
            writer.writerows(rows)
    return {"shape": list(shape), "pose_count": len(poses), "unique_xy": len(groups),
            "max_direct_distance_error_m": max_error,
            "files_sha256": {p.name: sha(p) for p in sorted(out.iterdir())}}


def static_stage(args, pool):
    original_path = args.station_root / "F6_R5_RT_POSES_CANDIDATE.csv"
    original = table(original_path)
    if sha(args.static_poses) != STATIC_POSE_SHA256:
        raise ValueError("Static retained pose table does not match the frozen SHA-256")
    retained = table(args.static_poses)
    pose_ids = [int(row["pose_id"]) for row in retained]
    if len(pose_ids) != 899 or len(set(pose_ids)) != 899 or min(pose_ids) < 0 or max(pose_ids) >= len(original):
        raise ValueError("Static retained pose IDs differ")
    poses = []
    for row, pose_id in zip(retained, pose_ids):
        old = original[pose_id]
        if any(float(old[k]) != float(row[k]) for k in ("x_m", "y_m")):
            raise ValueError(f"Static coordinates do not match pose {pose_id}")
        poses.append({**row, "x_map_m": old["x_m"], "y_map_m": old["y_m"],
                      "z_m": old["z_m"], "yaw_deg": old["yaw_deg"]})
    trace_root = args.station_root / "merged_results"
    manifest, by_xy = receipts(trace_root)
    for name in ("H_full.npy", "H_LoS.npy", "frequencies_hz.npy"):
        if sha(trace_root / name) != manifest["outputs_sha256"][name]:
            raise ValueError(f"Archived channel SHA-256 mismatch: {name}")
    np.testing.assert_array_equal(np.load(trace_root / "frequencies_hz.npy", allow_pickle=False), FREQUENCIES)
    out = args.out / "static_899"
    record = project_set(poses, trace_root, by_xy, ALPHAS, STATIC_ANCHOR, out, pool)
    differences = {}
    for name in ("H_full.npy", "H_LoS.npy"):
        archived = np.load(trace_root / name, mmap_mode="r", allow_pickle=False)[pose_ids]
        calculated = np.load(out / name, mmap_mode="r", allow_pickle=False)[0]
        differences[name] = float(np.max(abs(archived - calculated)))
        np.testing.assert_allclose(calculated, archived, rtol=1e-12, atol=1e-15)
    new_q = native_1tap_s(calculated[:, :, :, 0])
    frozen_q = np.array([float(row["q"]) for row in retained])
    tau = np.load(out / "tau_los_s.npy", allow_pickle=False)
    q_3 = [power_to_s(powers_3tap(a[:, :, :, 0], tau)[0]) for a in (calculated, archived)]
    max_legacy = float(np.max(abs(new_q - frozen_q)))
    max_3tap = float(np.max(abs(q_3[0] - q_3[1])))
    status = "PASS" if max_legacy < P0_TOL and max_3tap < P0_TOL else "FAIL"
    parity = {"status": status, "static_pose_count": len(pose_ids), "threshold": P0_TOL,
              "static_pose_sha256": sha(args.static_poses), "max_abs_original_h": differences,
              "legacy_one_tap_max_abs": max_legacy, "same_detector_three_tap_max_abs": max_3tap}
    if args.preflight_json:
        ref = json.loads(args.preflight_json.read_bytes())
        ref_static = [digest for path, digest in ref["input_sha256"].items()
                      if path.replace("\\", "/").endswith("/poses.csv")]
        if ref_static != [STATIC_POSE_SHA256] or ref["pose_count"] != 899:
            raise ValueError("Preflight receipt and static input disagree")
        checks = ref["checks"]
        external = {name: checks[name]["max_abs"] for name in (
            "frozen_ffd_legacy_vs_archive_legacy", "ffd_3tap_exact_vs_archive_3tap_exact")}
        if not all(0 <= value < P0_TOL for value in external.values()):
            status = parity["status"] = "FAIL"
        parity["external_static_preflight_sha256"] = sha(args.preflight_json)
        parity["external_static_preflight_max_abs"] = external
    write_json(args.out / "STATIC_PARITY.json", parity)
    print(json.dumps(parity), flush=True)
    if status != "PASS":
        raise ValueError("Static detector parity failed")
    return {"static_899": record}


def dynamic_stage(args, pool):
    parity = json.loads((args.out / "STATIC_PARITY.json").read_bytes())
    if parity["status"] != "PASS" or parity["static_pose_count"] != 899:
        raise ValueError("Expected passing static parity before dynamic projection")
    _, dynamic = receipts(args.dynamic_results, "dynamic_8runs")
    _, nadir = receipts(args.dynamic_results, "nadir_36")
    poses = table(args.dynamic_poses)
    if len(poses) != 9482 or {p["run"] for p in poses} != set(RUN_COUNTS):
        raise ValueError("Wrong frozen dynamic route coverage")
    keys = {(p["run"], p["txn"]) for p in poses}
    if len(keys) != len(poses):
        raise ValueError("Duplicate dynamic transaction")
    pos_xy = {(float(p["x_map_m"]), float(p["y_map_m"])) for p in poses}
    if not pos_xy.issubset(dynamic):
        raise ValueError(f"Missing {len(pos_xy - dynamic.keys())} dynamic positions")
    nadir_poses = [{"pose_id": yaw // 10, "x_map_m": STATIC_ANCHOR[0], "y_map_m": STATIC_ANCHOR[1],
                    "z_m": Z_TAG, "yaw_deg": yaw} for yaw in range(0, 360, 10)]
    manifest = {"nadir_36": project_set(nadir_poses, args.dynamic_results, nadir, NADIR_ALPHAS,
                                        STATIC_ANCHOR, args.out / "nadir_36", pool)}
    for run, count in RUN_COUNTS.items():
        group = [p for p in poses if p["run"] == run]
        if len(group) != count or not np.all(np.diff([float(p["t_mono_s"]) for p in group]) > 0):
            raise ValueError(f"{run}: wrong count or order")
        name = "dynamic_" + run
        manifest[name] = project_set(group, args.dynamic_results, dynamic, ALPHAS, DYNAMIC_ANCHOR,
                                     args.out / name, pool)
        print(f"projected {run} {count} poses", flush=True)
    return manifest


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("static", "dynamic", "all"), default="all")
    parser.add_argument("--station-root", type=Path, default=Path("/station"))
    parser.add_argument("--static-poses", type=Path)
    parser.add_argument("--preflight-json", type=Path)
    parser.add_argument("--dynamic-poses", type=Path)
    parser.add_argument("--dynamic-results", type=Path, help="Merged RT-1 results for dynamic and nadir")
    parser.add_argument("--banks-dir", type=Path, default=Path("/ref"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.stage != "dynamic" and args.static_poses is None:
        parser.error("--static-poses is required for the static stage")
    if args.stage != "static" and None in (args.dynamic_poses, args.dynamic_results):
        parser.error("--dynamic-poses and --dynamic-results are required for dynamic")
    return args


def main():
    args = parse_args()
    start = time.monotonic()
    global _BANKS
    _BANKS = load_banks(args.banks_dir)
    bank_paths = [args.banks_dir / f"{port}_bank.npz" for port in PORTS]
    implementation_files = [Path(__file__), Path(patterns.__file__), Path(load_banks.__code__.co_filename)]
    np.testing.assert_array_equal(_BANKS[0].freqs_hz, FREQUENCIES)
    args.out.mkdir(parents=True, exist_ok=True)
    frequency_path = args.out / "frequencies_hz.npy"
    if frequency_path.exists():
        np.testing.assert_array_equal(np.load(frequency_path, allow_pickle=False), FREQUENCIES)
    else:
        with frequency_path.open("xb") as stream:
            np.save(stream, FREQUENCIES, allow_pickle=False)
    pool = ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("fork")) \
        if args.workers > 1 else None
    try:
        for stage, fn in (("static", static_stage), ("dynamic", dynamic_stage)):
            if args.stage not in (stage, "all"):
                continue
            started = time.monotonic()
            sets = fn(args, pool)
            source = (args.static_poses, args.station_root / "merged_results/RUN_MANIFEST.json") \
                if stage == "static" else (args.dynamic_poses, args.dynamic_results / "RUN_MANIFEST.json",
                                            args.out / "STATIC_PARITY.json")
            data = {"question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213", "role": "IMPLEMENTER",
                    "status": "COMPLETE", "stage": stage, "axes": ["alpha", "pose", "frequency", "RX", "TX"],
                    "physical_rx_and_tx_port_order": list(PORTS),
                    "governance_sha256": GOVERNANCE_SHA256,
                    "runtime": {key: version(key) for key in ("numpy", "scipy", "sionna-rt")},
                    "depth_0": "direct path selected from the frozen depth-3 trace",
                    "direct_delay": "antenna separation / c in the registered scene coordinates",
                    "detector": {"TX_port": 0, "leg_A_RX": 1, "leg_B_RX": 0, "ifft_length": NFFT,
                                 "tap_offsets_ns": [0, 1, 2], "window": "Hann",
                                 "interpolation": "exact fractional inverse DFT", "power_reference_w": 1,
                                 "ifft_normalization": "NFFT divided by Hann weight sum",
                                 "rx_power": "sum over all padded CIR tap magnitudes squared",
                                 "delta_MP_db": "max(RX A - FP A, RX B - FP B)"},
                    "input_sha256": {str(p): sha(p) for p in
                                     (*source, frequency_path, *implementation_files, *bank_paths)},
                    "sets": sets, "elapsed_s": time.monotonic() - started}
            write_json(args.out / f"RT_CACHE_MANIFEST_{stage.upper()}.json", data)
            print(f"{stage} complete in {data['elapsed_s']:.2f} s", flush=True)
    finally:
        if pool:
            pool.shutdown()
    print(f"projection complete in {time.monotonic()-start:.2f} s", flush=True)


if __name__ == "__main__":
    main()
