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


def _measured_bartlett(history, floor, rho_max, kappa_min=1.):
    if len(history) < _MEASURED_WINDOW:
        return floor * kappa_min, 0.
    v = np.asarray(history, dtype=float)
    if v.ndim == 2:
        left, right = v[:-1] - v[:-1].mean(0), v[1:] - v[1:].mean(0)
        denom = np.linalg.norm(left, axis=0) * np.linalg.norm(right, axis=0)
        rho = np.clip(np.divide((left * right).sum(0), denom, out=np.zeros_like(denom),
                                where=denom > 0.), 0., rho_max)
        return np.maximum(kappa_min, (1. + rho) / (1. - rho)) * np.maximum(floor, v.var(0, ddof=1)), rho
    left, right = v[:-1] - v[:-1].mean(), v[1:] - v[1:].mean()
    denom = np.linalg.norm(left) * np.linalg.norm(right)
    rho = float(np.clip((left @ right) / denom, 0., rho_max)) if denom > 0. else 0.
    return max(kappa_min, (1. + rho) / (1. - rho)) * max(floor, float(v.var(ddof=1))), rho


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
                 psi0_off_deg=0., seeds=MEASURED_SEEDS, _v4_replay=None,
                 elev_coefficients=(0.843, 0.305), _observability=None):
    """Replay IMU/odom inputs and measured valid transaction rows, without reference access.

    init_pose is (x, y, unwrapped yaw) at the first selected IMU sample. The caller
    supplies a vectorized polarization(x, y, yaw) -> (s, ds/dx, ds/dy, ds/dyaw)
    in drive coordinates, and sweep-only variances (scalar or three distance zones).
    """
    if arm not in _MEASURED_ARMS:
        raise ValueError(f"Unknown measured EKF arm {arm!r}")
    use_r, use_s = arm in ("H1", "H2"), arm in ("H2", "H2s")
    if policy not in (*_MEASURED_POLICIES, "A_Bartlett_floor5") and (use_s or policy != "N/A"):
        raise ValueError(f"Unknown measured EKF policy {policy!r}")
    if use_s and not callable(polarization):
        raise ValueError("A polarization callback is required by this arm")
    if _v4_replay is not None and (arm != "H2" or policy != "P0_Fixed" or zupt or psi0_off_deg):
        raise ValueError("Frozen v4 parity callbacks require nominal H2 with ZUPT off")
    obs_rule, obs_tau = _observability if _observability is not None else ("none", 0.)
    if _observability is not None and (obs_rule not in ("none", "hard", "soft") or
            not np.isfinite(obs_tau) or (obs_tau != 0. if obs_rule == "none" else obs_tau <= 0.) or
            (use_s and policy != "A_Bartlett_floor5")):
        raise ValueError("Invalid Phase 2B observability configuration")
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
    floor5_history = deque(maxlen=_MEASURED_WINDOW) if policy == "A_Bartlett_floor5" else None
    if obs_rule == "hard" and use_s:
        hard_history = np.empty((_MEASURED_WINDOW, n))
        hard_count = np.zeros(n, dtype=int)
        history_order = np.arange(_MEASURED_WINDOW)[:, None]
    last_attempt = np.full((n, 2), np.nan)
    state_trace = np.empty((len(tt), n, 5))
    cov_trace = np.empty((len(tt), n, 5, 5))
    numeric = {name: np.full((len(tt), n), np.nan)
               for name in ("nis_r", "Rrr", "nis_s", "Rss", "rho", "nu_s", "S_ss", "s_hat")}
    flags = {name: np.zeros((len(tt), n), dtype=bool)
             for name in ("eligible_r", "eligible_s", "rejected_r", "rejected_s")}
    if _observability is not None:
        numeric["obs_gpsi"] = np.full((len(tt), n), np.nan)
        numeric["obs_inflate_factor"] = np.full((len(tt), n), np.nan)
        flags["obs_skipped"] = np.zeros((len(tt), n), dtype=bool)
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
                    b0, b1 = elev_coefficients
                    prediction = distance + b0 + b1 * rho_xy / distance
                    gradient = 1. / distance + b1 * (1. / ((rho_xy + 1e-9) * distance) - rho_xy / distance ** 3)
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
                    if _observability is not None:
                        gpsi = np.abs(dhdpsi)
                        numeric["obs_gpsi"][xi, idx] = gpsi
                        if obs_rule == "hard":
                            keep = gpsi >= obs_tau
                            flags["obs_skipped"][xi, idx[~keep]] = True
                            idx, selected, selected_p = idx[keep], selected[keep], selected_p[keep]
                            prediction, dhdx, dhdy, dhdpsi = (
                                value[keep] for value in (prediction, dhdx, dhdy, dhdpsi))
                    h = np.zeros_like(selected)
                    h[:, 0], h[:, 1], h[:, 2] = dhdx, dhdy, dhdpsi
                    variance = _measured_zone_variance(rss0, selected[:, 0] - anchor[0])
                    if _v4_replay is not None:
                        variance = _v4_replay[1](variance, selected[:, 1])
                    rho = np.zeros(len(idx))
                    if obs_rule == "hard":
                        inflated = 5. * variance
                        ready = hard_count[idx] >= _MEASURED_WINDOW
                        if ready.any():
                            members = idx[ready]
                            order = (history_order + hard_count[members]) % _MEASURED_WINDOW
                            inflated[ready], rho[ready] = _measured_bartlett(
                                hard_history[order, members], variance[ready], 0.90, kappa_min=5.)
                        variance = inflated
                    elif floor5_history is not None:
                        variance, rho = _measured_bartlett(floor5_history, variance, 0.90, kappa_min=5.)
                    elif policy != "P0_Fixed":
                        upper = 0.80 if policy == "B_DistTrig" else 0.90
                        variance, rho = np.asarray([
                            _measured_bartlett(histories[index], floor, upper)
                            for index, floor in zip(idx, variance)
                        ]).T
                    if obs_rule == "soft":
                        factor = np.maximum(1., (obs_tau / np.maximum(gpsi, 1e-3)) ** 2)
                        variance *= factor
                        numeric["obs_inflate_factor"][xi, idx] = factor
                    elif _observability is not None:
                        numeric["obs_inflate_factor"][xi, idx] = 1.
                    innovation = s_meas[xi] - prediction
                    last_attempt[idx] = selected[:, :2]
                    nis, accepted, ss = _measured_joseph(
                        selected, selected_p, h, innovation, variance, _MEASURED_GATE)
                    state[idx], covariance[idx] = selected, selected_p
                    if obs_rule == "hard":
                        hard_history[hard_count[idx] % _MEASURED_WINDOW, idx] = innovation
                        hard_count[idx] += 1
                    elif floor5_history is not None:
                        floor5_history.append(innovation)
                    elif policy != "P0_Fixed":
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
if mode == "stationary":
    build().to_pickle(work / "sweep_txn.pkl")
    from model import ST
    ST.to_csv(work / "station_table.csv", index=False)

elif mode == "inputs":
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
    if not report["complete"] or not all(report.get(f"gate_e{i}", {}).get("passed") for i in range(3)):
        raise ValueError("Short route export is incomplete")
    e1 = report["gate_e1"]
    for run in ("B", "C2"):
        check = e1["rows"][run]
        if not check["passed"] or any(
            not (0 <= check["metrics"][key]["max_abs"] < 1e-12)
            or check["metrics"][key]["n_compared"] <= 0 or check["metrics"][key]["n_missing_mismatch"]
            for key in ("s", "range_direct_m")
        ):
            raise ValueError(f"B/C2 RF parser regression is invalid: {run}")
    if report["source_commits"]["short_routes"] != "93106b2f8a668c1ad2c23610fb78ccee008d9b8f":
        raise ValueError("Unexpected short-route source revision")
    exporter = record_file(Path(__file__).with_name("export_short_routes.py"), hashes)
    if hashes[str(exporter)] != report["exporter_sha256"]:
        raise ValueError("Short cache was made by a different exporter")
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
        for relative in (*cache_files, f"scans_{name}.pkl", f"mapicp_{name}.pkl"):
            if relative not in meta["file_sha256"]:
                raise ValueError(f"Missing short-cache data hash: {name}/{relative}")
        parts = [pd.read_csv(cache / name / f, float_precision="round_trip")
                 for f in cache_files]
        if not {"Hxx", "Hyy", "rms_m", "fit_gap_s", "low_icp_quality"} <= set(parts[2]):
            raise ValueError(f"Short-cache reference lacks ICP quality fields: {name}")
        drive = drive_data(*parts, off)
        support = meta["rf_control_reference_overlap_s"]
        lo, hi = float(support["start"]), float(support["end"])
        if not np.isfinite([lo, hi]).all() or lo >= hi or (
                lo < max(drive.controls.t.iloc[0], drive.truth.t.iloc[0]) or
                hi > min(drive.controls.t.iloc[-1], drive.truth.t.iloc[-1])):
            raise ValueError(f"Invalid short-route evaluation window: {name}")
        drive.segments["full"] = (lo, hi)
        rf = drive.rf[drive.rf.t.between(lo, hi)]
        counts = dict(n_txn=len(rf), n_valid_s=int(np.isfinite(rf.s).sum()),
                      n_valid_leg_a=int((rf.pair_leg.eq("A") & rf.range_direct_m.between(
                          .5, 15., inclusive="neither")).sum()))
        if not counts["n_txn"] or any(meta["evaluation"][key] != value for key, value in counts.items()):
            raise ValueError(f"Short-cache evaluation counts disagree with its RF rows: {name}")
        runs[name] = drive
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


