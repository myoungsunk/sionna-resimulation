"""RA-SWFG factor residuals and Jacobians in metres and radians."""

from dataclasses import dataclass

import numpy as np

from research.DRSD_EKF_20261211.update import polarization_gate


def dr_factor(previous, current, bias, ds, gyro_angle, dt, transition):
    """Return local SE(2) error and Jacobian blocks for previous pose, current pose and bias.

    The frozen transition consumes an angle increment. Convert a rate to an
    increment upstream, exactly once.
    """
    previous, current = np.asarray(previous), np.asarray(current)
    predicted, F, _ = transition(np.r_[previous, bias], ds, gyro_angle, dt)
    c, s = np.cos(previous[2]), np.sin(previous[2])
    world_to_body = np.array([[c, s], [-s, c]])
    local_error = world_to_body @ (current[:2] - predicted[:2])
    yaw_error = (current[2] - predicted[2] + np.pi) % (2 * np.pi) - np.pi
    residual = np.r_[local_error, np.pi if yaw_error == -np.pi else yaw_error]
    jacobian = -F[:3].copy()
    jacobian[:2] = world_to_body @ jacobian[:2]
    jacobian[:2, 2] += (local_error[1], -local_error[0])
    current_jacobian = np.eye(3)
    current_jacobian[:2, :2] = world_to_body
    return residual, jacobian[:, :3], current_jacobian, jacobian[:, 3:]


def range_factor(pose, measured, anchor_xy, height_difference=0.0, offset=0.0):
    """Use horizontal range by default or the calibrated raw slant-range model."""
    delta = np.asarray(pose)[:2] - anchor_xy
    distance = float(np.hypot(np.linalg.norm(delta), height_difference))
    if not np.isfinite(distance) or distance <= 0:
        raise ValueError('range derivative is undefined at zero 3D separation')
    return float(measured - distance - offset), np.r_[-delta / distance, 0.]


def pol_factor(pose, measured, observe):
    """The injected observer owns the antenna mount convention and derivative."""
    prediction, jacobian = observe(pose)
    return float(measured - prediction), -np.asarray(jacobian, dtype=float)[:3]


@dataclass(frozen=True)
class GateDecision:
    nis: float | None
    accepted: bool
    reason: str


def gate(residual, jacobian, covariance, nominal_variance, cutoff, *, j_eps=0.0):
    if not np.isfinite(residual):
        return GateDecision(None, False, 'missing_observation')
    if not np.isfinite([nominal_variance, cutoff, j_eps]).all() or min(nominal_variance, cutoff) <= 0 or j_eps < 0:
        raise ValueError('invalid scalar gate configuration')
    if j_eps and abs(jacobian[2]) < j_eps:
        return GateDecision(None, False, 'zero_heading_sensitivity')
    nis, accepted = polarization_gate(residual, jacobian, covariance, nominal_variance, cutoff)
    return GateDecision(nis, accepted, 'accepted' if accepted else 'nis')


def _physical_guard(row, limit, j_eps=0.):
    residual, jacobian = row
    if not (np.isfinite(residual) and np.isfinite(jacobian).all()):
        return GateDecision(None, False, 'missing_or_nonfinite_observation')
    magnitude = abs(float(residual))
    if abs(jacobian[2]) < j_eps:
        return GateDecision(magnitude, False, 'zero_heading_sensitivity')
    accepted = magnitude <= limit
    return GateDecision(magnitude, accepted, 'accepted' if accepted else 'physical_residual_limit')


def frontend(range_row, pol_row, *, range_limit=1.5, pol_limit=1., j_eps=1e-3):
    """Admit finite factors using geometry and residual bounds only."""
    return _physical_guard(range_row, range_limit), _physical_guard(pol_row, pol_limit, j_eps)
