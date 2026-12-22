"""Trace the F6 map and synthesize both simulated antenna ports at measured yaws."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import shutil
import time

import numpy as np

from run_tb3_g1_pilot import load_runtime, sha
from run_tb3_g8_pilot import capture_trace
from tb3_paths_near import C_M_S, h_and_near_for_poses


def load_scene(core, location, spec, setup):
    rt, mi = core.rt, core.mi
    scene = rt.load_scene()
    objects = []
    for spec_item in spec["material_bindings"]:
        name = spec_item["object"]
        path = location / spec_item["ply"]
        if sha(path) != spec_item["sha256"]:
            raise ValueError(f"Mesh hash mismatch: {path}")
        options = dict(name="rm_" + name, thickness=spec_item["thickness_m"])
        if "itu_type" in spec_item:
            material = rt.ITURadioMaterial(itu_type=spec_item["itu_type"], **options)
        else:
            material = rt.RadioMaterial(relative_permittivity=spec_item["relative_permittivity"],
                                        conductivity=spec_item["conductivity"], **options)
        objects.append(rt.SceneObject(fname=str(path), name=name, radio_material=material))
    scene.edit(add=objects)
    scene.add(rt.Transmitter("tx", position=setup.anchor_position.tolist()))
    scene.add(rt.Receiver("rx", position=setup.robot_position(1.0, 0.0).tolist()))
    for name in ("tx_array", "rx_array"):
        setattr(scene, name, rt.AntennaArray(core.Ports([core.IsoPort(0), core.IsoPort(1)]),
                                            mi.Point3f(0, 0, 0)))
    return scene


def exact_bins(core, scene, solver, config, banks, frequencies, yaws, path):
    """Synthesize each bin's own paths and delays, with no cross-bin matching."""
    from qclean_uwb.drivesim import pattern_apply as patterns

    none = int(core.rt.constants.InteractionType.NONE)
    all_tau, all_angles, all_events, all_objects, all_jones = [], [], [], [], []
    for k, frequency in enumerate(frequencies):
        scene.frequency = float(frequency)
        result = solver(scene, **config)
        tau = np.asarray(result.tau).ravel().astype(float)
        iso = (np.asarray(result.a[0]) + 1j * np.asarray(result.a[1])).reshape(2, 2, -1)
        angles = np.array([np.asarray(getattr(result, a)).ravel()
                           for a in ("theta_t", "phi_t", "theta_r", "phi_r")], dtype=float)
        interactions = np.asarray(result.interactions).reshape(config["max_depth"], -1).T
        objects = np.asarray(result.objects).reshape(config["max_depth"], -1).T
        los = np.flatnonzero(np.all(interactions == none, axis=1))
        if len(los) != 1 or not np.isfinite(tau).all() or np.any(tau < 0):
            raise ValueError(f"Expected one valid direct path in bin {k}")
        jones = patterns.jones_from_iso(iso, *angles)
        all_tau.append(tau)
        all_angles.append(angles.T)
        all_events.append(interactions)
        all_objects.append(np.where(interactions == none, -1, objects.astype(np.int64)))
        all_jones.append(jones)
        if (k + 1) % 64 == 0:
            print(f"{path.stem}: {k+1}/{len(frequencies)} direct bins", flush=True)
    np.savez_compressed(path, node_freq_hz=frequencies, bin_path_offsets=np.r_[0, np.cumsum(
        [len(tau) for tau in all_tau])], tau=np.concatenate(all_tau), ang=np.concatenate(all_angles),
        jones=np.concatenate(all_jones), interactions=np.concatenate(all_events),
        objects=np.concatenate(all_objects))
    return synthesize_exact(path, banks, frequencies, yaws, none)