def run_phase1b_ablation(args, work, task=None, *, receipt=None, forward=None, drives=None, linear=None):
    """Run the controlled Phase 1B grid, or one condition in a spawned worker."""
    common = "K_V4_InSample"
    raw, floor5 = "A_Bartlett_raw", "A_Bartlett_floor5"
    all_zones = "H2_AllZones"
    fixed = {"K_Fixed_1": 1., "K_Fixed_5": 5., "K_Fixed_8": 8.}
    range_modes = {
        all_zones: ("H2", (0, 1, 2), 1.),
        "H2_NoNearRange": ("H2", (1, 2), 1.),
        "H2_KappaR3": ("H2", (0, 1, 2), 3.),
        "H2s_PolarOnly": ("H2s", (), 1.),
        "H0_NoRF": ("H0", (), 1.),
    }
    if task is not None:
        global _PHASE1B_WORKER
        if globals().get("_PHASE1B_WORKER", (None,))[0] != work:
            import importlib
            from types import SimpleNamespace

            legacy_work = work / f"ablation_worker_{os.getpid()}"
            (legacy_work / "out").mkdir(parents=True)
            for leaf in ("sweep_txn.pkl", "mapicp_B.pkl", "mapicp_C2.pkl"):
                shutil.copyfile(work / leaf, legacy_work / leaf)
            env = dict(BC2_ROOT=str(args.bc2_root), EQ5_DATA=str(args.eq5_data), WORK=str(legacy_work))
            saved_env = {key: os.environ.get(key) for key in env}
            saved_path = sys.path[:]
            saved_bytecode = sys.dont_write_bytecode
            try:
                os.environ.update(env)
                sys.path.insert(0, str(args.analysis_root))
                sys.dont_write_bytecode = True
                legacy = importlib.import_module("v5common")
            finally:
                sys.path[:] = saved_path
                sys.dont_write_bytecode = saved_bytecode
                for key, value in saved_env.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value

            # v5common already derives the ZUPT-capable replay from frozen run_ekf2.
            # These bounded changes add the 2D observation, online Rss, and diagnostics.
            source = legacy.src
            for old, new in (
                ("def run_ekf5(", "def run_ekf2("),
                ("psi0_sig_deg=3.0,zupt=False,", "psi0_sig_deg=3.0,zupt=False,kappa_min=None,"),
                ("    xi=0; out=[]; nis=", "    history=deque(maxlen=_MEASURED_WINDOW)\n    xi=0; out=[]; nis="),
                ("    for k in range(1,len(u)):", "    xt,xr,xs=x.t.values,x.range_direct_m.values,x.s.values\n"
                 "    ref_x,ref_y,ref_p=tx(xt),ty(xt),tp(xt)\n    for k in range(1,len(u)):"),
                ("        while xi<len(x) and x.t.iloc[xi]<=ut[k]:\n            row=x.iloc[xi]; xi+=1",
                 "        while xi<len(xt) and xt[xi]<=ut[k]:\n            i=xi; xi+=1"),
                ("zm=row.range_direct_m", "zm=xr[i]"),
                ("zm=row.s", "zm=xs[i]"),
                ("hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp",
                 "hv,hx,hy,hp=model.hs_pose(*St[:,:3].T); Hr[:,0],Hr[:,1],Hr[:,2]=hx,hy,hp"),
                ("                    else: Rv=kappa_s*rs(St[:,0],St[:,1])",
                 "                    elif kappa_min is None: Rv=kappa_s*rs(St[:,0],St[:,1])\n"
                 "                    else:\n"
                 "                        Rv,_=_measured_bartlett(history,rs(St[:,0],St[:,1]),0.90,kappa_min)\n"
                 "                        history.append(zm-hv)"),
                ("tt=row.t; e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)",
                 "tt=xt[i]; e=np.stack([St[:,0]-ref_x[i],St[:,1]-ref_y[i],wrap(St[:,2]-ref_p[i])],1)"),
                ("xy_rmse=np.sqrt((exy**2).mean(0)),",
                 "xy_rmse=np.sqrt((exy**2).mean(0)),xy_p95=np.percentile(exy,95,axis=0),"),
                ("rej_s=rej['s']/max(nupd['s'],1),",
                 "rej_r=rej['r']/max(nupd['r'],1),rej_s=rej['s']/max(nupd['s'],1),"
                 "nupd_r=nupd['r'],nupd_s=nupd['s'],"),
                ('(np.array([o["t"] for o in out]),eh)', '(np.array([o["t"] for o in out]),eh,exy)'),
            ):
                if source.count(old) != 1:
                    raise ValueError(f"Frozen v5-derived EKF anchor not unique: {old}")
                source = source.replace(old, new, 1)
            namespace = dict(vars(legacy), deque=deque, _MEASURED_WINDOW=_MEASURED_WINDOW,
                             _measured_bartlett=_measured_bartlett)
            exec(compile(source, "<phase1b pinned v5-derived run_ekf2>", "exec"), namespace)
            if tuple(legacy.SEEDS) != MEAS_STAGE_SEEDS:
                raise ValueError("Frozen v4 seed identities differ from Phase 1B")

            frozen_models = {name: legacy.Model4(legacy.ST, name, "elev") for name in ("M4", "M5")}
            for model in frozen_models.values():
                def hs_pose(x, y, yaw, predict=model.hs):
                    value, hx, hp = predict(x, yaw)
                    return value, hx, 0., hp
                model.hs_pose = hs_pose
            worker_drives, predictions, _, _ = _STAGE_B_WORKER
            worker_models, rf = {}, {}
            for run, drive in worker_drives.items():
                worker_models[run] = dict(frozen_models)
                for name in (*FFD_MODELS, "LUT5"):
                    worker_models[run][name] = SimpleNamespace(
                        hr=frozen_models["M5"].hr, hs_pose=predictions[run][1][name])
                rf[run] = drive.rf.copy()
                rf[run].loc[rf[run].pair_leg.ne("A"), "range_direct_m"] = np.nan
            _PHASE1B_WORKER = (work, namespace["run_ekf2"], legacy, frozen_models["M5"],
                               worker_drives, worker_models, rf)

        _, run_ekf2, legacy, m5, worker_drives, models, rf = _PHASE1B_WORKER
        run, seg, zupt, step, policy, range_mode, name = task
        drive = worker_drives[run]
        arm, rzones, kappa_r = range_modes[range_mode]
        kappa_s = legacy.KAP[run] if policy == common else fixed.get(policy, 1.)
        kappa_min = {raw: 1., floor5: 5.}.get(policy)
        dyf = legacy.DYF if step == "S1_Model" else np.ones(3)
        per, aux, _, (times, eh, exy) = run_ekf2(
            drive.controls, rf[run], drive.truth, models[run].get(name, m5), arm, *drive.segments[seg],
            rss=legacy.ZS["M5"], rrr=legacy.RR["elev"], dyf=dyf, variant="A", kappa_s=kappa_s,
            kappa_r=kappa_r, rzones=rzones, kappa_min=kappa_min, zupt=zupt)
        per["head_rmse_deg"] = per.head_rmse
        per["xy_rmse_cm"] = 100. * per.xy_rmse
        row = dict(run=run, seg=seg, step=step, policy=policy, range_mode=range_mode, zupt=zupt,
            model=name, head_rmse_deg=per.head_rmse_deg.median(), xy_rmse_cm=per.xy_rmse_cm.median(),
            head_p95_deg=per.head_p95.median(), xy_p95_cm=100. * per.xy_p95.median(),
            mirror_seeds=int(per.mirror.sum()), nees3=per.nees3.median(), n_txn=len(times),
            **{key: aux[key] for key in ("nis_r", "nis_s", "rej_r", "rej_s", "nupd_r", "nupd_s")})
        subgroup = None
        if run == "B" and step in ("S1_Model", "S2_NoDyf"):
            mask = np.abs(np.interp(times, drive.truth.t, drive.truth.y) - legacy.AYd) >= 0.35
            row["n_txn_dy_ge_035"] = int(mask.sum())
            if mask.any():
                subgroup = pd.DataFrame(dict(seed=MEAS_STAGE_SEEDS,
                    head_rmse_deg=np.sqrt((eh[mask]**2).mean(0)),
                    xy_rmse_cm=100. * np.sqrt((exy[mask]**2).mean(0))))
        if step == "S1_Model" and seg == "full" and name == "M5" and not zupt:
            row["_v4_constants"] = dict(KAP=legacy.KAP, DYF=legacy.DYF, Rss0=legacy.ZS["M5"],
                                         Rrr=legacy.RR["elev"], elev_coefficients=m5.c,
                                         s_nis_gate=legacy.GATE, range_nis_gate=legacy.GATE)
        return row, per, subgroup

    def write_outputs(results, out, receipt):
        """Assemble paired contrasts after verifying the full scenario and seed grids."""
        nominal = "K_V4_InSample"
        raw, floor = "A_Bartlett_raw", "A_Bartlett_floor5"
        full, no_near = "H2_AllZones", "H2_NoNearRange"
        core = (("S1_Model", nominal, full), ("S2_NoDyf", nominal, full),
                ("S3_Kappa", raw, full), ("S4_Range", raw, no_near))
        recovery = (("S3_Kappa", floor, full), ("S4_Range", floor, no_near))
        settings = [*core[:2], *(("S3_Kappa", policy, full)
                      for policy in ("K_Fixed_1", "K_Fixed_5", "K_Fixed_8", raw, floor)),
                    *(("S4_Range", policy, mode) for policy in (raw, floor)
                      for mode in (full, no_near, "H2_KappaR3", "H2s_PolarOnly"))]
        drives = [(run, seg, zupt) for run, seg in (("B", "full"), ("B", "lap1"), ("C2", "full"))
                  for zupt in (False, True)]
        baseline = "Baseline", "NONE", "H0_NoRF", "H0"
        key_fields = ["run", "seg", "zupt", "step", "policy", "range_mode", "model"]
        metric_fields = ["head_rmse_deg", "xy_rmse_cm"]
        required = {*key_fields, *metric_fields, "head_p95_deg", "xy_p95_cm", "mirror_seeds",
                    "nees3", "nis_r", "nis_s", "rej_r", "rej_s", "n_txn"}
        seeds = list(MEAS_STAGE_SEEDS)
        expected = {(*drive, *setting, model) for drive in drives for setting in settings for model in MODELS}
        expected.update((*drive, *baseline) for drive in drives)
        rows = {}
        scores = {}
        lateral = {}

        def paired(frame):
            index = frame.set_index("seed", verify_integrity=True)
            if set(index.index) != set(seeds):
                raise ValueError("Phase 1B condition has incomplete seed pairs")
            values = index.loc[seeds, metric_fields].to_numpy(float)
            if not np.isfinite(values).all():
                raise ValueError("Phase 1B seed results contain nonfinite RMSE")
            return values

        for row, per, subgroup in results:
            if not required <= set(row):
                raise ValueError(f"Missing Phase 1B metrics: {sorted(required - set(row))}")
            key = tuple(row[k] for k in key_fields)
            if key in rows:
                raise ValueError(f"Duplicate Phase 1B scenario: {key}")
            if not np.isfinite([row[k] for k in (*metric_fields, "head_p95_deg", "xy_p95_cm", "nees3")]).all():
                raise ValueError(f"Nonfinite Phase 1B summary: {key}")
            rows[key] = row
            scores[key] = paired(per)
            if subgroup is not None and not subgroup.empty:
                if row["run"] != "B":
                    raise ValueError("Phase 1B lateral subgroup is defined only for B")
                lateral[key] = paired(subgroup)
        if set(rows) != expected:
            raise ValueError(f"Phase 1B scenario grid mismatch: {len(expected - rows.keys())} missing, "
                             f"{len(rows.keys() - expected)} unexpected")

        medians = {key: np.median(values, axis=0) for key, values in scores.items()}
        attribution = []
        assessment = []
        for drive in drives:
            if len({rows[key]["n_txn"] for key in rows if key[:3] == drive}) != 1:
                raise ValueError(f"Phase 1B conditions have different transaction counts: {drive}")
            label = dict(zip(key_fields[:3], drive, strict=True))
            for model in ("M3_radial", "LUT5", "M5"):
                keys = [(*drive, *setting, model) for setting in core]
                initial = medians[keys[0]]
                change = np.diff([medians[key] for key in keys], axis=0)
                sub_change = (np.median(lateral[keys[1]], axis=0) - np.median(lateral[keys[0]], axis=0)
                              if all(key in lateral for key in keys[:2]) else [np.nan, np.nan])
                row = dict(**label, model=model, S1_head_deg=initial[0], S1_xy_cm=initial[1],
                           delta_S2_dyf_head=change[0, 0], delta_S2_dyf_xy=change[0, 1],
                           delta_S3_kappa_head=change[1, 0], delta_S3_kappa_xy=change[1, 1],
                           delta_S4_range_head=change[2, 0], delta_S4_range_xy=change[2, 1],
                           delta_S2_dyf_head_dy_ge_035=sub_change[0], delta_S2_dyf_xy_dy_ge_035=sub_change[1])
                for comparator in ("M5", "LUT5"):
                    gap = initial - medians[(*drive, *core[0], comparator)]
                    row[f"S1_delta_vs_{comparator}_head"] = gap[0]
                    row[f"S1_delta_vs_{comparator}_xy"] = gap[1]
                attribution.append(row)
                if model != "M3_radial":
                    continue
                margin = np.array([1., 3.])
                s1_m5 = initial - medians[(*drive, *core[0], "M5")]
                s1_lut5 = initial - medians[(*drive, *core[0], "LUT5")]
                dominant = [(("dyf", "kappa", "range")[int(np.argmax(x))] if max(x) > 0. else None)
                            for x in change.T]
                options = {}
                for step, policy, mode in (*recovery, core[3]):
                    key = (*drive, step, policy, mode, model)
                    gap = medians[key] - medians[(*drive, *core[0], "M5")]
                    mirror = int(rows[key]["mirror_seeds"])
                    options[f"{policy}/{mode}"] = dict(delta_vs_matched_S1_M5=gap.tolist(), mirror_seeds=mirror,
                                                         within_loss_margin_and_mirror_zero=bool(np.all(gap <= margin) and mirror == 0))
                assessment.append(dict(**label, s1_delta_vs_m5=s1_m5.tolist(), s1_delta_vs_lut5=s1_lut5.tolist(),
                    s1_equivalent_to_m5=bool(np.all(np.abs(s1_m5) <= margin)),
                    s1_exceeds_loss_margin_vs_m5=bool(np.any(s1_m5 > margin)),
                    s1_exceeds_loss_margin_vs_lut5=bool(np.any(s1_lut5 > margin)),
                    largest_positive_increment=dominant, blind_recovery_options=options))

        rng = np.random.default_rng(BOOTSTRAP_SEED)
        draws = rng.integers(0, len(seeds), (BOOTSTRAP_DRAWS, len(seeds)))
        boot = []
        for drive in drives:
            h0 = (*drive, *baseline)
            h0_draws = np.median(scores[h0][draws], axis=1)
            for setting in (*core, *recovery):
                primary = (*drive, *setting, "M3_radial")
                primary_draws = np.median(scores[primary][draws], axis=1)
                for comparator in ("H0", "M0", "LUT5", "M5"):
                    other = h0 if comparator == "H0" else (*drive, *setting, comparator)
                    other_draws = h0_draws if comparator == "H0" else np.median(scores[other][draws], axis=1)
                    delta = medians[primary] - medians[other]
                    lo, hi = np.percentile(primary_draws - other_draws, [2.5, 97.5], axis=0)
                    boot.append(dict(zip(key_fields, primary, strict=True), comparator=comparator, n_seeds=len(seeds),
                        draws=BOOTSTRAP_DRAWS, delta_head_rmse_deg=delta[0], delta_xy_rmse_cm=delta[1],
                        head_ci95_lower=lo[0], head_ci95_upper=hi[0], xy_ci95_lower=lo[1], xy_ci95_upper=hi[1]))

        receipt["ablation_attribution"] = dict(
            core_settings=[list(x) for x in core], increments="next condition minus preceding condition",
            lateral_support="B only, abs(reference y minus drive-frame anchor y) >= 0.35 m, same transaction mask",
            rmse_metrics=metric_fields, comparison_margins=[1., 3.],
            bootstrap=dict(draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED,
                           statistic="paired resampling of seeds, difference of medians", ci="percentile 95%"),
            assessment=assessment,
        )
        pd.DataFrame(rows.values()).to_csv(out / "phase1b_ablation_summary.csv", index=False)
        pd.DataFrame(attribution).to_csv(out / "phase1b_error_attribution.csv", index=False)
        pd.DataFrame(boot).to_csv(out / "phase1b_bootstrap.csv", index=False)

    from functools import partial

    if args.runs != "all" and sorted(args.runs.split(",")) != ["B", "C2"]:
        raise ValueError("Phase 1B requires the two distinct B,C2 recordings")
    kind = forward.parity["selected_bank"]
    if kind != "direct_257":
        raise ValueError("Phase 1B requires the certified direct_257 FFD bank")
    paths = next(item["paths"] for item in forward.parity["candidates"] if item["bank"] == kind)
    initargs = (kind, paths, forward.fits, drives, linear, None, None)
    receipt["current_gate"] = "phase1b_step1_regression"
    cases = []
    for run, seg in (("B", "full"), ("B", "lap1"), ("C2", "full")):
        for zupt in (False, True):
            cases.append((run, seg, zupt, "Baseline", "NONE", "H0_NoRF", "H0"))
            for step, policies, modes in (
                ("S1_Model", (common,), (all_zones,)),
                ("S2_NoDyf", (common,), (all_zones,)),
                ("S3_Kappa", (*fixed, raw, floor5), (all_zones,)),
                ("S4_Range", (raw, floor5), tuple(mode for mode in range_modes if mode != "H0_NoRF")),
            ):
                cases.extend((run, seg, zupt, step, policy, mode, name)
                             for policy in policies for mode in modes for name in MODELS)
    checks = [(run, "full", False, "S1_Model", common, all_zones, "M5") for run in ("B", "C2")]
    def reused(case):
        return case[3] == "S4_Range" and case[5] == all_zones

    replay = partial(run_phase1b_ablation, args, work)
    if args.workers > 1:
        pool_context = ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                           initializer=stage_b_worker_init, initargs=initargs)
    else:
        stage_b_worker_init(*initargs)
        pool_context = nullcontext()
    with pool_context as pool:
        run_cases = pool.map if pool else map
        results = dict(zip(checks, run_cases(replay, checks), strict=True))
        v4 = {row["run"]: row for row in receipt["v4_replay"]["rows"]}
        compared = []
        for case, (row, _, _) in results.items():
            ref = v4[case[0]]
            constants = row.pop("_v4_constants")
            observed = np.array([row["head_rmse_deg"], row["xy_rmse_cm"]])
            compared.append(dict(run=case[0], observed=observed.tolist(), published=ref["published"],
                legacy_unrounded=ref["legacy_unrounded"],
                max_abs_published=float(np.max(abs(np.round(observed, 3) - ref["published"]))),
                max_abs_unrounded=float(np.max(abs(observed - ref["legacy_unrounded"])))))
        error = max(max(row["max_abs_published"], row["max_abs_unrounded"]) for row in compared)
        receipt["step1_m5_regression"] = dict(passed=error < 1e-10, max_abs=error, tolerance=1e-10,
                                               zupt=False, rows=compared)
        receipt["phase1b_contract"] = dict(
            common_v4_constants=constants, fixed_kappa=fixed, blind_kappa_min={raw: 1., floor5: 5.},
            window=_MEASURED_WINDOW, rho_cap=0.90, range_modes=range_modes, init_err_deg=0,
            Rss_policy="common frozen M5 v4 LOSO floor in every condition",
            Rss_history="previous eligible pre-update innovations, including rejected attempts",
            nis="mean over attempted seed updates; absent when that channel has no attempts",
            rejection_denominator="attempted seed updates; zero when the channel has no attempts",
            blind_scope="S3/S4 use static calibration and online innovations; S1/S2 use v4 in-sample kappa",
            range_zone_gate="legacy median predicted seed x before range; per-seed x selects Rrr",
            all_zone_reuse="S4 H2_AllZones is the identical S3 Bartlett condition")
        if not receipt["step1_m5_regression"]["passed"]:
            raise ValueError("Phase 1B Step 1 M5 does not reproduce frozen v4")
        receipt.update(passed=True, current_gate="Stage_B")
        json_write(args.out / "phase1b_parity.json", receipt)
        pending = [case for case in cases if case not in results and not reused(case)]
        pending.sort(key=lambda case: ("Baseline", "S1_Model", "S2_NoDyf", "S3_Kappa", "S4_Range").index(case[3]))
        print(f"Phase 1B parity passed. Running {len(pending)} remaining conditions.", flush=True)
        for i, (case, result) in enumerate(zip(pending, run_cases(replay, pending), strict=True), 1):
            results[case] = result
            if i % 30 == 0 or i == len(pending):
                print(f"Phase 1B replays {i}/{len(pending)}", flush=True)
        for case in filter(reused, cases):
            row, per, lateral = results[(*case[:3], "S3_Kappa", *case[4:])]
            results[case] = (dict(row, step="S4_Range"), per, lateral)
    write_outputs((results[case] for case in cases), args.out, receipt)
    receipt["current_gate"] = "final_input_recheck"
    for path, expected in receipt["input_sha256"].items():
        if file_hash(Path(path)) != expected:
            raise ValueError(f"Frozen input changed during Phase 1B: {path}")
    receipt["output_sha256"] = {p.name: file_hash(p) for p in args.out.glob("phase1b_*.csv")}
    receipt["current_gate"] = "complete"
    print("Phase 1B ablation complete.", flush=True)


