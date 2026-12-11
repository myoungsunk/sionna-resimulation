"""Physical calibration and hyperparameter selection on route-excluded windows."""

from dataclasses import asdict, replace
from itertools import product

import numpy as np

from research.RA_SWFG_20261211.factors import dr_factor
from research.RA_SWFG_20261211.sliding import SolverConfig, diagnose_range_dr


def windows(n, size):
    # Take fixed half-overlapping windows so every configuration sees the same grid.
    starts = list(range(0, n - size + 1, max(1, size // 2)))
    if starts and starts[-1] != n - size:
        starts.append(n - size)
    return [slice(start, start + size) for start in starts]


def cache_trial(native, observer, sigma, distance, angle):
    # Stress all coordinate signs and the joint boundary at fixed development poses.
    directions = np.array(list(product((-1., 1.), repeat=3)))
    offsets = directions * [distance / np.sqrt(2.), distance / np.sqrt(2.), angle]
    max_error = 0.
    branch_changes = 0
    evaluations = 0
    for data in native:
        n = len(data['t'])
        poses = data['gt'][np.linspace(0, n - 1, 24, dtype=int), :3]
        base, jac, diagnostics = observer.batch(poses, data['spec'], return_diagnostics=True)
        shifted = (poses[:, None, :] + offsets).reshape(-1, 3)
        candidates, _, trial = observer.batch(shifted, data['spec'], gradient=False, return_diagnostics=True)
        approximation = base[:, 1, None] + jac[:, 1, :3] @ offsets.T
        errors = np.abs(candidates[:, 1].reshape(approximation.shape) - approximation) / sigma
        switched = np.zeros(approximation.shape, bool)
        for name in ('tap', 'strong_port'):
            switched |= trial[name].reshape(switched.shape) != diagnostics[name][:, None]
        max_error = max(max_error, float(np.max(errors)))
        branch_changes += int(switched.sum())
        evaluations += errors.size
    return dict(distance_m=distance, angle_rad=angle, max_error_in_nominal_sigma=max_error,
                branch_changes=branch_changes, evaluations=evaluations)


def fit_loro(held_out, development, observer, transition, settings, offset, physical):
    """Fit DR, geometry and cache budgets using only development-route Native LoS."""
    routes = {data['case'].split('_')[0] for data in development}
    if (routes != set(settings['routes']) - {held_out} or len(development) != 8 or
            any(data['bias'] != 'B0' or data['channel'] != 'Native LoS' for data in development)):
        raise ValueError(f'invalid calibration partition for {held_out}: {routes}')
    r_nom, s_nom = physical['R_r_nom'], physical['R_s_nom']
    sigma = np.sqrt(s_nom)
    motion_errors = []
    for data in development:
        poses = data['gt'][:, :3]
        for k in np.flatnonzero(data['dt'] > 0):
            error, *_ = dr_factor(poses[k - 1], poses[k], 0., data['ds'][k], data['gy'][k], data['dt'][k], transition)
            motion_errors.append(error)
    dr_cov = np.cov(np.asarray(motion_errors), rowvar=False, ddof=1)
    np.linalg.cholesky(dr_cov)

    geometry = []
    for size in settings['window_nodes']:
        adequate, total = 0, 0
        turn = 5 * np.sqrt(dr_cov[2, 2] * (size - 1))
        for data in development:
            for window in windows(len(data['t']), size):
                poses = data['gt'][window, :3]
                adequate += int(np.linalg.norm(poses[-1, :2] - poses[0, :2]) >= settings['min_baseline_m']
                                or np.ptp(np.unwrap(poses[:, 2])) > turn)
                total += 1
        geometry.append(dict(nodes=size, adequate=adequate, windows=total, turn_resolution_rad=float(turn)))
    chosen = max(geometry, key=lambda row: (row['adequate'] / row['windows'], -row['nodes']))
    size = chosen['nodes']
    cache = []
    for distance, degrees in settings['relinearization_grid_m_deg']:
        cache.append(cache_trial(development, observer, sigma, distance, np.radians(degrees)))
    screened = [trial for trial in cache if trial['max_error_in_nominal_sigma'] <= settings['relinearization_error_sigma']
                and not trial['branch_changes']]
    accepted = screened[-1] if screened else dict(distance_m=0., angle_rad=0.)
    tune = SolverConfig(window_nodes=size, r_nom=float(r_nom), s_nom=float(s_nom), dr_covariance=dr_cov,
                        lambda_threshold=1., range_offset=offset, max_iter=settings['lm_max_iterations'],
                        bias_scale=settings['bias_scale_rad_s'],
                        pol_relinearize_m=accepted['distance_m'], pol_relinearize_rad=accepted['angle_rad'],
                        **settings['soft_frontend'])

    info = []
    for data in development:
        selected = windows(len(data['t']), size)
        for k in np.unique(np.linspace(0, len(selected) - 1, 5, dtype=int)):
            region = selected[k]
            local = {**data, **{name: data[name][region] for name in ('z', 'ds', 'gy', 'dt')}}
            value = diagnose_range_dr(local, data['gt'][region, :3], 0., tune)
            info.append(dict(case=data['case'], first_frame=region.start, lambda_min=float(value)))
    threshold = float(np.quantile([sample['lambda_min'] for sample in info], settings['lambda_quantile']))
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError(f'invalid fitted information threshold for {held_out}')
    tune = replace(tune, lambda_threshold=threshold)
    fit_config = asdict(tune)
    fit_config['dr_covariance'] = dr_cov.tolist()
    audit = dict(held_out_route=held_out, development_routes=sorted(routes),
                 development_conditions=[(d['case'], d['channel'], d['bias'], d['seed']) for d in development],
                 physical_variance_source_sha256=settings['physical_variance_sha256'],
                 native_dr_samples=len(motion_errors), window_geometry=geometry, relinearization_trials=cache,
                 range_dr_information=info, selected=fit_config)
    return tune, audit
