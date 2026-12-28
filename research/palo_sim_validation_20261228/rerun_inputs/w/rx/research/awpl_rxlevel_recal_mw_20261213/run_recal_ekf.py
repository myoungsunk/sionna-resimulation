"""Run S2 residual diagnostics or S3 v5 replay with fixed range inputs."""

import argparse
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


RUNS = ("B", "C2")
CALIBRATIONS = ("CURRENT", "PRIMARY", "SENS")
MODELS = ("M5", "M4")
ARMS = ("H0", "H1", "H2", "H2s")
ZONES = ("near", "mid", "far")
COEFFICIENTS = ["c0", "a", "b", "e0", "ea", "eb"]
BOX_OFFSET = {"B": 49.8, "C2": 41.7}
B_LAP_BOUNDARY = 544.2
KAPPA_S = 7.309
DYF = np.array([1.0, 1.68, 1.27])
TIE_DEG = 0.5
MODEL_MIN_IMPROVEMENT = 0.10


def baseline(stage, work):
    """Keep upstream import outputs separate from its pinned stage and S0 evidence."""
    code = stage / "code"
    for name in ("sweep_txn.pkl", "mapicp_B.pkl", "mapicp_C2.pkl"):
        shutil.copyfile(stage / "work" / name, work / name)
    (work / "out").mkdir()
    os.environ.update(BC2_ROOT=str(stage / "inputs"), BC2_WORK=str(work), WORK=str(work),
                      SR_ROOT=str(stage / "short_inputs"), SR_WORK=str(work),
                      EQ5_DATA=str(stage / "eq5"))
    os.environ.pop("TRUTH_DELTA", None)
    sys.path[:0] = [str(code), str(code / "rs")]
    import common_rs
    from ekf_v2 import GATE, SEEDS

    if GATE != 10.83 or list(SEEDS) != list(range(10, 30)):
        raise ValueError("Upstream EKF gate or seed configuration differs from the handover")
    return common_rs


def filter_with_trace(rs):
    """Expose additional per-seed diagnostics only at the upstream return statement."""
    old = 'return per,ex,trace,(np.array([o["t"] for o in out]),eh)'
    new = ('return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,NE,\n'
           '                         np.array([o["ex"] for o in out]),\n'
           '                         np.array([o["ey"] for o in out]),\n'
           '                         np.array([o["rb"] for o in out]))')
    if rs.src.count(old) != 1:
        raise ValueError("Inspect upstream run_ekf5f return format before using the trace")
    namespace = dict(rs.run_ekf5f.__globals__)
    exec(compile(rs.src.replace(old, new), "<upstream run_ekf5f with trace>", "exec"), namespace)
    return namespace["run_ekf5f"]


def station_policies(out, rs):
    coeff = pd.read_csv(out / "station_model_recal.csv").set_index(["calibration", "station"])
    zone = pd.read_csv(out / "zone_table_recal.csv").set_index(["calibration", "model", "zone"])
    if not coeff.index.is_unique or not zone.index.is_unique:
        raise ValueError("Duplicate station or zone model keys")
    if set(coeff.index.get_level_values("calibration")) != set(CALIBRATIONS):
        raise ValueError("Station coefficients must cover the three calibration modes")
    if set(zone.index) != {(cal, model, z) for cal in CALIBRATIONS for model in MODELS for z in ZONES}:
        raise ValueError("Zone table must cover all calibration, model, zone combinations")

    policies = {}
    for cal in CALIBRATIONS:
        st = rs.ST.copy(deep=True)
        side = coeff.loc[cal]
        if set(side.index) != set(st.station):
            raise ValueError(f"{cal}: station identities differ from the baseline")
        values = side.loc[st.station, COEFFICIENTS].to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"{cal}: nonfinite station coefficients")
        if cal == "CURRENT":
            np.testing.assert_allclose(values, st[COEFFICIENTS].to_numpy(), atol=5e-7, rtol=0,
                                       err_msg="CURRENT must retain published station coefficients")
        else:
            st[COEFFICIENTS] = values
        for model in MODELS:
            noise = zone.loc[cal, model].loc[list(ZONES), ["loso_s_rms", "sigma_p"]].to_numpy(float)
            rss = np.sum(noise**2, axis=1)
            if not np.isfinite(noise).all() or np.any(noise < 0) or np.any(rss <= 0):
                raise ValueError(f"{cal} {model}: invalid s noise parameters")
            if cal == "CURRENT":
                rss = rs.ZS[model]
                np.testing.assert_allclose(noise[:, 0]**2 + rs.SIG_SP**2, rss, atol=1e-7, rtol=0,
                                           err_msg="CURRENT must retain published LOSO")
            policies[cal, model] = rs.Model4(st, model, "elev"), rss
    return policies, zone


