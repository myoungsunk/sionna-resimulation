"""Port-matched N1–N6 V1 replay using the original Snowball archives."""
import argparse
import copy
import hashlib
import inspect
import json
import pickle
import runpy
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

import run_n1_n6_v1 as v1
from extract_n1_n6_cir import FEATURE_SHA256, FREQUENCY_SHA256, MEASURED

BASE = Path("/run")
WORK = Path("/tx1")
ARCHIVE = BASE / "v1_h2_reference"
CALIBRATION = BASE / "v1_calibration"
REFERENCE = BASE / "v1_replay_reference"
LABEL_ROOT = Path("/donors")
TX_PORT = 1
SOURCE_SHA = "e2591ecb238917e656e2effe50b0cb92543be343e90aef460edcf7b859820ba3"
V1_SHA = "e145919f41ddf5e5c388a9f37f7e12c0a69e12b39e5cb3606d0e6d73964ffa30"
SWEEP_SHA = "2917a06c8317fa81f3729e90d4c65a077af14c73c56137c75777eea6d710c320"
SWEEP = {
    "center": (1440, "f4fd89a4ef246c1f1972f97a73d158ce324ee23702d10b4768cc83af895dbe8f",
               "835b6ccbe38975fb04fdc53b3a28ddfd06d00bb201eab4cbb74fdaaed5e73a3c"),
    "far4": (2016, "9c60c3009a054331274acf3d87c1fc811fc1827c7d2fb8d5ae475419c6801547",
             "c65f8ce6ba9f49921b4e73e207b1255087fa3ecc58ac76e4ec397ee4df2dabaf"),
    "mid4": (3744, "6fdfc3ee04930d16765dacdd24898b0d5a7a875765a5b31b917f63aa74ccfaa2",
             "16e5935f76360ceb1a603c4a8496f20c47c11a4cbadae5d43cd112214f77a5b9"),
}


def verify(path, digest):
    value = v1.sha(path)
    if value != digest:
        raise ValueError(f"Frozen SHA mismatch: {path} ({value})")
    return value


def extract_features(channel, port):
    source = BASE / "code/c2913abc9347_features.py"
    verify(source, FEATURE_SHA256)
    frequencies_path = BASE / "results/FREQUENCIES_HZ.npy"
    verify(frequencies_path, FREQUENCY_SHA256)
    extract = runpy.run_path(str(source))["extract"]
    frequencies = np.load(frequencies_path, allow_pickle=False)
    if channel.shape[1:] != (len(frequencies), 2, 2):
        raise ValueError(f"Unexpected channel dimensions: {channel.shape}")
    frames = []
    for start in range(0, len(channel), 64):
        result = extract(channel[start:start + 64, :, :, port], frequencies)
        frames.append(pd.DataFrame({key: result[key] for key in MEASURED}))
    frame = pd.concat(frames, ignore_index=True)
    if not frame["valid"].all() or not np.isfinite(frame.to_numpy(dtype=float)).all():
        raise ValueError("Invalid CIR feature in calibration inputs")
    return frame


def parity(actual, expected, label, tol=1e-9):
    a = np.asarray(actual, dtype=float)
    b = np.asarray(expected, dtype=float)
    np.testing.assert_allclose(a, b, atol=tol, rtol=0, err_msg=label)
    return float(np.max(np.abs(a - b)))


def features_parity(current, saved):
    keys = ["range_m", "s_fp", "tap"] + list(MEASURED[4:])
    columns = {"tap": "fp_tap"} if "tap" not in saved else {}
    return {
        name: parity(current[name], saved[columns.get(name, name)], name)
        for name in keys
    }


def native_tx1(model):
    # The frozen class already holds both bank and cap pairs.
    source = Path(inspect.getsourcefile(type(model)))
    verify(source, SOURCE_SHA)
    text = inspect.getsource(type(model))
    before = "self._cartesian_field(0,qt,gradient)"
    after = "self._cartesian_field(1,qt,gradient)"
    if text.count(before) != 1 or text.count("self._cartesian_field(ib,qr,gradient)") != 1:
        raise ValueError("Unexpected frozen FFD TX or RX selection")
    namespace = vars(inspect.getmodule(type(model))).copy()
    exec(compile(text.replace(before, after, 1), str(source), "exec"), namespace)
    result = copy.copy(model)
    result.__class__ = namespace[type(model).__name__]
    return result