def phase2_replay_batch(task, *, obs=None):
    run, name, zupt, stress, modes = task
    drives, models, floor, (rrr, elev) = _STAGE_B_WORKER
    drive = drives[run]
    _, h, anchor = models[run]
    lo, hi = drive.segments["full"]
    active = drive.controls[drive.controls.t.between(lo, hi)]
    if len(active) < 2:
        raise ValueError(f"No control samples in short-route window: {run}")
    first_pose = ref_positions(drive.truth, [active.t.iloc[0]])[0]
    expected_t = drive.rf.t[drive.rf.t.between(lo, hi)].to_numpy()
    rows = []
    for mode in (modes[:1] if name == "H0" else modes):
        trace = measured_ekf(drive.controls, drive.rf, t0=lo, t1=hi, anchor=anchor, init_pose=first_pose,
            arm="H0" if name == "H0" else "H2", polarization=h.get(name), rss0=floor.get(name),
            rrr=rrr * (3. if mode == "H2_KappaR3" else 1.), elev_coefficients=elev,
            policy="P0_Fixed" if name == "H0" else "A_Bartlett_floor5", zupt=zupt, psi0_off_deg=stress,
            _observability=obs)
        if not np.array_equal(trace["t"], expected_t):
            raise ValueError(f"EKF did not replay the full sealed RF evaluation window: {run}")
        per = measured_seed_metrics(trace, drive.truth).set_index("seed", verify_integrity=True)
        ordered = per.loc[list(MEAS_STAGE_SEEDS)]
        scores = ordered[["head_rmse_deg", "xy_rmse_cm"]].to_numpy()
        if len(per) != len(MEAS_STAGE_SEEDS) or not np.isfinite(scores).all():
            raise ValueError(f"Invalid Phase 2 seed results: {run}/{name}")
        row = dict(run=run, policy="A_Bartlett_floor5", range_mode=mode, zupt=zupt,
            init_err_deg=stress, model=name, n_txn=len(expected_t),
            **{key: ordered[key].median() for key in STAGE_METRICS},
            mirror_seeds=int(ordered.mirror.sum()), nees3=ordered.mean_nees3.median())
        for leg in ("r", "s"):
            mask = trace[f"eligible_{leg}"]
            row[f"nupd_{leg}"] = int(mask.sum())
            row[f"nis_{leg}"] = float(trace[f"nis_{leg}"][mask].mean()) if mask.any() else np.nan
            row[f"rej_{leg}"] = float(trace[f"rejected_{leg}"].sum() / max(mask.sum(), 1))
        if obs is not None:
            candidates = np.isfinite(trace["obs_gpsi"])
            attempted = trace["eligible_s"]
            skipped = trace["obs_skipped"]
            if not np.array_equal(candidates, attempted | skipped) or (attempted & skipped).any():
                raise ValueError(f"Phase 2B observability accounting disagrees with RF eligibility: {run}/{name}")
            row.update(obs_skip_pct=100. * skipped.sum() / max(candidates.sum(), 1),
                mean_obs_inflate_factor=trace["obs_inflate_factor"][attempted].mean() if attempted.any() else 1.,
                median_gpsi_rad_inv=np.median(trace["obs_gpsi"][candidates]) if candidates.any() else np.nan,
                obs_candidate_seeds=int(candidates.sum()))
        heading = dict(last60_rmse_deg=ordered.last60_rmse_deg.median(),
            seeds_conv10=int(ordered.converged10.sum()), flipped_180=int(ordered.flipped_180.sum()))
        rows.append((row, scores, heading))
    if name == "H0" and len(modes) == 2:
        row, scores, heading = rows[0]
        rows.append((dict(row, range_mode=modes[1]), scores, heading))
    return rows


