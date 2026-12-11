"""Normalize the pinned F6 short-route captures for measured EKF replay."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, contextmanager
import csv
from datetime import datetime, timezone
from functools import partial
import hashlib
import json
import math
import os
from pathlib import Path
import pickle
import re
import sqlite3
import struct
import sys

import numpy as np
import pandas as pd

SHORT_COMMIT = "93106b2f8a668c1ad2c23610fb78ccee008d9b8f"
BC2_COMMIT = "b2438d92d12e396defb014817c4ec099623e49ab"
ANALYSIS_COMMIT = "046f949b6ab5a874afef00f70b464bb6c9e2a5b2"
REPORT_NAME = "short_routes_export_report.json"
ROUTES = {
    "S1_R18": (2049463118, "020804", 1522, 15, 15),
    "S2_R18": (3998340397, "022913", 448, 7, 55),
    "A1_R19B": (3320719312, "032526", 1075, 10, 10),
    "A2_R19B": (1032806408, "034916", 545, 6, 10),
    "A2_R20": (2536951746, "041524", 965, 9, 10),
    "C2S_R20": (2946644877, "044823", 971, 12, 64),
}
PIN_KEYS = ("bag", "tag", "anchor", "lidar", "rf_odom", "meta", "time", "clock")
ROUTE_PINS = {
    "S1_R18": (
        "e4c90e8e4e369957b1d3eb9f4d37620b82b20a6acc31af36a41eecf2e203ff76",
        "4a23b4740d65735b959ff58b3cdb64aacbc0cbe99f1edd37b77ed27f7ddcd409",
        "9ef3565624563b6190839bef27a0d422ef0d74017aeaf1537dd5c08afc979dc8",
        "36ff3ed3b4475cabfbc9227193bc717e410345ac3ae8c485a1398508033a5a28",
        "4507a919718bd86e23211f946f5d5c23ea769a34d56b9fd50243e53f6b0c0fab",
        "373155b24240a8fbf6611fd634ef72116dc3d72f",
        "8e4711f30b230eb97c22e582a87a60d3ffcb70bf",
        "221e85ab2199f78ffe177367558e40405b984230",
    ),
    "S2_R18": (
        "922da519d84ce07cf98dacf7b4af1c66bb4e4af81cfe9b034e4f54a8c6ee7e83",
        "4ab2ab06b083655d322bbfc4e30b5be9333f6d95a0414a57755af37328bd8df6",
        "7d78fe7989abe2beb4d611dfc00af218567970f7395fbf130365ad54b64da621",
        "633f3c7585612649e7928d123c740043532345e1345dfd97c2a0bd5f8339fd55",
        "77f111f1e4556c19ffa15cd454dcbde72388f7041aa20a879f01d0d9f824c024",
        "15a90b60095476a5323b06e1123321c01ae2ebf7",
        "0deb9710702081b644c6036a55cbdf4c8f7fb745",
        "4e6d7a81dbcb19a4bbf8d13bba3ea0b31b839662",
    ),
    "A1_R19B": (
        "7177e8394ef903fe66641f076977299c912b87a3cfa2dd5eecb07096e9a499cf",
        "ed06b5e8a40a0aa37cbc63bba7e5a2114e1d8745e334155baea9a1d553eca75c",
        "1ba53c51c74c200d988c66b73fbe56d9473825d9a942bd0078fb5adcf78b1184",
        "d28949ff02bf5aad4268a0d8c273c521f040baed6fb1b43e2d83ceaec6ba4964",
        "5c71a8f7efbd660ece329dc7d3230b5f0f722d2876c16421f4bfbf99f7a9db42",
        "eada594ba1ea78d059dc1784804b11c14e75e54f",
        "6353291d135d1147881ed6b62348c55a33b49fc6",
        "cebfd7ce77c7c751814db08aae9f5fcd57125764",
    ),
    "A2_R19B": (
        "38cb1fe7104f074245bef84fd7593e44f82464ae13f7f98e07e0ab40b127928c",
        "9eea1baf90301a2da696a894d3ae2abef63a5ae70eb511fe502fa52a6b0f7901",
        "ad48ede40b6b5a01c66e2c8bf6f3f2e85d7c4bd30e781dbdc003174f31df81b4",
        "702de3ae34d88ab5aa4ce583895263054d63fafb1792e37dc9e60a90c6814887",
        "f4ef6766d9a736b919bebad33eaf564b0a04b35d0f1c67fa5ce5584d1ed9ec3e",
        "0fd84f5e79f6db9e7eb9c6366c376ec367c8deb9",
        "874f938dd90e92acdf39de97c7cd905cec5bc34f",
        "537d4a00a462e3e45c9ed6f7c6b4d3eab98019a3",
    ),
    "A2_R20": (
        "6375cf429a8c803616d131efda9e0efdd02640f943cfe9e5164637445d3feb92",
        "de97ad113cf562697b119a0c969a9817ee757ac7f06267a65c4aaf847c38ac7c",
        "43ef6ff6347a17797bc48b3e7a0b297d845c154f8ef552fb6efa5489efe94da3",
        "0403e761155d398266a3fbe2722b6eca02e730afc1e00dc568c6aa16f1698790",
        "7608fa76ea9a3488889d54e4e988523e40dcbf68889e320ef62cfe7c9c476b2e",
        "decd2821122bfb34677d210837eed2c93da7ae3e",
        "2a4f32aa573feb75bbf72b0230e8649f6508987d",
        "eaae3ac95506613df6b93e0e29d34c1e7e57e1ef",
    ),
    "C2S_R20": (
        "e6338b9f0b1e31cefbe039377cd83cdf298dc3feb52a7e91abf768c24f444e2b",
        "63744fcaeba5f6c86901f83f02f6c89f9c57362ca121973b5a6d16e8ba9f4254",
        "a85e601bc6568d6bc6a6036744c160493036c23d87a3f97d86c48948e96dab9e",
        "052dd2dacd415d30e9d8ab6573eaccbb6ca82a970e32eec7284b98af643de8b2",
        "e58a5392442c577758a41ff7e426daeeb53d9c0cc3761b63a615eda92136fd18",
        "161094dfccda2f5973c230a1ba3c4036aa77b739",
        "becb90c2b1f94314ae6e871ba644d1dd3907022c",
        "3892ccf72494fbcff7256917fbffe215598ffcbc",
    ),
}
P01_PINS = {
    "S1_R18": "e654886861d3ebc9ef4cae168df85e2f776dda33b7b741a7cc622dae9b1529e5",
    "S2_R18": "833c3d0dcfc93d3223928e2ac7ee05a102205560a030ad8c72fac8ad8f6e3e5f",
    "A1_R19B": "d9e52e5f118255b2cd0352e99fad60fa2559d965aa880ebc1573f07b19cce585",
    "A2_R19B": "70249174222a694323e59fd36737ee77e085f3da707a5ebaf4c9e7b4fd36de67",
    "A2_R20": "69493891b0f0cc2d30443490d8df07e0100fd937b4fdbdb70907631051152a50",
    "C2S_R20": "3f0bfd587b5baf0aa633a2257d3a63d46c37f0bcb3469a5854f592fd3d04a984",
}
COMPLETION_PINS = {
    "A1_R19B": "75abe26679aff61c5f85b6adcdfba5680de82ba4",
    "A2_R19B": "b52b32341526114e6a7a8ef415e8f7fe5b13bac8",
    "A2_R20": "ce2a01c04f308ce83d611f1ac171be4e22a88cb3",
    "C2S_R20": "36f662d526ac5219da19d5c8d324ae19fb0bb1ac",
    "S1_R18": "d7e9cc0da635761f1cfe79526119bcc016643a2c",
    "S2_R18": "29dcf3eb537e75af1b5b1f0f422e0e7089edfda2",
}
LOGICAL_PAIRS_PINS = {
    "A1_R19B": "25209293c4c9e5f3e250043d4632c29c47468017",
    "A2_R19B": "fcd04410b77532d25684667643c7b920941a9f31",
    "A2_R20": "bf99d13ec5f6f0747ae64d746dd0b3dcc15f7b3f",
    "C2S_R20": "909a8da735dc5a432a832c493123c8190b507995",
    "S1_R18": "8442f7e36418f0cc10995015b6f3017a2aeda9db",
    "S2_R18": "0be5845238f3d0629b512f513bcfe2398e794c4c",
}
RF_PARSER_PIN = "26d7aa98acce20290c3812cf0afa62dc9b27ee34"
BC2_RF_INPUTS = {
    "B": {
        "session": 207603670,
        "tags": (
            ("route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5",
             "6b010476f7c9e9c3fa06f453a5d69ef2d7343d1cc74d1d52ac4f5655d4e94b12"),
            ("route_001.piece_0002/tag_raw.rfb5",
             "1f186f99aba5f09e742b0ef00c39d794f1d9dfdc68ead931437ad1008ee38561"),
        ),
        "anchor": ("serial_20261210T171518Z.bin",
                   "5bfb536f8809428437b2e7fd62f94fad34d9fede836bdfe1d8a0d29dfd6e0971"),
        "timing": "a36b07b25d24e27a99bd8e5df9685935b9bd2efe",
        "published": "6f0b90314e18dd0f3e3868e5047280d5a5f69f89",
    },
    "C2": {
        "session": 1489517081,
        "tags": (
            ("route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5",
             "847238ff03ca36b8027dcc35d0f7a43e9a51d067168134665c23654b35fe5c14"),
        ),
        "anchor": ("serial_20261210T175121Z.bin",
                   "d58dfef79fd23ed0c5e8b09a1c540d184b287a733cf9388b77b91c5b10efebc5"),
        "timing": "e90f886b5ac863fadd771ede8dfa0f26b2cfda17",
        "published": "61ea732b87f8a02e4b26baa9fafacb9c241ef286",
    },
}
TOPICS = {
    "/imu": "sensor_msgs/msg/Imu",
    "/odom": "nav_msgs/msg/Odometry",
    "/scan": "sensor_msgs/msg/LaserScan",
    "/cmd_vel": "geometry_msgs/msg/TwistStamped",
}


def file_sha256(path):
    with path.open("rb") as handle:
        digest = hashlib.sha256()
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(path, expected):
    """Verify against the pinned LFS payload SHA-256 or Git blob SHA-1."""
    with path.open("rb") as handle:
        prefix = handle.read(100)
    if prefix.startswith(b"version https://git-lfs.github.com/spec/v1"):
        raise ValueError(f"Git LFS object has not been hydrated: {path}")
    actual = file_sha256(path)
    if len(expected) == 40:
        data = path.read_bytes()
        blob = lambda buf: hashlib.sha1(f"blob {len(buf)}\0".encode() + buf).hexdigest()
        got = blob(data)
        if got != expected:
            got = blob(data.replace(b"\r\n", b"\n"))
    else:
        got = actual
    if got != expected:
        raise ValueError(f"Pinned input mismatch: {path} (actual {got}, expected {expected})")
    return actual


@contextmanager
def legacy_modules(bc2_root, bc2_raw_root, analysis_root):
    """Import the frozen parsers and pure map-ICP primitives without running their CLIs."""
    sys_path = sys.path[:]
    names = ("load", "mapicp", "bagread", "rfb5")
    saved = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    saved_root = os.environ.get("BC2_ROOT")
    saved_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(analysis_root), str(bc2_root / "ekf_export"), str(bc2_raw_root / "ekf_export")]
    os.environ["BC2_ROOT"] = str(bc2_root)
    try:
        import bagread
        import mapicp
        import rfb5
        from load import LASER_X

        for module, path in (
            (bagread, bc2_root / "ekf_export/bagread.py"),
            (rfb5, bc2_raw_root / "ekf_export/rfb5.py"),
            (mapicp, analysis_root / "mapicp.py"),
            (sys.modules["load"], analysis_root / "load.py"),
        ):
            if Path(module.__file__).resolve() != path:
                raise ValueError(f"Unexpected source for {module.__name__}: {module.__file__}")
        yield bagread, rfb5, mapicp, float(LASER_X)
    finally:
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(saved)
        sys.path[:] = sys_path
        sys.dont_write_bytecode = saved_bytecode
        if saved_root is None:
            del os.environ["BC2_ROOT"]
        else:
            os.environ["BC2_ROOT"] = saved_root


def route_paths(short_root, route, session, anchor_time):
    run = short_root / route
    collection = run / "F6_execute_E1/collection"
    capture = collection / "capture"
    stream = capture / "rf_stream/route_001"
    tag = stream / f"route_{session}/point_0001/attempt_01/tag_raw.rfb5"
    return {
        "bag": collection / "rosbag/rosbag_0.db3",
        "tag": tag,
        "anchor": run / f"labpc/serial_20261211T{anchor_time}Z.bin",
        "lidar": capture / "lidar_estimate.jsonl",
        "rf_odom": capture / "rf_odom.jsonl",
        "meta": collection / "rosbag/metadata.yaml",
        "time": stream / "uwb_times.csv",
        "clock": stream / "clock_fit.json",
        "p01": capture / "scans/P001.npz",
        "completion": capture / "route_completion.json",
        "logical_pairs": tag.with_name("logical_pairs.json"),
    }


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def json_rows(path):
    with path.open(encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def read_clock(path, time_path, expected_rows):
    clock = json_file(path)
    wall = int(clock["wall_minus_mono_ns"])
    slope = float(clock["slope_ns_per_us"])
    intercept = float(clock["intercept_mono_ns"])
    with time_path.open(encoding="utf-8-sig", newline="") as handle:
        times = list(csv.DictReader(handle))
    if len(times) != expected_rows:
        raise ValueError(f"RF timing row count mismatch: {len(times)} != {expected_rows}")
    if {(row["point"], row["attempt"]) for row in times} != {("1", "1")}:
        raise ValueError("RF timing identities do not match point 1, attempt 1")
    keys = [int(r["txn"]) for r in times]
    if len(set(keys)) != len(keys):
        raise ValueError("Repeated txn in a single RF timing stream")
    mono = np.array([int(r["t_begin_mono_ns"]) for r in times], dtype=np.int64)
    wall_seen = np.array([int(r["t_begin_wall_ns"]) for r in times], dtype=np.int64)
    begin = np.array([int(r["begin_us"]) for r in times], dtype=np.int64)
    if not np.isfinite([slope, intercept]).all() or slope <= 0 or (np.diff(mono) <= 0).any():
        raise ValueError("Invalid clock model or nonmonotonic RF times")
    wall_error = int(np.max(np.abs((wall_seen - mono) - wall)))
    tag_fit_error = float(np.max(np.abs(mono - (slope * begin + intercept))))
    if wall_error > 100 or tag_fit_error > 100:
        raise ValueError(f"RF clock conversion mismatch: wall {wall_error} ns, tag {tag_fit_error} ns")
    acceptance_fields = (
        "residual_abs_max_le_2ms", "uncertainty_max_le_5ms", "no_wall_step_gt_5ms",
    )
    acceptance = clock["acceptance"]
    accepted = all(acceptance.get(key) is True for key in acceptance_fields)
    audit = {
        "wall_minus_mono_ns": wall, "slope_ns_per_us": slope, "intercept_mono_ns": intercept,
        "max_wall_conversion_error_ns": wall_error, "max_tag_conversion_error_ns": tag_fit_error,
        "clock_gate_pass": accepted, "capture_acceptance": acceptance,
        "residual_abs_max_ns": clock.get("residual_abs_max_ns"),
        "residual_abs_max_ms": float(clock["residual_abs_max_ns"]) * 1e-6,
        "uncertainty_ns_max": clock.get("uncertainty_ns_max"),
    }
    return wall, dict(zip(keys, times)), audit


def rfb5_results(parser, path, session, tag, *, allow_repeated=False):
    results = {}
    for record, _ in parser.records(path):
        if record.get("event") != "RESULT":
            continue
        if tag:
            if record.get("role") != "tag":
                continue
            recorded_session = record.get("session")
            if recorded_session is not None and int(recorded_session) != session:
                raise ValueError(f"Tag session mismatch: {path}")
        elif record.get("session") is None or int(record["session"]) != session:
            continue
        txn = int(record["txn"])
        if txn in results and not allow_repeated:
            raise ValueError(f"Repeated txn {txn} in {path}")
        results[txn] = record
    if not results:
        raise ValueError(f"No matching RESULT records: {path}")
    return results


def powers(record):
    values = {k: {"A": [], "B": []} for k in ("fp_dbm", "fp_dbm_uncorrected", "rx_dbm")}
    poll = None
    for item in record.get("rx") or []:
        kind = item.get("type") or ""
        port = kind[:1]
        if kind == "POLL":
            poll = item.get("fp_dbm")
        elif port in ("A", "B") and item.get("received"):
            for key, ports in values.items():
                value = item.get(key)
                if value is not None and math.isfinite(float(value)):
                    ports[port].append(10 ** (float(value) / 10))
    return values, poll


def rf_table(times, tag, anchor, session, clock_ok):
    """Use the original B/C2 power average in mW before dBm or s conversion."""
    rows = []
    db = lambda m: round(10 * math.log10(m), 3) if m is not None else None
    for txn in sorted(tag.keys() | anchor.keys()):
        o, a, tr = tag.get(txn, {}), anchor.get(txn, {}), times.get(txn, {})
        values, poll = powers(o)
        pp = values["fp_dbm"]
        means = {k: {p: sum(v) / len(v) if v else None for p, v in ports.items()}
                 for k, ports in values.items()}
        pa, pb = means["fp_dbm"].values()
        complete = pa is not None and pb is not None
        s = round((pa - pb) / (pa + pb), 5) if complete else None
        mono = int(tr["t_begin_mono_ns"]) if tr else None
        if tr and o:
            for key in ("begin_us", "pair_leg", "probe_sequence"):
                if o.get(key) is not None and str(o[key]) != str(tr[key]):
                    raise ValueError(f"Tag/timing {key} mismatch for txn {txn}")
        row = {
            "txn": txn, "session": session, "ok": o.get("ok"),
            "failure": o.get("failure"), "pair_leg": o.get("pair_leg"),
            "probe_sequence": o.get("probe_sequence"), "begin_us": o.get("begin_us"),
            "t_begin_mono_ns": mono, "t_begin_wall_ns": int(tr["t_begin_wall_ns"]) if tr else None,
            "t": mono / 1e9 if tr else None, "n_A": len(pp["A"]), "n_B": len(pp["B"]),
            "fp_A_dbm": db(pa), "fp_B_dbm": db(pb),
            "fp_A_dbm_uncorrected": db(means["fp_dbm_uncorrected"]["A"]),
            "fp_B_dbm_uncorrected": db(means["fp_dbm_uncorrected"]["B"]),
            "rx_A_dbm": db(means["rx_dbm"]["A"]), "rx_B_dbm": db(means["rx_dbm"]["B"]),
            "s": s, "D_db": db(pa / pb) if complete else None,
            "P_dbm": db((pa + pb) / 2) if complete else None, "poll_fp_dbm": poll,
            "anchor_ok": a.get("ok"), "anchor_failure": a.get("failure"),
            "anchor_range_direct_m": a.get("range_direct_m"),
            "has_tag": txn in tag, "has_anchor": txn in anchor, "has_time": txn in times,
            "rf_time_usable": txn in tag and txn in times,
            "clock_gate_pass": clock_ok,
        }
        for field in ("range_direct_m", "range_direct_ci3_m", "range_a_direct_m", "range_b_direct_m",
                      "range_ci_inst_m", "range_ci3_m", "anchor_fp_dbm", "anchor_rx_dbm"):
            row[field] = o.get(field)
        rows.append(row)
    return rows


def rf_quality(rows):
    def finite(value):
        return value is not None and math.isfinite(value)

    n_txn = len(rows)
    usable = [row for row in rows if row["ok"] is True and finite(row["t"])]
    n_s = sum(finite(row["s"]) for row in usable)
    n_leg_a = sum(row["pair_leg"] == "A" and finite(row["range_direct_m"])
                  and 0.5 < row["range_direct_m"] < 15. for row in usable)
    return {
        "n_txn": n_txn, "n_usable_timed_tag": len(usable),
        "n_valid_s": n_s, "valid_s_fraction": n_s / n_txn if n_txn else None,
        "n_valid_leg_a": n_leg_a, "valid_leg_a_fraction": n_leg_a / n_txn if n_txn else None,
        "fraction_denominator": "all exported transaction IDs (Tag or Anchor union)",
    }


def bc2_rf_parity(bc2_raw_root, parser, gate):
    """Use the shared short-route parser on both published transaction streams."""
    tol = gate["tolerance"]
    for run, contract in BC2_RF_INPUTS.items():
        row = gate["rows"][run] = {"passed": False}
        try:
            stream = bc2_raw_root / run / "collection/capture/rf_stream"
            timing = stream / "route_001/uwb_times.csv"
            tags = [(stream / tag, pin) for tag, pin in contract["tags"]]
            anchor = bc2_raw_root / "labpc" / contract["anchor"][0]
            published = bc2_raw_root / "ekf_export" / f"rf_txn_{run}.csv"
            inputs = [(timing, contract["timing"]), (anchor, contract["anchor"][1]),
                      (published, contract["published"]), *tags]
            row["input_sha256"] = {str(path): verify(path, pin) for path, pin in inputs}
            with timing.open(encoding="utf-8-sig", newline="") as handle:
                times = {int(record["txn"]): record for record in csv.DictReader(handle)}
            session = contract["session"]
            tag = {}
            for path, _ in tags:
                tag.update(rfb5_results(parser, path, session, True, allow_repeated=True))
            source = rfb5_results(parser, anchor, session, False, allow_repeated=True)
            observed = pd.DataFrame(rf_table(times, tag, source, session, True)).set_index("txn")
            expected = pd.read_csv(published, float_precision="round_trip").set_index("txn")
            if not np.array_equal(observed.index, expected.index):
                raise ValueError("Published and reconstructed transaction IDs differ")
            row["n_txn"] = len(observed)
            row["metrics"] = {}
            for field in ("s", "range_direct_m", "fp_A_dbm", "fp_B_dbm",
                          "fp_A_dbm_uncorrected", "fp_B_dbm_uncorrected"):
                act, ref = observed[field].to_numpy(float), expected[field].to_numpy(float)
                finite_act, finite_ref = np.isfinite(act), np.isfinite(ref)
                joint = finite_act & finite_ref
                mismatches = int(np.count_nonzero(finite_act != finite_ref))
                error = float(np.max(np.abs(act[joint] - ref[joint]))) if joint.any() else None
                row["metrics"][field] = dict(max_abs=error, n_compared=int(joint.sum()),
                                             n_missing_mismatch=mismatches)
            for field in ("ok", "anchor_ok", "pair_leg"):
                act = observed[field].where(observed[field].notna(), "").tolist()
                ref = expected[field].where(expected[field].notna(), "").tolist()
                if act != ref:
                    raise ValueError(f"Published and reconstructed {field} values differ")
            row["passed"] = all(m["n_missing_mismatch"] == 0 and m["max_abs"] is not None and m["max_abs"] < tol
                                for m in row["metrics"].values())
            if not row["passed"]:
                row["error"] = "Published RF values or missingness differ"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            row["error"] = str(exc)
    gate["passed"] = all(row["passed"] for row in gate["rows"].values())


def scan_record(data, bagread):
    stamp, frame, offset = bagread._hdr(data)
    offset = bagread._al(offset, 4)
    amin, _, ainc, *_ = struct.unpack_from("<7f", data, offset)
    n, = struct.unpack_from("<I", data, offset + 28)
    ranges = np.frombuffer(data, dtype="<f4", count=n, offset=offset + 32).astype(float)
    return stamp, frame, amin, ainc, ranges


def twist_record(data, bagread):
    stamp, _, offset = bagread._hdr(data)
    return stamp, struct.unpack_from("<6d", data, bagread._al(offset))


def read_bag(path, metadata, bagread):
    records = {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA query_only = ON")
        tid = {
            name: (topic_id, typename, serialization)
            for topic_id, name, typename, serialization in db.execute(
                "SELECT id, name, type, serialization_format FROM topics"
            )
        }
        for name, kind in TOPICS.items():
            if name not in tid or tid[name][1:] != (kind, "cdr"):
                raise ValueError(f"Missing or unsupported ROS topic {name}: {path}")
        decoders = {
            "/imu": bagread.imu, "/odom": bagread.odom,
            "/scan": lambda buf: scan_record(buf, bagread),
            "/cmd_vel": lambda buf: twist_record(buf, bagread),
        }
        for name, decoder in decoders.items():
            messages = db.execute(
                "SELECT timestamp, data FROM messages WHERE topic_id = ? ORDER BY timestamp, id",
                (tid[name][0],),
            )
            records[name] = [(arrival, decoder(bytes(data))) for arrival, data in messages]
            if not records[name]:
                raise ValueError(f"Empty ROS topic {name}: {path}")
    text = metadata.read_text(encoding="utf-8-sig")
    yaml_counts = dict(re.findall(
        r"^\s+name:\s+(/\S+)\s*\n(?:[^\n]*\n){3}\s*message_count:\s+(\d+)\s*$",
        text, flags=re.M,
    ))
    counts = {name: len(values) for name, values in records.items()}
    if any(int(yaml_counts.get(name, -1)) != count for name, count in counts.items()):
        raise ValueError(f"Bag/metadata topic counts differ: {counts} vs. {yaml_counts}")
    return records


def control_table(records, wall):
    imu = {m["stamp_ns"]: m for _, m in records["/imu"]}
    odom = {m["stamp_ns"]: m for _, m in records["/odom"]}
    if len(imu) != len(records["/imu"]) or len(odom) != len(records["/odom"]):
        raise ValueError("Duplicate /imu or /odom header stamps")
    imu_stamps = np.array(sorted(imu), dtype=np.int64)
    stamps = np.array(sorted(odom), dtype=np.int64)
    supported = stamps[(stamps >= imu_stamps[0]) & (stamps <= imu_stamps[-1])]
    if len(supported) < 2:
        raise ValueError("Insufficient /imu–/odom timestamp overlap")
    offsets = supported - wall
    t = offsets / 1e9
    pos = np.array([odom[k]["p"][:2] for k in supported])
    speed = np.array([odom[k]["v"][0] for k in supported])
    wz = np.interp(offsets, imu_stamps - wall, [imu[k]["w"][2] for k in imu_stamps])
    right = np.searchsorted(imu_stamps, supported)
    left = np.where(imu_stamps[right] == supported, right, np.maximum(right - 1, 0))
    nearest = np.minimum(supported - imu_stamps[left], imu_stamps[right] - supported)
    if not np.isfinite(np.r_[pos.ravel(), speed, wz]).all():
        raise ValueError("Nonfinite IMU or odometry controls")
    ds = np.r_[0., np.linalg.norm(np.diff(pos, axis=0), axis=1)] * np.sign(np.r_[0., speed[1:] + speed[:-1]] + 1e-12)
    # Legacy standstill rule in the same wall receipt clock as /cmd_vel.
    ta = np.array([arr for arr, (_, v) in records["/cmd_vel"] if abs(v[0]) > 1e-4 or abs(v[5]) > 1e-4],
                  dtype=np.int64)
    odom_arrival = {m["stamp_ns"]: arrival for arrival, m in records["/odom"]}
    receipt_ns = np.array([odom_arrival[k] for k in supported], dtype=np.int64)
    near = np.zeros(len(supported), dtype=bool)
    if len(ta):
        slot = np.searchsorted(ta, receipt_ns)
        for index in (slot - 1, slot):
            ok = (index >= 0) & (index < len(ta))
            near[ok] |= np.abs(ta[index[ok]] - receipt_ns[ok]) < 500_000_000
    radius = int(.5 / .049)
    moved = np.convolve(np.abs(ds) > 1e-6, np.ones(2 * radius + 1), mode="full")[radius:radius + len(ds)] > 0
    result = pd.DataFrame({
        "t": t, "stamp_ns": supported, "wz": wz, "ds": ds, "still": ~near & ~moved,
        "odom_x": pos[:, 0], "odom_y": pos[:, 1], "odom_vx": speed,
    })
    exact = int((left == right).sum())
    audit = {
        "shared_header_stamps": exact, "unmatched_imu": len(imu) - exact,
        "unmatched_odom": len(odom) - exact, "median_control_dt_s": float(np.median(np.diff(t))),
        "interpolated_gyro_rows": len(supported) - exact, "odom_outside_imu_support": len(stamps) - len(supported),
        "gyro_interpolation": "linear /imu wz at each odom header stamp without extrapolation",
        "max_nearest_imu_header_offset_ns": int(nearest.max()),
        "max_imu_interpolation_bracket_ns": int((imu_stamps[right] - imu_stamps[left]).max()),
        "still_rows": int(result["still"].sum()), "start_mono_s": float(t[0]), "end_mono_s": float(t[-1]),
    }
    return result, audit


def position_series(path, time_key, value_key, valid=lambda row: True):
    series = {}
    for row in json_rows(path):
        if valid(row):
            t, state = float(row[time_key]), np.array(row[value_key], dtype=float)
            if state.shape != (3,) or not np.isfinite(np.r_[t, state]).all():
                raise ValueError(f"Invalid pose row in {path}")
            series.setdefault(t, state)
    if len(series) < 2:
        raise ValueError(f"Insufficient pose samples: {path}")
    times = np.array(sorted(series))
    states = np.array([series[t] for t in times])
    states[:, 2] = np.unwrap(states[:, 2])
    return times, states


def rotate_xy(xy, yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    return np.asarray(xy) @ np.array([[c, s], [-s, c]])


def register_p01(path, mapicp):
    """Fit the route's saved P01 initial scans before replaying any driving scan."""
    with np.load(path, allow_pickle=False) as initial:
        scans = np.atleast_2d(np.asarray(initial["ranges"], dtype=float))
        amin = np.asarray(initial["angle_min"], dtype=float).flatten()
        ainc = np.asarray(initial["angle_inc"], dtype=float).flatten()
    if scans.ndim != 2 or not len(scans):
        raise ValueError(f"Invalid P01 scan array: {path}")
    if (len(amin) not in (1, len(scans)) or len(ainc) not in (1, len(scans))
            or not np.isfinite(np.r_[amin, ainc]).all() or np.any(ainc == 0.)):
        raise ValueError(f"Invalid P01 scan angle metadata: {path}")
    amin, ainc = np.broadcast_to(amin, (len(scans),)), np.broadcast_to(ainc, (len(scans),))
    seed = np.array([mapicp.REAR0, mapicp.LAT0, 0.])
    fits = []
    diagnostics = []
    for i, ranges in enumerate(scans):
        body = mapicp.body_pts(amin[i], ainc[i], ranges)
        if len(body) < 30:
            continue
        pose, hessian, n = mapicp.icp(seed, body)
        if hessian is None or n < 30 or not np.isfinite(pose).all() or not np.isfinite(hessian).all():
            continue
        eig = np.linalg.eigvalsh(hessian)
        if eig[0] <= 0.:
            continue
        errors, inliers, _, _ = mapicp.residuals(pose, body, .05)
        if not inliers.any():
            continue
        fits.append(pose)
        diagnostics.append({
            "scan_index": i, "n_inliers": int(n), "rms_m": float(np.sqrt(np.mean(errors[inliers] ** 2))),
            "Hxx": float(hessian[0, 0]), "inlier_fraction": float(inliers.mean()),
            "hessian_min_eigenvalue": float(eig[0]), "map_pose_m_rad": pose.tolist(),
        })
    if not fits:
        raise ValueError(f"No full-rank initial P01 scan registration: {path}")
    fitted = np.array(fits)
    origin = np.median(fitted, axis=0)
    origin[2] = np.median(seed[2] + np.angle(np.exp(1j * (fitted[:, 2] - seed[2]))))
    relative = origin[:2] - seed[:2]
    return origin, {
        "method": "median of supported initial P001 scan-to-static-map ICP fits",
        "scans": len(scans), "fitted_scans": len(fits), "fits": diagnostics,
        "REAR0_run": float(origin[0]), "LAT0_run": float(origin[1]),
        "run_p01_to_map_yaw_rad": float(origin[2]),
        "run_p01_to_r13_translation_m": relative.tolist(),
        "translation_difference_norm_m": float(np.linalg.norm(relative)),
        "run_p01_to_r13_rotation_rad": float(origin[2]),
        "run_p01_to_r13_xy": "xy_R13 = rotate(xy_run_p01, rotation_rad) + translation_m",
    }


