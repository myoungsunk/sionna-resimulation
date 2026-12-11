"""Scalar gates and range-first observation updates for the frozen four-state EKF."""

from dataclasses import dataclass
from math import isfinite, pi, sqrt
from typing import Callable

import numpy as np


ObservationModel = Callable[[np.ndarray], tuple[float, np.ndarray]]


@dataclass(frozen=True)
class UpdateConfig:
    """Variances are in observation units squared, and heading angles in radians."""

    r_nom: float
    s_nom: float
    delta_r: float
    delta_s: float
    gamma_r: float = 6.6349
    gamma_s: float = 3.8415
    d_corr: float = 0.0
    theta_corr: float = 0.0
    j_min: float = 0.0
    alpha_corr: float = 1.0

    def __post_init__(self):
        for name in ("r_nom", "s_nom", "delta_r", "delta_s", "gamma_r", "gamma_s"):
            value = getattr(self, name)
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        for name in ("d_corr", "theta_corr", "j_min"):
            value = getattr(self, name)
            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        if not isfinite(self.alpha_corr) or self.alpha_corr < 1:
            raise ValueError("alpha_corr must be finite and at least one")


@dataclass(frozen=True)
class ChannelResult:
    accepted: bool
    reason: str
    nis: float | None = None
    residual: float | None = None
    weight: float | None = None
    effective_variance: float | None = None
    heading_jacobian: float | None = None


@dataclass(frozen=True)
class UpdateResult:
    x: np.ndarray
    P: np.ndarray
    last_pose: np.ndarray | None
    range: ChannelResult
    polarization: ChannelResult


def _wrap(angle: float) -> float:
    if -pi <= angle < pi:
        return angle
    return (angle + pi) % (2 * pi) - pi


def _innovation_variance(jacobian: np.ndarray, covariance: np.ndarray, noise: float) -> float:
    variance = float(jacobian @ covariance @ jacobian) + noise
    if not isfinite(variance) or variance <= 0:
        raise ValueError("innovation variance must be finite and positive")
    return variance


def _nominal_gate(innovation, jacobian, covariance, nominal_variance, threshold):
    if not isfinite(innovation):
        raise ValueError("innovation must be finite")
    variance = _innovation_variance(jacobian, covariance, nominal_variance)
    nis = innovation * innovation / variance
    return nis, nis <= threshold, variance


def polarization_gate(
    innovation: float,
    jacobian: np.ndarray,
    prior_covariance: np.ndarray,
    s_nom: float,
    gamma_s: float,
) -> tuple[float, bool]:
    """Compute the gate at a fixed prior using only the nominal polarization variance."""
    nis, accepted, _ = _nominal_gate(innovation, jacobian, prior_covariance, s_nom, gamma_s)
    return nis, accepted


def scalar_update(
    x: np.ndarray,
    P: np.ndarray,
    H: np.ndarray,
    innovation: float,
    variance: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Apply a scalar EKF observation and return its Joseph-form covariance."""
    if not isfinite(variance) or variance <= 0:
        raise ValueError("update variance must be finite and positive")
    gain = (P @ H) / _innovation_variance(H, P, variance)
    state = x + gain * innovation
    state[2] = _wrap(state[2])
    residual_map = np.eye(4) - np.outer(gain, H)
    covariance = residual_map @ P @ residual_map.T + variance * np.outer(gain, gain)
    return state, (covariance + covariance.T) / 2.0


def _cauchy_weight(scaled_residual: float) -> float:
    return 1.0 / (1.0 + scaled_residual * scaled_residual)


def sequential_update(
    x: np.ndarray,
    P: np.ndarray,
    range_value: float | None,
    polarization_value: float | None,
    range_model: ObservationModel,
    polarization_model: ObservationModel,
    config: UpdateConfig,
    last_pose: np.ndarray | None = None,
    s_update_variance: float | None = None,
) -> UpdateResult:
    """Use the previous accepted post-range, pre-polarization pose for decimation.

    A2 uses the default guard/correlation parameters. A3 sets them from the
    development fold. None and NaN represent absent observations.
    """
    range_result = ChannelResult(False, "missing")
    if range_value is not None and not np.isnan(range_value):
        prediction, H = range_model(x)
        innovation = float(range_value - prediction)
        nis, accepted, _ = _nominal_gate(innovation, H, P, config.r_nom, config.gamma_r)
        range_result = ChannelResult(False, "nis", nis, innovation)
        if accepted:
            weight = _cauchy_weight(innovation / config.delta_r)
            variance = config.r_nom / weight
            x, P = scalar_update(x, P, H, innovation, variance)
            range_result = ChannelResult(True, "accepted", nis, innovation, weight, variance)

    if polarization_value is None or np.isnan(polarization_value):
        return UpdateResult(x, P, last_pose, range_result, ChannelResult(False, "missing"))

    prediction, H = polarization_model(x)
    innovation = float(polarization_value - prediction)
    heading_jacobian = abs(float(H[2]))
    if heading_jacobian < config.j_min:
        polarization = ChannelResult(
            False, "low_sensitivity", residual=innovation, heading_jacobian=heading_jacobian
        )
        return UpdateResult(x, P, last_pose, range_result, polarization)

    if last_pose is not None:
        distance = np.linalg.norm(x[:2] - last_pose[:2])
        angle = abs(_wrap(x[2] - last_pose[2]))
        if distance < config.d_corr and angle < config.theta_corr:
            polarization = ChannelResult(
                False, "decimation", residual=innovation, heading_jacobian=heading_jacobian
            )
            return UpdateResult(x, P, last_pose, range_result, polarization)

    nis, accepted, gate_variance = _nominal_gate(innovation, H, P, config.s_nom, config.gamma_s)
    if not accepted:
        polarization = ChannelResult(False, "nis", nis, innovation, heading_jacobian=heading_jacobian)
        return UpdateResult(x, P, last_pose, range_result, polarization)

    normalized = abs(innovation) / sqrt(gate_variance)
    weight = _cauchy_weight(normalized / config.delta_s)
    update_variance = config.s_nom if s_update_variance is None else s_update_variance
    variance = config.alpha_corr * update_variance / weight
    last_pose = x[:3].copy()
    x, P = scalar_update(x, P, H, innovation, variance)
    polarization = ChannelResult(True, "accepted", nis, innovation, weight, variance, heading_jacobian)
    return UpdateResult(x, P, last_pose, range_result, polarization)