def run_phase2_short_routes(args, work, receipt):
    from meas_ffd_forward import FFDParityError, load_forward

    selection = SHORT_RUNS if args.runs == "all" else tuple(args.runs.split(","))
    if set(selection) != set(SHORT_RUNS) or len(selection) != len(SHORT_RUNS):
        raise ValueError("Phase 2 requires all six distinct short recordings")
    names = ("H0", "M0", "M3_radial", "LUT5", "M5")
    modes = ("H2_AllZones", "H2_KappaR3")
    stress_runs = ("A1_R19B", "S1_R18", "C2S_R20")
    parity_path = args.out / "phase2_parity.json"
    hashes = receipt["input_sha256"]
    receipt["current_gate"] = "short_route_cache"
    cache_report = record_file(args.short_cache / "short_routes_export_report.json", hashes)
    shutil.copyfile(cache_report, args.out / cache_report.name)
    drives, export_report = short_cache(args.short_cache, hashes)

    receipt["current_gate"] = "frozen_input_identities"
    results_root = Path(__file__).resolve().parent / "meas_ffd_ekf_results"
    p1_path = record_file(results_root / "phase1_bc2_parallel/meas_parity.json", hashes)
    p1b_path = record_file(results_root / "phase1b_ablation/phase1b_parity.json", hashes)
    p1, p1b = (json.loads(path.read_text(encoding="utf-8")) for path in (p1_path, p1b_path))
    if not all(p.get("passed") and p.get("status") == "COMPLETED" for p in (p1, p1b)) or not (
            p1b["step1_m5_regression"]["passed"] and p1b["step1_m5_regression"]["max_abs"] < 1e-10):
        raise ValueError("Completed Phase 1 and Phase 1B calibration receipts are required")
    def sealed(path, blob=None):
        path = record_file(path, hashes, blob)
        if p1b["input_sha256"].get(str(path)) != hashes[str(path)]:
            raise ValueError(f"Phase 1B frozen input SHA-256 mismatch: {path}")
        return path

    for folder, pins in ((args.analysis_root, LEGACY_GIT_BLOBS), (args.sweep_3zone_dir, SWEEP_GIT_BLOBS)):
        for filename, blob in pins.items():
            sealed(folder / filename, blob)
    for filename in ("station_sweep_points.csv", "station_fits.csv"):
        sealed(args.eq5_data / filename)
    for filename in ("rf_probes_r5.csv", "yaw_points.csv"):
        sealed(args.bc2_root / "station_sweep/DATA_FUSION_20261206" / filename)
    sealed(Path(__file__).with_name("meas_ffd_forward.py"))
    record_file(Path(__file__), hashes)
    sealed(args.corridor_zip)
    receipt["frozen_inputs"] = dict(passed=True, phase1=p1_path, phase1b=p1b_path)

    receipt["current_gate"] = "ffd_los_parity"
    dense = args.bank257 or default_bank_pair(("LP_plus45_bank.npz", "LP_minus45_bank.npz"), args.corridor_zip)
    dense = tuple(sealed(path) for path in dense)
    try:
        forward = load_forward(args.corridor_zip, args.sweep_3zone_dir, bank41=(), bank257=dense)
    except FFDParityError as exc:
        receipt["eval_ffd_los_q"] = exc.audit
        raise
    receipt["eval_ffd_los_q"] = forward.parity
    if forward.parity["selected_bank"] != "direct_257" or forward.parity["pose_count"] != 899:
        raise ValueError("Phase 2 requires the frozen 899-pose direct_257 gate")

    receipt["current_gate"] = "jacobian_parity"
    checks = [forward.with_map_frame(drives[run].offset).validate_jacobians(
        {run: drives[run].truth}, models=("M0", "M3_radial")) for run in selection]
    receipt["jacobian"] = dict(checks[0], passed=all(check["passed"] for check in checks),
        max_abs=max((check["max_abs"] for check in checks if check["max_abs"] is not None), default=None),
        cases=[case for check in checks for case in check["cases"]])
    if not receipt["jacobian"]["passed"]:
        raise ValueError("Short-route FFD Jacobian parity gate failed")

    receipt["current_gate"] = "stationary_calibration"
    fixed = p1b["phase1b_contract"]["common_v4_constants"]
    rrr, elev = np.asarray(fixed["Rrr"], float), tuple(fixed["elev_coefficients"])
    floor = {name: np.asarray(p1["blinded_variance"]["Rss0"][name], float) for name in names[1:]}
    if (elev != (0.843051324289476, 0.3051420005582771) or not np.array_equal(
            np.round(rrr, 9), [0.016108211, 0.027268347, 0.044385743]) or
            any(v.shape != (3,) or not np.isfinite(v).all() or np.any(v <= 0) for v in floor.values()) or
            any(not np.array_equal(np.round(floor[name], 6), rounded) for name, rounded in (
                ("M0", [0.091631, 0.068863, 0.151611]), ("M3_radial", [0.060776, 0.064843, 0.086045]),
                ("LUT5", [0.048727, 0.078467, 0.088720]), ("M5", [0.055439, 0.059528, 0.093293])))):
        raise ValueError("Phase 2 calibration does not match the requested frozen v4/Phase 1 settings")
    for name in ("M0", "M3_radial"):
        if not np.array_equal(floor[name], forward.validation_floors[name] + SIG_SP**2):
            raise ValueError(f"Phase 2 stationary FFD variance changed: {name}")
    legacy_process(args, work, "stationary")
    linear = linear_models(pd.read_csv(work / "station_table.csv", float_precision="round_trip"),
                           args.sweep_3zone_dir)
    receipt["blind_contract"] = dict(policy="A_Bartlett_floor5", Rss0=floor, Rrr=rrr, elevation=elev,
        dyf=[1., 1., 1.], W=20, rho_cap=.9, kappa_s_min=5., rzones=[0, 1, 2],
        range_kappa=dict(zip(modes, (1., 3.))), nis_gate=10.83,
        history="previous eligible pre-update innovations, including rejected attempts",
        init_reference="first active IMU sample, stress sign alternates over identical seed IDs",
        icp_filter="HIGH_HXX requires Hxx >= 5.0 in both reference scans that bracket the transaction",
        pooled="equal recording weight for Stage B; pooled Stage A transactions and within-recording lag pairs",
        bootstrap=dict(draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED,
                       statistic="paired seed resamples of median within each recording"))
    receipt.update(passed=True, current_gate="Stage_A")
    json_write(parity_path, receipt)
    print("Phase 2 numerical preflight passed. Starting the six short-route evaluations.", flush=True)

    # Retain raw residuals and only within-run lag pairs for pooled statistics.
    residuals = {}
    for run, drive in drives.items():
        ffd, h, anchor = benchmark_models(forward, linear, drive.offset)
        rf = drive.rf[drive.rf.t.between(*drive.segments["full"]) & np.isfinite(drive.rf.s)]
        t, tr = rf.t.to_numpy(), drive.truth.t.to_numpy()
        if not len(t):
            raise ValueError(f"No valid Stage A polarization rows: {run}")
        right = np.searchsorted(tr, t, side="left")
        left = np.maximum(right - (tr[right] != t), 0)
        hxx = drive.truth.Hxx.to_numpy()
        ref = ref_positions(drive.truth, t)
        distance, dy = abs(ref[:, 0] - anchor[0]), abs(ref[:, 1] - anchor[1])
        zone = np.searchsorted([.8, 2.], distance, side="right")
        all_txn = np.ones(len(t), dtype=bool)
        subsets = {"ALL": all_txn, "HIGH_HXX": (hxx[left] >= 5.) & (hxx[right] >= 5.)}
        zones = {"ALL": all_txn, **{label: zone == i for i, label in enumerate(ZONES)}}
        bins = {"ALL": all_txn, "LT_0p15": dy < .15, "0p15_TO_0p35": (dy >= .15) & (dy < .35),
                "GE_0p30": dy >= .30, "GE_0p35": dy >= .35}
        adjacent = np.diff(rf.txn.to_numpy()) == 1
        for name in names[1:]:
            prediction = ffd.predict(ref, name) if name in ("M0", "M3_radial") else h[name](*ref.T)[0]
            delta = rf.s.to_numpy() - prediction
            if not np.isfinite(delta).all():
                raise ValueError(f"Invalid Stage A predictions: {run}/{name}")
            for icp, valid_icp in subsets.items():
                for zone_name, valid_zone in zones.items():
                    for bin_name, valid_dy in bins.items():
                        selected = valid_icp & valid_zone & valid_dy
                        pairs = selected[:-1] & selected[1:] & adjacent
                        key = (zone_name, bin_name, icp, name)
                        residuals.setdefault(key, {})[run] = (delta[selected], delta[:-1][pairs], delta[1:][pairs])
    stage_a = []
    for (zone, dy_bin, icp, name), by_run in residuals.items():
        pooled = tuple(np.concatenate([by_run[run][i] for run in selection]) for i in range(3))
        for run, (errors, a, b) in (*by_run.items(), ("Pooled", pooled)):
            stage_a.append(dict(run=run, zone=zone, dy_bin=dy_bin, icp_filter=icp, model=name,
                n_txn=len(errors), s_rmse=np.sqrt(np.mean(errors**2)) if len(errors) else np.nan,
                s_p90=np.quantile(abs(errors), .90) if len(errors) else np.nan, bias=errors.mean() if len(errors) else np.nan,
                resid_rho1=np.corrcoef(a, b)[0, 1] if len(a) >= 3 and min(a.std(), b.std()) > 0 else np.nan,
                lag1_pairs=len(a)))
    stage_a = pd.DataFrame(stage_a)
    stage_a.to_csv(args.out / "phase2_stageA_openloop.csv", index=False)

    receipt["current_gate"] = "Stage_B"
    jobs = [(run, name, zupt, 0, modes) for run in selection for zupt in (False, True) for name in names]
    jobs += [(run, name, True, stress, modes[:1]) for run in stress_runs for stress in (10, 30) for name in names]
    initargs = ("direct_257", dense, forward.fits, drives, linear, floor, (rrr, elev))
    if args.workers > 1:
        pool_context = ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                           initializer=stage_b_worker_init, initargs=initargs)
    else:
        stage_b_worker_init(*initargs)
        pool_context = nullcontext()
    nominal, start_heading, seed_tables = [], [], {}
    with pool_context as pool:
        run_cases = pool.map if pool else map
        for count, replay in enumerate(run_cases(phase2_replay_batch, jobs), 1):
            for row, scores, heading in replay:
                run = row["run"]
                meta = export_report["runs"][run]
                evaluation = meta["evaluation"]
                row = dict(row, completion_status=meta["completion_status"], dur_s=evaluation["dur_s"],
                           n_valid_s=evaluation["n_valid_s"], n_valid_leg_a=evaluation["n_valid_leg_a"])
                case = (row["range_mode"], row["zupt"], row["model"])
                if row["init_err_deg"] == 0:
                    nominal.append(row)
                    seed_tables[run, *case] = scores
                if run in stress_runs and case[:2] == (modes[0], True):
                    start_heading.append(dict(row, **heading))
            if count % 15 == 0 or count == len(jobs):
                print(f"Phase 2 EKF batches {count}/{len(jobs)}", flush=True)
    expected = {(run, mode, zupt, name) for run in selection for mode in modes for zupt in (False, True)
                for name in names}
    if len(nominal) != len(expected) or set(seed_tables) != expected or len(start_heading) != 45:
        raise ValueError("Phase 2 scenario grid is incomplete or duplicated")
    raw = pd.DataFrame(nominal).assign(aggregation="recording")
    condition = ["range_mode", "zupt", "model"]
    pooled = []
    base_counts = ("n_txn", "n_valid_s", "n_valid_leg_a", "mirror_seeds", "nupd_r", "nupd_s")
    metrics = (*STAGE_METRICS, "nees3", "nis_r", "nis_s", "rej_r", "rej_s")
    for (mode, zupt, name), group in raw.groupby(condition, sort=False):
        value = dict(run="Pooled", completion_status="MIXED", policy="A_Bartlett_floor5", init_err_deg=0,
                     range_mode=mode, zupt=zupt, model=name,
                     **{key: group[key].sum() for key in (*base_counts, "dur_s")})
        pooled.extend(dict(value, aggregation=f"run_equal_{stat}", **getattr(group[list(metrics)], stat)().to_dict())
                      for stat in ("mean", "median"))
    fields = ["run", "completion_status", "dur_s", "n_txn", "policy", "range_mode", "zupt", "init_err_deg",
              "model", *STAGE_METRICS, "mirror_seeds", "nees3", "nis_r", "nis_s", "rej_r", "rej_s"]
    summary = pd.concat((raw, pd.DataFrame(pooled)), ignore_index=True)
    summary[[*fields, *[col for col in summary if col not in fields]]].to_csv(
        args.out / "phase2_stageB_summary.csv", index=False)
    pd.DataFrame(start_heading).to_csv(args.out / "phase2_init_heading.csv", index=False)

    seed_index = np.random.default_rng(BOOTSTRAP_SEED).integers(
        0, len(MEAS_STAGE_SEEDS), size=(BOOTSTRAP_DRAWS, len(MEAS_STAGE_SEEDS)))
    med = {key: np.median(per, axis=0) for key, per in seed_tables.items()}
    samples = {key: np.median(per[seed_index], axis=1) for key, per in seed_tables.items()}
    bootstrap = []
    for mode in modes:
        for zupt in (False, True):
            for other in ("H0", "M0", "LUT5", "M5"):
                def pairs(values, name):
                    return np.stack([values[run, mode, zupt, name] for run in selection])
                primary, comparison = pairs(med, "M3_radial"), pairs(med, other)
                a, b = pairs(samples, "M3_radial"), pairs(samples, other)
                grouped = [(run, "recording", delta, draws)
                           for run, delta, draws in zip(selection, primary - comparison, a - b)]
                grouped.extend(("Pooled", f"run_equal_{stat.__name__}", stat(primary, 0) - stat(comparison, 0),
                                stat(a, 0) - stat(b, 0)) for stat in (np.mean, np.median))
                for run, aggregation, delta, draws in grouped:
                    lo, hi = np.percentile(draws, [2.5, 97.5], axis=0)
                    bootstrap.append(dict(run=run, aggregation=aggregation, policy="A_Bartlett_floor5",
                        range_mode=mode, zupt=zupt, init_err_deg=0, model="M3_radial", comparator=other,
                        n_seeds=len(MEAS_STAGE_SEEDS), draws=BOOTSTRAP_DRAWS,
                        delta_head_rmse_deg=delta[0], head_ci95_lower=lo[0], head_ci95_upper=hi[0],
                        delta_xy_rmse_cm=delta[1], xy_ci95_lower=lo[1], xy_ci95_upper=hi[1]))
    pd.DataFrame(bootstrap).to_csv(args.out / "phase2_stageB_bootstrap.csv", index=False)

    primary = summary[summary.range_mode.eq(modes[0]) & ~summary.zupt]
    full = primary[primary.aggregation.eq("recording")]
    scores = full.pivot(index="run", columns="model", values=["head_rmse_deg", "xy_rmse_cm"])
    wins = (scores["head_rmse_deg"]["M3_radial"] < scores["head_rmse_deg"]["M0"]) & (
        scores["xy_rmse_cm"]["M3_radial"] < scores["xy_rmse_cm"]["M0"])
    combined = primary[primary.aggregation.eq("run_equal_mean")].set_index("model")
    difference = combined.loc["M3_radial", list(STAGE_METRICS[:2])].astype(float) - combined[
        list(STAGE_METRICS[:2])]
    criteria = dict(stability=bool(full.loc[full.model.eq("M3_radial"), "mirror_seeds"].eq(0).all()),
        versus_M0_at_least_four=bool(wins.sum() >= 4), versus_H0_xy=bool(difference.loc["H0", "xy_rmse_cm"] < 0.),
        versus_M5_equivalent=bool(np.all(np.abs(difference.loc["M5"]) <= [1., 3.])),
        versus_LUT5_heading=bool(difference.loc["LUT5", "head_rmse_deg"] <= 0.))
    receipt["verdict"] = dict(decision="GO" if all(criteria.values()) else "NO_GO", criteria=criteria,
        policy="A_Bartlett_floor5", range_mode=modes[0], zupt=False, init_err_deg=0, pooled="run_equal_mean",
        wins_vs_M0=wins.to_dict(), n_wins_vs_M0=int(wins.sum()),
        completed_recording_wins={run: bool(wins[run]) for run in ("A1_R19B", "S1_R18")},
        pooled_M3_radial_minus_comparator=difference.to_dict(orient="index"))
    receipt["current_gate"] = "final_input_recheck"
    for path, expected_hash in hashes.items():
        if file_hash(Path(path)) != expected_hash:
            raise ValueError(f"Frozen input changed during Phase 2: {path}")
    receipt["output_sha256"] = {p.name: file_hash(p) for p in args.out.iterdir()
                                if p.is_file() and p.name != parity_path.name}
    receipt["current_gate"] = "complete"
    print(receipt["verdict"]["decision"], flush=True)


