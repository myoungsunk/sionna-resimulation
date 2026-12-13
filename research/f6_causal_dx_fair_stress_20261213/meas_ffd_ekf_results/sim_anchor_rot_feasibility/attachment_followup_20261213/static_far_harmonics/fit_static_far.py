"""Fit matched 2-yaw harmonic contrasts in the static and A2 far sets."""

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
sys.path.insert(0, str(ROOT))
import meas_ffd_forward as ffd
from run_measured_ffd_ekf import benchmark_models, ref_positions

RT_CACHE = OUT.parents[1] / "rt_cache"
STATIC = RT_CACHE / "static_899"
STATIC_MANIFEST = RT_CACHE / "RT_CACHE_MANIFEST_STATIC.json"
A2 = OUT.parent / "A1_R19B_A2_R20_LOCAL_DATA/A2_R20_Far_RESIDUALS.csv"
SWEEP = ROOT / "deliverables/AWPL_3ZONE_GITHUB_20261210/payload"
ARCHIVE = ROOT / "deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"
BANK = ROOT / "artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git"
BANKS = tuple(BANK / f"LP_{port}_bank.npz" for port in ("plus45", "minus45"))
FREEZE = ROOT / "meas_ffd_ekf_results/step1b_across_freeze/step1b_parity.json"
SHORT = ROOT / "meas_ffd_ekf_results/phase2_short_cache"
SHORT_EXPORT = SHORT / "short_routes_export_report.json"
A2_TRUTH = SHORT / "A2_R20/truth.csv"
A2_RF = SHORT / "A2_R20/rf_txn_A2_R20.csv"
PRIOR_REPLAY = OUT.parent / "far_replay/replay.py"
GOVERNANCE = Path("C:/Users/Myoungsun Kim/.codex/research-governance")
STATIC_SOURCES = {
    "measured": "s_meas",
    "frozen_m3_global": "s_pred_M3_global",
    "rt_ideal_los_3tap": "s_rt_los",
    "rt_ideal_full_3tap": "s_rt_full",
}


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def wrap180(degrees):
    return (degrees + 90) % 180 - 90


def station_fit(yaw_deg, values):
    angles = np.deg2rad(yaw_deg)
    design = np.column_stack((np.ones(len(angles)), np.cos(2 * angles), np.sin(2 * angles)))
    p, _, rank, singular = np.linalg.lstsq(design, values, rcond=None)
    if rank != 3 or not np.isfinite(p).all():
        raise ValueError("Harmonic fit is nonfinite or underidentified")
    residual = values - design @ p
    phase_angles = np.unique(np.round(np.asarray(yaw_deg) % 180, 8))
    max_gap = np.diff(np.r_[phase_angles, phase_angles[0] + 180]).max()
    return dict(n_rows=len(angles), unique_yaw_180=len(phase_angles),
                max_yaw_gap_180_deg=max_gap, design_condition=singular[0] / singular[-1],
                s0=p[0], cos2=p[1], sin2=p[2], eta=np.hypot(p[1], p[2]),
                psi0_deg=wrap180(np.rad2deg(np.arctan2(p[2], p[1])) / 2),
                fit_rmse=np.sqrt(np.mean(residual**2)),
                fit_r2=1 - np.mean(residual**2) / np.var(values))


def summarize(table, groups):
    rows = []
    for keys, g in table.groupby(groups, sort=True):
        eta = g.eta
        angle = complex(np.exp(2j * np.deg2rad(g.psi0_deg)).mean())
        rows.append(dict(zip(groups, keys), n_station_takes=len(g), n_pose_rows=int(g.n_rows.sum()),
                         eta_min=eta.min(), eta_med=eta.median(), eta_max=eta.max(),
                         psi0_min_deg=g.psi0_deg.min(), psi0_max_deg=g.psi0_deg.max(),
                         psi0_axial_mean_deg=wrap180(np.rad2deg(np.angle(angle)) / 2),
                         phase_coherence=abs(angle), eta_over_m3_med=g.eta_over_m3.median(),
                         psi0_minus_m3_min_deg=g.psi0_minus_m3_deg.min(),
                         psi0_minus_m3_max_deg=g.psi0_minus_m3_deg.max()))
    return pd.DataFrame(rows)