def drive_input(out, stage, rs, run):
    rs.use_run(run)
    u, truth, base_loaded = rs.load_run(run)
    original = pd.read_csv(stage / "inputs" / "ekf_export" / f"rf_txn_{run}.csv")
    recal = pd.read_csv(out / f"rf_txn_{run}_recal.csv")
    if recal.columns[:len(original.columns)].to_list() != original.columns.to_list():
        raise ValueError(f"{run}: baseline CSV columns must be retained in order")
    pd.testing.assert_frame_equal(recal[original.columns], original, check_dtype=False, check_exact=True)
    recal = recal.loc[recal.ok.eq(True)]
    np.testing.assert_array_equal(recal.txn, base_loaded.txn)
    if not base_loaded.t.is_monotonic_increasing or not np.isfinite(base_loaded.t).all():
        raise ValueError(f"{run}: baseline transaction time is invalid")
    original_s = base_loaded.s.to_numpy(float)
    observations = recal[[f"s_{cal}" for cal in CALIBRATIONS]].to_numpy(float)
    valid = np.isfinite(observations)
    np.testing.assert_array_equal(valid, np.repeat(valid[:, :1], len(CALIBRATIONS), axis=1))
    np.testing.assert_array_equal(valid[:, 0], recal.s_common_valid.to_numpy(dtype=bool))
    np.testing.assert_array_equal(observations[valid[:, 0], 0], original_s[valid[:, 0]])
    if np.isinf(observations).any() or np.any(np.abs(observations[valid]) > 1):
        raise ValueError(f"{run}: invalid s observation")
    return u, truth, base_loaded, observations


def corr(x, y):
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return np.nan
    return float(np.corrcoef(x, y)[0, 1])


