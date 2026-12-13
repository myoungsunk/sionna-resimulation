"""Replay the published nine-station reference with its original extraction and fit."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
import subprocess
import sys

from drive_recal import CAMPAIGN


PINS = {
    "extract_station_records.py": "a4aad7dd9fe3acff90075d5067472601df1009f6",
    "nine_station_eval.py": "b80f8ae84d5fc300c1bf310514d02c7f03ce960f",
    "nine_station_results.csv": "f48b8e6a7057b518a52f94fc74514a7c5c989294",
}
STATIONS = [("campaign", f"P{n:03d}") for n in (9, 10, 11)] + [
    ("campaign_p012", f"P{n:03d}") for n in (1, 2)
] + [("campaign_p013", f"P{n:03d}") for n in (1, 2, 3, 4)]


def main(ref, work):
    work.mkdir()
    files = {}
    for name, expected_blob in PINS.items():
        data = (ref / name).read_bytes()
        if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != expected_blob:
            raise ValueError(f"Reference file does not match the Git blob: {name}")
        files[name] = data

    raw = CAMPAIGN / "pi_rf_retrieval_P001_P024_20261206"
    idx = []
    for campaign, station in STATIONS:
        directory = raw / "data" / campaign / station / "F6_execute_E1/collection/capture/mode6_rf"
        candidates = sorted(directory.glob("P*/capture/route_*/point_0001/attempt_01/tag_raw.rfb5"))
        # The published preprocessing keeps the last sorted path for each pose.
        routes = {p.relative_to(directory).parts[0]: p.relative_to(directory).parts[2]
                  for p in candidates if "_R2" not in p.relative_to(directory).parts[0]}
        if not routes:
            raise ValueError(f"Missing published capture source: {campaign}/{station}")
        idx.extend(f"{campaign}/{station} {pose} {route} point_0001 attempt_01" for pose, route in routes.items())
    (work / "idx.txt").write_text("\n".join(idx) + "\n", encoding="utf-8")

    original = 'os.path.expanduser("~/mnt/pi_rf_retrieval_P001_P024_20261206")'
    extractor = files["extract_station_records.py"].decode()
    if extractor.count(original) != 1:
        raise ValueError("Published extractor root expression changed")
    (work / "extract.py").write_text(extractor.replace(original, repr(raw.as_posix())), encoding="utf-8")
    (work / "evaluate.py").write_bytes(files["nine_station_eval.py"])
    for campaign, station in STATIONS:
        subprocess.run([sys.executable, "-B", "extract.py", campaign, station, "3600"], cwd=work, check=True)
    result = subprocess.check_output([sys.executable, "-B", "evaluate.py"], cwd=work)
    result = result.replace(b"\r\n", b"\n")
    expected = files["nine_station_results.csv"]
    rows = list(csv.DictReader(io.StringIO(result.decode())))
    published = list(csv.DictReader(io.StringIO(expected.decode())))
    keys = {(row["station"], row["curve"]) for row in rows}
    if len(rows) != len(keys) or keys != {(row["station"], row["curve"]) for row in published}:
        raise ValueError("Published station-curve coverage differs")
    with (Path(__file__).parent / "out/nine_station_reference_replay.csv").open("xb") as file:
        file.write(result)
    print(f"Nine-station reference: {len(rows)} rows, byte-exact LF CSV match = {result == expected}", flush=True)
    return int(result != expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_dir", type=Path)
    parser.add_argument("work_dir", type=Path)
    args = parser.parse_args()
    raise SystemExit(main(args.reference_dir.resolve(), args.work_dir.resolve()))