_PHASE2B_OBS = {
    "Obs_None": ("none", 0.),
    "ObsGate_Hard_0.40": ("hard", .40),
    "ObsGate_Hard_0.60": ("hard", .60),
    "ObsSoft_Floor_0.50": ("soft", .50),
    "ObsSoft_Floor_0.70": ("soft", .70),
}
_PHASE2B_STRESS_POLICIES = ("Obs_None", "ObsGate_Hard_0.40", "ObsSoft_Floor_0.50")


def phase2b_replay_batch(job):
    task, policy = job
    route, name, zupt, _, _ = task
    result = phase2_replay_batch(task, obs=_PHASE2B_OBS[policy])
    aliases = (_PHASE2B_STRESS_POLICIES if zupt else _PHASE2B_OBS) if name == "H0" else (policy,)
    return [(dict(row, route_group="straight" if route in SHORT_RUNS[:3] else "turning",
                  obs_policy=label, tau_obs=_PHASE2B_OBS[label][1]), per, heading)
            for row, per, heading in result for label in aliases]


def phase2b_stage_a(drives, forward, linear, names):
    residuals = {}
    for run, drive in drives.items():
        ffd, h, anchor = benchmark_models(forward, linear, drive.offset)
        lo, hi = drive.segments["full"]
        rf = drive.rf[drive.rf.t.between(max(lo, drive.truth.t.iloc[0]), min(hi, drive.truth.t.iloc[-1]))
                      & np.isfinite(drive.rf.s)]
        if rf.empty:
            raise ValueError(f"No Stage A polarization support: {run}")
        ref = ref_positions(drive.truth, rf.t)
        ax, ay = np.abs(ref[:, :2] - anchor).T
        zone = np.searchsorted([.8, 2.], ax, side="right")
        all_txn = np.ones(len(rf), dtype=bool)
        zones = {"ALL": all_txn, **{label: zone == i for i, label in enumerate(ZONES)}}
        bins = {"ALL": all_txn, "LT_0p15": ay < .15, "0p15_TO_0p35": (ay >= .15) & (ay < .35),
                "GE_0p30": ay >= .30, "GE_0p35": ay >= .35}
        subsets = {"ALL": all_txn}
        if "Hxx" in drive.truth:
            t, tr = rf.t.to_numpy(), drive.truth.t.to_numpy()
            right = np.searchsorted(tr, t, side="left")
            left = np.maximum(right - (tr[right] != t), 0)
            hxx = drive.truth.Hxx.to_numpy()
            subsets["HIGH_HXX"] = (hxx[left] >= 5.) & (hxx[right] >= 5.)
        adjacent = np.diff(rf.txn.to_numpy()) == 1
        for name in names:
            predicted = ffd.predict(ref, name) if name in FFD_MODELS else h[name](*ref.T)[0]
            error = rf.s.to_numpy() - predicted
            if not np.isfinite(error).all():
                raise ValueError(f"Nonfinite Phase 2B Stage A residual: {run}/{name}")
            for zone_name, z in zones.items():
                for bin_name, dy in bins.items():
                    for icp_name, icp in subsets.items():
                        selected = z & dy & icp
                        pairs = selected[:-1] & selected[1:] & adjacent
                        residuals.setdefault((zone_name, bin_name, icp_name, name), {})[run] = (
                            error[selected], error[:-1][pairs], error[1:][pairs])
    rows = []
    for (zone, dy, icp, name), by_run in residuals.items():
        pooled = tuple(np.concatenate([by_run[run][i] for run in SHORT_RUNS]) for i in range(3))
        for run, (e, a, b) in (*by_run.items(), ("Pooled", pooled)):
            rows.append(dict(run=run, zone=zone, dy_bin=dy, icp_filter=icp, model=name, n_txn=len(e),
                s_rmse=np.sqrt(np.mean(e**2)) if len(e) else np.nan,
                s_p90=np.quantile(abs(e), .90) if len(e) else np.nan, bias=e.mean() if len(e) else np.nan,
                resid_rho1=np.corrcoef(a, b)[0, 1] if len(a) >= 3 and min(a.std(), b.std()) > 0 else np.nan,
                lag1_pairs=len(a)))
    return pd.DataFrame(rows)


