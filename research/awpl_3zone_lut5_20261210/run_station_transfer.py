"""Evaluate station-level FFD-LoS transfer on the fixed FAFB12R5 split."""
from argparse import ArgumentParser
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares


KEYS = ["station", "rf_dir"]
TRAIN = {"R5/campaign/P009", "R5/campaign_p012/P001", "R5/campaign_p013/P003"}
VALIDATION = {
    "R5/campaign/P010", "R5/campaign/P011", "R5/campaign_p012/P002",
    "R5/campaign_p013/P001", "R5/campaign_p013/P002",
}
BOUNDS = {
    "delta_rad": (-np.pi / 4, np.pi / 4), "g": (-1.5, 1.5),
    "kappa": (0.0, np.log(10)), "beta": (-np.log(4), np.log(4)),
}
FAMILIES = {"M2": (), "M3_attenuation": ("kappa",), "M3_logit": ("beta",)}
RIDGES = (0.0, 0.001, 0.01, 0.1)
EPS = 1e-6


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def fp_proxy(channel, tx):
    """Use the same FP proxy as analysis notebook cell 46."""
    h = channel[..., tx]
    n_freq = h.shape[1]
    cir = np.fft.ifft(h * np.hanning(n_freq)[None, :, None], n=4*n_freq, axis=1) * n_freq
    magnitude = abs(cir)
    strong = magnitude.max(axis=1).argmax(axis=1)
    reference = magnitude[np.arange(len(h)), :, strong]
    peak = reference.max(axis=1)
    if np.any(~np.isfinite(peak) | (peak <= 0)):
        raise ValueError("Invalid LoS reference pulse")
    first = (reference >= 0.30*peak[:, None]).argmax(axis=1)
    power = abs(cir[np.arange(len(h)), first, :]) ** 2
    return (power[:, 0]-power[:, 1])/power.sum(axis=1)