def synthesize_exact(path, banks, frequencies, yaws, none):
    from qclean_uwb.drivesim import pattern_apply as patterns
    from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION, rot_z

    with np.load(path, allow_pickle=False) as archive:
        if not np.array_equal(archive["node_freq_hz"], frequencies):
            raise ValueError("Direct-bin trace has a different frequency grid")
        boundaries = archive["bin_path_offsets"][1:-1]
        all_tau, all_angles, all_events, all_jones = [
            np.split(archive[key], boundaries) for key in ("tau", "ang", "interactions", "jones")]
    shape = (len(yaws), len(frequencies), 2, 2)
    full, direct = np.empty(shape, complex), np.empty(shape, complex)
    delays = np.empty(len(frequencies), float)
    groups = defaultdict(list)
    for k, (tau, angles, events) in enumerate(zip(all_tau, all_angles, all_events)):
        los = np.flatnonzero(np.all(events == none, axis=1))
        if len(los) != 1 or not np.isfinite(tau).all() or np.any(tau < 0):
            raise ValueError(f"Expected one valid direct path in bin {k}")
        i = int(los[0])
        delays[k] = tau[i]
        groups[(tau.tobytes(), angles.T.tobytes(), i)].append(k)

    for indices in groups.values():
        bins = np.asarray(indices)
        head = indices[0]
        jones = np.stack([all_jones[k] for k in indices])
        tau = all_tau[head]
        theta_t, phi_t, theta_r, phi_r = all_angles[head].T
        tx = np.stack([patterns.field_world(bank, ANCHOR_ROTATION, theta_t, phi_t, bins)
                       for bank in banks])
        i = int(np.flatnonzero(np.all(all_events[head] == none, axis=1))[0])
        for row, yaw in enumerate(yaws):
            rx = np.stack([patterns.field_world(bank, rot_z(yaw), theta_r, phi_r, bins)
                           for bank in banks])
            full[row, bins] = patterns.channel_from_jones(jones, tau, frequencies[bins], rx, tx)
            direct[row, bins] = patterns.channel_from_jones(
                jones[:, i:i+1], tau[i:i+1], frequencies[bins], rx[:, :, i:i+1], tx[:, :, i:i+1])
    return full, direct, delays


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resume-from", type=Path, action="append", default=[])
    parser.add_argument("--resume-log", type=Path, action="append", default=[])
    parser.add_argument("--tasks", nargs=2, type=int, metavar=("START", "STOP"))
    args = parser.parse_args()
    if len(args.resume_from) != len(args.resume_log):
        raise ValueError("Resume requires the prior output folder and log")
    reusable = {}
    for folder, log in zip(args.resume_from, args.resume_log):
        for line in log.read_text().splitlines():
            if line.startswith('{"task":'):
                record = json.loads(line)
                reusable.setdefault(record["task"], (folder, record))
    start = time.monotonic()
    root = Path(__file__).resolve().parent
    out = args.out
    out.mkdir(exist_ok=False)
    trace_dir = out / "trace"
    trace_dir.mkdir()
    source = Path("/ref")
    core, _, versions = load_runtime(source)
    from qclean_uwb.drivesim.rf_store import h_for_antenna_yaws, load_banks
    from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION, rot_z

    scene_path = root / "scene_f6"
    spec = json.loads((scene_path / "SCENE.json").read_text())
    config = json.loads((root / "M7_RT_CONFIG.json").read_text())
    cfg = config["solver"]
    if cfg != json.loads(core.C.SOLVER_SOURCE.read_text())["solver"]:
        raise ValueError("Solver config differs from the frozen M7 settings")
    pose_path = root / "F6_R5_RT_POSES_CANDIDATE.csv"
    if sha(pose_path) != spec["candidate_pose_sha256"]:
        raise ValueError("Pose file differs from the frozen F6 input")
    with pose_path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (len(rows) != spec["counts"]["angle_records"]
            or len({(r["attempt"], r["rf_dir"]) for r in rows}) != len(rows)
            or any(int(row["pose_id"]) != index for index, row in enumerate(rows))
            or sum(int(r["eligible_for_comparison"]) for r in rows) != spec["counts"]["eligible_for_comparison"]):
        raise ValueError("F6 angle records differ from the expected coverage")
    ax, ay, az = [spec["anchor"][name] for name in ("x_m", "y_m", "z_m")]
    tag_z = spec["tag"]["z_m"]
    length, width = spec["map"]["approximate_plan_dimensions_m"]
    height = spec["map"]["ceiling_height_m"]
    setup = core.CorridorSetup(length_m=length, width_m=width, height_m=height, anchor_x_m=ax,
                               anchor_y_m=ay, anchor_standoff_m=height-az, robot_antenna_z_m=tag_z)
    if (not np.allclose(setup.anchor_position, [ax, ay, az], rtol=0, atol=1e-12)
            or not np.array_equal(ANCHOR_ROTATION[:, 2], spec["anchor"]["boresight"])
            or not np.array_equal(ANCHOR_ROTATION[:, 0], spec["anchor"]["local_x_world"])
            or not np.array_equal(rot_z(60)[:, 2], spec["tag"]["boresight"])):
        raise ValueError("Antenna position or rotation does not match the scene")
    if len({r["attempt"] for r in rows}) != spec["counts"]["attempts"]:
        raise ValueError("Incomplete coverage of station attempts")
    groups = defaultdict(lambda: defaultdict(list))
    for pose_id, row in enumerate(rows):
        x, y, z, yaw = (float(row[k]) for k in ("x_m", "y_m", "z_m", "yaw_deg"))
        if not (0 < x < length and abs(y) < .89 and z == tag_z and np.isfinite(yaw)):
            raise ValueError(f"Invalid pose {pose_id}")
        groups[x, y][yaw].append(pose_id)
    scene = load_scene(core, scene_path, spec, setup)
    solver = core.rt.PathSolver()
    banks = load_banks(source)
    frequencies = np.asarray(banks[0].freqs_hz, dtype=float)
    bins = core.node_bins(len(frequencies), "17")
    if len(frequencies) != 257 or bins != config["base_node_bins"]:
        raise ValueError("Expected the frozen M7 frequency grid")
    shape = (len(rows), len(frequencies), 2, 2)
    full, los = np.full(shape, np.nan, complex), np.full(shape, np.nan, complex)
    none = int(core.rt.constants.InteractionType.NONE)
    receipts = []
    task_start, task_stop = args.tasks or (0, len(groups))
    if not 0 <= task_start < task_stop <= len(groups):
        raise ValueError("Invalid task index range")
    for index, ((x, y), ids) in enumerate(groups.items()):
        if not task_start <= index < task_stop:
            continue
        before = time.monotonic()
        yaws = list(ids)
        poses = [dict(pose_id=ids[yaw][0], yaw_body_deg=yaw) for yaw in yaws]
        task = dict(x=x, y=y, tag=f"position_{index:03d}")
        raw_path = trace_dir / (task["tag"] + ".npz")
        fallback = None
        reused = None
        if index in reusable:
            folder, reused = reusable[index]
            prior = folder / raw_path.relative_to(out)
            if (reused["x_m"] != x or reused["y_m"] != y or reused["path"] != raw_path.relative_to(out).as_posix()
                    or sha(prior) != reused["sha256"]):
                raise ValueError(f"Trace receipt and input do not agree for {task['tag']}")
            fallback = reused["fallback"]
            if fallback is None:
                with np.load(prior, allow_pickle=False) as archive:
                    raw = dict(archive)
                raw["status"] = str(raw["status"])
                used = raw.pop("node_bins")
        else:
            try:
                raw, used = capture_trace(core, scene, solver, cfg, frequencies, bins, task, setup)
            except ValueError as exc:
                if not str(exc).startswith((task["tag"] + ": PATH_SET_CHANGED_WITH_FREQUENCY",
                                            "Conflicting metadata at ", "Unaligned path metadata at ")):
                    raise
                fallback = str(exc)
        if fallback:
            if reused:
                shutil.copyfile(prior, raw_path)
                h, h_los, tau = synthesize_exact(raw_path, banks, frequencies, yaws, none)
            else:
                print(f"{fallback}; tracing all bins directly", flush=True)
                scene.receivers["rx"].position = core.mi.Point3f(*setup.robot_position(x, y).tolist())
                h, h_los, tau = exact_bins(core, scene, solver, cfg, banks, frequencies, yaws, raw_path)
            used = np.arange(len(frequencies))
        else:
            h, near = h_and_near_for_poses(raw, banks, poses, none_event=none)
            parity = h_for_antenna_yaws(raw, banks, yaws[:1])
            if not np.array_equal(h[:1], parity):
                raise ValueError("Channel differs from the original synthesis")
            direct = np.flatnonzero(np.all(raw["interactions"] == none, axis=1))
            if len(direct) != 1 or not raw["present"][:, direct].all():
                raise ValueError("Expected one direct path at every adaptive node")
            tau = near["tau_s"][near["is_los"]]
            h_los = near["coefficients"][near["is_los"]] * np.exp(
                -2j*np.pi*tau[:, None]*frequencies[None, :])[:, :, None, None]
            if reused:
                shutil.copyfile(prior, raw_path)
            else:
                np.savez_compressed(raw_path, **raw, node_bins=used)
        distance_error = float(np.max(np.abs(C_M_S*tau - np.linalg.norm(
            setup.anchor_position - setup.robot_position(x, y)))))
        if distance_error > .001 or not np.isfinite(h).all() or not np.isfinite(h_los).all():
            raise ValueError(f"Invalid channel or direct distance for {task['tag']}: {distance_error}")
        for j, yaw in enumerate(yaws):
            full[ids[yaw]] = h[j]
            los[ids[yaw]] = h_los[j]
        receipts.append(dict(task=index, x_m=x, y_m=y, observations=sum(map(len, ids.values())),
                             unique_yaws=len(ids), path=raw_path.relative_to(out).as_posix(),
                             output_nodes=len(used), fallback=fallback, direct_distance_error_m=distance_error,
                             elapsed_s=round(time.monotonic()-before, 3), sha256=sha(raw_path),
                             prior_trace_elapsed_s=(reused.get("prior_trace_elapsed_s") or reused["elapsed_s"])
                             if reused else None))
        print(json.dumps(receipts[-1]), flush=True)
    if args.tasks:
        (out / "TRACE_FRAGMENT.json").write_text(json.dumps(dict(status="TRACE_FRAGMENT_COMPLETE",
             tasks=[task_start, task_stop], receipts=receipts), indent=2) + "\n")
        return
    if not np.isfinite(full).all() or not np.isfinite(los).all():
        raise ValueError("Missing or invalid output pose")
    for name, array in (("H_full", full), ("H_LoS", los), ("frequencies_hz", frequencies)):
        np.save(out / (name + ".npy"), array)
    labels = ["A_TX0", "A_TX1", "B_TX0", "B_TX1"]
    columns = [f"{kind}_{label}_db" for kind in ("full", "los") for label in labels]
    powers = [10*np.log10(np.maximum(np.mean(abs(h)**2, axis=1), np.finfo(float).tiny)).reshape(-1, 4)
              for h in (full, los)]
    with (out / "POWER.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, [*rows[0], *columns])
        writer.writeheader()
        for row, values in zip(rows, np.column_stack(powers)):
            writer.writerow(dict(row, **dict(zip(columns, values))))
    outputs = {name: sha(out / name) for name in ("H_full.npy", "H_LoS.npy", "frequencies_hz.npy", "POWER.csv")}
    manifest = dict(status="COMPLETE", question_id=spec["question_id"], versions=versions,
                    counts=spec["counts"], data_shape=shape, channel_axes=["pose", "frequency", "RX", "TX"],
                    ports=["LP_plus45", "LP_minus45"], power="10*log10(mean(abs(H)**2)), relative to TX",
                    xyz_count=len(receipts), adaptive_count=sum(r["fallback"] is None for r in receipts),
                    exact_bin_count=sum(r["fallback"] is not None for r in receipts),
                    max_direct_distance_error_m=max(r["direct_distance_error_m"] for r in receipts),
                    input_sha256={name: sha(root / name) for name in (
                        "M7_RT_CONFIG.json", "scene_f6/SCENE.json", "F6_R5_RT_POSES_CANDIDATE.csv", Path(__file__).name)},
                    reference_code_sha256={name: sha(Path(name)) for name in (
                        core.__file__, "/original/run_tb3_g1_pilot.py", "/original/run_tb3_g8_pilot.py",
                        "/original/tb3_paths_near.py")},
                    model_assumptions=spec["model_assumptions"], receipts=receipts,
                    solver=cfg, outputs_sha256=outputs, elapsed_s=round(time.monotonic()-start, 3),
                    reused_trace_elapsed_s=round(sum(r["prior_trace_elapsed_s"] or 0 for r in receipts), 3),
                    reused_trace_count=len(reusable))
    (out / "RUN_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("status", "data_shape", "xyz_count", "adaptive_count",
                     "exact_bin_count", "max_direct_distance_error_m", "elapsed_s")}), flush=True)


if __name__ == "__main__":
    main()
