"""Export the TX1 sweep in the original TX0 CSV schema and pose order."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

from replay_n1_n6_tx1 import FREQUENCY_SHA256, SWEEP, SWEEP_SHA, verify
from run_n1_n6_v1 import read, sha, write

M8 = Path("/home/claude/sionna-resimulation/research/G1_PACKET_EKF_20261114"
          "/CHAR_002/S2_EKF")
FEATURE_SOURCE = M8 / "INTEGRITY_DIAG_001/dist_unc_m8/step3_sweep/dev_02/code/feats.py"
FEATURE_ROOT = M8 / "MOUNT45_VALIDATION_20261116/frozen_inputs/OFFICE_CORRIDOR_TRANSFER_FIX_20261026"
MODEL_ROOT = M8 / "MOUNT45_VALIDATION_20261116/frozen_model003_src"
REFERENCE = Path("/home/claude/m8cal/SWEEP_FEATURES.csv.gz")
PREVIOUS_TX1 = Path("/tx1/cal_tx1/SWEEP_FEATURES.csv.gz")
PREVIOUS_SHA = "19d6cee19a18db95a43af68b7543d59f8772b638b083371e284578fb68701f9b"
PINS = {
    FEATURE_SOURCE: "dc705ed8691761f81eca31783cb88c7cac6e99578ed8f8b2071378bfc7207bda",
    FEATURE_ROOT / "c2913abc9347_features.py": "c2913abc9347286ad83812c0f84beadb5b2c0d7ce2a9ee57bc1ae6bd44ac2466",
    FEATURE_ROOT / "d108122613e5_series_dump.py": "d108122613e5751a1a061b27301128854e4fd545eec85ea63615639e24003010",
    Path("/run/results/FREQUENCIES_HZ.npy"): FREQUENCY_SHA256,
    Path("/banks/LP_plus45_bank.npz"): "b29ae471a64617eacb0cf02ddbbcc3b2db190de171fba85f05dddb9cec0c453b",
    Path("/banks/LP_minus45_bank.npz"): "39729fe9f02cf80119a8492be8fcc43e08e2e9e00beebda2909e7c9819c76eb9",
    MODEL_ROOT / "qclean_uwb/drivesim/hs_lut.py": "24f1007e12d84dc68e07ab62164b92997a5a92377c1079ec679505da4ca5d8a6",
    MODEL_ROOT / "qclean_uwb/drivesim/observation.py": "95079dc044a31d94a1aa7f771fb0d59093d15571bcc4752167ad93e47837dbab",
    MODEL_ROOT / "qclean_uwb/drivesim/pattern_apply.py": "ab991a70a7333dbd7b0b9b90d8845ce306fc5e1bd6c73de7c6e62184242969e8",
}
LOS_SHA = {
    "center": "56fa3c5e9366923a5295851dd364ecdd3fda64d40380b671d577b695a9b00a55",
    "far4": "ddb6ce6eb8cddbf0c045a58b65933f3014cc9a15d6dfc722df73ca89d44b9ab8",
    "mid4": "228944dd412cbfb5ea790b3a1a30b1360c3f634d84f76d7da292eb6d01dc340a",
}
KEYS = ["x_eval", "y_eval", "yaw_deg"]
EXACT = {*KEYS, "src", "tap", "valid"}
TOLERANCE = 1e-12


def load_original_features():
    text = FEATURE_SOURCE.read_text(encoding="utf-8")
    old_path = 'f"{FZ}/DRIVE_SIM_POST_A23_UPLOAD_20261010/fe0bcfeb1426_freqs_hz.npy"'
    if text.count(old_path) != 1:
        raise ValueError("Original frequency loader differs")
    result = {}
    exec(compile(text.replace(old_path, '"/run/results/FREQUENCIES_HZ.npy"'),
                 str(FEATURE_SOURCE), "exec"), result)
    return result["features"], result["B_OLD"]


def at_tap(cir, tap):
    power = np.abs(cir[np.arange(len(cir)), tap, :]) ** 2
    return (power[:, 0] - power[:, 1]) / power.sum(axis=1)


def sensitivity(los_h, cir_batch, banks, direction, distance, yaw):
    """Original held-tap central difference with ±0.5° and both TX columns."""
    step = 0.5
    result = np.empty((len(yaw), 2))
    for start in range(0, len(yaw), 256):
        stop = min(start + 256, len(yaw))
        spectra = [np.stack([los_h(banks, direction[i], float(yaw[i] + offset), float(distance[i]))
                             for i in range(start, stop)]) for offset in (-step, 0., step)]
        for port in range(2):
            early, center, late = (cir_batch(h[..., port]) for h in spectra)
            mag = np.abs(center)
            stronger = mag.max(axis=1).argmax(axis=1)
            selected = mag[np.arange(len(mag)), :, stronger]
            tap = (selected >= 0.3 * selected.max(axis=1)[:, None]).argmax(axis=1)
            result[start:stop, port] = (at_tap(late, tap) - at_tap(early, tap)) / (2 * step) * 180 / np.pi
    return result


def compare(new, reference):
    errors = {}
    if list(new.columns) != list(reference.columns) or len(new) != len(reference):
        raise ValueError("Data schema or count mismatch")
    for name in new:
        if name in EXACT:
            np.testing.assert_array_equal(new[name], reference[name], err_msg=name)
        else:
            x, y = new[name].to_numpy(float), reference[name].to_numpy(float)
            np.testing.assert_allclose(x, y, atol=TOLERANCE, rtol=0, err_msg=name)
            errors[name] = float(np.max(np.abs(x - y)))
    return errors


def export(directory):
    begin = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    for path, digest in {**PINS, REFERENCE: SWEEP_SHA, PREVIOUS_TX1: PREVIOUS_SHA}.items():
        verify(path, digest)
    sys.path.insert(0, str(MODEL_ROOT))
    from qclean_uwb.drivesim import hs_lut, observation, pattern_apply

    features, b_old = load_original_features()
    banks = []
    for name in ("LP_plus45_bank.npz", "LP_minus45_bank.npz"):
        with np.load(Path("/banks") / name, allow_pickle=False) as source:
            banks.append(pattern_apply.Bank(dict(source)))
    archived = pd.read_csv(REFERENCE, float_precision="round_trip")
    if archived.shape != (7200, 38) or archived.duplicated(KEYS).any():
        raise ValueError("Unexpected original sweep schema or pose identity")
    csv_order = archived.columns.tolist()
    tx1_frames, source_reports = [], {}
    for name, (count, channel_sha, pose_sha) in SWEEP.items():
        base = Path("/") / name / "results"
        full_path = base / "H/BLOCKC_B/H_full.npy"
        los_path = base / "H/BLOCKC_B/H_LoS.npy"
        pose_path = base / "poses/BLOCKC_B/rf_poses.json"
        verify(full_path, channel_sha)
        verify(los_path, LOS_SHA[name])
        verify(pose_path, pose_sha)
        full = np.load(full_path, mmap_mode="r", allow_pickle=False)
        los = np.load(los_path, mmap_mode="r", allow_pickle=False)
        pose = pd.DataFrame(read(pose_path)).rename(
            columns={"x": "x_eval", "y": "y_eval", "yaw_body_deg": "yaw_deg"})
        np.testing.assert_array_equal(pose["pose_id"], np.arange(count))
        if full.shape != (count, 257, 2, 2) or los.shape != full.shape:
            raise ValueError(f"Unexpected Full / LoS shape in {name}")
        archived_part = archived[archived["src"] == name].set_index(KEYS).loc[
            pd.MultiIndex.from_frame(pose[KEYS])].reset_index()[csv_order]
        geometry = archived_part[KEYS + ["src"]].copy()
        displacement = np.column_stack((
            pose["x_eval"].to_numpy() - 10.,
            pose["y_eval"].to_numpy(),
            np.full(count, .45 - 2.65)))
        geometry["d3"] = np.linalg.norm(displacement, axis=1)
        geometry["rho"] = np.hypot(displacement[:, 0], displacement[:, 1])
        a = sensitivity(hs_lut.los_h, observation.cir_batch, banks,
                        displacement / geometry["d3"].to_numpy()[:, None],
                        geometry["d3"].to_numpy(), pose["yaw_deg"].to_numpy())
        results = []
        for port in (0, 1):
            full_view = full if port == 0 else full[..., ::-1]
            los_view = los if port == 0 else los[..., ::-1]
            measured = features(full_view)
            direct = features(los_view)
            frame = pd.concat((measured, geometry), axis=1)
            frame["e_r"] = frame["range_m"] - (frame["d3"] + b_old)
            frame["e_s"] = frame["s_fp"] - direct["s_fp"]
            frame["a"] = a[:, port]
            if not frame["valid"].all() or not np.isfinite(frame.select_dtypes(include="number")).all(axis=None):
                raise ValueError(f"Invalid sweep feature in {name}, TX{port}")
            np.testing.assert_allclose(frame["s_fp_chk"], frame["s_fp"], atol=TOLERANCE, rtol=0)
            results.append(frame[csv_order])
        errors = compare(results[0], archived_part)
        tx1_frames.append(results[1])
        source_reports[name] = dict(rows=count, full_sha256=channel_sha, los_sha256=LOS_SHA[name],
                                    pose_sha256=pose_sha, tx0_reconstruction_max_abs_delta=errors)
        print(name, count, max(errors.values()), flush=True)

    full_table = pd.concat(tx1_frames, ignore_index=True)
    if full_table.duplicated(KEYS).any():
        raise ValueError("Duplicate TX1 sweep key")
    table = full_table.set_index(KEYS).loc[pd.MultiIndex.from_frame(archived[KEYS])].reset_index()[csv_order]
    np.testing.assert_array_equal(table[KEYS + ["src"]], archived[KEYS + ["src"]])
    station_yaw = table.groupby(KEYS[:2])["yaw_deg"].apply(lambda yaw: tuple(sorted(yaw)))
    if len(station_yaw) != 200 or any(yaws != tuple(range(-180, 180, 10)) for yaws in station_yaw):
        raise ValueError("Incomplete 200 × 36 station sweep")
    previous = pd.read_csv(PREVIOUS_TX1, float_precision="round_trip")
    shared = compare(table[previous.columns], previous)
    directory.mkdir(exist_ok=False)
    report_path = directory / "STATION_SWEEP_TX1_REPORT.json"
    output = directory / "SWEEP_FEATURES_TX1.csv.gz"
    table.to_csv(output, index=False, compression={"method": "gzip", "mtime": 0})
    reread = pd.read_csv(output, float_precision="round_trip")
    round_trip = compare(reread, table)
    write(report_path, dict(
        status="PASS", question_id="N1N6-TX1-STATION-SWEEP-EXPORT", role="IMPLEMENTER",
        repository="myoungsunk/sionna-resimulation", branch="research/fg-v1-test-20261128",
        base_commit="066162e475a351682e7cfcd39d857692dc7cda62",
        governance_sha256={
            "COMMON_CONTRACT.md": "a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb",
            "ROLE_IMPLEMENTER.md": "2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da"},
        started_utc=begin, finished_utc=datetime.now(timezone.utc).isoformat(),
        wall_s=time.monotonic()-start, tx_port_index=1, anchor_tx_angle_deg=-45,
        shape=list(table.shape), station_count=200, yaw_count=36, columns=csv_order,
        geometry="BLOCK_C, anchor B at (10, 0, 2.65) m, robot z 0.45 m, mount 0 degrees",
        range_bias_m=b_old, heading_derivative_step_deg=.5, tap_at_nominal_yaw_held_fixed=True,
        numerical_check_absolute_tolerance=TOLERANCE, paired_pose_order_match=True,
        tx0_published_sha256=SWEEP_SHA, previous_tx1_calibration_features_sha256=PREVIOUS_SHA,
        source_pins={str(path): digest for path, digest in PINS.items()},
        previous_tx1_shared_columns_max_abs_delta=shared,
        csv_round_trip_max_abs_delta=max(round_trip.values()),
        inputs=source_reports, output_sha256=sha(output), script_sha256=sha(__file__),
        image_digest="sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f",
        runtime=dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__),
    ))
    print(report_path, output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(parser.parse_args().output)