def load_data(part1, part2):
    with ZipFile(part1) as data, ZipFile(part2) as ffd:
        bank = json.loads(ffd.read("03_ffd/BANK_MANIFEST.json"))
        inventory = pd.read_csv(ffd.open("MANIFEST.csv")).set_index("archive_path")
        hashes = {"03_ffd/"+n: s for n, s in bank["source_raw_file_sha256"].items()
                  if n.startswith(("LP_plus45/", "LP_minus45/"))}
        if len(hashes) != 82:
            raise ValueError("Expected 82 FFD sources")
        for name, digest in hashes.items():
            if inventory.at[name, "sha256"] != digest:
                raise ValueError(f"FFD inventory mismatch: {name}")
            with ffd.open(name) as stream:
                header = [stream.readline().split() for _ in range(4)]
            expected_freq = float(Path(name).stem.removesuffix("MHz"))*1e6
            if header[:3] != [[b"0", b"180", b"181"], [b"-180", b"180", b"361"], [b"Frequencies", b"1"]] or float(header[3][1]) != expected_freq:
                raise ValueError(f"Unexpected FFD grid or frequency: {name}")
        meta = json.loads(data.read("02_simulation/results/RUN_MANIFEST.json"))
        scene = json.loads(data.read("02_simulation/scene_f6/SCENE.json"))
        package = json.loads(data.read("PACKAGE_INFO.json"))
        raw = data.read("02_simulation/results/H_LoS.npy")
        if hashlib.sha256(raw).hexdigest() != meta["outputs_sha256"]["H_LoS.npy"]:
            raise ValueError("H_LoS hash mismatch")
        h = np.load(BytesIO(raw), allow_pickle=False)
        freq = np.load(BytesIO(data.read("02_simulation/results/frequencies_hz.npy")), allow_pickle=False)
        np.testing.assert_allclose(freq, bank["freq_start_hz"] + np.arange(bank["n_freq"])*bank["freq_spacing_hz"], rtol=0, atol=1e-5)
        if h.shape != (1106, 257, 2, 2) or meta["ports"] != ["LP_plus45", "LP_minus45"] or meta["channel_axes"] != ["pose", "frequency", "RX", "TX"]:
            raise ValueError("Unexpected LoS channel layout")
        poses = pd.read_csv(data.open("04_eq5_analysis/data/station_sweep_points.csv"))
        cols = ["attempt", "rf_dir", "pose_id", "fp_LoS_tx0", "fp_LoS_tx1", "s_meas", "psi_deg"]
        matched = pd.read_csv(data.open("04_eq5_analysis/upstream/rt_meas_matched_fp.csv"), usecols=cols).rename(columns={"attempt": "station"})
        poses = poses.merge(matched, on=KEYS, suffixes=("", "_source"), validate="1:1")
        for col in ("s_meas", "psi_deg"):
            np.testing.assert_allclose(poses[col], poses[col+"_source"], rtol=0, atol=1e-12)
        if len(poses) != 899 or poses.pose_id.nunique() != 899:
            raise ValueError("Expected 899 matched pose IDs")
        parity = {}
        los_proxy = {tx: fp_proxy(h, tx) for tx in (0, 1)}
        for tx in (0, 1):
            col = f"fp_LoS_tx{tx}"
            derived = los_proxy[tx][poses.pose_id]
            np.testing.assert_allclose(derived, poses[col], rtol=0, atol=1e-12)
            parity[col] = float(np.max(abs(derived-poses[col])))
            poses[col] = derived
        # Interpolate only simulated q. Use the full yaw support even when a
        # measurement was rejected at that angle. The fit targets stay matched.
        cols = ["pose_id", "attempt", "rf_dir", "yaw_deg"]
        support = pd.read_csv(data.open("02_simulation/F6_RX_COMPARISON_20261207/MATCHED_RX.csv"), usecols=cols)
        support = support.rename(columns={"attempt": "station"}).set_index("pose_id", verify_integrity=True)
        if not np.array_equal(np.sort(support.index), np.arange(h.shape[0])) or not np.isfinite(support.yaw_deg).all():
            raise ValueError("Invalid RT interpolation support")
        rt_at_matched = support.loc[poses.pose_id]
        if not np.array_equal(rt_at_matched[KEYS].to_numpy(), poses[KEYS].to_numpy()):
            raise ValueError("RT pose ID refers to a different capture")
        np.testing.assert_allclose(rt_at_matched.yaw_deg, poses.psi_deg, rtol=0, atol=1e-12)
        support["q"] = -los_proxy[0][support.index]
        support["yaw_rad"] = np.deg2rad(support.yaw_deg)
        support = support[support.station.isin(poses.station)]
        blocks = pd.read_csv(data.open("01_measurement/grouping_hybrid_lateral/physical_stations.csv"), usecols=["attempt", "station_id"])
        blocks = blocks.rename(columns={"attempt": "station", "station_id": "physical_block"})
        poses = poses.merge(blocks, on="station", how="left", validate="m:1")
        cols = ["new_name", "rf_dir", "txn", "txn_ok", "probe", "route", "fp_dbm"]
        rf = pd.read_csv(data.open("01_measurement/rf_probes_r5.csv"), usecols=cols)

    rf = rf[(rf.txn_ok == 1) & (rf.probe != "POLL") & rf.route.isin(["A", "B"])]
    rf = rf.rename(columns={"new_name": "station"}).merge(poses[KEYS], on=KEYS, validate="m:1")
    paired = rf.groupby(KEYS+["txn", "route"]).fp_dbm.mean().unstack().dropna()
    paired["s"] = np.tanh((paired.A-paired.B)*np.log(10)/20)
    epoch = paired.groupby(KEYS).s.agg(epoch_n="size", epoch_mean="mean", epoch_sd="std").reset_index()
    poses = poses.merge(epoch, on=KEYS, how="left", validate="1:1")
    np.testing.assert_allclose(poses.epoch_mean, poses.s_meas, rtol=0, atol=1e-12)
    if not poses.epoch_n.ge(15).all():
        raise ValueError("Insufficient valid paired epochs")
    poses["split"] = "test"
    poses.loc[poses.station.isin(TRAIN), "split"] = "train"
    poses.loc[poses.station.isin(VALIDATION), "split"] = "val"
    counts = poses.groupby("split").agg(poses=("station", "size"), sweeps=("station", "nunique"), physical_blocks=("physical_block", "nunique"))
    if counts.poses.to_dict() != {"train":108, "val":179, "test":612} or counts.sweeps.to_dict() != {"train":3, "val":5, "test":18}:
        raise ValueError("Frozen 3/5/18 split changed")
    if poses.physical_block.isna().any() or poses.groupby("physical_block").split.nunique().max() != 1:
        raise ValueError("Physical block crosses split or is missing")
    poses["q"] = -poses.fp_LoS_tx0  # Provisional TX0_swapped convention.
    poses["yaw_rad"] = np.deg2rad(poses.psi_deg)
    evidence = dict(split=counts.to_dict("index"), bank_ffd_headers_checked=82,
                    rt_yaw_support_rows=len(support),
                    fp_proxy_max_abs_parity_error=parity, epoch_count=int(poses.epoch_n.sum()),
                    epoch_max_abs_parity_error=float(abs(poses.epoch_mean-poses.s_meas).max()),
                    anchor=scene["anchor"], tag=scene["tag"], analysis_commit=package["eq5_commit"])
    return poses, support, evidence


