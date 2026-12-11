"""Measured B/C2 EKF using the pinned v2/v4/v5 dynamics and blind s policies."""

from collections import deque

import numpy as np
import pandas as pd


MEASURED_SEEDS = tuple(range(10, 30))
_MEASURED_GATE = 10.83
_MEASURED_HW_HEIGHT = 1.568
_MEASURED_ARW = np.deg2rad(0.08)
_MEASURED_GYRO_RW = np.deg2rad(0.0003) ** 2
_MEASURED_RANGE_RW = 0.01 ** 2 / 100.
_MEASURED_WINDOW = 20
_MEASURED_POLICIES = ("P0_Fixed", "A_Bartlett", "B_DistTrig")
_MEASURED_ARMS = ("H0", "H1", "H2", "H2s")


def _measured_noise_spec(variance, label):
    values = np.asarray(variance, dtype=float)
    if values.shape not in ((), (3,)) or not np.all(np.isfinite(values) & (values > 0.)):
        raise ValueError(f"{label} requires a positive scalar or three positive zone variances")
    return values


def _measured_zone_variance(values, dx):
    if values.ndim == 0:
        return np.full_like(dx, values, dtype=float)
    return values[np.searchsorted((0.8, 2.0), np.abs(dx), side="right")]


def _measured_bartlett(history, floor, rho_max):
    if len(history) < _MEASURED_WINDOW:
        return floor, 0.
    v = np.asarray(history, dtype=float)
    left, right = v[:-1] - v[:-1].mean(), v[1:] - v[1:].mean()
    denom = np.linalg.norm(left) * np.linalg.norm(right)
    rho = float(np.clip((left @ right) / denom, 0., rho_max)) if denom > 0. else 0.
    return (1. + rho) / (1. - rho) * max(floor, float(v.var(ddof=1))), rho


def _measured_joseph(state, covariance, h, innovation, variance, gate):
    ph = np.einsum("sij,sj->si", covariance, h)
    predictive_variance = np.einsum("si,si->s", h, ph) + variance
    if not np.all(np.isfinite(predictive_variance) & (predictive_variance > 0.)):
        raise ValueError("Invalid predictive innovation variance")
    nis = np.square(innovation) / predictive_variance
    accepted = nis <= gate
    gain = ph / predictive_variance[:, None]
    gain[~accepted] = 0.
    state += gain * innovation[:, None]
    ikh = np.eye(5) - np.einsum("si,sj->sij", gain, h)
    covariance[:] = ikh @ covariance @ ikh.swapaxes(1, 2) + np.einsum("si,sj,s->sij", gain, gain, variance)
    return nis, accepted, predictive_variance


def measured_ekf(U, X, *, t0, t1, anchor, init_pose, arm, polarization=None,
                 rss0=None, rrr=None, policy="P0_Fixed", zupt=False,
                 psi0_off_deg=0., seeds=MEASURED_SEEDS, _v4_replay=None):
    """Replay IMU/odom inputs and measured valid transaction rows, without reference access.

    init_pose is (x, y, unwrapped yaw) at the first selected IMU sample. The caller
    supplies a vectorized polarization(x, y, yaw) -> (s, ds/dx, ds/dy, ds/dyaw)
    in drive coordinates, and sweep-only variances (scalar or three distance zones).
    """
    if arm not in _MEASURED_ARMS:
        raise ValueError(f"Unknown measured EKF arm {arm!r}")
    use_r, use_s = arm in ("H1", "H2"), arm in ("H2", "H2s")
    if policy not in _MEASURED_POLICIES and (use_s or policy != "N/A"):
        raise ValueError(f"Unknown measured EKF policy {policy!r}")
    if use_s and not callable(polarization):
        raise ValueError("A polarization callback is required by this arm")
    if _v4_replay is not None and (arm != "H2" or policy != "P0_Fixed" or zupt or psi0_off_deg):
        raise ValueError("Frozen v4 parity callbacks require nominal H2 with ZUPT off")
    if use_r:
        rrr = _measured_noise_spec(rrr, "rrr")
    if use_s:
        rss0 = _measured_noise_spec(rss0, "rss0")

    u = U.loc[U.t.between(t0, t1)]
    txn = X.loc[X.t.between(t0, t1)]
    if "ok" in txn.columns:
        txn = txn.loc[txn["ok"].eq(True)]
    ut, gyro, ds = (u[key].to_numpy(float) for key in ("t", "wz", "ds"))
    tt = txn.t.to_numpy(float)
    if len(ut) < 2 or not np.isfinite(np.column_stack((ut, gyro, ds))).all() or np.any(np.diff(ut) <= 0.):
        raise ValueError("Measured motion input must be finite with strictly increasing time")
    if not len(tt) or not np.isfinite(tt).all() or np.any(np.diff(tt) < 0.):
        raise ValueError("Valid UWB transaction times must be nonempty and nondecreasing")
    if zupt and ("still" not in u.columns or u.still.isna().any()):
        raise ValueError("ZUPT requires frozen finite standstill flags")
    still = u.still.to_numpy(bool) if zupt else np.zeros(len(u), dtype=bool)
    leg_a = txn.pair_leg.eq("A").to_numpy() if use_r else None
    range_m = txn.range_direct_m.to_numpy(float) if use_r else None
    s_meas = txn.s.to_numpy(float) if use_s else None

    seeds = tuple(seeds)
    n = len(seeds)
    if not n or len(set(seeds)) != n or not set(seeds).issubset(MEASURED_SEEDS):
        raise ValueError("Seeds must be drawn without duplicates from the frozen 10–29 grid")
    init_pose = np.asarray(init_pose, dtype=float)
    anchor = np.asarray(anchor, dtype=float)
    if init_pose.shape != (3,) or anchor.shape != (2,) or not np.isfinite(np.r_[init_pose, anchor, psi0_off_deg]).all():
        raise ValueError("Invalid initial pose, anchor, or heading stress magnitude")
    state = np.zeros((n, 5))
    state[:, :3] = [init_pose + np.random.default_rng(seed).normal(0., [0.1, 0.1, np.deg2rad(3.)])
                    for seed in seeds]
    state[:, 2] += np.deg2rad(psi0_off_deg) * np.where((np.asarray(seeds) - 10) % 2 == 0, 1., -1.)
    covariance = np.tile(np.diag([0.01, 0.01, np.deg2rad(max(abs(psi0_off_deg), 3.)) ** 2,
                                  np.deg2rad(0.03) ** 2, 0.1 ** 2]), (n, 1, 1))
    histories = [deque(maxlen=_MEASURED_WINDOW) for _ in seeds]
    last_attempt = np.full((n, 2), np.nan)
    state_trace = np.empty((len(tt), n, 5))
    cov_trace = np.empty((len(tt), n, 5, 5))
    numeric = {name: np.full((len(tt), n), np.nan)
               for name in ("nis_r", "Rrr", "nis_s", "Rss", "rho", "nu_s", "S_ss", "s_hat")}
    flags = {name: np.zeros((len(tt), n), dtype=bool)
             for name in ("eligible_r", "eligible_s", "rejected_r", "rejected_s")}
    xi = 0
    for k in range(1, len(ut)):
        dt = ut[k] - ut[k - 1]
        dpm = 0.5 * (gyro[k] + gyro[k - 1]) * dt
        dpe = dpm - state[:, 3] * dt
        c, s = np.cos(state[:, 2] + dpe / 2.), np.sin(state[:, 2] + dpe / 2.)
        state[:, 0] += ds[k] * c
        state[:, 1] += ds[k] * s
        state[:, 2] += dpe
        f = np.tile(np.eye(5), (n, 1, 1))
        f[:, 0, 2], f[:, 1, 2], f[:, 2, 3] = -ds[k] * s, ds[k] * c, -dt
        q = np.zeros_like(f)
        qs = (0.01 * ds[k]) ** 2 + 1e-8
        q[:, 0, 0], q[:, 1, 1] = qs * c * c + 1e-8, qs * s * s + 1e-8
        q[:, 0, 1] = q[:, 1, 0] = qs * c * s
        q[:, 2, 2] = _MEASURED_ARW ** 2 * dt + (0.01 * dpm) ** 2
        q[:, 3, 3], q[:, 4, 4] = _MEASURED_GYRO_RW * dt, _MEASURED_RANGE_RW * dt
        covariance = f @ covariance @ f.swapaxes(1, 2) + q
        if still[k]:
            h = np.zeros_like(state)
            h[:, 3] = 1.
            _measured_joseph(state, covariance, h, gyro[k] - state[:, 3],
                             np.full(n, _MEASURED_ARW ** 2 / dt), np.inf)

        while xi < len(tt) and tt[xi] <= ut[k]:
            if use_r and leg_a[xi] and 0.5 < range_m[xi] < 15.:
                xy = state[:, :2] - anchor
                rh = np.zeros_like(state)
                if _v4_replay is None:
                    rho_xy = np.hypot(*xy.T)
                    distance = np.hypot(rho_xy, _MEASURED_HW_HEIGHT)
                    prediction = distance + 0.843 + 0.305 * rho_xy / distance
                    gradient = 1. / distance + 0.305 * (1. / ((rho_xy + 1e-9) * distance) - rho_xy / distance ** 3)
                    rh[:, :2] = xy * gradient[:, None]
                else:
                    prediction, rh[:, 0], rh[:, 1] = _v4_replay[0](*state[:, :2].T)
                rh[:, 4] = 1.
                variance = _measured_zone_variance(rrr, xy[:, 0])
                nis, accepted, _ = _measured_joseph(
                    state, covariance, rh, range_m[xi] - (prediction + state[:, 4]), variance, _MEASURED_GATE)
                numeric["nis_r"][xi] = nis
                numeric["Rrr"][xi] = variance
                flags["eligible_r"][xi], flags["rejected_r"][xi] = True, ~accepted

            if use_s and np.isfinite(s_meas[xi]):
                eligible = np.ones(n, dtype=bool)
                if policy == "B_DistTrig":
                    eligible = np.isnan(last_attempt[:, 0]) | (np.linalg.norm(state[:, :2] - last_attempt, axis=1) >= 0.60)
                idx = np.flatnonzero(eligible)
                if len(idx):
                    selected, selected_p = state[idx], covariance[idx]
                    prediction, dhdx, dhdy, dhdpsi = (
                        np.broadcast_to(np.asarray(value, dtype=float), (len(idx),))
                        for value in polarization(*selected[:, :3].T))
                    if not np.isfinite([prediction, dhdx, dhdy, dhdpsi]).all():
                        raise ValueError("Nonfinite polarization callback value or Jacobian")
                    h = np.zeros_like(selected)
                    h[:, 0], h[:, 1], h[:, 2] = dhdx, dhdy, dhdpsi
                    variance = _measured_zone_variance(rss0, selected[:, 0] - anchor[0])
                    if _v4_replay is not None:
                        variance = _v4_replay[1](variance, selected[:, 1])
                    rho = np.zeros(len(idx))
                    if policy != "P0_Fixed":
                        upper = 0.80 if policy == "B_DistTrig" else 0.90
                        variance, rho = np.asarray([
                            _measured_bartlett(histories[index], floor, upper)
                            for index, floor in zip(idx, variance)
                        ]).T
                    innovation = s_meas[xi] - prediction
                    last_attempt[idx] = selected[:, :2]
                    nis, accepted, ss = _measured_joseph(
                        selected, selected_p, h, innovation, variance, _MEASURED_GATE)
                    state[idx], covariance[idx] = selected, selected_p
                    if policy != "P0_Fixed":
                        # Retain attempted innovations only after computing this packet's R.
                        for index, value in zip(idx, innovation):
                            histories[index].append(value)
                    for key, value in (("nis_s", nis), ("Rss", variance), ("rho", rho),
                                       ("nu_s", innovation), ("S_ss", ss), ("s_hat", prediction)):
                        numeric[key][xi, idx] = value
                    flags["eligible_s"][xi, idx], flags["rejected_s"][xi, idx] = True, ~accepted

            state_trace[xi], cov_trace[xi] = state, covariance
            xi += 1
    if not xi or not np.isfinite(state_trace[:xi]).all() or not np.isfinite(cov_trace[:xi]).all():
        raise ValueError("Measured EKF produced an empty or nonfinite trace")
    return dict(t=tt[:xi], seed=np.asarray(seeds), state=state_trace[:xi], P=cov_trace[:xi],
                **{key: value[:xi] for key, value in {**numeric, **flags}.items()})