def reference_quality(truth):
    def quantiles(series):
        values = series.to_numpy(float)
        if not len(values) or not np.isfinite(values).all():
            raise ValueError(f"Invalid Map-ICP quality column: {series.name}")
        return dict(zip(("min", "p05", "median", "p95", "max"),
                        np.quantile(values, [0., .05, .5, .95, 1.]).tolist()))

    return {key: quantiles(truth[key]) for key in ("Hxx", "Hyy", "n_inliers", "inlier_fraction", "rms_m", "fit_gap_s")}


def map_reference(scans, wall, paths, mapicp, origin, frame_xy):
    """Replay the sealed B/C2 ICP geometry for one route, retaining failure gaps."""
    ot, op = position_series(paths["rf_odom"], "source_mono", "raw_odom")
    lt, lp = position_series(
        paths["lidar"], "scan_t", "fit",
        lambda row: row.get("kind") == "scan" and row.get("error") is None and row.get("fit") is not None,
    )
    previous = previous_od = None
    rows = []
    for stamp, amin, ainc, ranges in scans:
        t = (stamp - wall) / 1e9
        if not ot[0] <= t <= ot[-1]:
            continue
        od = np.array([np.interp(t, ot, op[:, i]) for i in range(3)])
        body = mapicp.body_pts(amin, ainc, ranges)
        if previous is None:
            local = lp[np.argmin(np.abs(lt - t))]
            seed = np.r_[origin[:2] + rotate_xy(local[:2], origin[2]), origin[2] + local[2]]
        else:
            dx, dy, dpsi = od - previous_od
            yaw = previous[2] - previous_od[2]
            c, s = np.cos(yaw), np.sin(yaw)
            seed = previous + np.array([c * dx - s * dy, s * dx + c * dy, dpsi])
        pose, hessian, n = mapicp.icp(seed, body)
        previous_od = od
        if hessian is None or n < 30 or not np.isfinite(pose).all() or not np.isfinite(hessian).all():
            previous = seed
            rows.append({"t": t, "icp_ok": False, "n_inliers": 0})
            continue
        previous = pose
        errors, inliers, _, _ = mapicp.residuals(pose, body, .05)
        if inliers.sum() < 30:
            rows.append({"t": t, "icp_ok": False, "n_inliers": 0})
            continue
        drive_xy = pose[:2] - frame_xy
        rows.append({
            "t": t, "x": drive_xy[0], "y": drive_xy[1], "map_yaw": pose[2],
            "Hxx": hessian[0, 0], "Hyy": hessian[1, 1],
            "rms_m": np.sqrt(np.mean(errors[inliers] ** 2)), "n_inliers": n, "inlier_fraction": inliers.mean(),
            "icp_ok": True,
        })
    trace = pd.DataFrame(rows)
    if trace.empty or not trace["icp_ok"].any():
        raise ValueError("No usable match to the sealed measured corridor map")
    trace = trace.drop_duplicates("t", keep="first")
    good = trace.loc[trace["icp_ok"]].copy()
    aligned = np.interp(good.t, lt, lp[:, 2])
    head = np.unwrap(good.map_yaw.to_numpy())
    early = np.interp(good.t, lt, lp[:, 0]) < 1.
    if not early.any():
        raise ValueError("No early pose samples to align map ICP yaw to the P01 convention")
    delta = float(np.angle(np.exp(1j * np.median((head - aligned)[early]))))
    good["yaw"] = head - delta
    local = rotate_xy(good[["x", "y"]].to_numpy() + frame_xy - origin[:2], -origin[2])
    good["x_run_p01"], good["y_run_p01"] = local.T
    good["yaw_run_p01"] = head - origin[2]
    good["fit_gap_s"] = good.t.diff().fillna(0.)
    good["low_icp_quality"] = (good.Hxx < 5.) | (good.rms_m > .03)
    truth = good[["t", "x", "y", "yaw", "Hxx", "rms_m", "Hyy", "n_inliers", "inlier_fraction", "map_yaw",
                  "fit_gap_s", "low_icp_quality",
                  "x_run_p01", "y_run_p01", "yaw_run_p01"]]
    trace = trace.merge(good[["t", "yaw", "fit_gap_s", "low_icp_quality"]], on="t", how="left")
    trace["low_icp_quality"] = trace["low_icp_quality"].eq(True) | ~trace["icp_ok"]
    for alias, column in (("mx", "x"), ("my", "y"), ("myaw", "map_yaw"),
                          ("n", "n_inliers"), ("rms", "rms_m"), ("inl", "inlier_fraction")):
        trace[alias] = trace[column]
    audit = {
        "map_to_drive_x_offset_m": -float(frame_xy[0]), "map_to_drive_y_offset_m": -float(frame_xy[1]),
        "REAR0_run": float(origin[0]), "LAT0_run": float(origin[1]),
        "yaw_ref_is_map_yaw_minus_delta_yaw_run": True, "delta_yaw_run_rad": delta,
        "reference_kind": "derived_static_map_icp_not_independent_ground_truth",
        "reference_attempts": len(trace), "reference_successes": len(truth),
        "reference_failures": int((~trace["icp_ok"]).sum()), "early_yaw_alignment_rows": int(early.sum()),
        "quality_of_successful_scans": reference_quality(truth),
        "fit_gap_rule": "seconds since the previous successful scan; zero at the first successful scan",
    }
    return truth, trace, audit, (lt, lp)