def periodic_sweeps(data):
    curves, gaps = {}, {}
    period = 2*np.pi
    for name, g in data.groupby("station"):
        samples = g.assign(theta=g.yaw_rad % period).groupby("theta").q.mean()
        angle = samples.index.to_numpy()
        curves[name] = PchipInterpolator(np.r_[angle-period, angle, angle+period], np.tile(samples.to_numpy(), 3))
        gaps[name] = float(np.rad2deg(np.diff(np.r_[angle, angle[0]+period]).max()))
    return curves, gaps


def shifted(data, curves, delta):
    q = np.empty(len(data))
    yaw = data.yaw_rad.to_numpy()
    for name, idx in data.groupby("station").indices.items():
        q[idx] = curves[name]((yaw[idx]-delta) % (2*np.pi))
    return q


def transfer(q, g, model, shape=0):
    if model == "M3_logit":
        return np.tanh(np.exp(shape)*np.arctanh(np.clip(q, -1+EPS, 1-EPS))+g)
    u = q*np.exp(-shape)
    t = np.tanh(g)
    return (u+t)/(1+u*t)


def predict(data, curves, family, params):
    delta, g, *shape = params
    return transfer(shifted(data, curves, delta), g, family, *shape)


def harmonic_design(yaw):
    return np.column_stack((np.ones(len(yaw)), np.cos(2*yaw), np.sin(2*yaw)))


def fit_harmonics(data, value):
    return np.linalg.lstsq(harmonic_design(data.yaw_rad), data[value], rcond=None)[0]


def lut(train, data):
    stations = [(g.dx_m.median(), fit_harmonics(g, "s_meas")) for _, g in train.groupby("station")]
    offset, coefficient = zip(*sorted(stations, key=lambda row: row[0]))
    interpolated = np.column_stack([np.interp(data.dx_m, offset, c) for c in np.array(coefficient).T])
    return np.clip(np.sum(interpolated*harmonic_design(data.yaw_rad), axis=1), -1, 1)


def block_rmse(data, pred):
    squared = (np.asarray(pred)-data.s_meas.to_numpy())**2
    return float(np.sqrt(pd.Series(squared).groupby(data.physical_block.to_numpy()).mean().mean()))


def tune(train, val, curves):
    trial_rows, best = [], {}
    for model, extra in FAMILIES.items():
        names = ("delta_rad", "g", *extra)
        lower, upper = map(np.array, zip(*(BOUNDS[n] for n in names)))
        scale = np.maximum(abs(lower), abs(upper))
        for ridge in RIDGES:
            def residual(params):
                error = (predict(train, curves, model, params)-train.s_meas.to_numpy())/np.sqrt(len(train))
                return np.r_[error, np.sqrt(ridge)*params/scale]

            fits = []
            for start in (-40, -20, 0, 20, 40):
                init = np.zeros(len(names))
                init[0] = np.deg2rad(start)
                result = least_squares(residual, init, bounds=(lower, upper), x_scale=scale, max_nfev=500)
                if result.success:
                    fits.append(result)
            if not fits:
                raise ArithmeticError(f"No successful fit: {model}, ridge={ridge}")
            params = min(fits, key=lambda f: f.cost).x
            hit_bounds = np.isclose(params, lower, atol=1e-5) | np.isclose(params, upper, atol=1e-5)
            selected = dict(model=model, ridge=ridge, val_block_rmse=block_rmse(val, predict(val, curves, model, params)),
                            delta_deg=float(np.rad2deg(params[0])), active_bounds=",".join(n for n, hit in zip(names, hit_bounds) if hit),
                            **dict(zip(names, map(float, params))))
            trial_rows.append(selected)
            if model not in best or selected["val_block_rmse"] < best[model][0]["val_block_rmse"]:
                best[model] = (selected, params)
    return best, pd.DataFrame(trial_rows)