def sweep_table():
    frozen = Path("/home/claude/m8cal/SWEEP_FEATURES.csv.gz")
    verify(frozen, SWEEP_SHA)
    old = pd.read_csv(frozen, float_precision="round_trip")
    key = ["x_eval", "y_eval", "yaw_deg"]
    if len(old) != 7200 or old.duplicated(key).any():
        raise ValueError("Unexpected frozen 200-station sweep coverage")
    frames, checks = [], {}
    for name, (count, channel_sha, pose_sha) in SWEEP.items():
        root = Path("/") / name / "results"
        channel_path = root / "H/BLOCKC_B/H_full.npy"
        pose_path = root / "poses/BLOCKC_B/rf_poses.json"
        verify(channel_path, channel_sha)
        verify(pose_path, pose_sha)
        channel = np.load(channel_path, mmap_mode="r", allow_pickle=False)
        geometry = pd.DataFrame(v1.read(pose_path)).rename(
            columns={"x": "x_eval", "y": "y_eval", "yaw_body_deg": "yaw_deg"})
        np.testing.assert_array_equal(geometry["pose_id"], np.arange(count))
        subset = old[old["src"] == name].set_index(key).loc[pd.MultiIndex.from_frame(geometry[key])]
        current = extract_features(channel, 0)
        errors = features_parity(current, subset)
        tx1 = extract_features(channel, TX_PORT)
        tx1[key] = geometry[key]
        tx1["e_r"] = tx1["range_m"] - (subset["range_m"] - subset["e_r"]).to_numpy()
        frames.append(tx1)
        checks[name] = dict(rows=count, full_sha256=channel_sha, pose_sha256=pose_sha,
                            tx0_feature_max_abs_delta=errors)
    sweep = pd.concat(frames, ignore_index=True)
    if sweep.duplicated(key).any():
        raise ValueError("Duplicate TX1 sweep pose")
    sweep = sweep.set_index(key).loc[pd.MultiIndex.from_frame(old[key])].reset_index()
    return sweep, checks


def swb_block(sweep_features):
    from rebuild_n1_n6_v1_swb import ARCHIVED_SWEEP_CALL, FARST_SHA256

    path = REFERENCE / "sw_block_farst.py"
    verify(path, FARST_SHA256)
    text = path.read_bytes()
    if text.count(b"FAR_STATION = True") != 1 or text.count(ARCHIVED_SWEEP_CALL) != 1:
        raise ValueError("Unexpected SWB source layout")
    text = text.replace(b"FAR_STATION = True", b"FAR_STATION = False", 1)
    text = text.replace(ARCHIVED_SWEEP_CALL, b"read_tx1_sweep()", 1)
    namespace = dict(__name__="fullco_tx1", read_tx1_sweep=lambda: pd.read_csv(sweep_features))
    exec(compile(text, str(path), "exec"), namespace)
    return SimpleNamespace(**namespace)