def measured_seed_metrics(trace, reference):
    """Score a completed blind trace against (t, x, y, unwrapped yaw) reference columns."""
    t = trace["t"]
    t_ref = reference.t.to_numpy(float)
    pose_ref = np.column_stack([np.interp(t, t_ref, reference[col].to_numpy(float))
                                for col in ("x", "y", "yaw")])
    error = trace["state"][:, :, :3] - pose_ref[:, None, :]
    error[:, :, 2] = (error[:, :, 2] + np.pi) % (2. * np.pi) - np.pi
    head = np.rad2deg(error[:, :, 2])
    xy = 100. * np.linalg.norm(error[:, :, :2], axis=2)
    p = trace["P"][:, :, :3, :3]
    l = np.linalg.cholesky(p)
    nees = np.square(np.linalg.solve(l, error[..., None])[..., 0]).sum(axis=2)
    last60 = t > t[-1] - 60.
    abs_head = np.abs(head)
    conv10 = []
    for errors in abs_head.T:
        bad = np.flatnonzero(errors > 10.)
        if not len(bad):
            conv10.append(0.)
        elif bad[-1] == len(t) - 1:
            conv10.append(np.nan)
        else:
            conv10.append(t[bad[-1] + 1] - t[0])
    return pd.DataFrame(dict(
        seed=trace["seed"], xy_rmse_cm=np.sqrt(np.mean(xy ** 2, axis=0)),
        head_rmse_deg=np.sqrt(np.mean(head ** 2, axis=0)),
        xy_p95_cm=np.quantile(xy, 0.95, axis=0), head_p95_deg=np.quantile(abs_head, 0.95, axis=0),
        mirror=(abs_head > 30.).mean(axis=0) > 0.10, mean_nees3=nees.mean(axis=0),
        pose95_coverage=(nees <= 7.814727903251179).mean(axis=0),
        heading95_coverage=(np.abs(error[:, :, 2]) <= 1.96 * np.sqrt(p[:, :, 2, 2])).mean(axis=0),
        conv10_s=conv10, converged10=np.isfinite(conv10), 
        last60_rmse_deg=np.sqrt(np.mean(head[last60] ** 2, axis=0)),
        flipped_180=abs_head[last60].mean(axis=0) > 150.,
        rb_final_m=trace["state"][-1, :, 4], n_txn=len(t),
    ))


# Runner integration follows.

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd


SHORT_RUNS = ("A1_R19B", "A2_R19B", "A2_R20", "S1_R18", "S2_R18", "C2S_R20")
FFD_MODELS = ("M0", "M3_global", "M3_radial", "M3_signed")
MODELS = (*FFD_MODELS, "LUT5", "M4", "M5")
POLICIES = ("A_Bartlett", "P0_Fixed", "B_DistTrig")
REAR0, LAT0 = 2.0476936631970295, 0.00571432716697462
AX_MAP, AY_MAP = 5.3586, 0.0156
SIG_SP = 0.0906
BOOTSTRAP_SEED = 20261211
BOOTSTRAP_DRAWS = 10000
ZONES = ("Near", "Mid", "Far")
DY_BINS = ("LT_0p15", "0p15_TO_0p35", "GE_0p35")
STAGE_METRICS = ("head_rmse_deg", "xy_rmse_cm", "head_p95_deg", "xy_p95_cm")
BASELINES = ("H0", "H1", "M0", "LUT5", "M5")
MEAS_STAGE_SEEDS = tuple(range(10, 30))
QUESTION_ID = "FAFB12R5-MEAS-FFD-TRANSFER"
SOURCE_REFS = {
    "measured_analysis": "046f949b6ab5a874afef00f70b464bb6c9e2a5b2",
    "r13_recordings": "b2438d92d12e396defb014817c4ec099623e49ab",
    "station_eq5": "a5b3b7e0b6019b55e1adac20ce34f37bb57f2470",
    "station_3zone": "beec227b602b03be371825cfa68e79feaf641824",
}