def phase2b_outputs(nominal, seeds, heading, stage_a, out, receipt):
    """Seal matched recording, group, and stress summaries for the two Phase 2B hypotheses."""
    short = tuple(SHORT_RUNS)
    straight = ("A1_R19B", "A2_R19B", "A2_R20")
    turning = ("B", "C2", "S1_R18", "S2_R18", "C2S_R20")
    runs = ("B", "C2", *short)
    stress_runs = ("B", "C2", "A1_R19B", "S1_R18", "C2S_R20")
    range_modes = ("H2_AllZones", "H2_KappaR3")
    models = ("H0", "M0", "M3_radial", "M3_signed", "LUT5", "M5")
    tau = {policy: settings[1] for policy, settings in _PHASE2B_OBS.items()}
    control = "Obs_None"
    test_policies = ("ObsGate_Hard_0.40", "ObsSoft_Floor_0.50")
    test_models = ("M3_radial", "M3_signed", "M5")
    primary_range = range_modes[0]
    n_seeds = len(MEAS_STAGE_SEEDS)
    seed_stats = BOOTSTRAP_DRAWS, BOOTSTRAP_SEED
    head_xy = list(STAGE_METRICS[:2])
    keys = ["run", "obs_policy", "range_mode", "model"]
    metrics = [*STAGE_METRICS, "nees3", "obs_skip_pct", "mean_obs_inflate_factor"]
    expected = {(run, obs, mode, model) for run in runs for obs in tau for mode in range_modes for model in models}
    expected_stress = {(run, obs, primary_range, model, err) for run in stress_runs
                       for obs in (control, *test_policies) for model in models for err in (0, 10, 30)}
    recording = pd.DataFrame(nominal).set_index(keys, verify_integrity=True)
    stress = pd.DataFrame(heading).set_index([*keys, "init_err_deg"], verify_integrity=True)
    if set(recording.index) != expected or set(seeds) != expected or set(stress.index) != expected_stress:
        raise ValueError("Phase 2B nominal, seed, or heading-stress scenario grid is incomplete")
    if not stress["zupt"].eq(True).all():
        raise ValueError("Phase 2B heading stress must use ZUPT")
    for field in ("seeds_conv10", "mirror_seeds", "flipped_180"):
        if not stress[field].isin(range(n_seeds + 1)).all():
            raise ValueError(f"Invalid Phase 2B heading-stress counts: {field}")
    if not np.isfinite(stress["last60_rmse_deg"]).all() or (stress["last60_rmse_deg"] < 0.).any():
        raise ValueError("Invalid Phase 2B heading-stress RMSE")
    if not recording["mirror_seeds"].isin(range(n_seeds + 1)).all():
        raise ValueError("Invalid Phase 2B nominal mirror counts")
    if (recording.n_txn <= 0).any() or recording.groupby(level="run").n_txn.nunique().ne(1).any():
        raise ValueError("Phase 2B recording comparisons do not use identical transaction counts")
    main_metrics = [*STAGE_METRICS, "nees3"]
    if not np.isfinite(recording[main_metrics]).to_numpy().all() or (recording[main_metrics] < 0.).to_numpy().any():
        raise ValueError("Nonfinite or negative Phase 2B nominal metrics")
    for case, row in recording.iterrows():
        run, obs, _, model = case
        expected_tau = tau[obs]
        if (row.route_group != ("straight" if run in straight else "turning")
                or row.tau_obs != expected_tau):
            raise ValueError(f"Invalid Phase 2B group or threshold: {case}")
        if model != "H0" and (not 0. <= row.obs_skip_pct <= 100.
                              or not np.isfinite(row.mean_obs_inflate_factor)
                              or row.mean_obs_inflate_factor < 1.):
            raise ValueError(f"Invalid Phase 2B observability diagnostics: {case}")
        if model == "H0" and not np.array_equal(seeds[case], seeds[run, control, primary_range, model]):
            raise ValueError(f"Phase 2B H0 changed under RF settings: {case}")
    if "n_txn" in stress:
        support = recording.groupby(level="run").n_txn.first().to_dict()
        if any(count != support[key[0]] for key, count in stress.n_txn.items()):
            raise ValueError("Phase 2B stress and nominal comparisons use different transaction counts")

    # A pooled seed statistic first takes the seed median within each recording, then weights recordings equally.
    cohorts = (("Straight3", "straight", straight, np.mean), ("Turning5", "turning", turning, np.mean),
               ("Short6", "mixed", short, np.mean), ("All8", "mixed", runs, np.mean),
               ("All8", "mixed", runs, np.median))
    summary = recording.reset_index().assign(aggregation="recording", n_runs=1)
    pooled = []
    for label, route_group, members, stat in cohorts:
        subset = summary[summary.run.isin(members)]
        for (obs, mode, model), group in subset.groupby(keys[1:], sort=False):
            row = dict(run=label, route_group=route_group, aggregation=f"run_equal_{stat.__name__}",
                       n_runs=len(members), obs_policy=obs, tau_obs=tau[obs], range_mode=mode, model=model,
                       n_txn=int(group.n_txn.sum()), mirror_seeds=int(group.mirror_seeds.sum()))
            for field in ("policy", "zupt", "init_err_deg"):
                if field in group:
                    row[field] = group[field].iloc[0]
            pooled.append(dict(row, **getattr(group[metrics], stat.__name__)().to_dict()))
    summary = pd.concat([summary, pd.DataFrame(pooled)], ignore_index=True)
    summary_fields = ["run", "route_group", "obs_policy", "tau_obs", "range_mode", "model",
                      *STAGE_METRICS, "mirror_seeds", "nees3", "obs_skip_pct", "mean_obs_inflate_factor", "n_txn"]

    index = np.random.default_rng(BOOTSTRAP_SEED).integers(0, n_seeds, size=(BOOTSTRAP_DRAWS, n_seeds))
    observed, sampled = {}, {}
    for key, values in seeds.items():
        values = np.asarray(values, dtype=float)
        if values.shape != (n_seeds, 2) or not np.isfinite(values).all() or (values < 0.).any():
            raise ValueError(f"Invalid Phase 2B paired seed sample: {key}")
        med = np.median(values, axis=0)
        if not np.allclose(med, recording.loc[key, head_xy].to_numpy(float), rtol=1e-12, atol=1e-12):
            raise ValueError(f"Phase 2B seed medians disagree with the nominal summary: {key}")
        observed[key], sampled[key] = med, np.median(values[index], axis=1)

    bootstrap = []
    def contrast(obs, mode, model, other_obs, other_model, kind):
        pairs = {run: ((run, obs, mode, model), (run, other_obs, mode, other_model)) for run in runs}
        scopes = [(run, "recording", (run,), np.mean) for run in runs]
        scopes.extend((label, f"run_equal_{stat.__name__}", members, stat) for label, _, members, stat in cohorts)
        for label, aggregation, members, stat in scopes:
            def delta(table):
                arm, ref = zip(*(pairs[run] for run in members), strict=True)
                return stat(np.stack([table[case] for case in arm]), axis=0) - stat(
                    np.stack([table[case] for case in ref]), axis=0)
            estimate = delta(observed)
            ci_lo, ci_hi = np.percentile(delta(sampled), (2.5, 97.5), axis=0)
            bootstrap.append(dict(
                run=label, aggregation=aggregation, n_runs=len(members), contrast_type=kind,
                obs_policy=obs, tau_obs=tau[obs], range_mode=mode, model=model,
                comparator_obs_policy=other_obs, comparator_tau_obs=tau[other_obs], comparator=other_model,
                n_seeds=n_seeds, draws=BOOTSTRAP_DRAWS, bootstrap_seed=BOOTSTRAP_SEED,
                delta_head_rmse_deg=estimate[0], head_ci95_lower=ci_lo[0], head_ci95_upper=ci_hi[0],
                delta_xy_rmse_cm=estimate[1], xy_ci95_lower=ci_lo[1], xy_ci95_upper=ci_hi[1],
            ))

    for obs in tau:
        for mode in range_modes:
            for other in ("M3_radial", "LUT5", "M5", "H0"):
                contrast(obs, mode, "M3_signed", obs, other, "signed_vs_model")
            if obs != control:
                for model in models:
                    contrast(obs, mode, model, control, model, "policy_vs_none")
    boot = pd.DataFrame(bootstrap)

    # Far Stage A resamples the paired recordings and pools their squared errors by transaction count.
    far = stage_a.loc[stage_a.run.isin((*short, "Pooled")) & stage_a.zone.eq("Far")
                      & stage_a.dy_bin.eq("ALL") & stage_a.icp_filter.eq("ALL")
                      & stage_a.model.isin(("M3_signed", "M3_radial"))]
    far = far.set_index(["run", "model"], verify_integrity=True)
    n_far = far.n_txn.unstack().reindex((*short, "Pooled"))
    far_rmse = far.s_rmse.unstack().reindex((*short, "Pooled"))
    order = ["M3_signed", "M3_radial"]
    if (set(n_far.columns) != set(order) or n_far.isna().to_numpy().any()
            or n_far.lt(0).to_numpy().any() or not (n_far[order[0]] == n_far[order[1]]).all()
            or n_far.loc["Pooled", order[0]] <= 0
            or not np.isfinite(far_rmse.where(n_far > 0, 0.).to_numpy(float)).all()
            or far_rmse.lt(0).to_numpy().any()):
        raise ValueError("Phase 2B Far Stage A requires equal support and finite errors on populated recordings")
    n = n_far.loc[list(short), order[0]].to_numpy(float)
    sq = n[:, None] * far_rmse.where(n_far > 0, 0.).loc[list(short), order].to_numpy(float)**2
    far_obs = np.sqrt(sq.sum(0) / n.sum())
    if n.sum() != n_far.loc["Pooled", order[0]] or not np.allclose(
            far_obs, far_rmse.loc["Pooled", order].to_numpy(float), rtol=1e-12, atol=1e-12):
        raise ValueError("Phase 2B Far Stage A pooled row does not reconstruct from six recordings")
    # Recordings without Far observations have zero weight in a resampled pooled RMSE.
    # Condition on nonempty Far support while retaining the prespecified draw count.
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    route_draws = rng.integers(0, len(short), size=(BOOTSTRAP_DRAWS, len(short)))
    empty = n[route_draws].sum(1) == 0
    n_empty = 0
    while empty.any():
        n_empty += int(empty.sum())
        route_draws[empty] = rng.integers(0, len(short), size=(int(empty.sum()), len(short)))
        empty = n[route_draws].sum(1) == 0
    far_draw = np.sqrt(sq[route_draws].sum(1) / n[route_draws].sum(1)[:, None])
    low, high = np.percentile(far_draw[:, 0] - far_draw[:, 1], [2.5, 97.5])
    h1_a = dict(
        passed=bool(far_obs[0] < far_obs[1] and high < 0.), n_txn=int(n.sum()),
        signed_rmse=float(far_obs[0]), radial_rmse=float(far_obs[1]),
        delta_signed_minus_radial=float(far_obs[0] - far_obs[1]),
        signed_to_radial_ratio=float(far_obs[0] / far_obs[1]) if far_obs[1] > 0. else None,
        radial_matches_reported_0p3857=bool(round(float(far_obs[1]), 4) == .3857),
        paired_recording_ci95=[float(low), float(high)], route_draws=BOOTSTRAP_DRAWS,
        seed=BOOTSTRAP_SEED, empty_draws_resampled=n_empty,
        contributing_runs=int(np.count_nonzero(n)), per_run_n_txn=n_far[order[0]].astype(int).to_dict(),
        criterion="upper limit of paired six-recording 95% CI for signed minus radial is below zero",
        individual_route_deltas={run: float(far_rmse.loc[run, order[0]] - far_rmse.loc[run, order[1]])
                                 if n_far.loc[run, order[0]] else None for run in short},
    )
    delta_fields = ["delta_head_rmse_deg", "delta_xy_rmse_cm"]
    upper_fields = ["head_ci95_upper", "xy_ci95_upper"]
    lower_fields = ["head_ci95_lower", "xy_ci95_lower"]

    def bootstrap_row(kind, run, aggregation, obs, model, other):
        match = boot.loc[boot.contrast_type.eq(kind) & boot.run.eq(run) & boot.aggregation.eq(aggregation)
                         & boot.obs_policy.eq(obs) & boot.range_mode.eq(primary_range)
                         & boot.model.eq(model) & boot.comparator.eq(other)]
        if len(match) != 1:
            raise ValueError("Missing or repeated Phase 2B hypothesis contrast")
        return match.iloc[0]

    def comparison(row):
        return dict(delta=row[delta_fields].to_numpy(float).tolist(),
                    ci95_lower=row[lower_fields].to_numpy(float).tolist(),
                    ci95_upper=row[upper_fields].to_numpy(float).tolist())

    h1_b = {}
    for run, aggregation in (("S1_R18", "recording"), ("C2S_R20", "recording"), ("All8", "run_equal_mean")):
        vs = {model: comparison(bootstrap_row("signed_vs_model", run, aggregation, control, "M3_signed", model))
              for model in ("M3_radial", "LUT5")}
        h1_b[run] = dict(vs=vs, passed=all(x < 0. for x in vs["M3_radial"]["delta"])
                         and all(x <= 0. for x in vs["LUT5"]["delta"]))
    h2 = {}
    for policy in test_policies:
        checks = {}
        for model in test_models:
            straight_delta = comparison(bootstrap_row(
                "policy_vs_none", "Straight3", "run_equal_mean", policy, model, model))
            turning_delta = comparison(bootstrap_row(
                "policy_vs_none", "Turning5", "run_equal_mean", policy, model, model))
            mirrors = {run: int(recording.loc[(run, policy, primary_range, model), "mirror_seeds"]) for run in runs}
            convergence = {}
            for run in stress_runs:
                base = int(stress.loc[(run, control, primary_range, model, 10), "seeds_conv10"])
                active = int(stress.loc[(run, policy, primary_range, model, 10), "seeds_conv10"])
                convergence[run] = dict(none=base, policy=active, passed=active >= base)
            flags = dict(straight_distinct_improvement=all(x < 0. for x in straight_delta["ci95_upper"]),
                         no_mirror=sum(mirrors.values()) == 0,
                         turning_within_increase_limits=bool(np.all(np.array(turning_delta["delta"]) <= [.5, 1.5])),
                         convergence_maintained=all(x["passed"] for x in convergence.values()))
            checks[model] = dict(passed=all(flags.values()), criteria=flags, straight=straight_delta,
                                 turning=turning_delta, mirrors=mirrors, stress_pm10=convergence)
        h2[policy] = dict(passed=all(x["passed"] for x in checks.values()), models=checks)

    receipt["hypotheses"] = dict(
        contract=dict(primary_range_mode=primary_range, primary_nominal_zupt=False, primary_init_err_deg=0,
                      cohort_aggregation="equal-weight mean of per-recording seed medians",
                      contrasts="paired resampling with common seed indices; candidate minus comparator",
                      n_seeds=n_seeds, seed_bootstrap_draws=seed_stats[0], bootstrap_seed=seed_stats[1],
                      turning_max_increase_head_deg=.5, turning_max_increase_xy_cm=1.5,
                      h1_stage_b_rule="both RMSEs lower than radial and no higher than LUT5",
                      h2_straight_rule="paired 95% upper bounds below zero in both RMSEs",
                      h2_turning_rule="point increase capped in both RMSEs; decreases are unrestricted",
                      h2_stress_rule="same or more converged seeds per recording at alternating ±10 degrees"),
        H1_signed=dict(passed=h1_a["passed"] and all(x["passed"] for x in h1_b.values()),
                       stage_a_far=h1_a, stage_b_obs_none=h1_b),
        H2_observability=dict(passed=any(x["passed"] for x in h2.values()), candidates=h2),
    )
    summary[[*summary_fields, *[f for f in summary if f not in summary_fields]]].to_csv(
        out / "phase2b_stageB_summary.csv", index=False)
    boot.to_csv(out / "phase2b_stageB_bootstrap.csv", index=False)
    stress.reset_index().to_csv(out / "phase2b_init_heading.csv", index=False)
    return receipt["hypotheses"]


