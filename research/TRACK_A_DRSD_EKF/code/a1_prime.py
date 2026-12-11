"""Revised A1: scalar range update followed by a nominal polarization gate."""

from math import inf, isfinite, sqrt

import numpy as np

from replay import Replay, range_observer
from update import polarization_gate, scalar_update


def update_polarization(x, P, innovation, H, nominal, cutoff, alpha=1.0, delta=inf):
    """Compute NIS before consulting either update-only parameter."""
    nis, accepted = polarization_gate(innovation, H, P, nominal, cutoff)
    if accepted:
        variance = nominal * alpha * (1.0 + (sqrt(nis) / delta) ** 2)
        x, P = scalar_update(x, P, H, innovation, variance)
    return x, P, nis, accepted


def replay(data, predict, model, offset, r_nom, s_nom, gamma_r, gamma_s):
    n = len(data['t'])
    x, P = data['x0'].copy(), data['P0'].copy()
    result = Replay(np.empty((n, 4)), np.empty((n, 4, 4)), np.zeros(n, bool),
                    np.zeros(n, bool), np.full(n, np.nan), np.full(n, np.nan))
    observe_range = range_observer(data['spec'], offset)
    for k, (r, s) in enumerate(data['z']):
        if k:
            x, P = predict(x, P, data['ds'][k], data['gy'][k], data['dt'][k])
        if isfinite(r):
            h, H = observe_range(x)
            innovation = r - h
            _, accepted = polarization_gate(innovation, H, P, r_nom, gamma_r)
            if accepted:
                x, P = scalar_update(x, P, H, innovation, r_nom)
                result.range_used[k] = True
        if isfinite(s):
            h, H = model.model(x, data['spec'])
            innovation = s - h[1]
            x, P, result.pol_nis[k], result.pol_used[k] = update_polarization(
                x, P, innovation, H[1], s_nom, gamma_s)
            result.pol_residual[k] = innovation
        if x[2] == -np.pi:
            x[2] = np.pi
        result.X[k], result.P[k] = x, P
    return result


def invariance_test():
    rng = np.random.default_rng(0)
    changed_updates = bit_differences = mask_differences = accepted_frames = 0
    alphas, deltas = (1.0, 4.0, 10.0), (1.0, 2.0, inf)
    frames = 256
    for frame in range(frames):
        x = rng.normal(size=4)
        B = rng.normal(size=(4, 4)) / 5
        P = B @ B.T + 0.001 * np.eye(4)
        H = rng.normal(size=4)
        nominal = 0.0002
        cutoff = (3.8415, 6.6349)[frame % 2]
        innovation = rng.uniform(-3.5, 3.5) * sqrt(H @ P @ H + nominal)
        ref_x, ref_P, ref_nis, ref_mask = update_polarization(x, P, innovation, H, nominal, cutoff)
        accepted_frames += ref_mask
        for alpha in alphas:
            for delta in deltas:
                trial_x, trial_P, nis, mask = update_polarization(x, P, innovation, H, nominal, cutoff,
                                                                alpha, delta)
                bit_differences += np.float64(nis).tobytes() != np.float64(ref_nis).tobytes()
                mask_differences += mask != ref_mask
                changed_updates += not (np.array_equal(trial_x, ref_x) and np.array_equal(trial_P, ref_P))
    passed = bit_differences == mask_differences == 0 and changed_updates > 0 and 0 < accepted_frames < frames
    return dict(status='PASS' if passed else 'FAIL', same_post_range_priors=frames,
                trials=frames * len(alphas) * len(deltas), alpha=alphas, delta=[1.0, 2.0, 'inf'],
                unchanged_gate_bit_differences=bit_differences, mask_differences=mask_differences,
                changed_updates=changed_updates, reference_accepts=accepted_frames)