@dataclass
class RecordedDrive:
    controls: pd.DataFrame
    rf: pd.DataFrame
    truth: pd.DataFrame
    offset: np.ndarray
    segments: dict


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record_file(path, receipt, expected_blob=None):
    path = path.resolve(strict=True)
    with path.open("rb") as stream:
        if stream.read(60).startswith(b"version https://git-lfs.github.com/spec/v1"):
            raise ValueError(f"Git LFS pointer must be hydrated: {path}")
    if expected_blob:
        original = path.read_bytes()
        for candidate in (original, original.replace(b"\r\n", b"\n")):
            header = f"blob {len(candidate)}\0".encode()
            if hashlib.sha1(header + candidate).hexdigest() == expected_blob:
                break
        else:
            raise ValueError(f"Pinned Git blob mismatch: {path}")
    digest = file_hash(path)
    receipt[str(path)] = digest
    return path


def json_write(path, value):
    def encode(node):
        if isinstance(node, np.ndarray):
            return node.tolist()
        if isinstance(node, np.generic):
            return node.item()
        if isinstance(node, Path):
            return str(node)
        raise TypeError(type(node).__name__)
    path.write_text(json.dumps(value, default=encode, allow_nan=False, ensure_ascii=False,
                               indent=2) + "\n", encoding="utf-8")


LEGACY_PREP = r'''
import json, os, pickle
from pathlib import Path
import numpy as np
import pandas as pd
from sweep import build
from load import scans, txn, lidar
import mapicp

work = Path(os.environ["WORK"])
mode = os.environ["MEAS_PREP_MODE"]
if mode == "inputs":
    build().to_pickle(work / "sweep_txn.pkl")
    from ekf_meas import inputs
    from model import ST, T, zidx, loso
    from still import still_flags
    from truth import truth

    ST.to_csv(work / "station_table.csv", index=False)
    s_floor, s_floor_details = {}, {}
    for name in ("M4", "M5"):
        _, _, held_out = loso(name)
        groups = held_out.loc[held_out.k.eq("s")].groupby("zone").e
        counts = groups.size().reindex(range(3))
        variances = groups.var(ddof=1).reindex(range(3))
        if not (counts.gt(1).all() and np.isfinite(variances).all()):
            raise ValueError(f"Insufficient stationary polarization LOSO residuals: {name}")
        s_floor[name] = variances.to_list()
        s_floor_details[name] = {"n_pose": counts.to_list(), "bias": groups.mean().reindex(range(3)).to_list()}

    # v4 elevation LOSO range variances, using the stationary sweep only.
    rho = np.hypot(ST.dx, ST.dy).to_numpy()
    d = np.hypot(rho, 1.568)
    X = np.column_stack((np.ones(len(d)), rho / d))
    residuals = [[] for _ in range(3)]
    for i, station in ST.iterrows():
        train = np.arange(len(d)) != i
        c = np.linalg.lstsq(X[train], (ST.r_med - d).to_numpy()[train], rcond=None)[0]
        rows = T[T.new_name.eq(station.station) & T.rng.between(0.5, 15, inclusive="neither")]
        rho_test = np.hypot(rows.dx, rows.dy)
        d_test = np.hypot(rho_test, 1.568)
        e = rows.rng - (d_test + c[0] + c[1] * rho_test / d_test)
        residuals[int(zidx(station.dx))].extend(e.to_list())
    if any(not zone for zone in residuals):
        raise ValueError("Missing stationary range LOSO zone")
    rrr = [float(np.mean(np.square(zone))) for zone in residuals]
    registration = {}
    for run in ("B", "C2"):
        if not (work / f"mapicp_{run}.pkl").is_file():
            with (work / f"scans_{run}.pkl").open("wb") as f:
                pickle.dump(scans(run), f, protocol=pickle.HIGHEST_PROTOCOL)
            mapicp.run(run)
        ref, delta = truth(run)
        u = inputs(run)
        u = u.assign(still=still_flags(run, len(u), u.ds.to_numpy()))
        u.to_csv(work / f"{run}_controls.csv", index=False)
        ref.to_csv(work / f"{run}_truth.csv", index=False)
        rf = txn(run)
        rf.to_csv(work / f"{run}_rf.csv", index=False)
        registration[run] = {"delta_yaw_rad": float(delta), "segments": {}}
        if run == "B":
            L = lidar(run)
            W = L[L.ok].groupby("win").t.agg(["min", "max"])
            registration[run]["segments"]["lap1"] = [float(W.loc["L006", "min"]),
                                                        float(W.loc["T019", "max"])]
    (work / "legacy_inputs.json").write_text(json.dumps({"s_variance": s_floor, "rrr": rrr,
        "s_variance_details": s_floor_details, "registration": registration}, allow_nan=False))

elif mode == "v4":
    # Execute only the pinned v4 calibrator, then the two exact published arms.
    # This process and its in-sample kappa/dyf are isolated from blind Stage B.
    v4 = Path("run_v4.py").resolve()
    source = v4.read_text(encoding="utf-8")
    marker = "\nrows=[]\nfor run in"
    if source.count(marker) != 1:
        raise ValueError("Pinned v4 entry boundary not found")
    prefix = source.split(marker, 1)[0]
    env = {"__file__": str(v4), "__name__": "measured_v4_replay"}
    exec(compile(prefix, str(v4), "exec"), env)
    import inspect, sys
    sys.path.append(os.environ["MEAS_RUNNER_DIR"])
    from run_measured_ffd_ekf import measured_ekf, measured_seed_metrics

    legacy = env["run_ekf2"]
    instrumented = inspect.getsource(legacy)
    for marker, replacement in (
        ("    ut,uw,ud=u.t.values,u.wz.values,u.ds.values", "    samples=[]\n    ut,uw,ud=u.t.values,u.wz.values,u.ds.values"),
        ("            row=x.iloc[xi]; xi+=1", "            row=x.iloc[xi]; xi+=1\n            accepted={}; variance={}"),
        ("                nis[q]+=ni.tolist()", "                accepted[q]=ok.copy(); variance[q]=Rv.copy()\n                nis[q]+=ni.tolist()"),
        ("            tt=row.t; e=", "            samples.append((row.t,St[:,:5].copy(),P[:,:5,:5].copy(),accepted,variance))\n            tt=row.t; e="),
        ("    return per,ex,trace", "    return per,ex,trace,samples"),
    ):
        if instrumented.count(marker) != 1:
            raise ValueError(f"Pinned v4 trace instrumentation marker missing: {marker}")
        instrumented = instrumented.replace(marker, replacement, 1)
    legacy_env = dict(legacy.__globals__)
    exec(compile(instrumented, inspect.getsourcefile(legacy), "exec"), legacy_env)
    output = []
    for run in ("B", "C2"):
        U = env["inputs"](run)
        T, _ = env["truth"](run)
        X = env["txn"](run)
        X = X[X.ok.eq(True)].copy()
        X.loc[X.pair_leg.ne("A"), "range_direct_m"] = np.nan
        lo = max(X.t.min(), T.t.min()) - 0.5
        hi = min(X.t.max(), T.t.max())
        model = env["Model4"](env["ST"], "M5", "elev")
        rss, rrr, dyf, kappa = env["ZS"]["M5"], env["RR"]["elev"], env["DYF"], env["KAP"][run]
        per, diag, _, samples = legacy_env["run_ekf2"](U, X, T, model, "H2", lo, hi, rss=rss,
            rrr=rrr, dyf=dyf, variant="A", kappa_s=kappa)
        anchor = env["AXd"], env["AYd"]
        first_t = U.loc[U.t.between(lo, hi), "t"].iloc[0]
        first_pose = [np.interp(first_t, T.t, T[k]) for k in ("x", "y", "yaw")]
        def polarization(x, y, yaw):
            value, dx, dyaw = model.hs(x, yaw)
            return value, dx, np.zeros_like(dx), dyaw
        def polarization_variance(base, y):
            return kappa * (base * env["dyfac"](y - anchor[1], dyf))
        trace = measured_ekf(U, X, t0=lo, t1=hi, anchor=anchor, init_pose=first_pose,
            arm="H2", polarization=polarization, rss0=rss, rrr=rrr,
            _v4_replay=(model.hr, polarization_variance))
        times, states, covariances, accepted, variance = zip(*samples)
        matched = bool(np.array_equal(times, trace["t"]))
        comparison = {"timestamps_equal": matched, "n_txn": len(times), "n_seed": len(per), "t0": lo, "t1": hi}
        if matched:
            comparison["state_max_abs"] = float(np.max(np.abs(np.stack(states) - trace["state"])))
            comparison["covariance_max_abs"] = float(np.max(np.abs(np.stack(covariances) - trace["P"])))
            for obs, field in (("r", "Rrr"), ("s", "Rss")):
                eligible = np.array([obs in packet for packet in accepted])
                a = np.stack([p.get(obs, np.zeros(len(per), dtype=bool)) for p in accepted])
                comparison[field + "_max_abs"] = float(np.max(np.abs(
                    np.stack([p[obs] for p in variance if obs in p]) - trace[field][eligible])))
                comparison[obs + "_eligibility_equal"] = bool(np.all(trace["eligible_" + obs] == eligible[:, None]))
                comparison[obs + "_acceptance_equal"] = bool(np.array_equal(
                    a, trace["eligible_" + obs] & ~trace["rejected_" + obs]))
        new = measured_seed_metrics(trace, T)
        output.append({"run": run, "head_rmse_deg": float(new.head_rmse_deg.median()),
                       "xy_rmse_cm": float(new.xy_rmse_cm.median()),
                       "head_p95_deg": float(new.head_p95_deg.median()), "xy_p95_cm": float(new.xy_p95_cm.median()),
                       "mirror_seeds": int(new.mirror.sum()), "nees3": float(new.mean_nees3.median()),
                       "rej_s": float(diag["rej_s"]), "n_txn": len(trace["t"]),
                       "legacy": [float(per.head_rmse.median()), float(100 * per.xy_rmse.median())],
                       "comparison": comparison})
    (work / "v4_replayed.json").write_text(json.dumps(output, allow_nan=False))

else:
    raise ValueError(mode)
'''


