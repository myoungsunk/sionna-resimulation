"""Direct FFD LoS forward model for the measured FAFB12R5 corridor.

The pinned source is research/awpl_3zone_lut5_20261210 at beec227 and the
LoS Cartesian polarization contraction is the Office Track 2 builder's
convention. The 899-pose channel gate is independent of the drive results.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json

import numpy as np
import pandas as pd
from scipy.fft import ifft


REAR0 = 2.0476936631970295
LAT0 = 0.00571432716697462
HEIGHT_M = 1.568
RT_ANCHOR = np.array([5.3564, 0.0, 1.8])
V4_ANCHOR_XY = np.array([5.3586, 0.0156])
V4_ANCHOR = np.r_[V4_ANCHOR_XY, RT_ANCHOR[2]]
TAG_HEIGHT_M = 0.232
TX_ROTATION = np.diag([1.0, -1.0, -1.0])
FREQUENCIES_HZ = 6_250_400_000.0 + 1_950_000.0 * np.arange(257)
RAW_FREQUENCIES_HZ = 6e9 + 25e6 * np.arange(41)
PORTS = ("LP_plus45", "LP_minus45")
BANK41_NAMES = ("AWPL_01_FFD_PLUS45_20261210.zip", "AWPL_02_FFD_MINUS45_20261210.zip")
FD_STEP = 1e-6
JACOBIAN_TOL = 1e-5
FFD_TOL = 1e-4
EPS = 1e-6
C0 = 299_792_458.0
FIELD_SCALE2 = 2.0 * np.pi / 376.730313668
WINDOW = np.hanning(len(FREQUENCIES_HZ))
FFT_LEN = 4 * len(WINDOW)
# The selected first-path tap needs only one row of the inverse DFT for its derivative.
TAP_KERNEL = np.exp((2j * np.pi / FFT_LEN) * np.outer(np.arange(FFT_LEN), np.arange(len(WINDOW)))) * WINDOW / 4
MODELS = ("M0", "M3_global", "M3_radial", "M3_signed")
ALIASES = {"GL": "M3_global", "RAD": "M3_radial", "SIGNED": "M3_signed"}
CORRIDOR_SHA256 = "1ce548e7093b1912936963f16b1546f7397cd5024b5adcbd5282ed43e5b291e8"
FROZEN_SHA256 = {
    "forward_replay_inputs/poses.csv": "7bc2948f43337eecb79c10b2db6923ccb23c5a6e9d8c749f7cc40d06f6d4b5a8",
    "results/fitted_knots.csv": "3e0a94a90a56a18eef7b0ba4596fa7f82eb5f8cc0b764277b32f8d4175ad646b",
    "results/predictions.csv": "0ac953691541b4886f1709b3b95654a9a63628f4c6b928f3239c4764e89988f9",
}


class FFDParityError(ValueError):
    """Raised when no available bank passes the independent corridor channel gate."""

    def __init__(self, audit):
        self.audit = audit
        details = "; ".join(f"{r['bank']}: {r.get('error', r.get('max_abs'))}" for r in audit["candidates"])
        super().__init__(f"No FFD bank passed the {FFD_TOL:g} corridor parity gate ({details})")


def _sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _verify_file(path, expected):
    digest = _sha(path)
    if digest != expected:
        raise ValueError(f"Frozen source SHA-256 mismatch: {path}")
    return digest


def _fp_tx0_swapped(channel, derivative=None):
    """Pinned 30 percent first-path rule with A/B swapped after TX0."""
    cir = ifft(channel * WINDOW[None, :, None], n=FFT_LEN, axis=1, workers=1) * len(WINDOW)
    magnitude = abs(cir)
    strongest = magnitude.max(axis=1).argmax(axis=1)
    rows = np.arange(len(channel))
    trace = magnitude[rows, :, strongest]
    peak = trace.max(axis=1)
    if np.any(~np.isfinite(peak) | (peak <= 0.0)):
        raise ValueError("Invalid direct FFD first-path pulse")
    first = (trace >= 0.30 * peak[:, None]).argmax(axis=1)
    pulse = cir[rows, first]
    power = abs(pulse) ** 2
    total = power.sum(axis=1)
    q = (power[:, 1] - power[:, 0]) / total
    if derivative is None:
        return q
    dc = np.einsum("nf,nfrk->nrk", TAP_KERNEL[first], derivative)
    dp = 2.0 * (pulse.conj()[..., None] * dc).real
    return q, (dp[:, 1] - dp[:, 0] - q[:, None] * dp.sum(axis=1)) / total[:, None]


def _read_41(path, port):
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("MANIFEST.json"))
        if manifest["port"] != port:
            raise ValueError(f"Wrong port in {path}")
        fields, theta, phi, freq = (
            np.load(BytesIO(archive.read(name)), allow_pickle=False)
            for name in ("field_rows_f64.npy", "theta_deg.npy", "phi_deg.npy", "frequency_hz.npy")
        )
    if (fields.shape != (41, 181 * 361, 4) or fields.dtype != np.dtype("<f8")
            or sha256(fields).hexdigest() != manifest["field_value_sha256"]):
        raise ValueError(f"Raw 41-bin FFD field digest or shape differs: {path}")
    fields = fields.reshape((41, 181, 361, 4))
    return theta, phi, freq, fields[..., 0] + 1j * fields[..., 1], fields[..., 2] + 1j * fields[..., 3]


def _read_257(path):
    with np.load(path, allow_pickle=False) as archive:
        return tuple(archive[name] for name in ("theta_deg", "phi_deg", "freqs_hz", "e_theta", "e_phi"))


class _DirectBank:
    def __init__(self, paths, kind):
        reader = _read_41 if kind == "raw_41" else None
        self.angular = []
        self.interpolate_frequency = reader is not None
        frequency = RAW_FREQUENCIES_HZ if reader is not None else FREQUENCIES_HZ
        for path, port in zip(paths, PORTS, strict=True):
            theta, phi, found, field_t, field_p = reader(path, port) if reader is not None else _read_257(path)
            if (not np.array_equal(theta, np.arange(181)) or not np.array_equal(phi, np.arange(-180, 181))
                    or not np.array_equal(found, frequency)):
                raise ValueError(f"Unexpected angle/frequency grid in {path}")
            if any(a.shape != (len(frequency), 181, 361) or a.dtype.kind != "c" or not np.isfinite(a).all()
                   for a in (field_t, field_p)):
                raise ValueError(f"Invalid complex FFD components in {path}")
            # Most evaluations request all frequencies for only four neighboring directions.
            self.angular.append(tuple(np.ascontiguousarray(np.moveaxis(a, 0, -1)) for a in (field_t, field_p)))
        frac = (FREQUENCIES_HZ - RAW_FREQUENCIES_HZ[0]) / 25e6
        self.lower = np.floor(frac).astype(int)
        self.weight = (frac - self.lower)[None, :]

    def _field(self, direction, rotation, components, d_direction=None, yaw_axis=None):
        local = np.einsum("ni,nij->nj", direction, rotation)
        theta = np.arccos(np.clip(local[:, 2], -1, 1))
        phi = np.arctan2(local[:, 1], local[:, 0])
        th = np.rad2deg(theta)
        ph = (np.rad2deg(phi) + 180) % 360
        ti = np.minimum(th.astype(int), 179)
        pi = np.minimum(ph.astype(int), 359)
        wt, wp = (th - ti)[:, None], (ph - pi)[:, None]
        et = np.column_stack((np.cos(theta) * np.cos(phi), np.cos(theta) * np.sin(phi), -np.sin(theta)))
        ep = np.column_stack((-np.sin(phi), np.cos(phi), np.zeros_like(phi)))
        et = np.einsum("nij,nj->ni", rotation, et)
        ep = np.einsum("nij,nj->ni", rotation, ep)
        if d_direction is not None:
            dlocal = np.einsum("nki,nij->nkj", d_direction, rotation)
            if yaw_axis is not None:
                dlocal[:, yaw_axis, 0] += local[:, 1]
                dlocal[:, yaw_axis, 1] -= local[:, 0]
            lx, ly = local[:, 0], local[:, 1]
            rho = np.hypot(lx, ly)
            safe = np.where(rho > 1e-13, rho, 1.0)
            dt = -dlocal[..., 2] / safe[:, None]
            dp = (lx[:, None] * dlocal[..., 1] - ly[:, None] * dlocal[..., 0]) / safe[:, None]**2
            d_et = (-dt[..., None] * direction[:, None, :] +
                    (dp * np.cos(theta)[:, None])[..., None] * ep[:, None, :])
            d_ep = -dp[..., None] * (np.sin(theta)[:, None] * direction + np.cos(theta)[:, None] * et)[:, None, :]
            if yaw_axis is not None:
                d_et[:, yaw_axis, :2] += et[:, [1, 0]] * [-1., 1.]
                d_ep[:, yaw_axis, :2] += ep[:, [1, 0]] * [-1., 1.]
        interp = []
        gradients = []
        for bank in components:
            f00, f01 = bank[ti, pi], bank[ti, pi + 1]
            f10, f11 = bank[ti + 1, pi], bank[ti + 1, pi + 1]
            low, high = (1 - wp) * f00 + wp * f01, (1 - wp) * f10 + wp * f11
            v = (1 - wt) * low + wt * high
            if d_direction is not None:
                v_t = high - low
                v_p = (1 - wt) * (f01 - f00) + wt * (f11 - f10)
                # FFD values are piecewise bilinear on a one-degree angular grid.
                v_grad = (v_t[..., None] * np.rad2deg(dt)[:, None, :] +
                          v_p[..., None] * np.rad2deg(dp)[:, None, :])
                if self.interpolate_frequency:
                    w = self.weight[..., None]
                    v_grad = (1 - w) * v_grad[:, self.lower] + w * v_grad[:, self.lower + 1]
                gradients.append(v_grad)
            if self.interpolate_frequency:
                v = (1 - self.weight) * v[:, self.lower] + self.weight * v[:, self.lower + 1]
            interp.append(v)
        field = interp[0][..., None] * et[:, None] + interp[1][..., None] * ep[:, None]
        if d_direction is None:
            return field
        derivative = (gradients[0][..., None] * et[:, None, None, :] + interp[0][..., None, None] * d_et[:, None] +
                      gradients[1][..., None] * ep[:, None, None, :] + interp[1][..., None, None] * d_ep[:, None])
        return field, derivative

    def _channel_tx0(self, states, anchor, axes=()):
        delta = np.column_stack((states[:, :2], np.full(len(states), TAG_HEIGHT_M))) - anchor
        distance = np.linalg.norm(delta, axis=1)
        direction = delta / distance[:, None]
        rotation = np.tile(np.eye(3), (len(states), 1, 1))
        yaw = states[:, 2]
        rotation[:, 0, 0] = rotation[:, 1, 1] = np.cos(yaw)
        rotation[:, 1, 0] = np.sin(yaw)
        rotation[:, 0, 1] = -rotation[:, 1, 0]
        tx_rotation = np.broadcast_to(TX_ROTATION, rotation.shape)
        amplitude = C0 / FREQUENCIES_HZ[None, :] / (4.0 * np.pi * distance[:, None])
        phase = np.exp(-2j * np.pi * FREQUENCIES_HZ[None, :] * distance[:, None] / C0)
        propagation = FIELD_SCALE2 * amplitude * phase
        if not axes:
            tx = self._field(direction, tx_rotation, self.angular[0])
            rx = np.stack([self._field(-direction, rotation, arm) for arm in self.angular], axis=2)
            return np.einsum("nfri,nfi->nfr", rx, tx) * propagation[..., None]
        # The third state is yaw, so its spatial displacement is zero.
        steps = np.array([[1., 0., 0.], [0., 1., 0.], [0., 0., 0.]])[list(axes)]
        dd = direction @ steps.T
        dn = (steps - dd[..., None] * direction[:, None, :]) / distance[:, None, None]
        tx, dtx = self._field(direction, tx_rotation, self.angular[0], dn)
        yaw = axes.index(2) if 2 in axes else None
        pairs = [self._field(-direction, rotation, arm, -dn, yaw) for arm in self.angular]
        rx, drx = (np.stack(items, axis=2) for items in zip(*pairs))
        channel = np.einsum("nfri,nfi->nfr", rx, tx) * propagation[..., None]
        dv = (np.einsum("nfrki,nfi->nfrk", drx, tx) + np.einsum("nfri,nfki->nfrk", rx, dtx))
        dlog = -1. / distance[:, None] - 2j * np.pi * FREQUENCIES_HZ[None, :] / C0
        return channel, dv * propagation[..., None, None] + channel[..., None] * dlog[..., None, None] * dd[:, None, None, :]

    def q_map(self, states, anchor=RT_ANCHOR, axes=()):
        out = np.empty(len(states))
        grad = np.empty((len(states), len(axes)))
        for start in range(0, len(states), 128):
            chunk = slice(start, start + 128)
            channel = self._channel_tx0(states[chunk], anchor, axes)
            if axes:
                out[chunk], grad[chunk] = _fp_tx0_swapped(*channel)
            else:
                out[chunk] = _fp_tx0_swapped(channel)
        if axes:
            pole = np.hypot(*(states[:, :2] - anchor[:2]).T) < FD_STEP
            for i, axis in enumerate(axes):
                if pole.any() and axis < 2:
                    step = FD_STEP * np.eye(3)[axis]
                    grad[pole, i] = (self.q_map(states[pole] + step, anchor) -
                                     self.q_map(states[pole] - step, anchor)) / (2.0 * FD_STEP)
            return out, grad
        return out


def _states(values):
    array = np.asarray(values, dtype=float)
    single = array.ndim == 1
    array = np.atleast_2d(array)
    if array.ndim != 2 or array.shape[1] < 3 or not np.all(np.isfinite(array[:, :3])):
        raise ValueError("Expected finite 2D x [m], y [m], heading [rad]")
    return array[:, :3], single


def _transfer(q, family, gain, shape):
    """Return the pinned transfer and its partials in q, gain and shape."""
    if family == "M0":
        return q, np.ones_like(q), np.zeros_like(q), np.zeros_like(q)
    if family == "M3_attenuation":
        m = np.exp(-shape)
        a = np.tanh(gain)
        denom = 1.0 + q * m * a
        s = (q * m + a) / denom
        scale = (1.0 - a * a) / denom**2
        return s, m * scale, (1.0 - (q * m)**2) * scale, -q * m * scale
    if family == "M3_logit":
        bound = 1.0 - EPS
        qclip = np.clip(q, -bound, bound)
        exponent = np.exp(shape)
        s = np.tanh(exponent * np.arctanh(qclip) + gain)
        slope = exponent * (1.0 - s**2) / (1.0 - qclip**2)
        return s, np.where(np.abs(q) < bound, slope, 0.0), 1.0 - s**2, (1.0 - s**2) * exponent * np.arctanh(qclip)
    raise ValueError(f"Unsupported transfer family: {family}")


def _normalize_model(model):
    return ALIASES.get(model, model)


@dataclass(frozen=True)
class MeasuredFFDForward:
    bank: _DirectBank
    fits: dict
    parity: dict
    validation_floors: dict
    xy_offset_m: tuple = (REAR0, LAT0)
    rotation_rad: float = 0.0
    yaw_offset_rad: float = 0.0

    def with_map_frame(self, xy_offset_m, rotation_rad=0.0, *, yaw_offset_rad=None):
        offset = np.asarray(xy_offset_m, dtype=float)
        yaw_offset = rotation_rad if yaw_offset_rad is None else yaw_offset_rad
        if offset.shape != (2,) or not np.isfinite(offset).all() or not np.isfinite([rotation_rad, yaw_offset]).all():
            raise ValueError("Require finite rigid map frame parameters")
        return replace(self, xy_offset_m=tuple(offset), rotation_rad=float(rotation_rad), yaw_offset_rad=float(yaw_offset))

    def _to_map(self, states):
        c, s = np.cos(self.rotation_rad), np.sin(self.rotation_rad)
        rot = np.array([[c, -s], [s, c]])
        return np.column_stack((states[:, :2] @ rot.T + self.xy_offset_m, states[:, 2] + self.yaw_offset_rad))

    def eval_ffd_los_q(self, x_drive, y_drive, yaw_rad):
        x, y, yaw = np.broadcast_arrays(x_drive, y_drive, yaw_rad)
        states, _ = _states(np.column_stack((x.ravel(), y.ravel(), yaw.ravel())))
        q = self.bank.q_map(self._to_map(states), V4_ANCHOR).reshape(x.shape)
        return float(q) if not q.ndim else q

    def _geometry(self, drive_states, model, with_slopes=False):
        states = self._to_map(drive_states)
        model = _normalize_model(model)
        family = "M0"
        gain = shape = np.zeros(len(states))
        knot_slope = np.zeros((len(states), 3))
        if model != "M0":
            family, axis, knots, values = self.fits[model]
            dxy = states[:, :2] - V4_ANCHOR_XY
            if axis == "theta_rad":
                coordinate = np.arctan(np.linalg.norm(dxy, axis=1) / HEIGHT_M)
            elif axis == "dx_m":
                coordinate = dxy[:, 0]
            else:
                coordinate = np.zeros(len(states))
            delta, gain, shape = [np.interp(coordinate, knots, values[:, col]) for col in range(3)]
            states[:, 2] -= delta
            if with_slopes and axis == "dx_m":
                slopes = np.vstack((np.zeros(3), np.diff(values, axis=0) / np.diff(knots)[:, None], np.zeros(3)))
                left = np.searchsorted(knots, coordinate, side="left")
                right = np.searchsorted(knots, coordinate, side="right")
                knot_slope = (slopes[left] + slopes[right]) * 0.5
        return states, family, gain, shape, knot_slope

    def _evaluate(self, drive_states, model, axes=()):
        states, family, gain, shape, knot_slope = self._geometry(drive_states, model, bool(axes))
        if not axes:
            return _transfer(self.bank.q_map(states, V4_ANCHOR), family, gain, shape)[0]
        q, qj = self.bank.q_map(states, V4_ANCHOR, axes)
        s, dq, dg, dk = _transfer(q, family, gain, shape)
        jac = dq[:, None] * qj
        if axes == (0, 1, 2):
            jac[:, 0] += np.einsum("ni,ni->n", knot_slope, np.column_stack((-jac[:, 2], dg, dk)))
            c, sn = np.cos(self.rotation_rad), np.sin(self.rotation_rad)
            jac[:, :2] = jac[:, :2] @ np.array([[c, -sn], [sn, c]])
        return s, jac

    def _grid_sensitivity(self, states, model, axes, jac):
        """Average the analytic chain on each smooth piece of a grid-crossing stencil."""
        offset = np.eye(3)[list(axes)] * FD_STEP
        probe = states[None, None] + np.stack((-offset, offset))[:, :, None]
        mapped = self._geometry(probe.reshape(-1, 3), model)[0].reshape(*probe.shape)
        dx = mapped[..., 0] - V4_ANCHOR[0]
        dy = mapped[..., 1] - V4_ANCHOR[1]
        angle = np.rad2deg(np.stack((np.arctan2(np.hypot(dx, dy), HEIGHT_M),
                                        np.arctan2(-dy, dx),
                                        np.arctan2(-dy, -dx) - mapped[..., 2]), axis=-1))
        lower, upper = angle
        upper[..., 1:] = lower[..., 1:] + (upper[..., 1:] - lower[..., 1:] + 180.) % 360. - 180.
        first = np.ceil(np.minimum(lower, upper))
        last = np.floor(np.maximum(lower, upper))
        grid_cross = (first <= last) & (lower != upper)
        has_crossing = grid_cross.any(axis=-1)
        signed = _normalize_model(model) == "M3_signed"
        if signed:
            knots = self.fits["M3_signed"][2]
            knot_cross = (np.minimum(dx[0], dx[1])[..., None] < knots) & (knots < np.maximum(dx[0], dx[1])[..., None])
            has_crossing |= knot_cross.any(axis=-1)
        for i, row in zip(*np.nonzero(has_crossing)):
            fractions = [0., 1.]
            for j in np.flatnonzero(grid_cross[i, row]):
                integers = np.arange(first[i, row, j], last[i, row, j] + 1)
                fractions.extend((integers - lower[i, row, j]) / (upper[i, row, j] - lower[i, row, j]))
            if signed and knot_cross[i, row].any():
                fractions.extend((knots[knot_cross[i, row]] - dx[0, i, row]) / (dx[1, i, row] - dx[0, i, row]))
            cuts = np.unique(np.clip(fractions, 0., 1.))
            mid = cuts[:-1] + cuts[1:] - 1.
            _, slopes = self._evaluate(states[row] + mid[:, None] * offset[i], model, axes)
            jac[row, i] = np.diff(cuts) @ slopes[:, i]

    def predict(self, states, model="M0"):
        array, single = _states(states)
        s = self._evaluate(array, model)
        return float(s[0]) if single else s

    def predict_and_jacobian(self, states, model="M0"):
        array, single = _states(states)
        if _normalize_model(model) == "M3_radial":
            offsets = FD_STEP * np.eye(3)[:2]
            probe = (array[:, None, :] + np.concatenate((offsets, -offsets))[None]).reshape(-1, 3)
            values = self._evaluate(probe, model).reshape(-1, 4)
            s, yaw = self._evaluate(array, model, (2,))
            self._grid_sensitivity(array, model, (2,), yaw)
            jac = np.column_stack(((values[:, :2] - values[:, 2:]) / (2.0 * FD_STEP), yaw))
        else:
            s, jac = self._evaluate(array, model, (0, 1, 2))
            self._grid_sensitivity(array, model, (0, 1, 2), jac)
        if single:
            return float(s[0]), jac[0]
        return s, jac

    def validate_jacobians(self, reference_by_route, models=MODELS):
        """Compare the requested chain to full h_s differences on every supplied reference pose."""
        if not reference_by_route or not models:
            raise ValueError("Jacobian gate requires reference poses and model arms")
        cases = []
        for route, states in reference_by_route.items():
            if isinstance(states, pd.DataFrame):
                states = states[["x", "y", "yaw"]].to_numpy()
            array, _ = _states(states)
            if not len(array):
                raise ValueError(f"Empty Jacobian reference route: {route}")
            for model in models:
                predicted, jac = self.predict_and_jacobian(array, model)
                full_columns = []
                for offset in FD_STEP * np.eye(3):
                    full_columns.append((self.predict(array + offset, model) - self.predict(array - offset, model)) /
                                        (2.0 * FD_STEP))
                full = np.column_stack(full_columns)
                finite = np.isfinite(jac) & np.isfinite(full) & np.isfinite(predicted[:, None])
                err = np.where(finite, np.abs(jac - full), -1.0)
                loc = np.unravel_index(err.argmax(), err.shape)
                cases.append({
                    "route": str(route), "model": model, "poses": len(array),
                    "max_abs": float(err.max()) if finite.any() else None,
                    "max_abs_jacobian": float(np.abs(jac[np.isfinite(jac)]).max()) if np.any(np.isfinite(jac)) else None,
                    "n_nonfinite": int(np.count_nonzero(~finite)),
                    "n_outside_tol": int(np.count_nonzero(err >= JACOBIAN_TOL)),
                    "n_over_1e3": int(np.count_nonzero((np.abs(jac) > 1e3) | (np.abs(full) > 1e3))),
                    "worst_pose_row": int(loc[0]), "worst_axis": ("x", "y", "yaw")[loc[1]],
                })
        return {
            "passed": all(not (r["n_nonfinite"] or r["n_outside_tol"] or r["n_over_1e3"]) for r in cases),
            "step_m_or_rad": FD_STEP, "tolerance": JACOBIAN_TOL,
            "method": "analytic chain, averaged on smooth pieces for grid and signed-knot crossings; radial XY central difference",
            "max_abs": max((r["max_abs"] for r in cases if r["max_abs"] is not None), default=None),
            "cases": cases,
        }


def eval_ffd_los_q(forward, x_drive, y_drive, yaw_rad):
    """Evaluate the uncorrected, certified TX0-swapped FFD model."""
    return forward.eval_ffd_los_q(x_drive, y_drive, yaw_rad)


def _sweep_reference(archive_path, poses):
    base = "02_simulation/results/"
    with ZipFile(archive_path) as archive:
        run = json.loads(archive.read(base + "RUN_MANIFEST.json"))
        scene = json.loads(archive.read("02_simulation/scene_f6/SCENE.json"))
        raw = archive.read(base + "H_LoS.npy")
        freqs = np.load(BytesIO(archive.read(base + "frequencies_hz.npy")), allow_pickle=False)
        if sha256(raw).hexdigest() != run["outputs_sha256"]["H_LoS.npy"]:
            raise ValueError("Corridor LoS tensor SHA-256 mismatch")
        los = np.load(BytesIO(raw), allow_pickle=False)
    anchor, tag = scene["anchor"], scene["tag"]
    if (not np.array_equal([anchor[f"{j}_m"] for j in "xyz"], RT_ANCHOR)
            or anchor["boresight"] != [0, 0, -1] or anchor["local_x_world"] != [1, 0, 0]
            or tag["boresight"] != [0, 0, 1] or tag["yaw_mount_offset_deg"] != 0.0 or tag["z_m"] != TAG_HEIGHT_M):
        raise ValueError("Original corridor RF geometry or mount differs")
    if (los.shape != (1106, 257, 2, 2) or run["ports"] != list(PORTS)
            or run["channel_axes"] != ["pose", "frequency", "RX", "TX"]
            or freqs.shape != FREQUENCIES_HZ.shape or not np.allclose(freqs, FREQUENCIES_HZ, atol=1e-5, rtol=0)):
        raise ValueError("Original corridor RF dimensions, port order, or frequency grid differs")
    ids = poses.pose_id.to_numpy(dtype=int)
    if len(poses) != 899 or len(np.unique(ids)) != 899 or np.min(ids) < 0 or np.max(ids) >= len(los):
        raise ValueError("Expected 899 distinct original corridor pose IDs")
    q = _fp_tx0_swapped(los[ids, :, :, 0])
    if not np.allclose(poses.q, q, rtol=0, atol=1e-12):
        raise ValueError("Stored retention table disagrees with archive TX0-swapped s")
    return poses[["x_m", "y_m", "yaw_rad"]].to_numpy(dtype=float), q


def _load_fits(path):
    all_rows = pd.read_csv(path, float_precision="round_trip")
    fits = {}
    for model, expected_axis, expected_count in (
        ("M3_global", "global", 1), ("M3_radial", "theta_rad", 3), ("M3_signed", "dx_m", 5),
    ):
        rows = all_rows[all_rows.model == model].sort_values("knot_x")
        if len(rows) != expected_count or not rows.knot_axis.eq(expected_axis).all() or rows.family.nunique() != 1:
            raise ValueError(f"Unexpected frozen calibration rows for {model}")
        family = rows.family.iloc[0]
        if family not in ("M3_attenuation", "M3_logit"):
            raise ValueError(f"Unknown frozen transfer family for {model}")
        shape_column = "kappa" if family == "M3_attenuation" else "beta"
        knots = rows.knot_x.to_numpy(dtype=float)
        values = rows[["delta_deg", "g", shape_column]].to_numpy(dtype=float)
        values[:, 0] = np.deg2rad(values[:, 0])
        if not np.isfinite(knots).all() or not np.isfinite(values).all() or np.any(np.diff(knots) <= 0.0):
            raise ValueError(f"Invalid frozen transfer knots for {model}")
        fits[model] = family, expected_axis, knots, values
    return fits


def _variance(path):
    table = pd.read_csv(path, float_precision="round_trip")
    val = table[table.split == "val"].copy()
    if len(val) != 246 or val.station.nunique() != 7 or val.physical_block.nunique() != 6:
        raise ValueError("Unexpected 3-zone held-out validation partition")
    # Each held-out physical block has equal total weight.
    def block_variance(group):
        center = group.groupby("physical_block").error.mean().mean()
        centered = group.assign(error2=np.square(group.error - center))
        return float(centered.groupby("physical_block").error2.mean().mean())

    floors, details = {}, {}
    for model in (*MODELS, "LUT5"):
        val["error"] = val.s_meas - val[model]
        pooled = block_variance(val)
        by_zone = []
        for zone in ("Near", "Mid", "Far"):
            group = val[val.zone == zone]
            blocks = group.physical_block.nunique()
            variance = block_variance(group) if blocks else pooled
            if not np.isfinite(variance) or variance <= 0.0:
                raise ValueError(f"Invalid held-out variance {model}/{zone}")
            by_zone.append({"zone": zone, "n_pose": len(group), "n_block": blocks,
                            "variance": variance, "uses_pooled_fallback": not bool(blocks)})
        floors[model] = np.array([r["variance"] for r in by_zone])
        details[model] = {"pooled": pooled, "by_zone": by_zone}
    return floors, {"statistic": "centered population variance of Val residual with equal physical-block weights",
                    "packet_variance_added": False, "models": details}


def load_forward(corridor_zip, frozen_3zone_dir, bank41=None, bank257=None):
    """Load the first bank that passes strict parity, trying raw 41 bins before 257.

    Each bank argument is a pair of paths in polarization +45, -45 order.
    frozen_3zone_dir is the prior branch's artifact folder, containing
    forward_replay_inputs/poses.csv and results/{fitted_knots,predictions}.csv.
    """
    archive = Path(corridor_zip).resolve()
    frozen = Path(frozen_3zone_dir).resolve()
    inputs = {str(archive): _verify_file(archive, CORRIDOR_SHA256)}
    inputs.update({str(frozen / p): _verify_file(frozen / p, digest) for p, digest in FROZEN_SHA256.items()})
    poses = pd.read_csv(frozen / "forward_replay_inputs/poses.csv", float_precision="round_trip")
    states, q = _sweep_reference(archive, poses)
    fits = _load_fits(frozen / "results/fitted_knots.csv")
    floors, floor_details = _variance(frozen / "results/predictions.csv")
    audit = {
        "passed": False,
        "pose_count": len(states),
        "max_abs_threshold": FFD_TOL,
        "mapping": "TX0_swapped",
        "rt_anchor_map_xyz_m": RT_ANCHOR.tolist(), "rt_tag_height_m": TAG_HEIGHT_M,
        "dynamic_anchor_map_xyz_m": V4_ANCHOR.tolist(), "v4_fit_height_m": HEIGHT_M,
        "default_drive_to_map_translation_m": [REAR0, LAT0],
        "input_sha256": inputs, "candidates": [], "validation_floor_details": floor_details,
    }
    default_41 = [archive.parent / p for p in BANK41_NAMES]
    default_257 = [archive.parent / f"{p}_bank.npz" for p in PORTS]
    for kind, paths in (("raw_41", default_41 if bank41 is None else bank41),
                        ("direct_257", default_257 if bank257 is None else bank257)):
        paths = tuple(Path(path).resolve() for path in paths)
        result = {"bank": kind, "paths": [str(p) for p in paths], "passed": False}
        audit["candidates"].append(result)
        if len(paths) != 2 or any(not p.is_file() for p in paths):
            result["error"] = "Both pinned bank files are required"
            continue
        try:
            result["bank_sha256"] = {str(p): _sha(p) for p in paths}
            bank = _DirectBank(paths, kind)
            estimate = bank.q_map(states)
            error = np.abs(estimate - q)
            if not np.isfinite(error).all():
                raise ValueError("Nonfinite corridor parity residual")
            result.update(max_abs=float(error.max()), rmse=float(np.sqrt(np.mean(error**2))),
                          n_at_or_above_tolerance=int(np.count_nonzero(error >= FFD_TOL)),
                          worst_pose_id=int(poses.pose_id.iloc[int(error.argmax())]))
            result["passed"] = result["max_abs"] < FFD_TOL
            if result["passed"]:
                audit.update(passed=True, selected_bank=kind, max_abs=result["max_abs"])
                return MeasuredFFDForward(bank, fits, audit, floors)
            del bank
        except (OSError, ValueError, TypeError, KeyError) as exc:
            result["error"] = str(exc)
    raise FFDParityError(audit)
