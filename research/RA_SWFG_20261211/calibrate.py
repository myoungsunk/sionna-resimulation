"""Physical calibration and hyperparameter selection on route-excluded windows."""

from dataclasses import asdict, replace
from itertools import product

import numpy as np

from research.RA_SWFG_20261211.factors import dr_factor
from research.RA_SWFG_20261211.sliding import SolverConfig, diagnose_range_dr
from research.RA_SWFG_20261211.weighting import correlation_scale


def windows(n, size):
    # Take fixed half-overlapping windows so every configuration sees the same grid.
    starts = list(range(0, n - size + 1, max(1, size // 2)))
    if starts and starts[-1] != n - size:
        starts.append(n - size)
    return [slice(start, start + size) for start in starts]


def observer_stats(data, observer):
    poses = data['gt'][:, :3]
    h = np.concatenate([observer.batch(poses[i:i + 64], data['spec'], gradient=False)[0]
                        for i in range(0, len(poses), 64)])
    return data['z'] - h


def cache_trial(native, observer, sigma, distance, angle):
    # Stress all coordinate signs and the joint boundary at fixed development poses.
    directions = np.array(list(product((-1., 1.), repeat=3)))
    offsets = directions * [distance / np.sqrt(2.), distance / np.sqrt(2.), angle]
    max_error = 0.
    branch_changes = 0
    evaluations = 0
    for data, _ in native:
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


def fit_loro(held_out, development, observer, transition, settings, offset):
    """Fit only on the supplied development trajectories, with no legacy donor mean."""
    routes = {data['case'].split('_')[0] for data in development}
    if routes != set(settings['routes']) - {held_out} or any(data['bias'] != 'B0' for data in development):
        raise ValueError(f'invalid calibration partition for {held_out}: {routes}')
    data_rows = [(data, observer_stats(data, observer)) for data in development]
    native = [(data, residual) for data, residual in data_rows if data['channel'] == 'Native LoS']
    if len(native) * 2 != len(data_rows) or not native:
        raise ValueError(f'expected matched Native LoS and Full development geometries for {held_out}')
    rf_errors = np.concatenate([residual[data['t'] >= 30 - 1e-9] for data, residual in native])
    rf_errors = rf_errors[np.isfinite(rf_errors).all(axis=1)]
    r_nom, s_nom = np.var(rf_errors, axis=0, ddof=1)
    sigma = np.sqrt(s_nom)
    motion_errors = []
    for data, _ in native:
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
        for data, _ in native:
            for window in windows(len(data['t']), size):
                poses = data['gt'][window, :3]
                adequate += int(np.linalg.norm(poses[-1, :2] - poses[0, :2]) >= settings['min_baseline_m']
                                or np.ptp(np.unwrap(poses[:, 2])) > turn)
                total += 1
        geometry.append(dict(nodes=size, adequate=adequate, windows=total, turn_resolution_rad=float(turn)))
    chosen = max(geometry, key=lambda row: (row['adequate'] / row['windows'], -row['nodes']))
    size = chosen['nodes']
    normalized = rf_errors[:, 1] / sigma
    core_q90 = float(np.quantile(np.abs(normalized), .90))
    delta_s = next((x for x in settings['delta_s_grid'] if x >= core_q90), max(settings['delta_s_grid']))

    grid = []
    for tau, cap in product(settings['tau_v_grid'], settings['alpha_max_grid']):
        scores = {'Native LoS': [], 'Full': []}
        for data, error in data_rows:
            for window in windows(len(data['t']), size):
                z = error[window, 1] / sigma
                finite = np.isfinite(z)
                stat = correlation_scale(data['pose_id'][window], z, finite, tau_v=tau, alpha_max=cap)
                if stat.energy is None:
                    continue
                if data['channel'] == 'Native LoS':
                    scores['Native LoS'].append(np.log(stat.alpha))
                elif stat.energy > 1. and stat.rho > 0.:
                    scores['Full'].append(abs(np.log(stat.energy / stat.alpha)))
        loss_los = float(np.mean(scores['Native LoS']))
        loss_full = float(np.mean(scores['Full'])) if scores['Full'] else 0.
        grid.append(dict(tau_v=tau, alpha_max=cap, loss_los=loss_los, loss_full=loss_full,
                         windows_los=len(scores['Native LoS']), windows_full=len(scores['Full'])))
    alpha = min(grid, key=lambda trial: (trial['loss_los'] + trial['loss_full'],
                                         trial['loss_los'], trial['alpha_max'], trial['tau_v']))
    cache = []
    for distance, degrees in settings['relinearization_grid_m_deg']:
        cache.append(cache_trial(native, observer, sigma, distance, np.radians(degrees)))
    screened = [trial for trial in cache if trial['max_error_in_nominal_sigma'] <= settings['relinearization_error_sigma']
                and not trial['branch_changes']]
    accepted = screened[-1] if screened else dict(distance_m=0., angle_rad=0.)
    tune = SolverConfig(window_nodes=size, r_nom=float(r_nom), s_nom=float(s_nom), dr_covariance=dr_cov,
                        lambda_threshold=1., range_offset=offset, delta_s=delta_s, tau_v=alpha['tau_v'],
                        alpha_max=alpha['alpha_max'], max_iter=settings['lm_max_iterations'],
                        bias_scale=settings['bias_scale_rad_s'],
                        pol_relinearize_m=accepted['distance_m'], pol_relinearize_rad=accepted['angle_rad'])

    info = []
    for data, _ in native:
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
                 development_conditions=[(d['case'], d['channel'], d['bias'], d['seed']) for d, _ in data_rows],
                 native_rf_samples=len(rf_errors), native_dr_samples=len(motion_errors),
                 native_rf_mean=np.mean(rf_errors, axis=0).tolist(), window_geometry=geometry,
                 pol_nominal_abs_q90=core_q90, alpha_trials=grid, relinearization_trials=cache,
                 range_dr_information=info, selected=fit_config)
    return tune, audit