def legacy_process(args, work, mode):
    env = dict(os.environ, BC2_ROOT=str(args.bc2_root), EQ5_DATA=str(args.eq5_data),
               WORK=str(work), MEAS_PREP_MODE=mode, PYTHONDONTWRITEBYTECODE="1",
               MEAS_RUNNER_DIR=str(Path(__file__).resolve().parent))
    (work / "out").mkdir(exist_ok=True)
    subprocess.run([sys.executable, "-B", "-u", "-c", LEGACY_PREP],
                   cwd=args.analysis_root, env=env, check=True)


def audit_r13(args, hashes):
    for relative in ("station_sweep_points.csv", "station_fits.csv"):
        record_file(args.eq5_data / relative, hashes)
    required = ("ekf_export/bagread.py", "maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz",
                "station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv",
                "station_sweep/DATA_FUSION_20261206/yaw_points.csv")
    for relative in required:
        record_file(args.bc2_root / relative, hashes,
                    BAGREAD_GIT_BLOB if relative == required[0] else None)
    for run in ("B", "C2"):
        root = args.bc2_root / run / "collection"
        record_file(args.bc2_root / "ekf_export" / f"rf_txn_{run}.csv", hashes)
        for relative in ("rosbag/rosbag_0.db3", "capture/rf_odom.jsonl", "capture/lidar_estimate.jsonl",
                         "capture/rf_stream/route_001/clock_fit.json"):
            record_file(root / relative, hashes)


def reuse_reference(args, work, receipt):
    cache = args.prepared_reference
    hashes = receipt["input_sha256"]
    manifest = record_file(cache / "reference_manifest.json", hashes)
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    required = [args.analysis_root / name for name in ("load.py", "mapicp.py")]
    required.append(args.bc2_root / "maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz")
    for run in ("B", "C2"):
        root = args.bc2_root / run / "collection"
        required.extend(root / name for name in ("rosbag/rosbag_0.db3", "capture/rf_odom.jsonl",
            "capture/lidar_estimate.jsonl", "capture/rf_stream/route_001/clock_fit.json"))
    for path in required:
        name = str(path.resolve())
        if data["input_sha256"].get(name) != hashes[name]:
            raise ValueError(f"Prepared reference input SHA-256 does not match: {name}")
    for run in ("B", "C2"):
        filename = f"mapicp_{run}.pkl"
        source = record_file(cache / filename, hashes)
        if data["mapicp_sha256"].get(filename) != hashes[str(source)]:
            raise ValueError(f"Prepared reference SHA-256 does not match: {source}")
        target = work / filename
        shutil.copyfile(source, target)
        if file_hash(target) != hashes[str(source)]:
            raise ValueError(f"Prepared reference changed while copying: {source}")
    receipt["prepared_reference"] = dict(manifest=str(manifest), **data)


def drive_data(controls, rf, truth, offset, extra_segments=None, *, legacy_segments=False):
    if not {"t", "wz", "ds", "still"} <= set(controls):
        raise ValueError("Missing control columns")
    if not {"t", "s", "range_direct_m", "pair_leg", "ok"} <= set(rf):
        raise ValueError("Missing RF columns")
    if not {"t", "x", "y", "yaw"} <= set(truth):
        raise ValueError("Missing reference columns")
    controls = controls.sort_values("t").reset_index(drop=True)
    truth = truth.dropna(subset=["t", "x", "y", "yaw"]).sort_values("t").reset_index(drop=True)
    truth["yaw"] = np.unwrap(truth.yaw.to_numpy())
    rf = rf[rf.ok.eq(True) & np.isfinite(rf.t)].sort_values("t", kind="stable").reset_index(drop=True)
    for label, frame, fields in (("controls", controls, ["t", "wz", "ds"]),
                                 ("reference", truth, ["t", "x", "y", "yaw"])):
        if len(frame) < 2 or not np.isfinite(frame[fields].to_numpy()).all() or not np.all(np.diff(frame.t) > 0):
            raise ValueError(f"Invalid {label} time series")
    if rf.empty or np.shape(offset) != (2,) or not np.isfinite(offset).all():
        raise ValueError("Empty valid RF stream or invalid map offset")
    lo = max(rf.t.iloc[0], truth.t.iloc[0])
    hi = min(rf.t.iloc[-1], truth.t.iloc[-1])
    if legacy_segments:
        lo -= 0.5
    else:
        lo, hi = max(lo, controls.t.iloc[0]), min(hi, controls.t.iloc[-1])
    if lo >= hi:
        raise ValueError("RF, control and reference time spans do not overlap")
    segments = {"full": (lo, hi)}
    for name, (a, b) in (extra_segments or {}).items():
        if not legacy_segments:
            a, b = max(a, lo), min(b, hi)
        if a >= b:
            raise ValueError(f"Empty segment: {name}")
        segments[name] = (a, b)
    return RecordedDrive(controls, rf, truth, np.asarray(offset, float), segments)


def load_r13(work, registrations):
    result = {}
    for run in ("B", "C2"):
        data = [pd.read_csv(work / f"{run}_{name}.csv", float_precision="round_trip")
                for name in ("controls", "rf", "truth")]
        result[run] = drive_data(*data, (REAR0, LAT0), registrations[run]["segments"], legacy_segments=True)
    return result


