"""Check reuse of stored station Jones traces for rotated antenna projection."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from qclean_uwb.drivesim import pattern_apply as pattern
from qclean_uwb.drivesim.rf_store import h_for_antenna_yaws, load_banks, load_trace
from qclean_uwb.scenarios.corridor import ANCHOR_ROTATION, rot_z
from sionna.rt.constants import InteractionType

STATION = Path("/station")
RESULT = STATION / "merged_results"
NONE = int(InteractionType.NONE)
ALPHAS = (0, 45, 90)
ROWS = (0, 714)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def los_index(interactions):
    direct = np.flatnonzero(np.all(interactions == NONE, axis=1))
    if len(direct) != 1:
        raise ValueError("Expected exactly one direct path")
    return int(direct[0])


def adaptive(path, banks, yaw, rotation):
    trace = load_trace(path)
    i = los_index(trace["interactions"])
    if not trace["present"][:, i].all():
        raise ValueError("Missing direct path at adaptive frequency nodes")
    d = dict(trace, jones=trace["jones"][:, i:i+1], tau=trace["tau"][i:i+1],
             ang=trace["ang"][:, i:i+1], present=trace["present"][:, i:i+1])
    return (
        h_for_antenna_yaws(trace, banks, [yaw], tx_rotation=rotation)[0],
        h_for_antenna_yaws(d, banks, [yaw], tx_rotation=rotation)[0],
    )


def full_bins(path, banks, yaw, rotation, frequencies):
    with np.load(path, allow_pickle=False) as archive:
        np.testing.assert_array_equal(archive["node_freq_hz"], frequencies)
        offsets = archive["bin_path_offsets"][1:-1]
        taus, angles, events, js = [
            np.split(archive[key], offsets) for key in ("tau", "ang", "interactions", "jones")]
    groups = defaultdict(list)
    for index, (tau, ang, interaction) in enumerate(zip(taus, angles, events)):
        i = los_index(interaction)
        groups[(tau.tobytes(), ang.T.tobytes(), i)].append(index)
    full = np.empty((len(frequencies), 2, 2), complex)
    direct = np.empty_like(full)
    for index_list in groups.values():
        bins = np.asarray(index_list)
        k = bins[0]
        i = los_index(events[k])
        tau = taus[k]
        theta_t, phi_t, theta_r, phi_r = angles[k].T
        jones = np.stack([js[b] for b in bins])
        tx = np.stack([pattern.field_world(b, rotation, theta_t, phi_t, bins) for b in banks])
        rx = np.stack([pattern.field_world(b, rot_z(yaw), theta_r, phi_r, bins) for b in banks])
        full[bins] = pattern.channel_from_jones(jones, tau, frequencies[bins], rx, tx)
        direct[bins] = pattern.channel_from_jones(
            jones[:, i:i+1], tau[i:i+1], frequencies[bins], rx[:, :, i:i+1], tx[:, :, i:i+1])
    return full, direct


def main():
    start = time.monotonic()
    manifest_path = RESULT / "RUN_MANIFEST.json"
    receipt = json.loads(manifest_path.read_bytes())
    poses_path = STATION / "F6_R5_RT_POSES_CANDIDATE.csv"
    with poses_path.open(newline="") as table:
        poses = list(csv.DictReader(table))
    rows = {(r["x_m"], r["y_m"]): r for r in receipt["receipts"]}
    f = np.load(RESULT / "frequencies_hz.npy", allow_pickle=False)
    for name in ("H_full.npy", "H_LoS.npy", "frequencies_hz.npy"):
        if sha(RESULT / name) != receipt["outputs_sha256"][name]:
            raise ValueError(f"Archived channel hash mismatch: {name}")
    full_old = np.load(RESULT / "H_full.npy", allow_pickle=False, mmap_mode="r")
    los_old = np.load(RESULT / "H_LoS.npy", allow_pickle=False, mmap_mode="r")
    banks = load_banks(Path("/ref"))
    np.testing.assert_array_equal(banks[0].freqs_hz, f)
    cases = []
    for pose_id in ROWS:
        p = poses[pose_id]
        yaw = float(p["yaw_deg"])
        r = rows[(float(p["x_m"]), float(p["y_m"]))]
        trace = RESULT / r["path"]
        if sha(trace) != r["sha256"]:
            raise ValueError("Unmatched archived trace")
        reference = (full_old[pose_id], los_old[pose_id])
        case = {"pose_id": pose_id, "yaw_deg": yaw, "trace_sha256": r["sha256"],
                "trace_mode": "direct257" if r["fallback"] else "adaptive",
                "rotations": []}
        for alpha in ALPHAS:
            rotation = rot_z(alpha) @ ANCHOR_ROTATION
            if r["fallback"]:
                got = full_bins(trace, banks, yaw, rotation, f)
            else:
                got = adaptive(trace, banks, yaw, rotation)
            if not all(h.shape == (257, 2, 2) and np.isfinite(h).all() for h in got):
                raise ValueError("Invalid projected frequency channel")
            diff = [float(np.max(np.abs(x - y))) for x, y in zip(got, reference)]
            if alpha == 0:
                for x, y in zip(got, reference):
                    np.testing.assert_allclose(x, y, rtol=1e-12, atol=1e-15)
            elif min(diff) <= 1e-12:
                raise ValueError("Rotation did not change the projected channel")
            case["rotations"].append({"alpha_deg": alpha, "max_abs_full_vs_original_0": diff[0],
                                      "max_abs_los_vs_original_0": diff[1]})
        cases.append(case)
    if {c["trace_mode"] for c in cases} != {"adaptive", "direct257"}:
        raise ValueError("Pilot did not cover the two trace modes")
    print(json.dumps({
        "question_id": "F6_ANCHOR_ROT_FEASIBILITY_20261213",
        "status": "PASS", "scope": "Projection-only pilot using archived depth-3 Jones",
        "angle_frame": "positive world z, R_z(alpha) @ ANCHOR_ROTATION",
        "filename_sha256": {str(p): sha(p) for p in (manifest_path, poses_path)},
        "max_reference_abs_tol": 1e-15,
        "reference_rel_tol": 1e-12,
        "cases": cases, "elapsed_s": time.monotonic()-start,
    }, indent=2))


if __name__ == "__main__":
    main()
