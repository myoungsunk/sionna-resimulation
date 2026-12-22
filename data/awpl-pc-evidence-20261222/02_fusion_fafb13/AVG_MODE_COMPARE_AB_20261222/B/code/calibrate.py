"""Recompute the offline C6 calibration, excluding all drive data."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "coefficients.json").read_bytes())
GEOM, COV = CFG["geometry"], CFG["covariance"]
HEIGHT = GEOM["height_difference_m"]
B0 = CFG["range_model"]["b0_m_fixed"]
EDGES = COV["bin_edges_m"][1:-1]
COEFFS = ["c0", "a", "b"]
FIELDS = ["dx", "dy", *COEFFS, "r_med"]


def read(name):
    return pd.read_csv(ROOT / name, float_precision="round_trip")


def check(x, y):
    np.testing.assert_allclose(x, y, rtol=0, atol=1e-11)


def slant(dx, dy):
    d = np.hypot(dx, dy)
    ell = np.hypot(d, HEIGHT)
    return ell, (d / ell) ** 2


def fit_slope(table):
    ell, sin2 = slant(table.dx.to_numpy(), table.dy.to_numpy())
    error = table.r_med.to_numpy() - ell - B0
    return float(np.linalg.lstsq(sin2[:, None], error, rcond=None)[0][0])


def correlation(table, residual, channel):
    # Adjacent retained transactions from the same pose. No cross-pose pairs.
    ids = table.pose_row.to_numpy()
    mask = ids[1:] == ids[:-1]
    r = np.asarray(residual)
    c = float(np.corrcoef(r[1:][mask], r[:-1][mask])[0, 1])
    stats = dict(n=len(r), poses=int(table.pose_row.nunique()), pairs=int(mask.sum()),
                 lag1=c, kappa=(1+c)/(1-c))
    for key, value in stats.items():
        check(value, COV[channel + "_correlation"][key])
    return stats


def calibrate():
    poses = read("inputs/poses.csv")
    ranges = read("inputs/range_for_Vr.csv")
    packet = read("inputs/polarization.csv")
    leg_a = read("inputs/range_for_kappa.csv")
    original = read("calibration/sweeps_26.csv")
    stations = read("calibration/stations_22.csv")
    check([len(original), len(stations), len(poses), len(ranges)], [26, 22, 895, 26283])
    # Per-sweep M4 fits use one s per pose and one median range per sweep.
    rows = []
    for name in original.station:
        p = poses.loc[poses.station == name]
        r = ranges.loc[ranges.new_name == name]
        angle = 2 * np.deg2rad(p.psi_deg)
        design = np.c_[np.ones(len(p)), np.cos(angle), np.sin(angle)]
        c = np.linalg.lstsq(design, p.s_PRIMARY, rcond=None)[0]
        rows.append([name, p.dx_m.median(), p.y_m.median()-GEOM["map_anchor_m"][1], *c, r.rng.median()])
    records = pd.DataFrame(rows, columns=["station", *FIELDS])
    check(records[FIELDS], original[FIELDS])
    groups = records.dx.diff().ge(GEOM["station_merge_gap_m"]).cumsum()
    merged = records.groupby(groups)[FIELDS].mean()
    check(merged, stations[FIELDS])
    ell, sin2 = slant(merged.dx, merged.dy)
    nearest = ell.idxmin()
    check(sin2.loc[nearest], 0)
    check(merged.r_med.loc[nearest], CFG["range_model"]["nadir_median_m"])
    check(merged.r_med.loc[nearest] - HEIGHT, B0)
    slope = fit_slope(merged)
    check(slope, CFG["range_model"]["b1_m_fitted"])
    residuals = read("calibration/station_residuals_22.csv")
    check(100*(merged.r_med - ell - B0 - slope*sin2), residuals.residual_cm)
    held = [100*(merged.r_med[i]-ell[i]-B0-fit_slope(merged.drop(i))*sin2[i])
            for i in merged.index]
    check(held, residuals.held_out_cm)

    # Historical variance folds use all 26 sweep visits before merging.
    predicted = poses.copy()
    predicted["pred_s"] = np.nan
    predicted["zone"] = -1
    per_bin = [[], [], []]
    for i, row in records.iterrows():
        keep = records.drop(i)
        zone = int(np.digitize(abs(row.dx), EDGES))
        r = ranges.loc[ranges.new_name == row.station]
        length, f = slant(r.dx, r.dy)
        per_bin[zone].extend(r.rng - (length + B0 + fit_slope(keep)*f))
        ix = predicted.station == row.station
        p = predicted.loc[ix]
        angle = 2 * np.deg2rad(p.psi_deg)
        c0, a, b = [np.interp(p.dx_m, keep.dx, keep[k]) for k in COEFFS]
        predicted.loc[ix, "pred_s"] = c0 + a*np.cos(angle) + b*np.sin(angle)
        predicted.loc[ix, "zone"] = zone

    def attach(frame):
        data = frame.merge(predicted, on="pose_row", how="left", validate="many_to_one")
        if data.pred_s.isna().any():
            raise ValueError("Missing pose prediction")
        return data.sort_values(["pose_row", "txn"])

    tx = attach(packet)
    a = attach(leg_a)
    length, f = slant(a.dx_m, a.y_m - GEOM["map_anchor_m"][1])
    cr = correlation(a, a.range_direct_m - (length + B0 + slope*f), "range")
    cs = correlation(tx, tx.s - tx.pred_s, "polarization")
    kr, ks = round(cr["kappa"], 2), round(cs["kappa"], 2)
    check([kr, ks], [COV["kappa_r"], COV["kappa_s"]])
    sigma = float(tx.groupby("pose_row").s.std().median())
    check(sigma, COV["sigma_packet_s"])
    vr = np.array([np.mean(np.square(v)) for v in per_bin])
    vs = (predicted.s_PRIMARY-predicted.pred_s).pow(2).groupby(predicted.zone).mean().to_numpy() + sigma**2
    knots = read("calibration/variance_knots.csv")
    for key, value in [("V_r_m2", vr), ("V_s", vs), ("R_rr_m2", kr*vr), ("R_ss", ks*vs)]:
        check(value, COV[key])
        check(value, knots[key])
    check(knots.d_m, COV["horizontal_knots_m"])
    check(knots.kappa_r, kr)
    check(knots.kappa_s, ks)
    return dict(sweeps=len(records), stations=len(merged), b0_fixed_m=B0, b1_fitted_m=slope,
                range=cr, polarization=cs, kappa_r=kr, kappa_s=ks, sigma_packet_s=sigma,
                range_counts=list(map(len, per_bin)), V_r_m2=vr.tolist(), V_s=vs.tolist())


if __name__ == "__main__":
    print(json.dumps(calibrate(), indent=2))
