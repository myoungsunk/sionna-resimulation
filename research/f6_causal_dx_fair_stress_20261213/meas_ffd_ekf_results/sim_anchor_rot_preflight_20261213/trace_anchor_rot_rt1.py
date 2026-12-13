"""Trace Jones geometry for dynamic_8runs and nadir_36 in the frozen F6 runtime."""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np


INPUT_SHA = "2f9f2d0c9643d1a885360486c83d6a84d1b84aa209cb8f671032883355cfeef6"
CONFIG_SHA = "c544d43924aa524e8bcfb88b7fc8da6d09e1382549c742487df55f7569227c54"
STATION = Path("/station")
LEGACY = Path("/legacy")
SOURCE = Path("/ref")
IMAGE = "sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f"
C_M_S = 299792458.0
FREQUENCIES = 6250400000.0 + 1950000.0 * np.arange(257)
ANCHORS = {"dynamic_8runs": (5.3586, 0.0156, 1.8), "nadir_36": (5.3564, 0.0, 1.8)}
TAG_Z = 0.232
EXPECTED_RUNS = {
    "B": 2699, "C2": 1406, "A1_R19B": 955, "A2_R19B": 534,
    "A2_R20": 958, "S1_R18": 1517, "S2_R18": 445, "C2S_R20": 968,
}
PLAN_PATH = Path("/work/DYNAMIC_8RUNS_POSES.csv")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    temp = path.with_suffix(path.suffix + ".part")
    with temp.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")
    temp.replace(path)


def inputs():
    if sha(PLAN_PATH) != INPUT_SHA:
        raise ValueError("Dynamic poses differ from the approved preflight export")
    counts = {run: 0 for run in EXPECTED_RUNS}
    observations = set()
    poses = {}
    with PLAN_PATH.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            run = r["run"]
            txn = int(r["txn"])
            xyz = tuple(float(r[k]) for k in ("x_map_m", "y_map_m", "z_m"))
            if ((run, txn) in observations or xyz[2] != TAG_Z
                    or not (0 < xyz[0] < 12.258 and abs(xyz[1]) < 0.89)
                    or not np.isfinite(float(r["yaw_deg"]))):
                raise ValueError(f"Invalid row {run}/{txn} at {xyz}")
            observations.add((run, txn))
            counts[run] += 1
            poses.setdefault(xyz, 0)
            poses[xyz] += 1
    if counts != EXPECTED_RUNS or len(poses) != 9482:
        raise ValueError(f"Dynamic pose coverage mismatch: {counts}, {len(poses)} coordinates")
    return [
        dict(task=i, dataset="dynamic_8runs", x_m=x, y_m=y, z_m=z, observations=count)
        for i, ((x, y, z), count) in enumerate(poses.items())
    ] + [dict(task=len(poses), dataset="nadir_36", x_m=5.3564, y_m=0.0, z_m=TAG_Z, observations=36)]


def config():
    if sha(STATION / "M7_RT_CONFIG.json") != CONFIG_SHA:
        raise ValueError("Frozen station solver receipt hash mismatch")
    native = read(STATION / "M7_RT_CONFIG.json")
    path = STATION / "merged_results/frequencies_hz.npy"
    np.testing.assert_array_equal(np.load(path, allow_pickle=False), FREQUENCIES)
    return native


def runtime():
    sys.path.insert(0, str(LEGACY))
    import run_f6_rt as frozen

    core, _, versions = frozen.load_runtime(SOURCE)
    return frozen, core, versions


def scene_for(frozen, core, dataset, spec):
    ax, ay, az = ANCHORS[dataset]
    length, width = spec["map"]["approximate_plan_dimensions_m"]
    height = spec["map"]["ceiling_height_m"]
    setup = core.CorridorSetup(length_m=length, width_m=width, height_m=height, anchor_x_m=ax,
                               anchor_y_m=ay, anchor_standoff_m=height-az, robot_antenna_z_m=TAG_Z)
    np.testing.assert_allclose(setup.anchor_position, [ax, ay, az], rtol=0, atol=1e-12)
    return frozen.load_scene(core, STATION / "scene_f6", spec, setup), setup