def v4_gate(args, work, receipt):
    legacy_process(args, work, "v4")
    target = pd.read_csv(args.analysis_root / "out/ekf_v4_summary.csv", float_precision="round_trip")
    target = target[(target.seg == "full") & (target.arm == "H2") & (target.model == "M5") &
                    (target.rbias == "elev") & (target.s_noise == "kappa_s")]
    actual = json.loads((work / "v4_replayed.json").read_text())
    tolerance = 1e-10
    book = []
    for row in actual:
        truth_row = target[target.run.eq(row["run"])]
        if len(truth_row) != 1:
            raise ValueError(f"Missing unique published v4 reference: {row['run']}")
        keys = ("head_rmse_deg", "xy_rmse_cm")
        target_values = truth_row.iloc[0].loc[list(keys)].to_numpy(float)
        raw = np.array([row[key] for key in keys])
        baseline = np.array(row["legacy"])
        diff = np.maximum(abs(np.round(raw, 3) - target_values), abs(np.round(baseline, 3) - target_values))
        comparison = row["comparison"]
        comparison["summary_max_abs"] = float(np.max(abs(raw - baseline)))
        comparison["passed"] = (all(comparison.get(k, False) for k in (
            "timestamps_equal", "r_eligibility_equal", "s_eligibility_equal", "r_acceptance_equal", "s_acceptance_equal"))
            and all(comparison.get(k, np.inf) < tolerance for k in (
            "state_max_abs", "covariance_max_abs", "Rrr_max_abs", "Rss_max_abs", "summary_max_abs")))
        book.append(dict(run=row["run"], published=target_values.tolist(), replay_unrounded=raw.tolist(),
                         legacy_unrounded=baseline.tolist(), max_abs_published_precision=float(diff.max()),
                         new_core_comparison=comparison))
    if sorted(row["run"] for row in book) != ["B", "C2"]:
        raise ValueError("Both v4 full runs are required")
    error = max(row["max_abs_published_precision"] for row in book)
    core_passed = all(row["new_core_comparison"]["passed"] for row in book)
    receipt["v4_replay"] = dict(passed=error < tolerance and core_passed, max_abs=error, tolerance=tolerance,
                                precision="3 decimals, identical to the published v4 writer",
                                calibration="in-sample v4 only", rows=book)
    if error >= tolerance:
        raise ValueError("Measured v4 B/C2 reproduction failed at published precision")
    if not core_passed:
        raise ValueError("New EKF core differs from the frozen v4 trace")
    summary = []
    for row in actual:
        row = {key: value for key, value in row.items() if key not in ("legacy", "comparison")}
        summary.append(dict(**row, seg="full", policy="V4_InSample_Ref", arm="H2", model="M5",
                            zupt=False, init_err_deg=0))
    return summary


def linear_models(station_table, sweep_dir):
    fits = {}
    for name, columns in (("M4", ["c0", "a", "b"]), ("M5", ["e0", "ea", "eb"])):
        fits[name] = (station_table.dx.to_numpy(), station_table[columns].to_numpy(), False)
    training = pd.read_csv(sweep_dir / "forward_replay_inputs/poses.csv", float_precision="round_trip")
    membership = json.loads((sweep_dir / "results/run_info.json").read_text())["train_stations"]
    train = training[training.station.isin(membership)]
    if len(membership) != 5 or train.station.nunique() != 5:
        raise ValueError("LUT5 did not select the five frozen training stations")
    rows = []
    for _, window in train.groupby("station"):
        yaw = window.yaw_rad.to_numpy()
        D = np.column_stack((np.ones(len(yaw)), np.cos(2*yaw), np.sin(2*yaw)))
        rows.append((window.dx_m.median(), np.linalg.lstsq(D, window.s_meas, rcond=None)[0]))
    rows.sort(key=lambda item: item[0])
    fits["LUT5"] = (np.array([item[0] for item in rows]), np.vstack([item[1] for item in rows]), True)
    return fits


def hull_model(knot, coeff, limited, anchor_x):
    if not np.all(np.diff(knot) > 0) or not np.isfinite(coeff).all():
        raise ValueError("Station regression knots must be finite and increasing")
    slopes = np.diff(coeff, axis=0) / np.diff(knot)[:, None]
    legacy_gradient = np.gradient(coeff, knot, axis=0)
    def predict(x, y, yaw):
        x, y, yaw = np.broadcast_arrays(x, y, yaw)
        dx = x - anchor_x
        eta = np.stack((np.ones_like(yaw), np.cos(2*yaw), np.sin(2*yaw)), axis=-1)
        coeff_at_x = np.stack([np.interp(dx, knot, col) for col in coeff.T], axis=-1)
        value = np.sum(coeff_at_x * eta, axis=-1)
        inside = (dx > knot[0]) & (dx < knot[-1])
        if limited:
            idx = np.clip(np.searchsorted(knot, dx, side="right") - 1, 0, len(knot) - 2)
            grad = slopes[idx]
            inside_clip = abs(value) < 1.
        else:
            grad = np.stack([np.interp(dx, knot, col) for col in legacy_gradient.T], axis=-1)
            inside_clip = True
        d_x = np.where(inside & inside_clip, np.sum(grad * eta, axis=-1), 0.)
        d_yaw = np.where(inside_clip, -2*coeff_at_x[..., 1]*np.sin(2*yaw)
                         + 2*coeff_at_x[..., 2]*np.cos(2*yaw), 0.)
        return np.clip(value, -1, 1) if limited else value, d_x, np.zeros_like(d_x), d_yaw
    return predict


def benchmark_models(forward, linear, offset):
    anchor = (AX_MAP-offset[0], AY_MAP-offset[1])
    model = forward.with_map_frame(offset)
    def callback(name):
        def h(x, y, yaw):
            states = np.column_stack((x, y, yaw))
            value, jac = model.predict_and_jacobian(states, name)
            return value, jac[:, 0], jac[:, 1], jac[:, 2]
        return h
    h = {name: callback(name) for name in FFD_MODELS}
    h.update({name: hull_model(*params, anchor[0]) for name, params in linear.items()})
    return model, h, anchor


def ref_positions(ref, times):
    return np.column_stack([np.interp(times, ref.t, ref[col]) for col in ("x", "y", "yaw")])


def open_loop(run, drive, ffd, h, anchor):
    lo, hi = drive.segments["full"]
    lo, hi = max(lo, drive.truth.t.iloc[0]), min(hi, drive.truth.t.iloc[-1])
    rf = drive.rf[drive.rf.t.between(lo, hi) & np.isfinite(drive.rf.s)]
    if rf.empty:
        raise ValueError(f"No valid polarization measurements: {run}")
    ref = ref_positions(drive.truth, rf.t)
    z = np.asarray(rf.s)
    zones = np.searchsorted([0.8, 2.0], abs(ref[:, 0] - anchor[0]), side="right")
    offset_y = abs(ref[:, 1] - anchor[1])
    lateral = np.searchsorted([0.15, 0.35], offset_y, side="right")
    all_rows = np.ones(len(ref), dtype=bool)
    zone_masks = {"ALL": all_rows, **{k: zones == i for i, k in enumerate(ZONES)}}
    dy_masks = {"ALL": all_rows, **{k: lateral == i for i, k in enumerate(DY_BINS)},
                "GE_0p30": offset_y >= 0.30}
    if "txn" in rf:
        adjacent = np.diff(rf.txn.to_numpy(float)) == 1
    else:
        adjacent = np.diff(rf.t.to_numpy()) <= .45
    output = []
    for name in MODELS:
        pred = ffd.predict(ref, name) if name in FFD_MODELS else h[name](*ref.T)[0]
        delta = z - np.asarray(pred)
        if delta.shape != z.shape or not np.isfinite(delta).all():
            raise ValueError(f"Invalid open-loop prediction: {run}/{name}")
        for zone, zone_mask in zone_masks.items():
            for dy_bin, dy_mask in dy_masks.items():
                sel = dy_mask & zone_mask
                selected = delta[sel]
                pairs = sel[:-1] & sel[1:] & adjacent
                a, b = delta[:-1][pairs], delta[1:][pairs]
                rho = (float(np.corrcoef(a, b)[0, 1]) if len(a) >= 3 and min(a.std(), b.std()) > 0
                       else np.nan)
                output.append(dict(run=run, zone=zone, dy_bin=dy_bin, model=name, n_txn=len(selected),
                    s_rmse=np.sqrt(np.mean(selected**2)) if len(selected) else np.nan,
                    s_p90=np.quantile(abs(selected), .90) if len(selected) else np.nan,
                    bias=np.mean(selected) if len(selected) else np.nan, resid_rho1=rho, lag1_pairs=int(pairs.sum())))
    return output