def rf_positions(rows, lidar):
    """Keep the legacy time-interpolated LiDAR locations as diagnostics only."""
    t, xy = lidar
    for row in rows:
        stamp = row["t"]
        row.update(x_m=None, y_m=None, fit_gap_s=None)
        if stamp is None or not t[0] <= stamp <= t[-1]:
            continue
        right = min(int(np.searchsorted(t, stamp, side="left")), len(t) - 1)
        left = right if t[right] == stamp else max(right - 1, 0)
        row.update(x_m=float(np.interp(stamp, t, xy[:, 0])),
                   y_m=float(np.interp(stamp, t, xy[:, 1])), fit_gap_s=float(t[right] - t[left]))


def save_report(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def evaluation_window(controls, truth, rows, completion_time):
    """Bracket all eligible transactions with controls inside reference and stop support."""
    ctl_t = controls.t.to_numpy()
    native_support = ctl_t[(ctl_t >= truth.t.iloc[0]) & (ctl_t <= truth.t.iloc[-1])
                           & (ctl_t < completion_time)]
    if len(native_support) < 2:
        raise ValueError("No control support within reference and before route stop")
    timed_ok = [r for r in rows if r["ok"] is True and r["t"] is not None]
    observed = [r for r in timed_ok if native_support[0] <= r["t"] <= native_support[-1]]
    if not observed:
        raise ValueError("No timed valid RF within control/reference/stop intersection")
    begin = min(r["t"] for r in observed)
    end = max(r["t"] for r in observed)
    left = int(np.searchsorted(native_support, begin, side="left")) - 1
    right = int(np.searchsorted(native_support, end, side="left"))
    lo, hi = float(native_support[max(left, 0)]), float(native_support[right])
    if hi <= lo:
        raise ValueError("No positive common RF/controls/Map-ICP duration")
    counts = rf_quality(observed)
    return {"start": lo, "end": hi}, dict(
        dur_s=hi - lo, n_txn=counts["n_txn"], n_valid_s=counts["n_valid_s"],
        n_valid_leg_a=counts["n_valid_leg_a"], n_timed_ok_outside_window=len(timed_ok) - len(observed),
        first_valid_txn_mono_s=begin, last_valid_txn_mono_s=end,
        stop_cutoff_mono_s=completion_time,
    )


def export_route(route, *, bc2_root, bc2_raw_root, analysis_root, out, route_inputs):
    paths, entry = route_inputs[route]
    session, _, expected_rows, completed, _ = ROUTES[route]
    try:
        completion = json_file(paths["completion"])
        finished = float(completion["finished_mono"])
        if (completion["schema"] != "f6_route_completion/v1"
                or int(completion["station_index"]) != completed or not np.isfinite(finished)):
            raise ValueError("Frozen route completion record does not match the declared route")
        entry["completion_record"] = completion
        wall, times, clock = read_clock(paths["clock"], paths["time"], expected_rows)
        entry["clock"] = clock
        with legacy_modules(bc2_root, bc2_raw_root, analysis_root) as (bagread, rfb5, mapicp, laser_x):
            tag = rfb5_results(rfb5, paths["tag"], session, True)
            anchor = rfb5_results(rfb5, paths["anchor"], session, False)
            if len(tag) != expected_rows:
                raise ValueError(f"Tag RESULT count mismatch: {len(tag)} != {expected_rows}")
            rf_rows = rf_table(times, tag, anchor, session, clock["clock_gate_pass"])
            records = read_bag(paths["bag"], paths["meta"], bagread)
            controls, control_audit = control_table(records, wall)
            scans = sorted((m[:1] + m[2:] for _, m in records["/scan"]), key=lambda m: m[0])
            origin, registration = register_p01(paths["p01"], mapicp)
            fitted_frame = registration["translation_difference_norm_m"] > .05
            frame_xy = origin[:2] if fitted_frame else np.array([mapicp.REAR0, mapicp.LAT0])
            truth, trace, reference, lidar = map_reference(scans, wall, paths, mapicp, origin, frame_xy)
            registration["delta_yaw_run_rad"] = reference["delta_yaw_run_rad"]
            registration["using_fitted_translation"] = fitted_frame
            entry["p01_registration"] = registration
            entry["frame_transform"] = {
                "REAR0": float(frame_xy[0]), "LAT0": float(frame_xy[1]), "laser_x_m": laser_x,
                "map_to_drive_xy": "x = x_map - REAR0; y = y_map - LAT0",
                "published_reference_yaw_to_bc2_yaw_rad": 0.,
            }
        rf_positions(rf_rows, lidar)
        entry["rf"] = {
            **rf_quality(rf_rows),
            "timing_rows": len(times), "tag_result_rows": len(tag), "anchor_result_rows": len(anchor),
            "paired_port_rows": sum(row["s"] is not None for row in rf_rows),
            "exports": len(rf_rows), "time_only": len(times.keys() - tag.keys() - anchor.keys()),
            "anchor_only": len(anchor.keys() - tag.keys()),
            "tag_without_timing": len(tag.keys() - times.keys()),
            "anchor_failure_counts": dict(Counter(row.get("failure") or "unknown" for row in anchor.values()
                                                  if row.get("ok") is not True)),
        }
        entry["controls"] = control_audit
        entry["reference"] = reference
        entry["bag_topics"] = {name: len(values) for name, values in records.items()}
        overlap, evaluation = evaluation_window(controls, truth, rf_rows, finished)
        entry["rf_control_reference_overlap_s"] = overlap
        entry["evaluation"] = evaluation
        valid_ref = truth.loc[truth.t.between(overlap["start"], overlap["end"])]
        if valid_ref.empty:
            raise ValueError("No successful Map-ICP scan within the evaluation window")
        def quality_flags(rows):
            return dict(
                n_scans=len(rows),
                Hxx_below_5_fraction=float(rows.Hxx.lt(5.).mean()) if len(rows) else None,
                low_icp_quality_fraction=float(rows.low_icp_quality.mean()) if len(rows) else None,
            )
        reference["evaluation_quality"] = quality_flags(valid_ref)
        if route == "A1_R19B":
            reference["evaluation_quality_x_ge_6_m"] = quality_flags(valid_ref.loc[valid_ref.x.ge(6.)])
        dest = out / route
        dest.mkdir()
        rf = pd.DataFrame(rf_rows)
        for name in ("t_begin_mono_ns", "t_begin_wall_ns", "begin_us"):
            rf[name] = pd.array([row[name] for row in rf_rows], dtype="Int64")
        exports = {f"rf_txn_{route}.csv": rf, "controls.csv": controls, "truth.csv": truth}
        for name, frame in exports.items():
            frame.to_csv(dest / name, index=False)
        scan_file, icp_file = f"scans_{route}.pkl", f"mapicp_{route}.pkl"
        with (dest / scan_file).open("wb") as handle:
            pickle.dump(scans, handle, protocol=pickle.HIGHEST_PROTOCOL)
        trace.to_pickle(dest / icp_file)
        entry["file_sha256"] = {name: file_sha256(dest / name) for name in (*exports, scan_file, icp_file)}
        entry["status"] = "READY" if clock["clock_gate_pass"] else "READY_CLOCK_WARNING"
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, IndexError,
            ImportError, sqlite3.Error, struct.error, np.linalg.LinAlgError) as error:
        entry["error"] = str(error)
    return route, entry


