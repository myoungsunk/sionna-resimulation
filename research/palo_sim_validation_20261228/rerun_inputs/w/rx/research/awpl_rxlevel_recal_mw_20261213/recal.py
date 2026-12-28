"""Per-reception FP corrections and raw capture input."""

import csv
import hashlib
import io
import json
import struct
import zipfile
import zlib

import numpy as np


PARAMETERS = {
    "PRIMARY": (-79.678, 7.989, -84.693, 5.927, 2.697, 0.05, 0.05),
    "SENS": (-84.875, 6.041, -87.194, 4.721, 2.670, 0.30, 0.20),
}
INPUT_GRID = np.linspace(-140.0, 20.0, 16001)
WIRE = struct.Struct("<IBBHIIII")
MAGIC = b"RFB5"
STATION_MEMBER = "04_eq5_analysis/data/station_sweep_points.csv"
STATION_BLOB = "9ec31c8f211960c9b68df158c23dfbbf8ee0af70"
THRESHOLD = 1e-6


def fwd(x, x0, w, s):
    return x - (1 - s) * w * np.logaddexp(0, (x - x0) / w)


def fp_recal(fp_unc, rx_unc, name="PRIMARY"):
    x0r, wr, x0f, wf, k, sr, sf = PARAMETERS[name]
    x = np.interp(rx_unc, fwd(INPUT_GRID, x0r, wr, sr), INPUT_GRID)
    u = x - k
    return fp_unc + (u - fwd(u, x0f, wf, sf))


def fp_current(fp_unc):
    return np.where(fp_unc > -88, fp_unc + 2.3334 * (fp_unc + 88), fp_unc)


def rfb5_results(data):
    """Read tag RESULT frames after header, bounds and CRC validation."""
    offset = 0
    while (offset := data.find(MAGIC, offset)) >= 0 and offset + WIRE.size <= len(data):
        _, version, _, header_len, _, json_len, raw_len, crc = WIRE.unpack_from(data, offset)
        body = offset + WIRE.size
        end = body + json_len + raw_len
        if (version != 1 or header_len != WIRE.size or json_len > 200_000
                or raw_len > 1_000_000 or end > len(data)):
            offset += 1
            continue
        if zlib.crc32(data[body:end], zlib.crc32(data[offset:offset + 20])) != crc:
            offset += 1
            continue
        if json_len:
            event = json.loads(data[body:body + json_len])
            if event.get("event") == "RESULT" and event.get("role") == "tag":
                yield event
        offset = end


def station_reference(archive):
    with zipfile.ZipFile(archive) as source:
        data = source.read(STATION_MEMBER).replace(b"\r\n", b"\n")
    blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if blob != STATION_BLOB:
        raise ValueError(f"Station reference differs from pinned Git blob: {blob}")
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