def direct_index(events, none):
    direct = np.flatnonzero((events == none).all(axis=1))
    if len(direct) != 1:
        raise ValueError("Expected one unique LoS Jones path")
    return int(direct[0])


def exact_bins(core, scene, solver, cfg, none):
    from qclean_uwb.drivesim.pattern_apply import jones_from_iso

    all_tau, all_angles, all_events, all_objects, all_jones, direct_tau = [], [], [], [], [], []
    for frequency in FREQUENCIES:
        scene.frequency = float(frequency)
        p = solver(scene, **cfg)
        tau = np.asarray(p.tau).ravel().astype(float)
        iso = (np.asarray(p.a[0]) + 1j * np.asarray(p.a[1])).reshape(2, 2, -1)
        ang = np.array([np.asarray(getattr(p, a)).ravel()
                        for a in ("theta_t", "phi_t", "theta_r", "phi_r")], dtype=float)
        events = np.asarray(p.interactions).reshape(cfg["max_depth"], len(tau)).T
        objects = np.asarray(p.objects).reshape(cfg["max_depth"], len(tau)).T
        direct_tau.append(tau[direct_index(events, none)])
        all_tau.append(tau)
        all_angles.append(ang.T)
        all_events.append(events)
        all_objects.append(np.where(events == none, -1, objects.astype(np.int64)))
        all_jones.append(jones_from_iso(iso, *ang))
    return dict(
        node_freq_hz=FREQUENCIES,
        bin_path_offsets=np.r_[0, np.cumsum([len(tau) for tau in all_tau])],
        tau=np.concatenate(all_tau), ang=np.concatenate(all_angles), jones=np.concatenate(all_jones),
        interactions=np.concatenate(all_events), objects=np.concatenate(all_objects),
    ), np.asarray(direct_tau)


def trace_task(frozen, core, scene, setup, solver, cfg, bins, task):
    x, y = task["x_m"], task["y_m"]
    tag = f"position_{task['task']:05d}"
    none = int(core.rt.constants.InteractionType.NONE)
    base = dict(x=x, y=y, tag=tag)
    fallback = None
    try:
        raw, used = frozen.capture_trace(core, scene, solver, cfg, FREQUENCIES, bins, base, setup)
    except ValueError as e:
        if not str(e).startswith((tag + ": PATH_SET_CHANGED_WITH_FREQUENCY",
                                  "Conflicting metadata at ", "Unaligned path metadata at ")):
            raise
        fallback = str(e)
    if fallback:
        scene.receivers["rx"].position = core.mi.Point3f(*setup.robot_position(x, y).tolist())
        raw, tau = exact_bins(core, scene, solver, cfg, none)
        used = np.arange(len(FREQUENCIES))
    else:
        i = direct_index(raw["interactions"], none)
        if not raw["present"][:, i].all():
            raise ValueError(f"Expected direct at every adaptive node: {tag}")
        tau = raw["tau"][i:i+1]
        raw = dict(raw, node_bins=used)
    dist = np.linalg.norm(setup.anchor_position - setup.robot_position(x, y))
    err = float(np.max(np.abs(C_M_S*tau - dist)))
    if (err > 0.001 or not np.isfinite(raw["tau"]).all() or np.any(raw["tau"] < 0)
            or not np.isfinite(raw["jones"]).all() or not np.isfinite(raw["ang"]).all()):
        raise ValueError(f"Invalid path tensor or direct distance: {tag}; distance error {err}")
    return raw, dict(task, fallback=fallback, output_nodes=len(used),
                     direct_distance_error_m=err, direct_delay_s=float(dist / C_M_S))


