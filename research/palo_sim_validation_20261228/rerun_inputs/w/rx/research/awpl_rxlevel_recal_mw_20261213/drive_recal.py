"""Reproduce the R13 transaction export and apply three FP curves in mW."""

import argparse
import csv
import hashlib
import math
from pathlib import Path

import numpy as np

from recal import THRESHOLD, fp_current, fp_recal, rfb5_results


CAMPAIGN = Path(r"D:\SLAM_bot\artifacts\F6_LEFT_SWEEP_SHADOW_20261127")
FUSION = CAMPAIGN / "run3_fafb_20261128/fusion_fafb13_20261206"
EXPORT = FUSION / "EKF_EXPORT_B_C2_R13_20261211"
R13 = CAMPAIGN / "pi_fafb13c7_06d_E_20261209/E12_lidar_rf_06i/s2_c707_20261210/r7_runs/runs_r13"
RAW = {
    "B": (FUSION / "RECOVERY_B_R13_20261211/capture/rf_stream", {
        "route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5":
            "6b010476f7c9e9c3fa06f453a5d69ef2d7343d1cc74d1d52ac4f5655d4e94b12",
        "route_001.piece_0002/tag_raw.rfb5":
            "1f186f99aba5f09e742b0ef00c39d794f1d9dfdc68ead931437ad1008ee38561",
    }),
    "C2": (R13 / "c2/run_c2_zigzag3/F6_execute_E1/collection/capture/rf_stream", {
        "route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5":
            "847238ff03ca36b8027dcc35d0f7a43e9a51d067168134665c23654b35fe5c14",
    }),
}
BASELINE_BLOBS = {
    "B": "6f0b90314e18dd0f3e3868e5047280d5a5f69f89",
    "C2": "61ea732b87f8a02e4b26baa9fafacb9c241ef286",
}
MODES = ("CURRENT", "PRIMARY", "SENS")


def read_input(path):
    with open("\\\\?\\" + str(path.resolve()), "rb") as stream:
        return stream.read()


def csv_rows(data):
    rows = list(csv.DictReader(data.decode("utf-8-sig").splitlines()))
    if len(rows) != len({row["txn"] for row in rows}):
        raise ValueError("Duplicate transaction in source CSV")
    return rows


def probe_ports(event):
    # The original export labels received A/B probes by the type prefix.
    ports = {"A": [], "B": []}
    for rx in event.get("rx", []):
        port = rx["type"][:1]
        if port in ports and rx.get("received") and rx.get("fp_dbm") is not None:
            ports[port].append(rx)
    return ports if all(ports.values()) else None


def mw_s(ports, mode):
    means = []
    for receptions in ports.values():
        fp = np.array([rx["fp_dbm_uncorrected"] for rx in receptions], dtype=float)
        if mode == "CURRENT":
            dbm = fp_current(fp)
        else:
            level = np.array([rx["rx_dbm_uncorrected"] for rx in receptions], dtype=float)
            dbm = fp_recal(fp, level, mode)
        if not np.isfinite(dbm).all():
            raise ValueError(f"Non-finite received power for {mode}")
        power = [10 ** (float(value) / 10) for value in dbm]
        means.append(sum(power) / len(power))
    a, b = means
    return round((a - b) / (a + b), 5)


def process(run, recalculate=False):
    raw_root, sources = RAW[run]
    data = read_input(EXPORT / f"rf_txn_{run}.csv").replace(b"\r\n", b"\n")
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if blob != BASELINE_BLOBS[run]:
        raise ValueError(f"{run}: baseline CSV differs from the pinned Git blob")
    baseline = csv_rows(data)
    clocks = {int(row["txn"]): row for row in csv_rows(read_input(raw_root / "route_001/uwb_times.csv"))}
    events = {}
    for name, digest in sources.items():
        raw = read_input(raw_root / name)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Raw input hash mismatch: {name}")
        for event in rfb5_results(raw):
            events[event["txn"]] = event  # Later B pieces supersede duplicate transaction IDs.

    differences = []
    missing_reference = clock_mismatch = eligible = missing_rx = 0
    observations = []
    excluded = []
    for row in baseline:
        txn = int(row["txn"])
        event = events.get(txn, {})
        ports = probe_ports(event)
        current = mw_s(ports, "CURRENT") if ports else None
        if row["s"] and current is not None:
            differences.append(abs(current - float(row["s"])))
            clock = clocks.get(txn, {})
            clock_mismatch += (str(event["begin_us"]) != row["begin_us"]
                               or clock.get("t_begin_mono_ns", "") != row["t_begin_mono_ns"])
        elif bool(row["s"]) != (current is not None):
            missing_reference += 1

        is_ok = row["ok"].lower() == "true"
        if event and is_ok != (event.get("ok") is True):
            raise ValueError(f"{run}: disagrees with recorded ok for txn {txn}")
        common = bool(is_ok and ports)
        if common:
            eligible += 1
            incomplete = any(rx.get("rx_dbm_uncorrected") is None
                             or not math.isfinite(rx["rx_dbm_uncorrected"])
                             for receptions in ports.values() for rx in receptions)
            if incomplete:
                missing_rx += 1
                excluded.append(txn)
                common = False
        if recalculate:
            new = {"s_CURRENT": current if common else None}
            new.update({f"s_{mode}": mw_s(ports, mode) if common else None for mode in MODES[1:]})
            observations.append({**row, **new, "s_common_valid": common})

    missing_tag_rows = len(set(events) - {int(row["txn"]) for row in baseline})
    failures = sum(delta >= THRESHOLD for delta in differences)
    status = "FAIL" if failures or missing_reference or clock_mismatch or missing_tag_rows else "PASS"
    evidence = dict(run=run, gate=status, baseline_rows=len(baseline), compared_s=len(differences),
                    coverage_errors=missing_reference + missing_tag_rows, clock_mismatches=clock_mismatch,
                    abs_diff_ge_1e_6=failures, abs_diff_max=max(differences), successful_two_port=eligible,
                    missing_rx=missing_rx, common_s=eligible - missing_rx,
                    missing_rx_txns=" ".join(map(str, excluded)), baseline_csv_sha=blob,
                    raw_sha256=" | ".join(sources.values()),
                    raw_paths=" | ".join(str(raw_root / path) for path in sources))
    return evidence, observations


def write_rows(path, rows):
    with path.open("x", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("s0", "s2"))
    args = parser.parse_args()
    out = Path(__file__).resolve().parent / "out"
    pairs = [process(run, recalculate=args.phase == "s2") for run in RAW]
    evidence = [row for row, _ in pairs]
    passed = all(row["gate"] == "PASS" for row in evidence)
    if args.phase == "s0":
        write_rows(out / "s0_drive_check.csv", evidence)
    elif passed:
        for row, observations in pairs:
            write_rows(out / f"rf_txn_{row['run']}_recal.csv", observations)
    for row in evidence:
        print({key: value for key, value in row.items() if key not in ("raw_paths", "raw_sha256")})
    raise SystemExit(int(not passed))
