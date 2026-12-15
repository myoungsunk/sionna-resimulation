"""Station S0.1 and signed heading-model recalibration using archived pose keys."""

import argparse
import ast
import csv
import hashlib
import math
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from recal import THRESHOLD, fp_current, fp_recal, rfb5_results, station_reference


HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
PREVIOUS = HERE.with_name("awpl_rxlevel_recal_20261213")
ARCHIVE = Path.home() / "Downloads" / "AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip"
MODES = ("CURRENT", "PRIMARY", "SENS")
COMMON = "CURRENT_common"
ZONES = ("near", "mid", "far")


def pose_key(row):
    return row["station"], row["rf_dir"]


def used_receptions(event):
    return [rx for rx in event["rx"]
            if rx.get("received") and rx["type"] != "POLL" and rx.get("ctrl") in (0, 1)]


def receiver_ports(event):
    if event.get("ok") is not True:
        return None
    ports = {0: [], 1: []}
    for rx in used_receptions(event):
        if rx.get("fp_dbm_uncorrected") is not None:
            ports[rx["ctrl"]].append(rx)
    return ports if all(ports.values()) else None


def s_from_ports(ports, mode):
    means = {}
    for port, group in ports.items():
        fp = np.array([rx["fp_dbm_uncorrected"] for rx in group], dtype=float)
        if mode == "CURRENT":
            corrected = fp_current(fp)
        else:
            levels = np.array([rx["rx_dbm_uncorrected"] for rx in group], dtype=float)
            corrected = fp_recal(fp, levels, mode)
        if not np.isfinite(corrected).all():
            raise ValueError(f"Non-finite corrected {mode} reception value")
        means[port] = np.mean([round(float(value), 4) for value in corrected])
    return math.tanh((means[1] - means[0]) * math.log(10) / 20)


def transaction_values(data, modes):
    result = {name: [] for name in modes}
    candidates = modes[1:]
    if candidates:
        result[COMMON] = []
    missing_rx = 0
    for event in rfb5_results(data):
        ports = receiver_ports(event)
        if ports is None:
            continue
        current = s_from_ports(ports, "CURRENT")
        result["CURRENT"].append(current)
        if not candidates:
            continue
        if any(rx.get(key) is None for rx in used_receptions(event)
               for key in ("fp_dbm_uncorrected", "rx_dbm_uncorrected")):
            missing_rx += 1
            continue
        result[COMMON].append(current)
        for name in candidates:
            result[name].append(s_from_ports(ports, name))
    return result, missing_rx


def read_capture_index():
    path = PREVIOUS / "out/s0_station_check.csv"
    with path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))
    index = {pose_key(row): row for row in rows}
    if len(index) != len(rows) or any(not row["raw_sha256"] for row in rows):
        raise ValueError("Previous verified capture bindings incomplete or duplicated")
    return index