def residual_rows(rs, run, truth, x, observations, policies):
    xx, yy, psi = (np.interp(x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
    zone = rs.zidx(xx - rs.AXd)
    rows = []
    for i, cal in enumerate(CALIBRATIONS):
        for model in MODELS:
            residual = observations[:, i] - policies[cal, model][0].hs(xx, psi)[0]
            valid = np.isfinite(residual)
            for j, label in enumerate((*ZONES, "all")):
                chosen = valid & (zone == j) if label != "all" else valid
                paired = chosen[1:] & chosen[:-1]
                rho = corr(residual[:-1][paired], residual[1:][paired])
                rows.append(dict(run=run, calibration=cal, model=model, zone=label,
                                 n_txn=int(chosen.sum()), n_pairs=int(paired.sum()),
                                 rms=float(np.sqrt(np.mean(residual[chosen]**2))) if chosen.any() else np.nan,
                                 lag1_corr=rho, kappa_s_diagnostic=(1 + rho)/(1 - rho) if rho < 1 else np.nan))
    return rows


def segment_definitions(rs, run, x, truth):
    row = rs.STARTS.loc[run]
    end = min(x.t.max(), truth.t.max())
    r2 = dict(rs.bases(run, x, truth))["R2"]
    box = float(row.p01_mono) + BOX_OFFSET[run]
    boundary = float(row.p01_mono) + B_LAP_BOUNDARY
    if not (truth.t.min() <= min(r2, box) < max(r2, box) < end):
        raise ValueError(f"{run}: an evaluation start is outside the usable record")
    if run == "B" and not box < boundary < end:
        raise ValueError("B: specified lap split is outside the box interval")
    return (("R2", r2, end, None), ("box", box, end, boundary if run == "B" else None))


def summary_row(meta, run, basis, arm, start, end, model, cal, segment, lo, hi, end_exclusive,
                truth, obs_t, traces, per):
    tt, heading, horizontal, nees, *_ = traces
    def in_window(t):
        return (t >= lo) & ((t < hi) if end_exclusive else (t <= hi))

    within = in_window(tt)
    if not within.any():
        raise ValueError(f"Empty condition {run} {basis} {segment} {arm} {model} {cal}")
    h, xy, ne, t = heading[within], horizontal[within], nees[within], tt[within]
    relative_t = t - t[0]
    last60 = relative_t > relative_t[-1] - 60
    head_rmse = np.sqrt(np.mean(h**2, axis=0))
    head_p95 = np.percentile(np.abs(h), 95, axis=0)
    xy_rmse = np.sqrt(np.mean(xy**2, axis=0))
    nees_mean = np.mean(ne, axis=0)
    mirror = (np.abs(h) > 30).mean(axis=0) > 0.10
    if segment == "full":
        if not within.all() or not np.array_equal(per.seed, np.arange(10, 30)):
            raise ValueError(f"{run} {basis}: per-seed or time coverage changed")
        for expected, actual in ((per.head_rmse, head_rmse), (per.head_p95, head_p95),
                                 (per.xy_rmse, xy_rmse), (per.nees3, nees_mean), (per.mirror, mirror)):
            np.testing.assert_array_equal(expected, actual)
    pose = truth[in_window(truth.t)]
    route_complete = meta.route_complete
    return dict(run=run, plan_name=meta.plan_name, basis=basis, arm=arm,
                t0_mono=start, duration_s=hi-lo, path_m=float(np.hypot(np.diff(pose.x), np.diff(pose.y)).sum()),
                included=(route_complete == True or hi-lo >= 200), route_complete=route_complete,
                n_txn=int(in_window(obs_t).sum()), kappa_s=(KAPPA_S if arm in ("H2", "H2s") else np.nan),
                head_rmse_deg=float(np.median(head_rmse)), head_p95_deg=float(np.median(head_p95)),
                last60_rmse_deg=float(np.median(np.sqrt(np.mean(h[last60]**2, axis=0)))),
                xy_rmse_cm=float(100*np.median(xy_rmse)), nees3=float(np.median(nees_mean)),
                mirror_seeds=int(mirror.sum()), model=model, calibration=cal, segment=segment,
                eval_start_mono=lo, eval_end_mono=hi, filter_end_mono=end, n_eval_txn=len(t))


def filter_rows(rs, run, u, truth, x, observations, policies, traced_ekf):
    rows = []
    for basis, start, end, lap in segment_definitions(rs, run, x, truth):
        control = {}
        segments = [("full", start, end, False)]
        if lap is not None:
            segments += [("lap1", start, lap, True), ("lap2_partial", lap, end, False)]
        for i, cal in enumerate(CALIBRATIONS):
            obs = x.assign(s=observations[:, i])
            for model in MODELS:
                geometry, rss = policies[cal, model]
                for arm in ARMS:
                    per, _, _, traces = traced_ekf(
                        U=u, X=obs, Tr=truth, model=geometry, arm=arm, t0=start, t1=end,
                        rss=rss, rrr=rs.RR["elev"], dyf=DYF, variant="A", kappa_s=KAPPA_S,
                        zupt=True, s_far_off=False,
                    )
                    if any(not np.isfinite(value).all() for value in traces):
                        raise ValueError(f"Nonfinite EKF trace {run} {basis} {arm} {model} {cal}")
                    if arm in ("H0", "H1"):
                        if arm not in control:
                            control[arm] = traces
                        for actual, expected in zip(traces, control[arm]):
                            np.testing.assert_array_equal(actual, expected, err_msg=f"{run} {basis} {arm} changed")
                    for segment, lo, hi, exclusive in segments:
                        rows.append(summary_row(rs.STARTS.loc[run], run, basis, arm, start, end, model, cal,
                                                segment, lo, hi, exclusive, truth, x.t, traces, per))
        print(f"{run} {basis}: H0/H1 seed-by-seed residual and NEES traces identical", flush=True)
    return rows


def filter_verdict(delta):
    """Changes are new minus CURRENT in degrees, one value per route."""
    if any(x > TIE_DEG for x in delta):
        return "채택 안 함"
    if any(x < -TIE_DEG for x in delta):
        return "채택"
    return "차이 없음"


def judgement(summary, zone):
    selected = summary.query("basis == 'R2' and segment == 'full' and arm == 'H2' and model == 'M5'")
    scores = selected.pivot(index="run", columns="calibration", values="head_rmse_deg").loc[list(RUNS)]
    deltas = scores[["PRIMARY", "SENS"]].sub(scores.CURRENT, axis=0)
    decisions = {cal: filter_verdict(deltas[cal]) for cal in ("PRIMARY", "SENS")}
    lines = ["R2 H2 M5 heading RMSE (deg, seed medians)"]
    for run in RUNS:
        lines.append(f"{run} CURRENT={scores.CURRENT[run]:.6f} "
                     f"PRIMARY={scores.PRIMARY[run]:.6f} ({deltas.PRIMARY[run]:+.6f}) "
                     f"SENS={scores.SENS[run]:.6f} ({deltas.SENS[run]:+.6f})")
    lines += [f"{cal} 필터 판정 = {decision}" for cal, decision in decisions.items()]
    if decisions["PRIMARY"] != decisions["SENS"]:
        lines.append("최종 필터 판정 = 곡선 위쪽에 의존, 보류")
    else:
        lines.append(f"최종 필터 판정 = {decisions['PRIMARY']}")
    for model in MODELS:
        for cal in ("PRIMARY", "SENS"):
            pct = []
            for z in ("near", "mid"):
                current = zone.loc[("CURRENT", model, z), "loso_s_rms"]
                new = zone.loc[(cal, model, z), "loso_s_rms"]
                pct.append((current - new) / current)
            label = "모델 개선" if all(value >= MODEL_MIN_IMPROVEMENT for value in pct) else "모델 개선 기준 미달"
            lines.append(f"{model} {cal} near={pct[0]:+.2%} mid={pct[1]:+.2%} {label}")
    lines.append("H0/H1 동등성 = PASS (공통 평가 시각, 각 seed 위치·heading 오차, range bias, NEES trace)")
    return "\n".join(lines) + "\n"


def main(step, stage, out):
    file = out / ("drive_residuals_recal.csv" if step == "S2" else "ekf_recal_summary.csv")
    decision = out / "recal_judgement.txt"
    if file.exists() or (step == "S3" and decision.exists()):
        raise FileExistsError(f"Refusing to overwrite existing {step} outputs")
    with TemporaryDirectory(prefix="awpl_rxlevel_ekf_", dir=stage.parent) as directory:
        rs = baseline(stage, Path(directory))
        policies, zone = station_policies(out, rs)
        traced = filter_with_trace(rs) if step == "S3" else None
        rows = []
        for run in RUNS:
            u, truth, x, observations = drive_input(out, stage, rs, run)
            if step == "S2":
                rows += residual_rows(rs, run, truth, x, observations, policies)
            else:
                rows += filter_rows(rs, run, u, truth, x, observations, policies, traced)
        table = pd.DataFrame(rows)
        if step == "S2":
            expected = len(RUNS) * len(CALIBRATIONS) * len(MODELS) * (len(ZONES) + 1)
            if len(table) != expected or table.duplicated(["run", "calibration", "model", "zone"]).any():
                raise ValueError("S2 condition coverage is incomplete")
        else:
            expected = (4 + 2) * len(CALIBRATIONS) * len(MODELS) * len(ARMS)
            if len(table) != expected or table.duplicated(["run", "basis", "segment", "arm", "model", "calibration"]).any():
                raise ValueError("S3 condition coverage is incomplete")
            verdict = judgement(table, zone)
            with decision.open("x", encoding="utf-8") as target:
                target.write(verdict)
        with file.open("x", newline="", encoding="utf-8") as target:
            table.to_csv(target, index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("S2", "S3"))
    parser.add_argument("stage", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "out")
    args = parser.parse_args()
    main(args.step, args.stage.resolve(), args.out.resolve())