def calibrate():
    from rebuild_n1_n6_v1_cal import PINS, load_calibrator

    started = time.monotonic()
    directory = WORK / "cal_tx1"
    directory.mkdir()
    sweep, sweep_checks = sweep_table()
    feature_path = directory / "SWEEP_FEATURES.csv.gz"
    sweep.to_csv(feature_path, index=False, compression={"method": "gzip", "mtime": 0})
    block = swb_block(feature_path)
    coefficients, _ = block.build_station_coefs()
    if coefficients.shape != (40, 5, 19) or not np.isfinite(coefficients).all():
        raise ValueError("Invalid full-column-out SWB coefficients")
    table, residual, _ = block.column_out_table()
    bins = np.clip(np.searchsorted(block.EDG, block.RHO, side="right") - 1, 0, 2)
    simple = [dict(n=int(residual[bins == i].size), mean=float(residual[bins == i].mean()),
                   var=float(residual[bins == i].var())) for i in range(3)]
    coefficient_sha = hashlib.sha256(np.ascontiguousarray(
        np.concatenate((coefficients.real, coefficients.imag), axis=2)).tobytes()).hexdigest()
    variance_path = directory / "V0_BLOCK_RSS.json"
    v1.write(variance_path, dict(simple=simple, coefficient_sha256=coefficient_sha,
                                 c1a2c0_reproduced=table))
    source = CALIBRATION / "v1_common.py"
    verify(source, PINS["v1_common"])
    builder, _ = load_calibrator(source, feature_path, variance_path)
    g, rr, rs = builder()
    if not (np.isfinite([rr, rs]).all() and (np.array([rr, rs]) > 0).all()):
        raise ValueError("Invalid TX1 variance tables")
    model_path = directory / "CAL_V1_TX1.pkl"
    with model_path.open("xb") as output:
        pickle.dump((g, rr, rs), output)
    v1.write(directory / "CAL_TX1_REPORT.json", dict(
        status="PASS", tx_port_index=TX_PORT, inputs=sweep_checks,
        sweep_sha256=v1.sha(feature_path), coef_sha256=coefficient_sha,
        variance_sha256=v1.sha(variance_path), model_sha256=v1.sha(model_path),
        range_label="TX1 native ranging minus (original distance + B_OLD)",
        Rrr=rr, Rss=rs, wall_s=time.monotonic()-started,
    ))