def paired_bootstrap(seed_tables):
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    index = rng.integers(0, len(MEAS_STAGE_SEEDS), (BOOTSTRAP_DRAWS, len(MEAS_STAGE_SEEDS)))
    native, rows = ["head_rmse_deg", "xy_rmse_cm"], []
    for (run, seg, policy, arm, model, zupt, init), primary in seed_tables.items():
        if (policy, model, init) != ("A_Bartlett", "M3_radial", 0):
            continue
        primary = primary.set_index("seed").loc[list(MEAS_STAGE_SEEDS), native].to_numpy()
        for comparator in BASELINES:
            alt_policy, alt_arm = ("NONE", comparator) if comparator in ("H0", "H1") else (policy, arm)
            other = seed_tables[run, seg, alt_policy, alt_arm, comparator, zupt, 0]
            other = other.set_index("seed").loc[list(MEAS_STAGE_SEEDS), native].to_numpy()
            d = np.median(primary, axis=0) - np.median(other, axis=0)
            draws = np.median(primary[index], axis=1) - np.median(other[index], axis=1)
            lower, upper = np.percentile(draws, [2.5, 97.5], axis=0)
            rows.append(dict(run=run, seg=seg, policy=policy, arm=arm, model=model, zupt=zupt, init_err_deg=init,
                             contrast=f"delta_vs_{comparator}", comparator=comparator, n_seeds=len(MEAS_STAGE_SEEDS),
                             draws=BOOTSTRAP_DRAWS, delta_head_rmse_deg=d[0], delta_xy_rmse_cm=d[1],
                             head_ci95_lower=lower[0], head_ci95_upper=upper[0],
                             xy_ci95_lower=lower[1], xy_ci95_upper=upper[1]))
    return pd.DataFrame(rows)


def stage_b_cases():
    cases = []
    for zupt in (False, True):
        cases.extend(("NONE", arm, arm, zupt, 0) for arm in ("H0", "H1"))
        cases.extend((policy, arm, name, zupt, 0) for policy in POLICIES
                     for arm in ("H2", "H2s") for name in MODELS)
    for stress in (10, 30):
        cases.extend(("NONE", arm, arm, True, stress) for arm in ("H0", "H1"))
        cases.extend(("A_Bartlett", "H2", name, True, stress)
                     for name in ("M0", "M3_radial", "LUT5", "M5"))
    return cases


def stage_b_batch(run, seg, drive, h, anchor, floor, rrr, cases):
    rows, init_rows, raw = [], [], {}
    lo, hi = drive.segments[seg]
    active = drive.controls[drive.controls.t.between(lo, hi)]
    if len(active) < 2:
        raise ValueError(f"No control samples in segment: {run}/{seg}")
    first_pose = ref_positions(drive.truth, [active.t.iloc[0]])[0]
    for policy, arm, name, zupt, stress in cases:
        trace = measured_ekf(drive.controls, drive.rf, t0=lo, t1=hi, anchor=anchor,
                             init_pose=first_pose, arm=arm, polarization=h.get(name),
                             rss0=floor.get(name), rrr=rrr,
                             policy="P0_Fixed" if policy == "NONE" else policy,
                             zupt=zupt, psi0_off_deg=float(stress), seeds=MEAS_STAGE_SEEDS)
        per = measured_seed_metrics(trace, drive.truth)
        if set(per.seed) != set(MEAS_STAGE_SEEDS) or len(per) != len(MEAS_STAGE_SEEDS):
            raise ValueError("Incomplete Stage B seed grid")
        info = dict(run=run, seg=seg, policy=policy, arm=arm, model=name, zupt=zupt, init_err_deg=stress)
        rate = float(np.sum(trace["rejected_s"]) / max(np.sum(trace["eligible_s"]), 1))
        row = dict(**info, **{key: float(per[key].median()) for key in STAGE_METRICS},
                   mirror_seeds=int(per.mirror.sum()), nees3=float(per.mean_nees3.median()), rej_s=rate,
                   n_txn=int(per.n_txn.iloc[0]))
        rows.append(row)
        if stress == 0:
            raw[run, seg, policy, arm, name, zupt, stress] = per
        if zupt and (policy in ("NONE", "A_Bartlett")) and arm != "H2s" and name in (
                "H0", "H1", "M0", "M3_radial", "LUT5", "M5"):
            conv = per.loc[per.converged10.astype(bool), "conv10_s"]
            init_rows.append(dict(**row, last60_rmse_deg=float(per.last60_rmse_deg.median()),
                seeds_conv10=int(per.converged10.sum()), conv10_s_median=float(conv.median()) if len(conv) else np.nan,
                flipped_180=int(per.flipped_180.sum())))
    return rows, init_rows, raw


def stage_b_worker_init(bank_kind, bank_paths, fits, drives, linear, floor, rrr):
    from meas_ffd_forward import MeasuredFFDForward, _DirectBank

    forward = MeasuredFFDForward(_DirectBank(bank_paths, bank_kind), fits, {}, {})
    global _STAGE_B_WORKER
    _STAGE_B_WORKER = (drives, {run: benchmark_models(forward, linear, d.offset) for run, d in drives.items()},
                       floor, rrr)


def stage_b_worker_batch(task):
    run, seg, cases = task
    drives, models, floor, rrr = _STAGE_B_WORKER
    _, h, anchor = models[run]
    return stage_b_batch(run, seg, drives[run], h, anchor, floor, rrr, cases)


def stage_b(run, drive, h, anchor, floor, rrr, *, pool=None, workers=1):
    rows, init_rows, raw = [], [], {}
    cases = stage_b_cases()
    chunks = max(8, 3 * workers)
    for seg in drive.segments:
        print(f"{run}/{seg}: Stage B started", flush=True)
        completed = 0
        if pool is None:
            batches = (stage_b_batch(run, seg, drive, h, anchor, floor, rrr, cases),)
        else:
            chunk_size = (len(cases) + chunks - 1) // chunks
            tasks = [(run, seg, cases[i:i+chunk_size]) for i in range(0, len(cases), chunk_size)]
            batches = pool.map(stage_b_worker_batch, tasks)
        for batch_rows, batch_init, batch_raw in batches:
            rows.extend(batch_rows)
            init_rows.extend(batch_init)
            raw.update(batch_raw)
            prior, completed = completed, completed + len(batch_rows)
            if prior // 25 < completed // 25 and completed < len(cases):
                print(f"{run}/{seg}: Stage B {completed}/{len(cases)} ordered cases collected", flush=True)
        print(f"{run}/{seg}: Stage B complete", flush=True)
    return rows, init_rows, raw