def run_phase2b_final_check(args, work, receipt):
    from functools import partial
    from meas_ffd_forward import FFDParityError, load_forward

    runs = ("B", "C2", *SHORT_RUNS)
    selection = runs if args.runs == "all" else tuple(args.runs.split(","))
    if set(selection) != set(runs) or len(selection) != len(runs):
        raise ValueError("Phase 2B requires B,C2 and all six distinct short recordings")
    names = ("H0", "M0", "M3_radial", "M3_signed", "LUT5", "M5")
    modes = ("H2_AllZones", "H2_KappaR3")
    guarded = ("M3_radial", "LUT5", "M5")
    stress_runs = ("B", "C2", "A1_R19B", "S1_R18", "C2S_R20")
    frozen_root = Path(__file__).resolve().parent / "meas_ffd_ekf_results"
    parity_path = args.out / "phase2b_parity.json"
    hashes = receipt["input_sha256"]
    receipt["current_gate"] = "frozen_input_identities"
    runner = record_file(Path(__file__), hashes)
    p2_dir = frozen_root / "phase2_short6"
    p1b_dir = frozen_root / "phase1b_ablation"
    p1_path, p1b_path, p2_path = (
        record_file(path, hashes) for path in (
            frozen_root / "phase1_bc2_parallel/meas_parity.json",
            p1b_dir / "phase1b_parity.json", p2_dir / "phase2_parity.json"))
    p1, p1b, p2 = [json.loads(path.read_text(encoding="utf-8")) for path in (p1_path, p1b_path, p2_path)]
    if not all(book["passed"] and book["status"] == "COMPLETED" for book in (p1, p1b, p2)):
        raise ValueError("Completed Phase 1, Phase 1B and Phase 2 evidence is required")

    for path, digest in p2["input_sha256"].items():
        if Path(path) != runner:
            file = record_file(Path(path), hashes)
            if hashes[str(file)] != digest:
                raise ValueError(f"Input differs from Phase 2 SHA-256: {file}")
    for folder, book in ((p2_dir, p2), (p1b_dir, p1b), (p1_path.parent, p1)):
        for filename, digest in book["output_sha256"].items():
            file = record_file(folder / filename, hashes)
            if hashes[str(file)] != digest:
                raise ValueError(f"Prior output changed: {file}")
    for folder, files in ((args.analysis_root, LEGACY_GIT_BLOBS), (args.sweep_3zone_dir, SWEEP_GIT_BLOBS)):
        for filename in files:
            if str((folder / filename).resolve()) not in p2["input_sha256"]:
                raise ValueError(f"Requested frozen source is outside the Phase 2 receipt: {folder / filename}")
    for file in (args.corridor_zip, args.eq5_data / "station_sweep_points.csv",
                 args.eq5_data / "station_fits.csv", args.short_cache / "short_routes_export_report.json"):
        if str(file.resolve()) not in p2["input_sha256"]:
            raise ValueError(f"Requested input is outside the Phase 2 receipt: {file}")
    prior_candidate = next(c for c in p2["eval_ffd_los_q"]["candidates"] if c["bank"] == "direct_257")
    dense = tuple(Path(path).resolve() for path in (args.bank257 or prior_candidate["paths"]))
    if list(map(str, dense)) != prior_candidate["paths"]:
        raise ValueError("Phase 2B requires the same direct_257 bank files as Phase 2")
    short, _ = short_cache(args.short_cache, hashes)
    receipt["frozen_inputs"] = dict(passed=True, phase1=p1_path, phase1b=p1b_path, phase2=p2_path,
                                    phase2_cache=args.short_cache)

    receipt["current_gate"] = "ffd_los_parity"
    try:
        forward = load_forward(args.corridor_zip, args.sweep_3zone_dir, bank41=(), bank257=dense)
    except FFDParityError as exc:
        receipt["eval_ffd_los_q"] = exc.audit
        raise
    receipt["eval_ffd_los_q"] = forward.parity
    if forward.parity["selected_bank"] != "direct_257" or forward.parity["pose_count"] != 899:
        raise ValueError("Phase 2B requires 899-pose direct_257 parity")

    receipt["current_gate"] = "signed_jacobian_parity"
    checked = [forward.with_map_frame(drive.offset).validate_jacobians({run: drive.truth}, models=("M3_signed",))
               for run, drive in short.items()]
    cases = [case for result in checked for case in result["cases"]]
    count = sum(case["poses"] for case in cases)
    error = max((case["max_abs"] for case in cases if case["max_abs"] is not None), default=None)
    receipt["jacobian"] = dict(checked[0], cases=cases, poses_total=count, max_abs=error,
                               passed=count == 19808 and all(result["passed"] for result in checked))
    if not receipt["jacobian"]["passed"]:
        raise ValueError(f"M3_signed short-route Jacobian gate failed: {count} poses, max_abs={error}")

    receipt["current_gate"] = "bc2_reference"
    audit_r13(args, hashes)
    reuse_reference(args, work, receipt)
    legacy_process(args, work, "inputs")
    calibration = json.loads((work / "legacy_inputs.json").read_text(encoding="utf-8"))
    bc2 = load_r13(work, calibration["registration"])
    for file, digest in p1b["input_sha256"].items():
        if file in hashes and file != str(runner) and hashes[file] != digest:
            raise ValueError(f"B/C2 reference or input differs from Phase 1B SHA-256: {file}")
    linear = linear_models(pd.read_csv(work / "station_table.csv", float_precision="round_trip"),
                           args.sweep_3zone_dir)
    drives = dict(bc2, **short)
    # Match the historical terminal IMU sample while using the common Phase 2 filter.
    for run, drive in bc2.items():
        lo, hi = drive.segments["full"]
        end = drive.controls.loc[drive.controls.t.between(lo, hi), "t"].iloc[-1]
        drives[run] = RecordedDrive(drive.controls, drive.rf, drive.truth, drive.offset, {"full": (lo, end)})
    floor = {name: np.asarray(p1["blinded_variance"]["Rss0"][name], float) for name in names[1:]}
    contract = p2["blind_contract"]
    legacy_floor = p1b["phase1b_contract"]["common_v4_constants"]["Rss0"]
    rrr, elev = np.asarray(contract["Rrr"], float), tuple(contract["elevation"])
    if (any(not np.array_equal(floor[name], values) for name, values in contract["Rss0"].items())
            or not np.array_equal(np.round(floor["M3_signed"], 6), [.050203, .073356, .092601])
            or not np.array_equal(floor["M3_signed"], forward.validation_floors["M3_signed"] + SIG_SP**2)
            or (contract["W"], contract["rho_cap"], contract["kappa_s_min"], contract["nis_gate"]) != (20, .9, 5., 10.83)
            or contract["dyf"] != [1., 1., 1.] or contract["rzones"] != [0, 1, 2]
            or contract["range_kappa"] != {modes[0]: 1., modes[1]: 3.}):
        raise ValueError("Phase 2B model floors or filter settings do not match the frozen contract")
    receipt["blind_contract"] = dict(contract, Rss0=floor, obs_settings=_PHASE2B_OBS,
        obs_gpsi="absolute prior predicted polarization heading derivative, after any range update",
        obs_skip_pct="skipped seed-attempts divided by all finite polarization candidates",
        obs_mean_inflate="mean Rss multiplier over attempted seed-updates, including NIS rejections",
        hard_history="maintain separate window per seed; omit observability skips",
        soft_gain="multiply Bartlett Rss by max(1, (tau / max(gpsi, 1e-3))**2)",
        evaluation_windows={run: drive.segments["full"] for run, drive in drives.items()},
        legacy_regression_Rss0=legacy_floor,
        legacy_regression_scope="B,C2 use original Phase 1B worker and shared variance for the archived comparison only")

    receipt["current_gate"] = "obs_none_regression"
    prior_long = pd.read_csv(p1b_dir / "phase1b_ablation_summary.csv", float_precision="round_trip")
    prior_long = prior_long[(prior_long.seg == "full") & ~prior_long.zupt &
                            (prior_long.step == "S4_Range") & (prior_long.policy == "A_Bartlett_floor5")]
    prior_short = pd.read_csv(p2_dir / "phase2_stageB_summary.csv", float_precision="round_trip")
    prior_short = prior_short[(prior_short.aggregation == "recording") & ~prior_short.zupt &
                              (prior_short.init_err_deg == 0) & (prior_short.policy == "A_Bartlett_floor5")]
    key_columns = ["run", "range_mode", "model"]
    past = pd.concat((prior_long, prior_short)).set_index(key_columns, verify_integrity=True)
    compare_fields = (*STAGE_METRICS, "mirror_seeds", "nees3", "nis_r", "nis_s",
                      "rej_r", "rej_s", "n_txn", "nupd_r", "nupd_s")
    record = dict(passed=False, tolerance=1e-12, rows=[])
    receipt["obs_none_regression"] = record

    def compare(row, source):
        key = tuple(row[field] for field in key_columns)
        expected = past.loc[key, list(compare_fields)].to_numpy(float)
        actual = np.array([row[field] for field in compare_fields], float)
        errors = np.where(np.isnan(expected) & np.isnan(actual), 0., np.abs(expected - actual))
        worst = int(np.argmax(np.where(np.isfinite(errors), errors, np.inf)))
        passed = np.isfinite(errors).all() and errors[worst] < record["tolerance"]
        record["rows"].append(dict(zip(key_columns, key), source=source, passed=bool(passed),
            worst_metric=compare_fields[worst], max_abs=errors[worst] if np.isfinite(errors[worst]) else None))
        if not passed:
            raise ValueError(f"Obs_None regression failed: {source}/{key}, {compare_fields[worst]}={errors[worst]}")

    def pool_for(initargs):
        if args.workers > 1:
            return ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                       initializer=stage_b_worker_init, initargs=initargs)
        stage_b_worker_init(*initargs)
        return nullcontext()

    json_write(parity_path, receipt)
    checks_long = [(run, "full", False, "S4_Range", "A_Bartlett_floor5", mode, name)
                   for run in ("B", "C2") for mode in modes for name in guarded]
    with pool_for(("direct_257", dense, forward.fits, bc2, linear, None, None)) as pool:
        replay = pool.map if pool else map
        for row, _, _ in replay(partial(run_phase1b_ablation, args, work), checks_long):
            compare(row, "Phase 1B")

    baseline_jobs = [((run, name, False, 0, modes), "Obs_None") for run in SHORT_RUNS for name in guarded]
    nominal, heading, seeds = [], [], {}

    def append(rows):
        for row, scores, tail in rows:
            if row["zupt"]:
                heading.append(dict(row, **tail))
            else:
                key = tuple(row[field] for field in ("run", "obs_policy", "range_mode", "model"))
                if key in seeds:
                    raise ValueError(f"Duplicate Phase 2B condition: {key}")
                seeds[key] = scores
                nominal.append(row)

    with pool_for(("direct_257", dense, forward.fits, drives, linear, floor, (rrr, elev))) as pool:
        replay = pool.map if pool else map
        for rows in replay(phase2b_replay_batch, baseline_jobs):
            for row, _, _ in rows:
                compare(row, "Phase 2")
            append(rows)
        if len(record["rows"]) != 48:
            raise ValueError("Incomplete Obs_None regression")
        record.update(passed=True, metrics=compare_fields, max_abs=max(row["max_abs"] for row in record["rows"]))
        receipt.update(passed=True, current_gate="Stage_A")
        json_write(parity_path, receipt)
        print("Phase 2B frozen-input, signed Jacobian, and Obs_None regression passed.", flush=True)
        stage_a = phase2b_stage_a(drives, forward, linear, names[1:])
        stage_a.to_csv(args.out / "phase2b_stageA_signed.csv", index=False)
        receipt["current_gate"] = "Stage_B"
        jobs = [((run, name, False, 0, modes), policy) for run in selection
                for name in names for policy in (("Obs_None",) if name == "H0" else _PHASE2B_OBS)
                if ((run, name, False, 0, modes), policy) not in baseline_jobs]
        jobs += [((run, name, True, stress, modes[:1]), policy) for run in stress_runs
                 for stress in (0, 10, 30) for name in names
                 for policy in (("Obs_None",) if name == "H0" else _PHASE2B_STRESS_POLICIES)]
        print(f"Phase 2B evaluating {len(jobs)} remaining replay batches.", flush=True)
        for index, rows in enumerate(replay(phase2b_replay_batch, jobs), 1):
            append(rows)
            if index % 30 == 0 or index == len(jobs):
                print(f"Phase 2B EKF batches {index}/{len(jobs)}", flush=True)
    phase2b_outputs(nominal, seeds, heading, stage_a, args.out, receipt)

    receipt["current_gate"] = "final_input_recheck"
    for path, digest in hashes.items():
        if file_hash(Path(path)) != digest:
            raise ValueError(f"Frozen Phase 2B input changed: {path}")
    receipt["output_sha256"] = {path.name: file_hash(path) for path in args.out.glob("phase2b_*.csv")}
    receipt["current_gate"] = "complete"
    print("Phase 2B ablation complete.", flush=True)