def donor_tables(h2, tools):
    import common

    taps, ds1, hgb, _ = tools
    _, old_merged = h2.donor_tables(ARCHIVE, hgb)
    old_all = pd.read_csv(ARCHIVE / "OBSERVATION_FEATURES_LABELS.csv.gz", float_precision="round_trip")
    manifest = LABEL_ROOT / h2.OLD_MANIFEST_REL
    verify(manifest, h2.OLD_MANIFEST_SHA256)
    model0 = common.env()["model"]
    model1 = native_tx1(model0)
    rows, checks = [], {}
    for case in v1.read(manifest)["cases"]:
        name = case["id"]
        samples_path = LABEL_ROOT / case["samples_path"]
        verify(samples_path, h2.DONOR_SAMPLE_PINS[case["route"]])
        samples = pd.DataFrame(v1.read(samples_path))
        full_path = LABEL_ROOT / case["full_path"]
        verify(full_path, h2.DONOR_CHANNEL_PINS[name])
        full = np.load(full_path, mmap_mode="r", allow_pickle=False)
        old = old_all[(old_all.case == name) & (old_all.channel == "full")].reset_index(drop=True)
        np.testing.assert_array_equal(old["pose_id"], samples["pose_id"])
        if len(old) != case["rf_count"] or list(full.shape) != case["H_shape"] or len(full) != len(old):
            raise ValueError("Unexpected frozen H2 donor dimensions: " + name)
        measured0 = extract_features(full, 0)
        measured1 = extract_features(full, TX_PORT)
        measured0_errors = features_parity(measured0, old)
        geometry = old[["x_eval", "y_eval", "yaw_eval_rad"]].to_numpy()
        h0 = np.concatenate([model0.batch(g, case, gradient=False)[0]
                             for g in np.array_split(geometry, (len(geometry)+63)//64)])
        h1 = np.concatenate([model1.batch(g, case, gradient=False)[0]
                             for g in np.array_split(geometry, (len(geometry)+63)//64)])
        r_ref = old["range_m"] - old["e_r"]
        s_ref = old["s_fp"] - old["e_s"]
        r_error = parity(h0[:, 0], r_ref, name + " range label")
        np.testing.assert_array_equal(h1[:, 0], h0[:, 0])
        s_error = parity(h0[:, 1], s_ref, name + " native FFD polarization label")
        print(name, "TX0 native FFD polarization label max abs error", s_error, flush=True)
        frame = old[h2.KEY + h2.XY + ["channel", "yaw_eval_rad"]].copy()
        frame["e_r"] = measured1["range_m"] - r_ref
        frame["e_s"] = measured1["s_fp"] - h1[:, 1]
        for field in ("range_m", "s_fp", *hgb["EXIST"]):
            frame[field] = measured1[field]
        frame["fp_tap"] = measured1["tap"]
        offsets = h2.measure_taps(full[..., ::-1], taps, ds1)
        offset_delta = parity(offsets["s_fp_chk"], frame["s_fp"], name + " TX1 offsets")
        rows.append(pd.concat([frame, offsets.drop(columns="fp_rel_power")], axis=1))
        checks[name] = dict(rows=len(frame), full_sha256=h2.DONOR_CHANNEL_PINS[name],
                            sample_sha256=h2.DONOR_SAMPLE_PINS[case["route"]],
                            tx0_full_max_abs_delta=measured0_errors,
                            tx0_range_label_delta=r_error, tx0_polarization_label_delta=s_error,
                            polarization_label="native_FFD", tx1_offset_s_delta=offset_delta)
    power = pd.concat(rows, ignore_index=True)
    if len(power) != 9519 or power.duplicated(h2.KEY).any():
        raise ValueError("Unexpected TX1 Full donor row coverage")
    # Reuse the original CSV conversion for HGB. Power keeps round-trip floats.
    path = WORK / "H2_TX1_DONOR_FEATURES.csv.gz"
    power.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
    fit = pd.read_csv(path).merge(old_merged[h2.KEY + ["t_s"]], how="left", on=h2.KEY, validate="one_to_one")
    v1.write(WORK / "H2_TX1_DONORS_REPORT.json", dict(
        status="PASS", tx_port_index=TX_PORT, donor_rows=len(power), target_labels_used=False,
        donor_table_sha256=v1.sha(path), donor_manifest_sha256=h2.OLD_MANIFEST_SHA256, cases=checks))
    return power, fit


def prepare_h2():
    import prepare_n1_n6_h2 as h2

    started = time.monotonic()
    tools = h2.load_archive(ARCHIVE)
    power, fit = donor_tables(h2, tools)
    measure_taps = h2.measure_taps
    h2.measure_taps = lambda channel, taps, ds1: measure_taps(channel[..., ::-1], taps, ds1)
    metadata = dict(adapter_sha256=v1.sha(h2.__file__),
                    archive_sha256={**h2.ARCHIVE_PINS, h2.DONOR_OFFSETS_NAME: h2.DONOR_OFFSETS_SHA256},
                    runtime=h2.runtime(), tx_port_index=TX_PORT,
                    matched_donor_report_sha256=v1.sha(WORK / "H2_TX1_DONORS_REPORT.json"))
    args = SimpleNamespace(started=started, parity_report=ARCHIVE / "H2_PARITY_attempt02.json",
                           results=BASE / "results", features_dir=WORK / "cir_tx1", output_dir=WORK / "h2_tx1")
    h2.prepare(args, tools, power, fit, metadata)


def replay(workers):
    from rebuild_n1_n6_v1_swb import swap_env

    original_setup = v1.setup

    def setup(args):
        original_setup(SimpleNamespace(root=BASE, reference=REFERENCE))
        baseline = v1.read(BASE / "v1_preflight_banks.json")
        if baseline["status"] != "PASS" or baseline["checked"] != 30 or baseline["provenance"] != v1.OUTPUT["provenance"]:
            raise ValueError("Original V1 reference preflight mismatch")
        cal = WORK / "cal_tx1"
        rr_report = v1.read(cal / "CAL_TX1_REPORT.json")
        verify(cal / "SWEEP_FEATURES.csv.gz", rr_report["sweep_sha256"])
        verify(cal / "V0_BLOCK_RSS.json", rr_report["variance_sha256"])
        model_path = cal / "CAL_V1_TX1.pkl"
        verify(model_path, rr_report["model_sha256"])
        with model_path.open("rb") as stream:
            g, rr, rs = pickle.load(stream)
        h2_report_path = WORK / "h2_tx1/H2_PACKET_REPORT.json"
        h2_report = v1.read(h2_report_path)
        if h2_report["status"] != "PASS" or h2_report["tx_port_index"] != TX_PORT or h2_report["target_labels_used"]:
            raise ValueError("Unexpected TX1 H2 provenance")
        for name, entry in h2_report["cases"].items():
            verify(WORK / "h2_tx1" / (name + ".npz"), entry["sha256"])
        env = v1.OUTPUT["env"]
        tx1_model = native_tx1(env["model"])
        env = dict(env, model=tx1_model)
        block = swb_block(cal / "SWEEP_FEATURES.csv.gz")
        coeff, _ = block.build_station_coefs()
        sha = hashlib.sha256(np.ascontiguousarray(np.concatenate((coeff.real, coeff.imag), axis=2)).tobytes()).hexdigest()
        if sha != rr_report["coef_sha256"]:
            raise ValueError("TX1 SWB coefficient checksum mismatch between stages")
        args_test = dict(anchor=[10., 0., 2.65], robot_z_m=.45, mount_deg=0.)
        sample = np.array([[1.2, -.3, 0., 0.], [5.25, 0., .1, 0.], [9.8, .2, 1., 0.]])
        tx0, jac0 = v1.OUTPUT["env"]["model"].batch(sample, args_test)
        tx1, jac1 = tx1_model.batch(sample, args_test)
        np.testing.assert_array_equal(tx0[:, 0], tx1[:, 0])
        np.testing.assert_array_equal(jac0[:, 0], jac1[:, 0])
        if not np.isfinite([tx0, tx1]).all() or not np.isfinite(jac1).all() or np.array_equal(tx0[:, 1], tx1[:, 1]):
            raise ValueError("Native TX1 FFD polarization check failed")
        v1.OUTPUT.update(g=g, rr=np.asarray(rr), rs=np.asarray(rs), env=env,
                         env_swb=swap_env(env, block.SWB()),
                         provenance=dict(tx_port_index=TX_PORT, tx_angle_deg=-45,
                                         original_preflight_sha256=v1.sha(BASE / "v1_preflight_banks.json"),
                                         original=baseline["provenance"], adapter_sha256=v1.sha(__file__),
                                         native_ffd_source_sha256=SOURCE_SHA,
                                         native_test_max_polarization_delta=float(np.max(np.abs(tx0[:, 1]-tx1[:, 1]))),
                                         tx1_cal_report_sha256=v1.sha(cal / "CAL_TX1_REPORT.json"),
                                         tx1_h2_report_sha256=v1.sha(h2_report_path)))

    args = SimpleNamespace(root=WORK / "replay_inputs", reference=REFERENCE,
                           preflight=WORK / "V1_TX1_PREFLIGHT.json", h2=WORK / "h2_tx1",
                           output=WORK / "v1_tx1", workers=workers)
    verify(v1.__file__, V1_SHA)
    for path, target in (("cir_features", WORK / "cir_tx1"), ("v1_controls", BASE / "v1_controls"),
                         ("CIR_PASS.json", WORK / "CIR_PARITY.json")):
        args.root.mkdir(exist_ok=True)
        (args.root / path).symlink_to(target)
    setup(args)
    v1.write(args.preflight, dict(status="PASS", provenance=v1.OUTPUT["provenance"],
                                  checks=["archived preflight hashes", "TX1 SWB coefficients",
                                          "TX1 H2 packet hashes", "TX1 FFD unchanged range and range Jacobian"]))
    # execute() verifies the receipt and runs the original worker/evaluator.
    v1.setup = lambda _: None
    v1.execute(args)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["calibrate", "h2", "replay"])
    parser.add_argument("--workers", type=int, default=48)
    arg = parser.parse_args()
    if arg.action == "calibrate":
        calibrate()
    elif arg.action == "h2":
        prepare_h2()
    else:
        replay(arg.workers)