def verdict_for(phase, summary, stage_a, references):
    zupt = phase == 2
    table = summary[(summary.seg == "full") & summary.zupt.eq(zupt) & summary.init_err_deg.eq(0)]
    runs = ("B", "C2") if phase == 1 else SHORT_RUNS
    results = {}
    for run in runs:
        all_rows = table[table.run.eq(run)]
        def score(model):
            arm, policy = (model, "NONE") if model in ("H0", "H1") else ("H2", "A_Bartlett")
            found = all_rows[all_rows.model.eq(model) & all_rows.arm.eq(arm) & all_rows.policy.eq(policy)]
            if len(found) != 1:
                raise ValueError(f"Missing comparison: {run}/{model}")
            return found.iloc[0]
        primary = score("M3_radial")
        comparison = ("H0", "H1", "M0") if phase == 1 else ("H0", "M0", "LUT5")
        checks = {model: all(primary[k] < score(model)[k] for k in ("head_rmse_deg", "xy_rmse_cm"))
                  for model in comparison}
        checks["mirror_zero"] = int(primary.mirror_seeds) == 0
        detail = {}
        if phase == 1:
            ref = next(r for r in references if r["run"] == run and r["zupt"] == zupt)
            if ref["n_txn"] != primary.n_txn:
                raise ValueError(f"v4 and blind Stage B sample counts differ: {run}")
            d_heading = float(primary.head_rmse_deg - ref["head_rmse_deg"])
            d_xy = float(primary.xy_rmse_cm - ref["xy_rmse_cm"])
            checks["within_published_v4_margin"] = d_heading <= 1.0 and d_xy <= 3.0
            detail = dict(delta_v4_heading_deg=d_heading, delta_v4_xy_cm=d_xy)
        else:
            large = stage_a[(stage_a.run == run) & (stage_a.zone == "ALL") & (stage_a.dy_bin == "GE_0p30")]
            ab = large.set_index("model")
            has_samples = int(ab.loc["M3_radial", "n_txn"]) > 0
            checks["large_offset_beats_LUT5"] = bool(has_samples and ab.loc["M3_radial", "s_rmse"] <
                                                     ab.loc["LUT5", "s_rmse"]) if has_samples else None
            detail = {"large_offset_n_txn": int(ab.loc["M3_radial", "n_txn"])}
        results[run] = dict(checks=checks, **detail)
    flags = [v for row in results.values() for v in row["checks"].values()]
    decision = "NO_GO" if False in flags else ("INCONCLUSIVE" if None in flags else "GO")
    return dict(decision=decision, selection=dict(seg="full", arm="H2", init_err_deg=0, zupt=zupt), runs=results)

LEGACY_GIT_BLOBS = {
    "ekf_meas.py": "899d73bce08c66a1f8041757481fc472b847376a",
    "ekf_v2.py": "33a31037e9115aea9c8d9091c2475bc62866359b",
    "load.py": "447cedf51fc41ce49bd138e24f0bd19ef4d30cea",
    "model.py": "0ccfecd99879ad2d97374909f4e1c2f0db6800b6",
    "mapicp.py": "0865249012adde28ce91794470d91ba31bbd94eb",
    "truth.py": "1b58ac52b5a547937c7611cf26ce440d26312ffc",
    "still.py": "81c2a2694f23386df5acb5cdff19ac2a8beff892",
    "sweep.py": "cefa9cf05e6fd6a135c8096d83b9520bdeb5a3df",
    "v5common.py": "ec2fae41c05eb6333b27b4f9547648afbf045669",
    "run_v3.py": "40843b21556bcd13bdc51e90d34e027bd466d8f2",
    "run_v4.py": "496a651c526fa9f25ebc706083ce62e4a4ca156d",
    "exp_init.py": "86b2f46ce7aeda2f7b15066beeb314b8df10d575",
    "out/ekf_v4_summary.csv": "093971743ab4b01e49cf2885dacad0b0542982ec"
}
SWEEP_GIT_BLOBS = {
    "run_station_transfer.py": "be6c2a390a5b42192857078713f84d74561bb9db",
    "run_station_transfer_3zone.py": "213e77b94e8daf31a0594351f370a48f44f6a5d3",
    "forward_replay_inputs/poses.csv": "8903c21360765030efcf2f58e04c511445ca21dd",
    "results/fitted_knots.csv": "0ce313c1c20ccf86eb968347474459442797b0bc",
    "results/predictions.csv": "da4e0726142fbeb360bc3f1520aef8c9c55e3da1",
    "results/run_info.json": "ed5f0757ab0c3609fbf7e10ea54f42eadbb1846d"
}
BAGREAD_GIT_BLOB = "6d1e754f261c197274bb5db4c797ff9fb802ccad"

def short_cache(cache, hashes):
    path = record_file(cache / "short_routes_export_report.json", hashes)
    report = json.loads(path.read_text(encoding="utf-8"))
    if not report["complete"]:
        raise ValueError("Short route export is incomplete")
    runs = {}
    for name in SHORT_RUNS:
        meta = report["runs"][name]
        if meta["status"] not in ("READY", "READY_CLOCK_WARNING"):
            raise ValueError(f"Short route not ready: {name}")
        frame = meta.get("frame_transform", report["frame_transform"])
        off = (float(frame["REAR0"]), float(frame["LAT0"]))
        if abs(float(frame.get("published_reference_yaw_to_bc2_yaw_rad", 0.0))) > 1e-12:
            raise ValueError(f"Unsupported short-cache heading frame: {name}")
        for relative, expected in meta["file_sha256"].items():
            file = record_file(cache / name / relative, hashes)
            if hashes[str(file)] != expected:
                raise ValueError(f"Short-route data seal mismatch: {file}")
        cache_files = ("controls.csv", f"rf_txn_{name}.csv", "truth.csv")
        for relative in cache_files:
            if relative not in meta["file_sha256"]:
                raise ValueError(f"Missing short-cache data hash: {name}/{relative}")
        parts = [pd.read_csv(cache / name / f, float_precision="round_trip")
                 for f in cache_files]
        runs[name] = drive_data(*parts, off)
    return runs, report


def available_pair(paths, label, input_hashes):
    files = [Path(p).resolve() for p in paths]
    defects = []
    for f in files:
        if not f.is_file():
            defects.append(dict(path=str(f), reason="missing"))
        else:
            with f.open("rb") as stream:
                if stream.read(60).startswith(b"version https://git-lfs.github.com/spec/v1"):
                    defects.append(dict(path=str(f), reason="Git LFS pointer"))
    if defects:
        return None, dict(label=label, unavailable=defects)
    for f in files:
        record_file(f, input_hashes)
    return tuple(files), None


def default_bank_pair(names, archive):
    current = tuple(Path(name) for name in names)
    beside_archive = tuple(archive.parent / name for name in names)
    if all(path.is_file() for path in current):
        return current
    return beside_archive