def points(modes):
    captures = read_capture_index()
    rows = station_reference(ARCHIVE)
    keys = [pose_key(row) for row in rows]
    if len(keys) != len(set(keys)) or set(keys) != captures.keys():
        raise ValueError("Station reference keys differ from capture index")

    for row in rows:
        capture = captures[pose_key(row)]
        data = Path(capture["raw_file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != capture["raw_sha256"]:
            raise ValueError(f"RF capture digest changed: {capture['raw_file']}")
        values, missing_rx = transaction_values(data, modes)
        yield row, capture, values, missing_rx


def write_rows(path, rows):
    with path.open("x", newline="", encoding="utf-8") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def chief_gate():
    result = []
    for row, capture, values, missing_rx in points(("CURRENT",)):
        values = values["CURRENT"]
        if len(values) < 15 or missing_rx:
            raise ValueError(f"Incomplete S0.1 pose support: {pose_key(row)}")
        reference = float(row["s_meas"])
        recreated = float(np.mean(values))
        delta = abs(recreated - reference)
        status = "pass" if delta < THRESHOLD else "out_of_tolerance"
        result.append(dict(station=row["station"], rf_dir=row["rf_dir"], reference_s=reference,
                           current_s=recreated, abs_delta=delta, transactions=len(values),
                           status=status, raw_file=capture["raw_file"], raw_sha256=capture["raw_sha256"]))
    write_rows(OUT / "s0_station_check.csv", result)
    fails = [r for r in result if r["status"] != "pass"]
    worst = max(result, key=lambda row: row["abs_delta"])
    print(f"S0.1 {len(result) - len(fails)}/{len(result)} pass; max |ds|={worst['abs_delta']:.16g} "
          f"at {pose_key(worst)}", flush=True)
    return int(bool(fails))


def free_fit(psi, s):
    design = np.c_[np.ones(len(psi)), np.cos(2 * psi), np.sin(2 * psi)]
    coef = np.linalg.lstsq(design, s, rcond=None)[0]
    phase = np.arctan2(coef[2], coef[1]) / 2
    return coef, phase, s - design @ coef


def published_eq5():
    with ZipFile(ARCHIVE) as archive:
        source = archive.read("04_eq5_analysis/code/station_sweep_eq5.py").replace(b"\r\n", b"\n")
    blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
    if blob != "a091b2552a0cbf6e2f38105bd2cbbc4d95db5559":
        raise ValueError(f"Unexpected pinned EQ5 code blob: {blob}")
    # Import the original numerical functions without rerunning the plotting entry point.
    body = [node for node in ast.parse(source).body
            if isinstance(node, ast.FunctionDef) and node.name in ("model", "eq5", "port_fit")]
    namespace = dict(np=np, least_squares=least_squares, RHO_MAX=0.999)
    exec(compile(ast.Module(body=body, type_ignores=[]), "station_sweep_eq5.py", "exec"), namespace)
    return namespace["port_fit"], namespace["eq5"]


def station_models(table, stage):
    os.environ.update(EQ5_DATA=str(stage / "eq5"), WORK=str(stage / "work"),
                      BC2_ROOT=str(stage / "inputs"))
    sys.path.insert(0, str(stage / "code"))
    from model import AXd, Model, SIG_SP, ST, loso, zidx

    port_fit, eq5 = published_eq5()
    models, zones = [], {}
    matched = table[table.eligible_recal]
    original_loso = {kind: loso(kind) for kind in ("M4", "M5")}
    for name in (*MODES, COMMON):
        current = ST.copy()
        support = table if name == "CURRENT" else matched
        for i, row in current.iterrows():
            group = support[support.station == row.station]
            if len(group) < 5:
                raise ValueError(f"Insufficient heading samples at {row.station}, {name}")
            degrees = group.psi_deg.to_numpy()
            values = group[f"s_{name}"].to_numpy()
            coef, phase, _ = free_fit(np.deg2rad(degrees), values)
            if name == "CURRENT":
                np.testing.assert_allclose(coef, row[["c0", "a", "b"]].to_numpy(dtype=float),
                                           rtol=0, atol=THRESHOLD)
                continue
            fit = port_fit(degrees, values, np.rad2deg(phase))
            s0, eta, psi0 = eq5(fit.x)
            # Apply the published EQ5 serialization before converting to e0, ea and eb.
            s0 = round(s0, 4)
            eta = round(eta, 4)
            psi0 = np.deg2rad(round(psi0, 3))
            current.loc[i, ["c0", "a", "b", "e0", "ea", "eb"]] = [
                *coef, s0, eta * np.cos(2 * psi0), eta * np.sin(2 * psi0)]
        if name != COMMON:
            models.extend(current.assign(calibration=name).to_dict(orient="records"))
        sigma_empirical = float(support[f"packet_std_{name}"].median())
        sigma_p = SIG_SP if name == "CURRENT" else sigma_empirical
        for kind in ("M4", "M5"):
            ref_s, ref_range, _ = original_loso[kind]
            residual = []
            for i, row in current.iterrows():
                g = support[support.station == row.station]
                leave_one_out = Model(current.drop(i).reset_index(drop=True), kind)
                predicted = leave_one_out.hs(g.dx_m.to_numpy() + AXd,
                                             np.deg2rad(g.psi_deg.to_numpy()))[0]
                residual.extend((int(zidx(row.dx)), value) for value in (g[f"s_{name}"] - predicted))
            residual = pd.DataFrame(residual, columns=["zone_id", "error"])
            for zone_id, zone in enumerate(ZONES):
                error = residual.loc[residual.zone_id == zone_id, "error"].to_numpy()
                rmse = np.sqrt(np.mean(error**2))
                if name == "CURRENT":
                    np.testing.assert_allclose(rmse, ref_s[zone_id], rtol=0, atol=THRESHOLD)
                range_rmse = ref_range[zone_id]
                zones[name, kind, zone] = dict(model=kind, zone=zone, loso_s_rms=rmse,
                                               loso_r_rms=range_rmse, R_ss=rmse**2 + sigma_p**2,
                                               R_rr=range_rmse**2, calibration=name, sigma_p=sigma_p,
                                               sigma_p_empirical=sigma_empirical, n_poses=len(error))
    rows = []
    for (name, kind, zone), metric in zones.items():
        if name == COMMON:
            continue
        common = zones[COMMON, kind, zone]
        published = zones["CURRENT", kind, zone]
        rows.append(dict(metric, baseline_common_loso_s_rms=common["loso_s_rms"],
                         baseline_common_sigma_p=common["sigma_p"],
                         baseline_common_n_poses=common["n_poses"],
                         baseline_published_loso_s_rms=published["loso_s_rms"]))
    if len(models) != 3 * 26 or len(rows) != 3 * 2 * 3:
        raise ValueError("Incomplete station model or LOSO table")
    write_rows(OUT / "station_model_recal.csv", models)
    write_rows(OUT / "zone_table_recal.csv", rows)


def recalibrate_station(stage):
    if not (OUT / "nine_station_reference_replay.csv").is_file():
        raise ValueError("The exact historical nine-station replay is required before S1 model fitting")
    result = []
    for row, capture, values, missing_rx in points(MODES):
        n_current = len(values["CURRENT"])
        n_complete = len(values[COMMON])
        eligible = n_complete >= 15
        if n_current < 15 or n_current != n_complete + missing_rx:
            raise ValueError(f"Unexpected S1 support at {pose_key(row)}")
        output = dict(row, n_transactions_current=n_current, n_transactions_common=n_complete,
                      missing_rx_transactions=missing_rx, eligible_recal=eligible,
                      raw_file=capture["raw_file"], raw_sha256=capture["raw_sha256"])
        for name, v in values.items():
            has_support = name == "CURRENT" or eligible
            output[f"s_{name}"] = np.mean(v) if has_support else None
            output[f"packet_std_{name}"] = np.std(v, ddof=1) if has_support else None
        result.append(output)
    write_rows(OUT / "station_sweep_points_recal.csv", result)
    table = pd.read_csv(OUT / "station_sweep_points_recal.csv")
    unsupported = table[~table.eligible_recal]
    print(f"S1.1 {int(table.eligible_recal.sum())}/{len(table)} paired poses, "
          f"{int(table.missing_rx_transactions.sum())}/{int(table.n_transactions_current.sum())} "
          "transactions lack raw power", flush=True)
    for row in unsupported.itertuples():
        print(f"Below 15 complete: {row.station} {row.rf_dir} dx={row.dx_m} "
              f"n={row.n_transactions_common}", flush=True)
    station_models(table, stage)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("s0", "s1"))
    parser.add_argument("--baseline-stage", type=Path)
    args = parser.parse_args()
    if args.stage == "s1" and args.baseline_stage is None:
        parser.error("s1 requires --baseline-stage")
    raise SystemExit(chief_gate() if args.stage == "s0" else recalibrate_station(args.baseline_stage))
