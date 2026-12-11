"""Window correlation statistics and robust loss/IRLS weights."""

from dataclasses import dataclass
from math import isfinite, log1p, sqrt

import numpy as np


@dataclass(frozen=True)
class CorrelationEstimate:
    alpha: float
    rho: float | None
    energy: float | None
    pairs: int


def polarization_scale(frame_ids, residual, mask, *, nominal, tau_v, alpha_max, rho_max):
    """Return the zero-centred MAD scale, correlation statistics and update variance."""
    sigma_mad = 1.4826 * float(np.median(np.abs(residual[mask]))) if mask.any() else 0.
    estimate = correlation_scale(frame_ids, residual / sqrt(nominal), mask, tau_v=tau_v,
                                 alpha_max=alpha_max, rho_max=rho_max)
    return sigma_mad, estimate, estimate.alpha * max(nominal, sigma_mad ** 2)


def correlation_scale(frame_ids, normalized_residuals, admitted, *, tau_v, alpha_max, rho_max=0.90):
    """Use normalized residuals from the solved Range+DR reference trajectory."""
    ids, z, mask = np.asarray(frame_ids), np.asarray(normalized_residuals, float), np.asarray(admitted, bool)
    if not (ids.ndim == z.ndim == mask.ndim == 1 and ids.shape == z.shape == mask.shape):
        raise ValueError('correlation inputs must be aligned vectors')
    if not np.issubdtype(ids.dtype, np.integer) or np.any(ids[1:] <= ids[:-1]):
        raise ValueError('frame IDs must be strictly increasing integers')
    if not all(map(isfinite, (tau_v, alpha_max, rho_max))) or tau_v <= 1 or alpha_max < 1 or not 0 <= rho_max < 1:
        raise ValueError('invalid correlation-scale configuration')
    if not np.isfinite(z[mask]).all():
        raise ValueError('admitted residuals must be finite')
    adjacent = (np.diff(ids) == 1) & mask[1:] & mask[:-1]
    pairs = int(adjacent.sum())
    if pairs < 10:
        return CorrelationEstimate(1., None, None, pairs)
    accepted = z[mask]
    centered = z - accepted.mean()
    numerator = np.sum(centered[:-1][adjacent] * centered[1:][adjacent])
    rho = float(numerator / (np.sum(centered[mask] ** 2) + 1e-9))
    energy = float(np.median(accepted ** 2) / 0.4549)
    if not isfinite(rho) or not isfinite(energy):
        raise ValueError('nonfinite window correlation statistics')
    clipped = float(np.clip(rho, 0, rho_max))
    excess = float(np.clip((energy - 1) / (tau_v - 1), 0, 1))
    inflation = min((1 + clipped) / (1 - clipped), alpha_max)
    return CorrelationEstimate(1 + excess * (inflation - 1), rho, energy, pairs)


def estimate_from_anchor(frame_ids, readings, admitted, observe, range_dr_solve, previous_extended, *,
                         pol_nominal, lambda_min, lambda_threshold, tau_v, alpha_max,
                         anchor_iterations=3):
    """Solve the polarization-free reference or use the explicit degeneracy fallback.

    range_dr_solve(iterations) returns [x, y, heading] at every frame with its
    own Range+DR prior. observe(pose) returns the scalar polarization prediction.
    """
    if anchor_iterations not in (2, 3) or not all(map(isfinite, (pol_nominal, lambda_min, lambda_threshold))):
        raise ValueError('invalid anchor-solve configuration')
    if pol_nominal <= 0 or lambda_threshold <= 0:
        raise ValueError('positive variance and information threshold required')
    degenerate = lambda_min < lambda_threshold
    trajectory = np.asarray(previous_extended if degenerate else range_dr_solve(anchor_iterations), dtype=float)
    readings, mask = np.asarray(readings, float), np.asarray(admitted, bool)
    if readings.ndim != 1 or mask.shape != readings.shape or trajectory.shape != (len(readings), 3):
        raise ValueError('anchor trajectory and observations must align')
    if not np.isfinite(trajectory).all():
        raise ValueError('nonfinite anchor trajectory')
    residuals = np.full(readings.shape, np.nan)
    for i in np.flatnonzero(mask):
        residuals[i] = (readings[i] - observe(trajectory[i])) / sqrt(pol_nominal)
    return correlation_scale(frame_ids, residuals, mask, tau_v=tau_v, alpha_max=alpha_max), degenerate


def huber_loss(squared, delta=2.5):
    """Return loss and derivative with respect to squared residual."""
    if not isfinite(squared) or not isfinite(delta) or squared < 0 or delta <= 0:
        raise ValueError('invalid Huber residual or scale')
    if squared <= delta ** 2:
        return squared, 1.
    magnitude = sqrt(squared)
    return 2 * delta * magnitude - delta ** 2, delta / magnitude


def pol_loss(squared, delta, *, kernel='cauchy', mu=1., weight_floor=0.):
    """Match the floored IRLS derivative with a linear tail in the LM objective."""
    if not all(map(isfinite, (squared, delta, mu, weight_floor))) or (
        squared < 0 or delta <= 0 or mu < 1 or not 0 <= weight_floor <= 1
    ):
        raise ValueError('invalid polarization loss configuration')
    if kernel == 'cauchy':
        scale = delta ** 2
        knee = scale * (1 / weight_floor - 1) if weight_floor else squared
        t = min(squared, knee)
        cost = scale * log1p(t / scale)
        weight = scale / (scale + t)
    elif kernel == 'gnc_gm':
        scale = mu * delta ** 2
        knee = scale * (1 / sqrt(weight_floor) - 1) if weight_floor else squared
        t = min(squared, knee)
        weight = scale / (scale + t)
        cost = weight * t
        weight **= 2
    else:
        raise ValueError(f'unknown polarization kernel {kernel}')
    return cost + weight_floor * (squared - t), max(weight_floor, weight)