def workflow(args, work, receipt):
    from meas_ffd_forward import FFDParityError, load_forward

    hashes = receipt["input_sha256"]
    receipt["current_gate"] = "frozen_input_identities"
    for folder, pins in ((args.analysis_root, LEGACY_GIT_BLOBS), (args.sweep_3zone_dir, SWEEP_GIT_BLOBS)):
        for filename, pin in pins.items():
            record_file(folder / filename, hashes, pin)
    for file in (Path(__file__), Path(__file__).with_name("meas_ffd_forward.py")):
        record_file(file, hashes)

    receipt["current_gate"] = "ffd_los_parity"
    raw_paths = args.bank41 or default_bank_pair(
        ("AWPL_01_FFD_PLUS45_20261210.zip", "AWPL_02_FFD_MINUS45_20261210.zip"), args.corridor_zip)
    dense_paths = args.bank257 or default_bank_pair(
        ("LP_plus45_bank.npz", "LP_minus45_bank.npz"), args.corridor_zip)
    bank41, missing41 = available_pair(raw_paths, "41-bin", hashes)
    bank257, missing257 = available_pair(dense_paths, "257-bin", hashes)
    receipt["bank_path_availability"] = [v for v in (missing41, missing257) if v]
    if bank41 is None and bank257 is None:
        raise ValueError("No complete FFD bank pair is available")
    record_file(args.corridor_zip, hashes)
    try:
        forward = load_forward(args.corridor_zip, args.sweep_3zone_dir, bank41=bank41, bank257=bank257)
    except FFDParityError as exc:
        receipt["eval_ffd_los_q"] = exc.audit
        raise
    receipt["eval_ffd_los_q"] = forward.parity

    receipt["current_gate"] = "r13_assets_and_reference"
    audit_r13(args, hashes)
    if args.prepared_reference is not None:
        reuse_reference(args, work, receipt)
    legacy_process(args, work, "inputs")
    calibration = json.loads((work / "legacy_inputs.json").read_text())
    drives = load_r13(work, calibration["registration"])
    receipt["r13_registration"] = calibration["registration"]

    receipt["current_gate"] = "jacobian_parity"
    jacobian = forward.validate_jacobians({r: d.truth[["x", "y", "yaw"]].to_numpy() for r, d in drives.items()})
    receipt["jacobian"] = jacobian
    if not jacobian["passed"]:
        raise ValueError("FFD transfer Jacobian parity gate failed")

    receipt["current_gate"] = "v4_legacy_replay"
    references = v4_gate(args, work, receipt)

    if args.phase == 2:
        receipt["current_gate"] = "short_route_cache"
        extra, export_report = short_cache(args.short_cache, hashes)
        drives.update(extra)
        json_write(args.out / "short_routes_export_report.json", export_report)

    receipt["current_gate"] = "stationary_calibration"
    linear = linear_models(pd.read_csv(work / "station_table.csv", float_precision="round_trip"), args.sweep_3zone_dir)
    variances = dict(forward.validation_floors, **calibration["s_variance"])
    floor = {name: np.asarray(variances[name], dtype=float) + SIG_SP**2 for name in MODELS}
    rrr = np.asarray(calibration["rrr"], dtype=float)
    if rrr.shape != (3,) or not np.isfinite(rrr).all() or np.any(rrr <= 0) or any(
            x.shape != (3,) or not np.isfinite(x).all() or np.any(x <= 0) for x in floor.values()):
        raise ValueError("Invalid stationary-only zone variance")
    receipt["blinded_variance"] = dict(sweep_variances=variances, Rss0=floor, Rrr=rrr, sig_sp=SIG_SP,
        M4_M5_statistic="centered LOSO sample variance, ddof=1", M4_M5_LOSO=calibration["s_variance_details"],
        Bartlett_window=20, Bartlett_history="previous eligible pre-update innovations, including rejected attempts")
    selection = tuple(drives) if args.runs == "all" else tuple(args.runs.split(","))
    if set(selection) != set(drives) or len(selection) != len(drives):
        raise ValueError("Phase 1 requires B,C2. Phase 2 requires all eight distinct recordings.")
    receipt["passed"] = True
    receipt["current_gate"] = "Stage_A"
    json_write(args.out / "meas_parity.json", receipt)
    print("All numerical preflight gates passed. Starting measured replay.", flush=True)

    rows_a = []
    run_models = {r: benchmark_models(forward, linear, drives[r].offset) for r in selection}
    for run in selection:
        ffd, h, anchor = run_models[run]
        rows_a.extend(open_loop(run, drives[run], ffd, h, anchor))
    a = pd.DataFrame(rows_a)
    a.to_csv(args.out / "stageA_openloop_metrics.csv", index=False)

    receipt["current_gate"] = "Stage_B"
    results, initial, seed_tables = list(references), [], {}
    pool_context = nullcontext()
    if args.workers > 1:
        kind = forward.parity["selected_bank"]
        paths = next(item["paths"] for item in forward.parity["candidates"] if item["bank"] == kind)
        pool_context = ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
            initializer=stage_b_worker_init, initargs=(kind, paths, forward.fits, drives, linear, floor, rrr))
    with pool_context as pool:
        for run in selection:
            _, h, anchor = run_models[run]
            by_scenario, by_offset, raw = stage_b(run, drives[run], h, anchor, floor, rrr,
                                                 pool=pool, workers=args.workers)
            results.extend(by_scenario)
            initial.extend(by_offset)
            seed_tables.update(raw)
    summary = pd.DataFrame(results)
    boot = paired_bootstrap(seed_tables)
    summary.to_csv(args.out / "stageB_ekf_summary.csv", index=False)
    boot.to_csv(args.out / "stageB_ekf_bootstrap.csv", index=False)
    pd.DataFrame(initial).to_csv(args.out / "stageB_init_heading.csv", index=False)

    receipt["current_gate"] = "final_input_recheck"
    for path, expected in hashes.items():
        if file_hash(Path(path)) != expected:
            raise ValueError(f"Frozen input changed during measured evaluation: {path}")
    receipt["verdict"] = verdict_for(args.phase, summary, a, references)
    receipt["output_sha256"] = {p.name: file_hash(p) for p in args.out.iterdir()
                                if p.is_file() and p.name != "meas_parity.json"}
    receipt["current_gate"] = "complete"
    print(receipt["verdict"]["decision"], flush=True)


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="FAFB12R5 measured FFD transfer replay")
    parser.add_argument("--phase", type=int, choices=(1, 2), required=True)
    parser.add_argument("--runs", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bc2-root", type=Path, default=Path(os.environ.get("BC2_ROOT", "data/b_c2_r13_20261211")))
    parser.add_argument("--analysis-root", type=Path, default=here if (here / "ekf_meas.py").is_file() else
                        Path("research/awpl_meas_ekf_bc2_20261211"))
    parser.add_argument("--eq5-data", type=Path, default=Path(os.environ.get(
                        "EQ5_DATA", "research/awpl_station_sweep_eq5_20261209/data")))
    parser.add_argument("--sweep-3zone-dir", type=Path, default=Path(os.environ.get(
                        "SWEEP_3ZONE_DIR", "research/awpl_3zone_lut5_20261210")))
    parser.add_argument("--corridor-zip", type=Path,
                        default=Path("deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip"))
    parser.add_argument("--bank41", type=Path, nargs=2, metavar=("PLUS", "MINUS"))
    parser.add_argument("--bank257", type=Path, nargs=2, metavar=("PLUS", "MINUS"))
    parser.add_argument("--short-cache", type=Path)
    parser.add_argument("--prepared-reference", type=Path,
                        help="Reuse B/C2 Map-ICP outputs sealed in reference_manifest.json")
    parser.add_argument("--workers", type=int, default=1,
                        help="Stage B processes (each loads its own copy of the certified FFD bank)")
    args = parser.parse_args()
    if args.phase == 2 and args.short_cache is None:
        parser.error("--phase 2 requires --short-cache")
    if not 1 <= args.workers <= 61:
        parser.error("--workers must be between 1 and 61")
    for attr in ("out", "bc2_root", "analysis_root", "eq5_data", "sweep_3zone_dir", "corridor_zip", "short_cache",
                 "prepared_reference"):
        path = getattr(args, attr)
        if path is not None:
            setattr(args, attr, path.resolve())
    frozen = [args.bc2_root, args.analysis_root, args.eq5_data, args.sweep_3zone_dir, args.short_cache, args.prepared_reference]
    if any(p is not None and args.out.is_relative_to(p) for p in frozen):
        parser.error("--out must be outside frozen input directories")
    args.out.mkdir(parents=True, exist_ok=False)
    parity = args.out / "meas_parity.json"
    report = dict(passed=False, status="RUNNING", current_gate="argument_validation",
                  phase=args.phase, requested_runs=args.runs, seeds=list(MEAS_STAGE_SEEDS),
                  input_sha256={}, command=[sys.executable, *sys.argv],
                  python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                  question_id=QUESTION_ID, role="IMPLEMENTER", source_refs=dict(SOURCE_REFS), workers=args.workers,
                  started_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat())
    if args.phase == 2:
        report["source_refs"]["short_recordings"] = "93106b2f8a668c1ad2c23610fb78ccee008d9b8f"
    try:
        report["current_gate"] = "governance_provenance"
        from scipy import __version__ as scipy_version
        report["scipy"] = scipy_version
        policy = Path.home() / ".codex" / "research-governance"
        docs = ("COMMON_CONTRACT.md", "ROLE_IMPLEMENTER.md")
        report["governance"] = {name: file_hash(policy / name) for name in docs if (policy / name).is_file()}
        json_write(parity, report)
        with tempfile.TemporaryDirectory(prefix="measured_replay_", dir=args.out) as tmp:
            workflow(args, Path(tmp), report)
    except Exception as exc:
        report.update(status="FAILED", error=f"{type(exc).__name__}: {exc}", exit_code=1,
                      completed_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat())
        if report["current_gate"] not in ("Stage_A", "Stage_B", "final_input_recheck", "complete"):
            report["passed"] = False
        json_write(parity, report)
        raise
    report.update(status="COMPLETED", completed_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat(), exit_code=0)
    json_write(parity, report)


if __name__ == "__main__":
    main()