def workflow(args, work, receipt):
    if args.phase == "2b":
        run_phase2b_final_check(args, work, receipt)
        return
    if args.phase == 2:
        run_phase2_short_routes(args, work, receipt)
        return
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

    receipt["current_gate"] = "stationary_calibration"
    linear = linear_models(pd.read_csv(work / "station_table.csv", float_precision="round_trip"), args.sweep_3zone_dir)
    if args.phase == "1b":
        run_phase1b_ablation(args, work, receipt=receipt, forward=forward, drives=drives, linear=linear)
        return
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
    parser.add_argument("--phase", choices=("1", "1b", "2", "2b"), required=True)
    parser.add_argument("--runs", required=True)
    parser.add_argument("--out", type=Path)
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
    if args.phase in ("1", "2"):
        args.phase = int(args.phase)
    if args.out is None:
        if args.phase != "1b":
            parser.error("--out is required")
        args.out = Path("meas_ffd_ekf_results/phase1b_ablation")
    if args.phase in (2, "2b") and args.short_cache is None:
        parser.error(f"--phase {args.phase} requires --short-cache")
    if args.phase == "2b" and args.prepared_reference is None:
        parser.error("--phase 2b requires --prepared-reference")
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
    parity = args.out / {1: "meas_parity.json", "1b": "phase1b_parity.json", 2: "phase2_parity.json",
                         "2b": "phase2b_parity.json"}[args.phase]
    report = dict(passed=False, status="RUNNING", current_gate="argument_validation",
                  phase=args.phase, requested_runs=args.runs, seeds=list(MEAS_STAGE_SEEDS),
                  input_sha256={}, command=[sys.executable, *sys.argv],
                  python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                  question_id=QUESTION_ID + ("-PHASE1B" if args.phase == "1b" else ""),
                  role="IMPLEMENTER", source_refs=dict(SOURCE_REFS), workers=args.workers,
                  started_at=pd.Timestamp.now(tz="Asia/Seoul").isoformat())
    if args.phase in (2, "2b"):
        report["source_refs"]["short_recordings"] = "93106b2f8a668c1ad2c23610fb78ccee008d9b8f"
        report["question_id"] += "-PHASE2-SHORT6" if args.phase == 2 else "-PHASE2B-FINAL"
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