def native_direct_error(core, scene, setup, solver, cfg, task, raw):
    from qclean_uwb.drivesim import pattern_apply as patterns

    none = int(core.rt.constants.InteractionType.NONE)
    if "bin_path_offsets" in raw:
        offsets = raw["bin_path_offsets"]
        indices = [a + direct_index(raw["interactions"][a:b], none)
                   for a, b in zip(offsets[:-1], offsets[1:])]
        expected = raw["jones"][indices]
        expected_tau = raw["tau"][indices]
    else:
        i = direct_index(raw["interactions"], none)
        expected = patterns.interp_jones(raw["jones"][:, i:i+1], raw["node_freq_hz"],
                                         FREQUENCIES, raw["present"][:, i:i+1])[:, 0]
        expected_tau = raw["tau"][i]
    direct_cfg = dict(cfg, max_depth=0, specular_reflection=False, refraction=False)
    x, y = task["x_m"], task["y_m"]
    scene.receivers["rx"].position = core.mi.Point3f(*setup.robot_position(x, y).tolist())
    snapped = []
    tau = []
    for f in FREQUENCIES:
        scene.frequency = float(f)
        p = solver(scene, **direct_cfg)
        delay = np.asarray(p.tau).ravel().astype(float)
        if len(delay) != 1:
            raise ValueError("Native depth0 solver did not return one LoS path")
        iso = (np.asarray(p.a[0]) + 1j*np.asarray(p.a[1])).reshape(2, 2, 1)
        ang = [np.asarray(getattr(p, a)).ravel().astype(float)
               for a in ("theta_t", "phi_t", "theta_r", "phi_r")]
        snapped.append(patterns.jones_from_iso(iso, *ang)[0])
        tau.append(delay[0])
    delta_tau = float(np.max(np.abs(np.asarray(tau) - expected_tau)))
    observed = np.stack(snapped)
    rel = float(np.max(np.linalg.norm(observed-expected, axis=(1, 2))
                       / np.linalg.norm(observed, axis=(1, 2))))
    return dict(relative_frobenius=rel, max_abs_delay_s=delta_tau)


def tracer(pilot, assignment, out, trace_root, case_list, source_cfg):
    started = time.monotonic()
    frozen, core, versions = runtime()
    spec = read(STATION / "scene_f6/SCENE.json")
    cfg = source_cfg["solver"]
    if cfg != read(core.C.SOLVER_SOURCE)["solver"]:
        raise ValueError("Original F6 and runtime solver configurations differ")
    bins = core.node_bins(len(FREQUENCIES), "17")
    if bins != source_cfg["base_node_bins"]:
        raise ValueError("Frozen node indices differ")
    solver = core.rt.PathSolver()
    loaded = {}
    checks = []
    for task in assignment:
        i = task["task"]
        stem = trace_root / f"position_{i:05d}"
        receipt_path = stem.with_suffix(".json")
        raw_path = stem.with_suffix(".npz")
        if receipt_path.exists():
            old = read(receipt_path)
            if not all(old[k] == v for k, v in task.items()) or old["sha256"] != sha(raw_path):
                raise ValueError(f"Existing receipt differs: {stem}")
            if pilot:
                checks.append(dict(old))
            continue
        dataset = task["dataset"]
        if dataset not in loaded:
            loaded[dataset] = scene_for(frozen, core, dataset, spec)
        scene, setup = loaded[dataset]
        t0 = time.monotonic()
        raw, receipt = trace_task(frozen, core, scene, setup, solver, cfg, bins, task)
        if pilot:
            errors = native_direct_error(core, scene, setup, solver, cfg, task, raw)
            receipt["native_d0_comparison"] = errors
            if not (errors["relative_frobenius"] <= 3e-6 and errors["max_abs_delay_s"] <= 2e-13):
                raise ValueError(f"Native d0 comparison failed at {task}: {errors}")
        tmp = raw_path.with_suffix(".part.npz")
        # Recovery preserves an unreceipted write and replaces it only after computing a new trace.
        if tmp.exists() or raw_path.exists():
            recovery_suffix = ".unreceipted." + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
            for path in (tmp, raw_path):
                if path.exists():
                    path.rename(path.with_name(path.name + recovery_suffix))
        np.savez_compressed(tmp, **raw)
        tmp.replace(raw_path)
        receipt.update(path=raw_path.relative_to(out).as_posix(), sha256=sha(raw_path),
                       elapsed_s=time.monotonic()-t0)
        write(receipt_path, receipt)
        print(json.dumps(dict(task=i, depth3_nodes=receipt["output_nodes"],
                              fallback=bool(receipt["fallback"]), elapsed_s=receipt["elapsed_s"])), flush=True)
        if pilot:
            checks.append(receipt)
    if pilot:
        write(out / "DEPTH0_REFERENCE_PILOT.json", dict(
            status="PASS", comparisons=checks, n_freq=257, production_geometry_count=len(case_list),
            relative_threshold=3e-6, max_delay_threshold_s=2e-13, versions=versions,
            image=IMAGE, elapsed_s=time.monotonic()-started, finished_utc=utc_now(),
        ))


