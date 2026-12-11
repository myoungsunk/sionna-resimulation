"""Track A recursion. The frozen motion model and RF observer are injected by the runner."""

import math
from dataclasses import dataclass

import numpy as np

from update import polarization_gate, sequential_update


@dataclass
class Replay:
    X: np.ndarray
    P: np.ndarray
    range_used: np.ndarray
    pol_used: np.ndarray
    pol_nis: np.ndarray
    pol_residual: np.ndarray


def joint_gate(innovation, H, P, range_variance, pol_nominal, cutoff):
    """A1 keeps the legacy 2D threshold and changes only the gate's s variance."""
    S = H @ P @ H.T + np.diag([range_variance, pol_nominal])
    S = 0.5 * (S + S.T)
    joint_nis = float(innovation @ np.linalg.solve(S, innovation))
    return joint_nis, joint_nis <= cutoff


def a1_candidate(x, P, z, mean, h, H, R_update, range_gate_variance, config, joint_cutoff):
    """Evaluate two diagnostics from the same prior and apply the legacy joint update."""
    innovation = z - h - mean
    pol_nis, _ = polarization_gate(innovation[1], H[1], P, config.s_nom, config.gamma_s)
    joint_nis, used = joint_gate(innovation, H, P, range_gate_variance, config.s_nom, joint_cutoff)
    if used:
        S = H @ P @ H.T + R_update
        K = np.linalg.solve(0.5 * (S + S.T), H @ P).T
        x = x + K @ innovation
        x[2] = (x[2] + np.pi) % (2 * np.pi) - np.pi
        A = np.eye(4) - K @ H
        P = A @ P @ A.T + K @ R_update @ K.T
        P = 0.5 * (P + P.T)
    return x, P, used, pol_nis, joint_nis, innovation[1]


def range_observer(spec, offset):
    """Fixed-height slant range and timing offset from the frozen SourceFFD observer."""
    ax, ay, az = spec['anchor']
    height = az - spec['robot_z_m']

    def observe(x):
        dx, dy = x[0] - ax, x[1] - ay
        rho = math.hypot(dx, dy)
        distance = math.sqrt(rho * rho + height * height)
        return distance + offset, np.array([dx / distance, dy / distance, 0., 0.])

    return observe


def run_variant(D, stage, config, predict, observer, offset, hand, joint_cutoff):
    """Use archived controls and model without exposing ground truth to the recursion."""
    if stage not in ('A1', 'A2', 'A3'):
        raise ValueError(f'unknown stage {stage}')
    n = len(D['t'])
    x, P = D['x0'].copy(), D['P0'].copy()
    result = Replay(np.empty((n, 4)), np.empty((n, 4, 4)), np.zeros(n, bool),
                    np.zeros(n, bool), np.full(n, np.nan), np.full(n, np.nan))
    last_pose = None
    spec = D['spec']
    observe_range = range_observer(spec, offset)

    def observe_pol(state):
        h, H = observer.model(state, spec)
        return h[1], H[1]

    for k in range(n):
        if stage == 'A1':
            anchor = spec['anchor']
            rho = math.hypot(x[0] - anchor[0], x[1] - anchor[1])
        if k:
            x, P = predict(x, P, D['ds'][k], D['gy'][k], D['dt'][k])
        z, mean = D['z'][k], D['mu']['MB'][k]
        if stage == 'A1':
            if np.isfinite(z).all():
                R = D['R'][k].copy()
                if R[0, 1] != 0 or R[1, 0] != 0:
                    raise ValueError('A1 gate requires the frozen diagonal measurement covariance')
                R[1, 1] += float(np.interp(rho, *hand)) ** 2
                h, H = observer.model(x, spec)
                x, P, used, nis, _, residual = a1_candidate(
                    x, P, z, mean, h, H, R, D['R'][k, 0, 0], config, joint_cutoff)
                result.range_used[k] = result.pol_used[k] = used
                result.pol_nis[k], result.pol_residual[k] = nis, residual
        else:
            r, s = z - mean
            step = sequential_update(x, P, r, s, observe_range, observe_pol, config, last_pose)
            x, P, last_pose = step.x, step.P, step.last_pose
            result.range_used[k], result.pol_used[k] = step.range.accepted, step.polarization.accepted
            result.pol_nis[k], result.pol_residual[k] = step.polarization.nis, step.polarization.residual
        result.X[k], result.P[k] = x, P
    return result


def gate_invariance(D, L, observer, config, joint_cutoff):
    """Re-evaluate A1 at identical stored priors at 1×, 2×, and 4× update variance."""
    comparisons, mask_differences, bit_differences = 0, 0, 0
    max_state_change = 0.0
    for k in np.flatnonzero(np.isfinite(L['nis'])):
        x, P = L['xp'][k], L['Pp'][k]
        h, H = observer.model(x, D['spec'])
        args = (x, P, D['z'][k], D['mu']['MB'][k], h, H)
        R = L['Ru'][k].copy()
        base = a1_candidate(*args, R, D['R'][k, 0, 0], config, joint_cutoff)
        for scale in (2, 4):
            scaled = R.copy()
            scaled[1, 1] *= scale
            trial = a1_candidate(*args, scaled, D['R'][k, 0, 0], config, joint_cutoff)
            mask_differences += int(base[2] != trial[2])
            bit_differences += int(np.asarray(base[3:5], dtype='<f8').tobytes() !=
                                   np.asarray(trial[3:5], dtype='<f8').tobytes())
            max_state_change = max(max_state_change, float(np.max(np.abs(base[0] - trial[0]))))
            comparisons += 1
    return dict(priors=comparisons // 2, comparisons=comparisons,
                update_variance_multipliers=[1, 2, 4], mask_differences=mask_differences,
                bit_differences=bit_differences, max_posterior_state_change=max_state_change,
                passed=comparisons > 0 and mask_differences == bit_differences == 0)