def summary(data, models):
    rows = []
    for split, g in data.groupby("split"):
        for model in models:
            r = g[model]-g.s_meas
            rows.append(dict(split=split, model=model, block_rmse=block_rmse(g, g[model]),
                             pose_rmse=np.sqrt(np.mean(r**2)), bias=r.mean(), abs_error_p90=np.quantile(abs(r), .9)))
    return pd.DataFrame(rows)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("part1", type=Path)
    p.add_argument("part2", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    poses, support, evidence = load_data(args.part1, args.part2)
    curves, gaps = periodic_sweeps(support)
    evidence["max_rt_yaw_gap_deg"] = max(gaps.values())
    for delta in (0, 2*np.pi):
        np.testing.assert_allclose(shifted(poses, curves, delta), poses.q, rtol=0, atol=1e-12)
    for family, atol in (("M3_attenuation", 1e-12), ("M3_logit", EPS+1e-14)):
        np.testing.assert_allclose(transfer(poses.q, 0, family), poses.q, rtol=0, atol=atol)
    train = poses[poses.split == "train"]
    val = poses[poses.split == "val"]
    best, trials = tune(train, val, curves)
    m3 = min(("M3_attenuation", "M3_logit"), key=lambda m: best[m][0]["val_block_rmse"])
    poses["Ideal"] = np.cos(2*poses.yaw_rad)
    poses["M0"] = poses.q
    poses["M2"] = predict(poses, curves, "M2", best["M2"][1])
    poses["M3"] = predict(poses, curves, m3, best[m3][1])
    poses["LUT3"] = lut(train, poses)
    models = ["Ideal", "M0", "M2", "M3", "LUT3"]
    pred = poses[models].to_numpy()
    if not np.all(np.isfinite(pred) & (abs(pred) <= 1+1e-12)):
        raise ValueError("Non-finite or out-of-range prediction")
    metrics = summary(poses, models)
    ref = poses.assign(split="in_sample_all", LUT26_in_sample=lut(poses, poses))
    poses["LUT26_in_sample"] = ref.LUT26_in_sample
    metrics = pd.concat([metrics, summary(ref, ["LUT26_in_sample"])], ignore_index=True)
    station_rows = []
    for name, g in poses.groupby("station"):
        _, mc, ms = fit_harmonics(g, "s_meas")
        _, qc, qs = fit_harmonics(g, "M0")
        phase = np.rad2deg(np.arctan2(ms, mc)-np.arctan2(qs, qc))/2
        station_rows.append(dict(station=name, physical_block=g.physical_block.iloc[0], split=g.split.iloc[0],
                                 dx_m=g.dx_m.median(), poses=len(g), max_yaw_gap_deg=gaps[name],
                                 measured_eta=np.hypot(mc, ms), M0_eta=np.hypot(qc, qs),
                                 phase_difference_deg=(phase+90) % 180-90,
                                 **{f"{m}_rmse": np.sqrt(np.mean((g[m]-g.s_meas)**2)) for m in models}))
    sweeps = pd.DataFrame(station_rows).sort_values("dx_m")
    test = poses[poses.split == "test"]
    mse = test[models].sub(test.s_meas, axis=0).pow(2).groupby(test.physical_block).mean()
    rng = np.random.default_rng(20261209)
    draws = rng.integers(len(mse), size=(10_000, len(mse)))
    bootstrap = np.sqrt(mse.to_numpy()[draws].mean(axis=1))
    dif = bootstrap-bootstrap[:, [models.index("M0")]]
    ci = pd.DataFrame(dict(model=models, delta_block_rmse_vs_M0=(np.sqrt(mse.mean())-np.sqrt(mse.M0.mean())).to_numpy(),
                           ci95_lo=np.quantile(dif, .025, axis=0), ci95_hi=np.quantile(dif, .975, axis=0)))
    cols = ["station", "physical_block", "rf_dir", "pose_id", "split", "dx_m", "x_m", "y_m", "psi_deg", "yaw_source",
            "s_meas", "epoch_n", "epoch_sd", "fp_LoS_tx0", "fp_LoS_tx1"]+models+["LUT26_in_sample"]
    args.out.mkdir(parents=True, exist_ok=False)
    for name, table in dict(metrics=metrics, sweeps=sweeps, predictions=poses[cols], validation_trials=trials, test_bootstrap=ci).items():
        table.to_csv(args.out/f"{name}.csv", index=False)
    record = dict(created_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(), exit_code=0,
                  command=sys.argv, source_sha256=sha256(Path(__file__)),
                  input_sha256={file.name:sha256(file) for file in (args.part1, args.part2)},
                  output_sha256={f.name:sha256(f) for f in sorted(args.out.glob("*.csv"))},
                  provisional_mapping="TX0_swapped", selected_fits={"M2":best["M2"][0], "M3":best[m3][0]}, **evidence)
    (args.out/"run_info.json").write_text(json.dumps(record, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print(metrics.round(5).to_string(index=False))
    print(ci.round(5).to_string(index=False))
    print(json.dumps(record["selected_fits"], indent=2))


if __name__ == "__main__":
    main()