def export_routes(short_root, bc2_root, analysis_root, out, names, *, bc2_raw_root=None, workers=1):
    short_root, bc2_root, analysis_root, out = (Path(p).resolve() for p in (short_root, bc2_root, analysis_root, out))
    if bc2_raw_root is None:
        staged_raw = Path(__file__).resolve().parent / "meas_ffd_ekf_results/phase2_inputs/bc2_raw"
        missing_anchor = any(not (bc2_root / "labpc" / case["anchor"][0]).is_file()
                             for case in BC2_RF_INPUTS.values())
        bc2_raw_root = staged_raw if missing_anchor and staged_raw.is_dir() else bc2_root
    else:
        bc2_raw_root = Path(bc2_raw_root).resolve()
    if any(out.is_relative_to(root) for root in (short_root, bc2_root, bc2_raw_root, analysis_root)):
        raise ValueError("Use an output directory outside the frozen input trees")
    requested = list(names)
    if not requested or len(set(requested)) != len(requested) or not set(requested) <= ROUTES.keys():
        raise ValueError("Expected unique short-route case names from ROUTES")
    out.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "short_routes_export/v2", "created_utc": datetime.now(timezone.utc).isoformat(),
        "exporter_sha256": file_sha256(Path(__file__).resolve()),
        "source_commits": {"short_routes": SHORT_COMMIT, "bc2": BC2_COMMIT, "measured_analysis": ANALYSIS_COMMIT},
        "coordinate_frame": "Fixed corridor axes; use the fitted P01 translation if >0.05 m from default",
        "time": "Pi monotonic seconds from native ROS header and Tag clock maps",
        "reference_yaw": "yaw = unwrap(map ICP yaw) - delta_yaw_run; legacy median ICP minus lidar-fit yaw at x_fit < 1 m",
        "evaluation_window": "timed Tag ok rows supported by controls and successful Map-ICP strictly before finished_mono",
        "requested_runs": requested, "runs": {}, "command": [sys.executable, *sys.argv],
        "bc2_raw_root": str(bc2_raw_root),
        "workers": workers, "question_id": "FAFB12R5-MEAS-FFD-TRANSFER-PHASE2", "role": "IMPLEMENTER",
        "gate_e0": {"passed": False}, "gate_e1": {"passed": False, "tolerance": 1e-12, "rows": {}},
        "gate_e2": {"passed": False}, "complete": False,
    }
    frozen = {
        bc2_root / "ekf_export/bagread.py": "6d1e754f261c197274bb5db4c797ff9fb802ccad",
        bc2_raw_root / "ekf_export/rfb5.py": RF_PARSER_PIN,
        bc2_raw_root / "ekf_export/rf_txn_export.py": "29cbeef5f587e3581c2aa7db0d5003577d4cc29f",
        analysis_root / "load.py": "447cedf51fc41ce49bd138e24f0bd19ef4d30cea",
        analysis_root / "mapicp.py": "0865249012adde28ce91794470d91ba31bbd94eb",
        bc2_root / "maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz":
            "2a741c871d5ceb388857a286ad658943483bd7394fc933bc1f9e9a9b5d704215",
        short_root / "plan_steps.json": "408561e70d0211cd081f08fcacb3d0c4a6de85c8",
    }
    governance = Path.home() / ".codex/research-governance"
    report["governance"] = {name: file_sha256(governance / name) for name in
                            ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md") if (governance / name).is_file()}
    active_gate = "gate_e0"
    try:
        route_inputs = {}
        for route in requested:
            session, anchor_time, _, completed, planned = ROUTES[route]
            entry = dict(session=session, steps_completed=completed, steps_planned=planned,
                         route_complete=completed == planned,
                         completion_status="COMPLETE" if completed == planned else "CONTROLLED_STOP",
                         status="BLOCKED")
            report["runs"][route] = entry
            paths = route_paths(short_root, route, session, anchor_time)
            pins = dict(zip(PIN_KEYS, ROUTE_PINS[route]), p01=P01_PINS[route],
                        completion=COMPLETION_PINS[route], logical_pairs=LOGICAL_PAIRS_PINS[route])
            entry["input_sha256"] = {str(path.relative_to(short_root)): verify(path, pins[key])
                                     for key, path in paths.items()}
            route_inputs[route] = paths, entry
        report["legacy_input_sha256"] = {str(path): verify(path, pin) for path, pin in frozen.items()}
        report["gate_e0"]["passed"] = True
        active_gate = "gate_e1"
        with legacy_modules(bc2_root, bc2_raw_root, analysis_root) as (_, rfb5, mapicp, laser_x):
            bc2_rf_parity(bc2_raw_root, rfb5, report["gate_e1"])
            if not report["gate_e1"]["passed"]:
                raise ValueError("Mandatory B/C2 raw RF replay parity failed")
            report["frame_transform"] = {
                "REAR0": float(mapicp.REAR0), "LAT0": float(mapicp.LAT0), "laser_x_m": laser_x,
                "map_to_bc2_drive_xy": "x_BC2 = x_map - REAR0; y_BC2 = y_map - LAT0",
                "published_reference_yaw_to_bc2_yaw_rad": 0.,
            }
        print("E0 input identities and E1 B/C2 raw RF parity passed.", flush=True)
        active_gate = "gate_e2"
        run_one = partial(export_route, bc2_root=bc2_root, bc2_raw_root=bc2_raw_root,
                          analysis_root=analysis_root, out=out, route_inputs=route_inputs)
        if workers > 1:
            with ProcessPoolExecutor(max_workers=min(workers, len(requested))) as pool:
                report["runs"].update(pool.map(run_one, requested))
        else:
            report["runs"].update(map(run_one, requested))
        report["gate_e2"]["passed"] = all(row["status"].startswith("READY") for row in report["runs"].values())
        report["complete"] = all(report[gate]["passed"] for gate in ("gate_e0", "gate_e1", "gate_e2"))
    except (OSError, ValueError, ImportError) as error:
        report["global_error"] = str(error)
        report[active_gate]["error"] = str(error)
    report["completed_utc"] = datetime.now(timezone.utc).isoformat()
    report["exit_code"] = 0 if report["complete"] else 1
    save_report(out / REPORT_NAME, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parent
    parser.add_argument("--short-root", type=Path, default=root / "data/short_routes_20261211")
    parser.add_argument("--bc2-root", type=Path, help="defaults to the B/C2 directory alongside --short-root")
    parser.add_argument("--bc2-raw-root", type=Path, help="pinned B/C2 raw assets when staged separately from --bc2-root")
    parser.add_argument("--analysis-root", type=Path, help="defaults to the sibling research directory")
    parser.add_argument("--out", "--output", dest="out", type=Path, required=True)
    parser.add_argument("--routes", choices=tuple(ROUTES), nargs="+", default=tuple(ROUTES))
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    data_root = args.short_root.resolve().parent
    report = export_routes(
        args.short_root,
        args.bc2_root or (data_root / "b_c2_r13_20261211"),
        args.analysis_root or (data_root.parent / "research/awpl_meas_ekf_bc2_20261211"),
        args.out,
        args.routes,
        bc2_raw_root=args.bc2_raw_root, workers=args.workers,
    )
    result = {name: row["status"] for name, row in report["runs"].items()}
    print(json.dumps(result, ensure_ascii=False))
    if not report["complete"]:
        print(f"Input export blocked; see {args.out / REPORT_NAME}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
