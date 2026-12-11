"""Fit nuisance statistics and select candidates within an outer route fold."""

from dataclasses import replace
from itertools import product

import numpy as np

from metrics import lag1, pose_errors, rmse
from update import UpdateConfig


def fit_loro(held_out, development, observer, config, run):
    """development rows are (D, DR replay), exclusively other routes, Full."""
    found = {D['case'].split('_')[0] for D, _ in development}
    if found != set(config['routes']) - {held_out} or any(D['channel'] != 'Full' for D, _ in development):
        raise ValueError(f'invalid LORO development partition for {held_out}: {found}')
    # RF packets are shared by the gyro bias variants. Use B0 once per geometry for noise statistics.
    physical_residuals, sensitivities = [], []
    noise_keys = set()
    for D, _ in development:
        if D['bias'] != 'B0' or D['case'] in noise_keys:
            continue
        noise_keys.add(D['case'])
        valid = (D['t'] >= 30 - 1e-9) & np.isfinite(D['z']).all(axis=1)
        indices = np.flatnonzero(valid)
        for k in range(0, len(indices), 64):
            idx = indices[k:k+64]
            h, H = observer.batch(D['gt'][idx, :3], D['spec'])
            physical_residuals.append(D['z'][idx] - h)
            sensitivities.append(np.abs(H[:, 1, 2]))
    residual = np.concatenate(physical_residuals)
    r_nom, s_nom = np.var(residual, axis=0, ddof=1)
    delta_r = np.quantile(np.abs(residual[:, 0]), config['delta_r_quantile'])
    j_min = float(np.quantile(np.concatenate(sensitivities), config['j_min_quantile']))
    audit = []

    def evaluate(stage, setting, recorded=None):
        losses = []
        for D, dr in development:
            if recorded is not None and D['bias'] != 'B0':
                continue
            # Legacy development-route donor fits can include the outer held-out route.
            clean = {**D, 'mu': {'MB': np.zeros_like(D['z'])}}
            trace = run(clean, stage, setting)
            m = D['t'] >= 30 - 1e-9
            if recorded is not None:
                rho = lag1(trace.pol_residual, m & trace.pol_used)
                if rho is not None:
                    recorded.append(dict(case=D['case'], rho=rho))
                continue
            trial, reference = (pose_errors(D['gt'], X)[m] for X in (trace.X, dr.X))
            losses.append((rmse(trial[:, 2]) / rmse(reference[:, 2]),
                           rmse(np.linalg.norm(trial[:, :2], axis=1)) /
                           rmse(np.linalg.norm(reference[:, :2], axis=1))))
        if recorded is not None:
            return None
        median, worst = float(np.median(np.max(losses, axis=1))), float(np.max(losses))
        return median, worst

    a2_trials = []
    for gamma, delta in product(config['gamma_s'], config['delta_s']):
        setting = UpdateConfig(r_nom=float(r_nom), s_nom=float(s_nom), delta_r=float(delta_r),
                               delta_s=delta, gamma_r=config['gamma_r'], gamma_s=gamma)
        loss = evaluate('A2', setting)
        a2_trials.append((loss, setting))
        audit.append(dict(stage='A2', config=vars(setting), loss=loss))
    _, a2 = min(a2_trials, key=lambda trial: trial[0])

    a3_trials = []
    for distance, angle in config['spatial_grid_m_deg']:
        pilot = replace(a2, d_corr=distance, theta_corr=float(np.deg2rad(angle)), j_min=j_min)
        correlations = []
        evaluate('A3', pilot, recorded=correlations)
        if not correlations:
            raise ValueError('no estimable accepted lag-1 correlations in development fold')
        rho = float(np.median([row['rho'] for row in correlations]))
        if not -1 <= rho < 1:
            raise ValueError(f'invalid accepted lag-1 estimate {rho}')
        setting = replace(pilot, alpha_corr=max(1., (1. + rho) / (1. - rho)))
        loss = evaluate('A3', setting)
        a3_trials.append((loss, setting))
        audit.append(dict(stage='A3', config=vars(setting), loss=loss, rho_dec=rho,
                          development_case_correlations=correlations))
    _, a3 = min(a3_trials, key=lambda trial: trial[0])
    return a2, a3, dict(held_out_route=held_out, development_routes=sorted(found),
                        noise_geometry_keys=sorted(noise_keys), noise_packets=len(residual),
                        a2=vars(a2), a3=vars(a3), trials=audit)
