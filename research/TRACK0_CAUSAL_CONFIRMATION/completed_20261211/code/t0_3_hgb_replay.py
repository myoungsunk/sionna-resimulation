#!/usr/bin/env python3
"""B169 BASE replay and paired L1-L3 using provenance-bound HGB predictions."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from datetime import datetime, timezone
from zipfile import ZipFile

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

import numpy as np
import pandas as pd

PINS = {
    "P2_original_validation.zip": "265b586283cbd3e50333530463ad1578a41bd0f7932b94b3728dfd87355dd4c1",
    "P2_source_snapshot.zip": "9691d5b96141331734ac726b3b82c1b33f2d55e60721b64dd61080e399e8f36d",
}
BANKS = {
    "LP_plus45_bank.npz": "b29ae471a64617eacb0cf02ddbbcc3b2db190de171fba85f05dddb9cec0c453b",
    "LP_minus45_bank.npz": "39729fe9f02cf80119a8492be8fcc43e08e2e9e00beebda2909e7c9819c76eb9",
}
PIN = "91d7adf40d92bf28269ee2bdbf308b4de4a100db"
SCORE_SHA = "e8156a02026506cefe3bf145a7ab61c18bc5a9fbc419ca984e1b43164b1ef4b7"
M_CORE_SHA = "17dee7ff6c2ed0b09dc5b1ec1d24370110b14a4595587af9611f58871195fd04"
P0 = "research/EKF3_INDEPENDENT_20261013/P0_INPUT_MANIFEST.json"
V2 = "results/DRIVE_SIM_HEADING_SENSOR_V2_20261010/RUN_01a124ff/source/src"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verified(path, expected):
    digest = sha(path)
    if expected != digest:
        raise ValueError(f"Wrong SHA-256 for {path}: {digest}")
    return digest


def verify_member(archive, actual, name, manifest):
    data = archive.read(name)
    digest = hashlib.sha256(data).hexdigest()
    manifest[str(actual)] = verified(actual, digest)


def branch_update(mc, x, P, z, h, H, mu, R, force=None):
    if force is None:
        y, C, _, acc, _ = mc.update(x[None], P[None], z, h, H, mu[None], R[None], R[None], np.ones(1))
        return y[0], C[0], bool(acc[0])
    if not force:
        return x.copy(), P.copy(), False
    H, h = H[0], h[0]
    S = H @ P @ H.T + R
    K = np.linalg.solve(.5 * (S + S.T), H @ P).T
    y = x + K @ (z - h - mu)
    y[2] = mc.wrap(y[2])
    A = np.eye(4) - K @ H
    C = A @ P @ A.T + K @ R @ K.T
    return y, .5 * (C + C.T), True


def replay(mc, motion, model, case, ticks, truth, bias, z, mu, R, *, override=None, frozen=None, stepwise=None):
    controls, x0 = motion.build_positive_bias_controls(ticks, truth, bias)
    np.testing.assert_allclose(controls["t_s"], ticks, atol=1e-3, rtol=0)
    np.testing.assert_allclose(controls["dt_s"][1:], np.diff(ticks), atol=1e-3, rtol=0)
    x = np.r_[x0, 0.]
    P = np.diag(np.r_[motion.INITIAL_POSE_STD ** 2, motion.BIAS_PRIOR_STD ** 2])
    trace = {k: [] for k in ("x", "P", "prior", "Pprior", "used")}
    for k, obs in enumerate(z):
        if stepwise is not None:
            x, P = stepwise["prior"][k], stepwise["Pprior"][k]
        elif k:
            x, P = motion.predict_one(x, P, *(controls[c][k] for c in ("ds_odom", "dtheta_gyro", "dt_s")))
        h, H = model.batch(x[None], case)
        trace["prior"].append(x.copy())
        trace["Pprior"].append(P.copy())
        m = mu[k] if override is None else np.array([mu[k, 0], override[k]])
        x, P, used = branch_update(mc, x, P, obs, h, H, m, R[k], None if frozen is None else frozen[k])
        trace["x"].append(x.copy())
        trace["P"].append(P.copy())
        trace["used"].append(used)
    return {**{k: np.asarray(v) for k, v in trace.items()}, "dr_time": np.asarray(controls["t_s"])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--p2-package", required=True, type=Path)
    p.add_argument("--pinned-scores", required=True, type=Path)
    p.add_argument("--pinned-m-core", required=True, type=Path)
    p.add_argument("--hgb-vector", type=Path)
    p.add_argument("--hgb-sha256")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--routes", nargs="+", choices=("R2", "R4", "R5"), default=None)
    p.add_argument("--vector-provenance", type=Path)
    a = p.parse_args()
    if bool(a.hgb_vector) != bool(a.hgb_sha256):
        p.error("Pass both --hgb-vector and --hgb-sha256 for the provenance-bound B169 predictions")
    if a.routes and (len(a.routes) != len(set(a.routes)) or not a.vector_provenance):
        p.error("Scoped replay requires unique routes and --vector-provenance")
    a.out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    package = a.p2_package.resolve()
    src = package / "p2"
    inputs = {str(package / name): verified(package / name, expected) for name, expected in PINS.items()}
    verified(a.pinned_scores, SCORE_SHA)
    verified(a.pinned_m_core, M_CORE_SHA)
    scores = pd.read_csv(a.pinned_scores).query("channel == 'full'").set_index(["case", "bias", "arm"])
    hgb = None
    if a.hgb_vector:
        inputs[str(a.hgb_vector)] = verified(a.hgb_vector, a.hgb_sha256)
        hgb = pd.read_csv(a.hgb_vector, float_precision="round_trip").set_index(["case", "pose_id"], verify_integrity=True)
    provenance = None
    if a.vector_provenance:
        inputs[str(a.vector_provenance)] = sha(a.vector_provenance)
        provenance = json.loads(a.vector_provenance.read_text(encoding="utf-8"))
        if provenance["vector_sha256"] != a.hgb_sha256:
            raise ValueError("Provenance vector digest mismatch")
    for relative in ("research/EKF4_RANGE_S_STAGED_20261014", "research/FFD_P0P3_20261016", V2):
        sys.path.insert(0, str(src / relative))
    sys.path.insert(0, str(a.pinned_m_core.resolve().parent))
    from source_model import SourceFFD
    from qclean_uwb.drivesim.pattern_apply import Bank
    from qclean_uwb.drivesim.observation import cir_batch, first_path_batch
    import r2_bias_replay as motion
    import m_core as mc
    if Path(mc.__file__).resolve() != a.pinned_m_core.resolve():
        raise ValueError("Imported m_core from wrong path")
    manifest = json.loads((src / P0).read_text(encoding="utf-8"))
    cases = [case for case in manifest["cases"] if a.routes is None or case["route"] in a.routes]
    if hgb is not None and set(hgb.index.get_level_values("case")) != {case["id"] for case in cases}:
        raise ValueError("HGB vector case coverage does not match requested scope")
    banks = []
    for name, expected in BANKS.items():
        path = package / name
        inputs[str(path)] = verified(path, expected)
        with np.load(path, allow_pickle=False) as data:
            banks.append(Bank(dict(data)))
    model = SourceFFD(banks=banks)
    rows, repro, alignment = [], {}, {}
    component_rows = []
    bg_rows = []
    saved = package / "p2_artifacts"
    with ZipFile(package / "P2_source_snapshot.zip") as source, ZipFile(package / "P2_original_validation.zip") as validation:
        verify_member(source, src / P0, P0, inputs)
        for name in ("source_model", "p0_initial", "r2_bias_replay", "p3_rf_adapter4", "core", "p3_frozen_inputs",
                     "r2_bias_audit", "qclean_uwb.drivesim.pattern_apply", "qclean_uwb.drivesim.observation",
                     "qclean_uwb.drivesim.sensor_v2", "qclean_uwb.drivesim.sensors", "qclean_uwb.drivesim.hs_lut",
                     "qclean_uwb.scenarios.corridor"):
            module_path = Path(sys.modules[name].__file__).resolve()
            verify_member(source, module_path, module_path.relative_to(src).as_posix(), inputs)
        tables = []
        for filename in ("OBSERVATION_FEATURES_LABELS.csv.gz", "OOF_PARAMETERS.csv.gz"):
            relative = f"prepared/{filename}"
            path = saved / relative
            verify_member(validation, path, relative, inputs)
            tables.append(pd.read_csv(path))
        feat, par = tables
        for case in cases:
            name = case["id"]
            print(f"Replay B169 {name}", flush=True)
            route = next(r for r in manifest["routes"] if r["id"] == case["route"])
            timeline = src / route["path"]
            samples = src / case["samples_path"]
            verify_member(source, timeline, route["path"], inputs)
            verify_member(source, samples, case["samples_path"], inputs)
            tl = pd.read_csv(timeline).set_index("pose_id", verify_integrity=True)
            rf_meta = pd.read_json(samples).set_index("pose_id", verify_integrity=True)
            verify_member(source, src / case["full_path"], case["full_path"], inputs)
            raw = np.load(src / case["full_path"], mmap_mode="r", allow_pickle=False)
            assert len(raw) == len(rf_meta) and rf_meta.index.is_unique
            source_rows = np.asarray(rf_meta.index.get_indexer(tl.index))
            assert np.all(source_rows >= 0)
            rf_obs = first_path_batch(cir_batch(raw[source_rows, :, :, 0]), 1950000)
            features = feat[(feat.case == name) & (feat.channel == "full")].set_index("pose_id", verify_integrity=True)
            base = par[(par.case == name) & (par.channel == "full") & (par.model == "POWER_DIAG")].set_index("pose_id", verify_integrity=True)
            for bias in ("B0", "L2"):
                key = f"{name}/{bias}"
                rel = f"separate-rs-final-replay-{name}-39376076166/{name}_full_{bias}_TRACE.npz"
                path = saved / rel
                verify_member(validation, path, rel, inputs)
                with np.load(path, allow_pickle=False) as data:
                    old = dict(data)
                ticks, ids, truth = old["t_s"], old["pose_id"], old["truth_scoring_only"]
                eval_ticks = ticks >= 30.
                np.testing.assert_array_equal(tl.index, ids)
                gt_timeline = tl.loc[ids, ["x", "y", "yaw_body_deg"]].to_numpy(float)
                gt_timeline[:, 2] = np.radians(gt_timeline[:, 2])
                np.testing.assert_allclose(truth, gt_timeline, atol=5.1e-7, rtol=0)
                np.testing.assert_allclose(features.loc[ids, ["x_eval", "y_eval", "yaw_eval_rad"]], gt_timeline, atol=5.1e-7, rtol=0)
                np.testing.assert_allclose(ticks, tl.loc[ids, "t_s"], atol=1e-3, rtol=0)
                rf_time = tl.loc[rf_meta.loc[ids].index, "t_s"].to_numpy()
                alignment[key] = {"max_abs_rf_gt_s": float(np.max(abs(rf_time - ticks))),
                                  "rf_timestamp_source": "timeline joined by source RF pose_id",
                                  "separate_rf_time_column": "t_s" in rf_meta, "observations_match_raw_RF": True}
                z = features.loc[ids, ["range_m", "s_fp"]].to_numpy(float)
                np.testing.assert_allclose(z[:, 0], rf_obs["range_m"], atol=1e-10, rtol=0)
                np.testing.assert_allclose(z[:, 1], rf_obs["s"], atol=1e-10, rtol=0)
                mu = base.loc[ids, ["mu_r", "mu_s"]].to_numpy(float)
                p0 = base.loc[ids]
                R = np.empty((len(ids), 2, 2))
                R[:, 0, 0], R[:, 1, 1] = p0.Vr, p0.Vs
                R[:, 0, 1] = R[:, 1, 0] = p0.Crs
                j = list(old["arms"]).index("POWER_DIAG")
                np.testing.assert_allclose(mu, old["mu"][:, j], atol=1e-11, rtol=0)
                np.testing.assert_allclose(R, old["R"][:, j], atol=1e-11, rtol=0)
                l0 = replay(mc, motion, model, case, ticks, truth, bias, z, mu, R)
                np.testing.assert_allclose(rf_time, l0["dr_time"], atol=1e-3, rtol=0)
                alignment[key]["max_abs_rf_dr_s"] = float(np.max(abs(rf_time - l0["dr_time"])))
                x_diff = float(np.max(abs(l0["x"] - old["state"][:, j])))
                P_diff = float(np.max(abs(l0["P"] - old["cov"][:, j])))
                assert x_diff < 1e-9 and P_diff < 1e-9
                np.testing.assert_array_equal(l0["used"], old["accepted"][:, j])
                traces = {"L0": l0}
                if hgb is not None:
                    override = hgb.loc[[(name, k) for k in ids], "mu_s_hgb"].to_numpy(float)
                    if not np.isfinite(override).all():
                        raise ValueError(f"Nonfinite HGB predictions in {key}")
                    traces["L1"] = replay(mc, motion, model, case, ticks, truth, bias, z, mu, R, override=override, frozen=l0["used"], stepwise=l0)
                    traces["L2"] = replay(mc, motion, model, case, ticks, truth, bias, z, mu, R, override=override, frozen=l0["used"])
                    traces["L3"] = replay(mc, motion, model, case, ticks, truth, bias, z, mu, R, override=override)
                for mode in ("L1", "L2"):
                    if mode in traces:
                        np.testing.assert_array_equal(traces[mode]["used"], l0["used"])
                base_error = np.degrees(mc.wrap(l0["x"][:, 2] - truth[:, 2]))
                record = {"L0_published_deg": float(scores.loc[(name, bias, "BASE"), "heading_rmse_deg"]),
                          "L3_published_deg": float(scores.loc[(name, bias, "A_HGB_PV"), "heading_rmse_deg"]),
                          "max_L0_state_error": x_diff, "max_L0_cov_error": P_diff, "L0_mask_exact": True}
                mses, rmses = {}, {}
                for mode, trace in traces.items():
                    angle = np.degrees(mc.wrap(trace["x"][:, 2] - truth[:, 2]))
                    rmse = float(np.sqrt(np.mean(angle[eval_ticks] ** 2)))
                    mses[mode] = float(np.mean(angle[eval_ticks] ** 2))
                    rmses[mode] = rmse
                    d2 = angle**2 - base_error**2
                    active = l0["used"] & eval_ticks
                    rows.append({"case": name, "bias": bias, "mode": mode,
                                 "step_loss_rate": float(np.mean(d2[active] > 0)) if mode == "L1" else None,
                                 "mean_delta_e2": float(np.mean(d2[active])) if mode == "L1" else None,
                                 "H_rmse_deg": rmse,
                                 "XY_rmse_cm": 100 * np.sqrt(np.mean(np.sum((trace["x"][eval_ticks, :2] - truth[eval_ticks, :2])**2, axis=1))),
                                 "gate_mismatch_cnt": int(np.count_nonzero(trace["used"] != l0["used"])),
                                 "final_bg_dps": float(np.degrees(trace["x"][-1, 3]))})
                    if mode in ("L0", "L3"):
                        record[f"{mode}_rerun_deg"] = rmse
                        assert abs(rmse - record[f"{mode}_published_deg"]) < 1e-8, (key, mode, record)
                    if mode in ("L0", "L3"):
                        arm = "BASE" if mode == "L0" else "A_HGB_PV"
                        official = scores.loc[(name, bias, arm)]
                        xy_m = float(rows[-1]["XY_rmse_cm"] / 100)
                        ne = float(np.mean(trace["used"][eval_ticks]))
                        assert abs(xy_m - official["xy_rmse_m"]) < 1e-8, (key, mode, xy_m)
                        assert abs(ne - official["accepted_fraction"]) < 1e-12, (key, mode, ne)
                        record[f"{mode}_xy_m_abs_error"] = abs(xy_m - official["xy_rmse_m"])
                        record[f"{mode}_accept_fraction_abs_error"] = abs(ne - official["accepted_fraction"])
                    if mode == "L1":
                        np.testing.assert_allclose(trace["prior"], l0["prior"], atol=0, rtol=0)
                        np.testing.assert_allclose(trace["Pprior"], l0["Pprior"], atol=0, rtol=0)
                        np.testing.assert_allclose(angle[~l0["used"]], base_error[~l0["used"]], atol=1e-12, rtol=0)
                        assert abs(mses["L1"] - mses["L0"] - np.sum(d2[active]) / np.count_nonzero(eval_ticks)) < 1e-10
                if hgb is not None:
                    mode_bg = {mode: np.degrees(trace["x"][:, 3]) for mode, trace in traces.items()}
                    bg_rows.extend({
                        "case": name, "bias": bias, "pose_id": int(ids[k]), "t_sec": float(ticks[k]),
                        **{f"{mode}_bg_dps": float(values[k]) for mode, values in mode_bg.items()},
                        "L2_minus_L0_bg_dps": float(mode_bg["L2"][k] - mode_bg["L0"][k]),
                    } for k in range(len(ids)))
                    frozen = l0["used"]
                    natural = traces["L3"]["used"]
                    component_rows.append({
                        "case": name, "bias": bias,
                        "score_frames": int(np.count_nonzero(eval_ticks)),
                        "accepted_local_frames": int(np.count_nonzero(frozen & eval_ticks)),
                        "direct_mse_deg2": mses["L1"] - mses["L0"],
                        "closed_loop_mse_deg2": mses["L2"] - mses["L1"],
                        "gate_rerouting_mse_deg2": mses["L3"] - mses["L2"],
                        "net_mse_deg2": mses["L3"] - mses["L0"],
                        "rmse_ratio_l3_l0": rmses["L3"] / rmses["L0"],
                        "added_by_l3": int(np.count_nonzero(natural & ~frozen)),
                        "dropped_by_l3": int(np.count_nonzero(frozen & ~natural)),
                    })
                repro[key] = record
    expected = len(cases) * 2
    assert len(repro) == len(alignment) == expected and len(rows) == expected * (4 if hgb is not None else 1)
    summary = None
    if hgb is not None:
        assert len(component_rows) == expected
        component_out = a.out / "t0_3_hgb_components.csv"
        pd.DataFrame(component_rows).to_csv(component_out, index=False)
        bg_out = a.out / "t0_3_bg_trajectory.csv"
        pd.DataFrame(bg_rows).to_csv(bg_out, index=False)
        summary = {"components_sha256": sha(component_out),
                   "bg_trajectory_sha256": sha(bg_out),
                   "max_component_sum_error_deg2": max(abs(c["direct_mse_deg2"] + c["closed_loop_mse_deg2"] +
                                                          c["gate_rerouting_mse_deg2"] - c["net_mse_deg2"]) for c in component_rows)}
    output = a.out / "t0_3_hgb_loop_decomp.csv"
    pd.DataFrame(rows).to_csv(output, index=False)
    (a.out / "t0_3_receipt.json").write_text(json.dumps({
        "status": "PASS" if hgb is not None else "INCOMPLETE_MISSING_FROZEN_HGB",
        "question": "T0-3",
        "scope": {"routes": a.routes or ["R2", "R4", "R5"], "cases": [case["id"] for case in cases],
                  "conditions": expected, "unrun_cases": [case["id"] for case in manifest["cases"] if case not in cases]},
        "validation_basis": "L0 archive state/P/mask and B169 L0/L3 archived aggregate scores",
        "parameters_adopted": False, "vector_provenance": provenance, "decomposition": summary,
        "governance": {"COMMON_CONTRACT.md": "a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb",
                       "ROLE_IMPLEMENTER.md": "2380fb1fe7302870a6c2d825cc2e65a73e91138677e095b4e51db43ab9ea90da"},
        "pin": PIN, "role": "IMPLEMENTER_SELF_CHECK", "script_sha256": sha(Path(__file__)),
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "numpy": np.__version__, "argv": sys.argv,
        "alignment": alignment, "reproduction": repro, "input_sha256": inputs,
        "source_csv_sha256": sha(a.pinned_scores), "m_core_sha256": sha(a.pinned_m_core),
        "output_sha256": sha(output), "new_training": False,
        "L1_window": "t>=30, L0 accepted packets, paired local posterior error",
        "L0_L3_window": "t>=30, all frames for state scores; gate mismatches over all frames",
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