def main():
    run_utc = datetime.now(ZoneInfo("UTC")).isoformat()
    # Sanity check on uneven yaw and wrap. Both coordinates are imposed independently.
    yaw = np.array([-171, -125, -70, -53, -10, 19, 48, 50, 90, 130, 170])
    fit = station_fit(yaw, .11 + .42 * np.cos(2 * np.deg2rad(yaw - 112)))
    np.testing.assert_allclose([fit["s0"], fit["eta"], fit["psi0_deg"]], [.11, .42, -68], atol=1e-13)

    receipt = json.loads(STATIC_MANIFEST.read_text(encoding="utf-8"))
    for name in ("POSES.csv", "FEATURES.csv"):
        assert sha(STATIC / name) == receipt["sets"]["static_899"]["files_sha256"][name]
    parity = json.loads(FREEZE.read_text(encoding="utf-8"))
    frozen_fit = SWEEP / "results/fitted_knots.csv"
    assert sha(frozen_fit) == parity["frozen_global_model"]["source_sha256"]

    poses = pd.read_csv(STATIC / "POSES.csv", float_precision="round_trip").rename_axis("pose_row").reset_index()
    feature = pd.read_csv(STATIC / "FEATURES.csv", float_precision="round_trip")
    ideal = feature[feature.alpha_deg.eq(0)].pivot(index="pose_row", columns="max_depth", values="s_ideal")
    ideal = ideal.rename(columns={0: "s_rt_los", 3: "s_rt_full"})
    assert len(poses) == 899 and poses.station.nunique() == 26
    assert list(ideal.columns) == ["s_rt_los", "s_rt_full"]
    assert ideal.index.equals(pd.Index(poses.pose_row))
    assert poses.pose_id.is_unique
    poses = poses.join(ideal, on="pose_row")
    dx = poses.dx_m
    side = np.select([dx.between(-3.3, -2.0), dx.between(2.0, 3.0), dx.eq(-3.3137)],
                     ["Far-x", "Far+x", "Far-x boundary"], default="")
    data = poses.assign(side=side).loc[side != ""].copy()
    assert data.groupby("side").station.nunique().to_dict() == {"Far+x": 6, "Far-x": 4, "Far-x boundary": 1}

    default_forward = ffd.load_forward(ARCHIVE, SWEEP, bank257=BANKS)
    forward = default_forward.with_map_frame((0., 0.))
    assert forward.parity["passed"] and forward.parity["selected_bank"] == "direct_257"
    states = data[["x_map_m", "y_map_m", "yaw_rad"]].to_numpy()
    data["s_pred_M3_global"] = forward.predict(states, "M3_global")
    station_rows = []
    for station, group in data.groupby("station", sort=True):
        fields = ["side", "dx_m", "x_map_m", "y_map_m", "split", "physical_block"]
        assert group[fields].nunique().eq(1).all()
        assert np.isfinite(group[list(STATIC_SOURCES.values()) + ["yaw_deg"]]).all(axis=None)
        reference = station_fit(group.yaw_deg, group.s_pred_M3_global)
        for source, column in STATIC_SOURCES.items():
            row = station_fit(group.yaw_deg, group[column])
            station_rows.append(dict(station=station, **group.iloc[0][fields].to_dict(), source=source,
                                     **row, eta_over_m3=row["eta"] / reference["eta"],
                                     psi0_minus_m3_deg=wrap180(row["psi0_deg"] - reference["psi0_deg"])))
    stations = pd.DataFrame(station_rows)
    side_summary = summarize(stations, ["side", "source"])

    a2_all = pd.read_csv(A2, float_precision="round_trip")
    assert len(a2_all) == 375 and a2_all.txn.is_unique
    a2_states = np.column_stack((a2_all.x_map_m, a2_all.y_map_m, np.deg2rad(a2_all.yaw_deg)))
    a2_all = a2_all.rename(columns={"s_pred_M3_global": "s_pred_M3_global_exported",
                                    "s_meas_minus_s_pred": "s_meas_minus_s_pred_exported"})
    a2_all["s_pred_M3_global"] = forward.predict(a2_states, "M3_global")
    a2_all["s_meas_minus_s_pred"] = a2_all.s_meas - a2_all.s_pred_M3_global
    old_prediction = default_forward.predict(a2_states, "M3_global")
    prediction_check = np.max(np.abs(old_prediction - a2_all.s_pred_M3_global_exported))
    corrected_difference = np.max(np.abs(a2_all.s_pred_M3_global - a2_all.s_pred_M3_global_exported))
    assert prediction_check < 1e-11, prediction_check

    for path in (SHORT_EXPORT, A2_TRUTH, A2_RF):
        assert sha(path) == parity["input_sha256"][str(path)]
    short_receipt = json.loads(SHORT_EXPORT.read_text(encoding="utf-8"))
    frame = short_receipt["runs"]["A2_R20"]["frame_transform"]
    offset = frame["REAR0"], frame["LAT0"]
    assert abs(frame["published_reference_yaw_to_bc2_yaw_rad"]) < 1e-12
    truth = pd.read_csv(A2_TRUTH, float_precision="round_trip")
    drive_states = ref_positions(truth, a2_all.t_mono_s.to_numpy())
    corrected_map_positions = drive_states[:, :2] + offset
    np.testing.assert_allclose(a2_states[:, :2], corrected_map_positions, atol=1e-10, rtol=0)
    np.testing.assert_allclose(np.exp(1j*a2_states[:, 2]), np.exp(1j*drive_states[:, 2]), atol=1e-10, rtol=0)
    _, callbacks, _ = benchmark_models(default_forward, {}, offset)
    prediction_callback, *_ = callbacks["M3_global"](*drive_states.T)
    callback_check = np.max(np.abs(prediction_callback - a2_all.s_pred_M3_global))
    assert callback_check < 1e-11, callback_check
    a2_rf = pd.read_csv(A2_RF, float_precision="round_trip")
    a2_truth_rf = a2_all[["txn", "t_mono_s"]].merge(a2_rf, on="txn", validate="one_to_one")
    assert len(a2_truth_rf) == len(a2_all)
    np.testing.assert_array_equal(a2_truth_rf.t_mono_s, a2_all.t_mono_s)
    np.testing.assert_array_equal(a2_truth_rf.s, a2_all.s_meas)
    a2 = a2_all.query("txn <= 205")
    assert len(a2) == 200
    a2_rows = []
    for window, group in (("txn_le_205", a2), ("txn_le_80", a2.query("txn <= 80")),
                          ("txn_120_to_205", a2.query("txn >= 120"))):
        reference = station_fit(group.yaw_deg, group.s_pred_M3_global)
        sources = {k: STATIC_SOURCES[k] for k in ("measured", "frozen_m3_global")}
        sources["m3_global_exported_with_extra_offset"] = "s_pred_M3_global_exported"
        for source, column in sources.items():
            row = station_fit(group.yaw_deg, group[column])
            a2_rows.append(dict(window=window, source=source, txn_first=group.txn.min(), txn_last=group.txn.max(),
                                dx_min_m=group.dx_m.min(), dx_max_m=group.dx_m.max(), y_min_m=group.y_map_m.min(),
                                y_max_m=group.y_map_m.max(), yaw_min_deg=group.yaw_deg.min(),
                                yaw_max_deg=group.yaw_deg.max(), **row, eta_over_m3=row["eta"]/reference["eta"],
                                psi0_minus_m3_deg=wrap180(row["psi0_deg"] - reference["psi0_deg"])))

    tables = dict(STATIC_FAR_FIT_INPUTS=data, STATIC_FAR_HARMONICS=stations,
                  STATIC_FAR_SIDE_SUMMARY=side_summary, A2_R20_ROTATION_INPUTS=a2,
                  A2_R20_ROTATION_HARMONICS=pd.DataFrame(a2_rows), A2_R20_FAR_RESIDUALS_CORRECTED=a2_all)
    for name, table in tables.items():
        table.to_csv(OUT / f"{name}.csv", index=False, lineterminator="\n")
    inputs = [STATIC / "POSES.csv", STATIC / "FEATURES.csv", STATIC_MANIFEST, A2, FREEZE,
              Path(ffd.__file__), SHORT_EXPORT, A2_TRUTH, A2_RF, PRIOR_REPLAY, ROOT / "run_measured_ffd_ekf.py", *(GOVERNANCE / file for file in ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md"))]
    manifest = dict(role="IMPLEMENTER", question_id="F6_ANCHOR_ROT_FAR_HARMONICS_20261213",
                    run_utc=run_utc, status="COMPLETE", command=f"python {Path(__file__).as_posix()}",
                    runtime=dict(python=sys.version, numpy=np.__version__, pandas=pd.__version__),
                    input_sha256={**forward.parity["input_sha256"], **{str(p): sha(p) for p in inputs}},
                    output_sha256={p.name: sha(p) for p in [Path(__file__), *(OUT / f"{x}.csv" for x in tables)]},
                    model="Unweighted s = s0 + eta*cos(2*(yaw-psi0)). Axial phase in [-90,90), station-take weighted equally.",
                    static_coordinate="Banding by frozen static dx_m; the -3.3137 m take is outside [-3.3,-2.0].",
                    m3_geometry="Frozen forward map-frame model uses stored measured anchor [5.3586,0.0156,1.8].",
                    ideal_geometry="Frozen static cache alpha=0 per-pose 3-tap Ideal; RT anchor [5.3564,0,1.8].",
                    interpretation="Retrospective descriptive contrast. Nearby station takes need not be independent; mechanism not identified.",
                    checks=dict(rt_csv_sha_matches=True, frozen_global_fit_sha_matches=True, synthetic_fit=True,
                                a2_export_reproduced_with_default_drive_to_map_translation_max_abs=float(prediction_check),
                                a2_m3_map_frame_correction_max_abs=float(corrected_difference),
                                a2_m3_frozen_drive_callback_max_abs=float(callback_check), static_pose_rows_total=len(poses),
                                static_selected_takes=data.station.nunique(), static_selected_rows=len(data)))
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(stations.loc[stations.source.eq("measured"), ["station", "dx_m", "n_rows", "eta", "psi0_deg",
                  "max_yaw_gap_180_deg", "fit_r2"]].to_string(index=False))
    print(side_summary.to_string(index=False))
    print(pd.DataFrame(a2_rows)[["window", "source", "eta", "psi0_deg", "unique_yaw_180", "max_yaw_gap_180_deg",
                                "design_condition", "fit_r2"]].to_string(index=False))


if __name__ == "__main__":
    main()