def verify(out, trace_root, cases, native):
    if read(out / "DEPTH0_REFERENCE_PILOT.json")["status"] != "PASS":
        raise ValueError("Missing direct native depth0 pilot PASS")
    receipts = []
    for task in cases:
        json_path = trace_root / f"position_{task['task']:05d}.json"
        receipt = read(json_path)
        if (not all(receipt[k] == v for k, v in task.items())
                or sha(out / receipt["path"]) != receipt["sha256"]):
            raise ValueError(f"Mismatched trace receipt {json_path}")
        receipts.append(receipt)
    write(out / "RUN_MANIFEST.json", dict(
        question_id="F6_ANCHOR_ROT_FEASIBILITY_20261213",
        role="IMPLEMENTER", status="COMPLETE", image=IMAGE, completed_utc=utc_now(),
        frequency_hz=FREQUENCIES.tolist(), center_hz=float(FREQUENCIES[128]),
        locations=len(receipts), observation_rows=sum(r["observations"] for r in receipts),
        dynamic_observations=9482, nadir_observations=36, anchors_xyz_m=ANCHORS, tag_z_m=TAG_Z,
        direct_depth0_definition="Unique direct path from depth3; native depth0 tested at every bin on pilot poses",
        frozen_sha256={str(p): sha(p) for p in (
            PLAN_PATH, STATION/"M7_RT_CONFIG.json", STATION/"scene_f6/SCENE.json",
            LEGACY/"run_f6_rt.py", Path(__file__), Path("/work/snowball_anchor_rot_trace.sh"),
            Path("/work/PRE_GATE_STATIC_LOS.json"), Path("/work/STATION_PROJECTION_PILOT.json"),
        )},
        solver_config=native, adaptive_count=sum(r["fallback"] is None for r in receipts),
        exact_count=sum(r["fallback"] is not None for r in receipts),
        max_direct_distance_error_m=max(r["direct_distance_error_m"] for r in receipts), receipts=receipts,
    ))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--worker", type=int)
    parser.add_argument("--workers", type=int)
    args = parser.parse_args()
    cases = inputs()
    native = config()
    out = args.out
    if args.pilot:
        sl = read(Path("/work/PRE_GATE_STATIC_LOS.json"))
        pilot_receipt = read(Path("/work/STATION_PROJECTION_PILOT.json"))
        checks = sl["checks"]
        if not (sl["pose_count"] == 899 and sl["frequency_hz"]["frozen_center"] == FREQUENCIES[128]
                and checks["frozen_ffd_legacy_vs_archive_legacy"]["max_abs"] < 1e-4
                and checks["ffd_3tap_exact_vs_archive_3tap_exact"]["max_abs"] < 1e-4
                and pilot_receipt["status"] == "PASS"):
            raise ValueError("Static extraction or projection checks did not pass")
    trace_root = out / "trace"
    trace_root.mkdir(parents=True, exist_ok=True)
    if args.verify:
        verify(out, trace_root, cases, native)
        return
    if args.pilot:
        assignment = [cases[i] for i in (0, 4000, len(cases)-1)]
    else:
        if args.workers is None or args.worker not in range(args.workers):
            raise ValueError("Invalid parallel worker assignment")
        random.Random(20261213).shuffle(cases)
        assignment = cases[args.worker::args.workers]
    tracer(args.pilot, assignment, out, trace_root, cases, native)


if __name__ == "__main__":
    main()
