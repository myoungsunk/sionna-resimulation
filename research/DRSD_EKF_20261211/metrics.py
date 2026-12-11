"""Paired replay scoring and acceptance for the predeclared time windows."""

import numpy as np


POSE_95 = 7.814727903251179
BIAS_DEG_S = {'B0': 0., 'L0': .01, 'L1': .05, 'L2': .20}
WINDOWS = (30, 40, 140)


def pose_errors(truth, X):
    err = X[:, :3] - truth[:, :3]
    err[:, 2] = (err[:, 2] + np.pi) % (2 * np.pi) - np.pi
    return err


def lag1(residual, admitted):
    series = residual[admitted & np.isfinite(residual)]
    if len(series) < 3 or np.std(series[:-1]) == 0 or np.std(series[1:]) == 0:
        return None
    return float(np.corrcoef(series[:-1], series[1:])[0, 1])


def rmse(values):
    return float(np.sqrt(np.mean(np.square(values))))


def score(D, replay, start):
    t = D['t']
    m = t >= start - 1e-9
    if not m.any():
        raise ValueError(f"empty score window {D['case']} t >= {start}")
    P = replay.P
    if not np.isfinite(replay.X).all() or not np.isfinite(P).all():
        raise ValueError('nonfinite state or covariance')
    if np.max(np.abs(P - P.swapaxes(1, 2))) > 1e-12:
        raise ValueError('nonsymmetric covariance')
    np.linalg.cholesky(P)
    error = pose_errors(D['gt'], replay.X)
    whitened = np.linalg.solve(np.linalg.cholesky(P[:, :3, :3]), error[..., None])[..., 0]
    nees = np.sum(whitened**2, axis=1)
    available = m & np.isfinite(D['z'][:, 1])
    late = t >= t[-1] - .25 * (t[-1] - start)
    return dict(n=int(m.sum()), heading_rmse_deg=rmse(np.degrees(error[m, 2])),
                xy_rmse_m=rmse(np.linalg.norm(error[m, :2], axis=1)),
                pose_nees=float(np.mean(nees[m])), pose_coverage95=float(np.mean(nees[m] <= POSE_95)),
                late_pose_coverage95=float(np.mean(nees[late] <= POSE_95)),
                bias_rmse_deg_s=rmse(np.degrees(replay.X[m, 3]) - BIAS_DEG_S[D['bias']]),
                final_bias_deg_s=float(np.degrees(replay.X[-1, 3])),
                final_bias_sigma_deg_s=float(np.degrees(np.sqrt(P[-1, 3, 3]))),
                pol_available=int(available.sum()), pol_used=int((m & replay.pol_used).sum()),
                pol_accept_rate=float(replay.pol_used[available].mean()) if available.any() else None,
                pol_residual_lag1=lag1(replay.pol_residual, m & replay.pol_used))


def accurate_guard(D, reference, candidate, start):
    """Count paired one-step departures on the control's prior-accurate packets."""
    baseline = pose_errors(D['gt'], reference.X)
    trial = pose_errors(D['gt'], candidate.X)

    def accurate(error):
        return (np.linalg.norm(error[:, :2], axis=1) <= .10) & (np.abs(error[:, 2]) <= np.deg2rad(1))

    baseline_ok, trial_ok = accurate(baseline), accurate(trial)
    paired = D['t'][1:] >= start - 1e-9
    eligible = paired & baseline_ok[:-1]
    return dict(eligible=int(eligible.sum()), baseline_departures=int((eligible & ~baseline_ok[1:]).sum()),
                candidate_departures=int((eligible & ~trial_ok[1:]).sum()),
                candidate_previously_accurate=int((paired & trial_ok[:-1]).sum()),
                candidate_own_departures=int((paired & trial_ok[:-1] & ~trial_ok[1:]).sum()))


def audit_alignment(t, ids, rf_t, rf_ids, dt):
    """Join independently keyed RF and DR rows and check the interval convention."""
    t, ids, rf_t, rf_ids, dt = map(np.asarray, (t, ids, rf_t, rf_ids, dt))
    if any(array.ndim != 1 for array in (t, ids, rf_t, rf_ids, dt)) or not len(t):
        raise ValueError('invalid RF/DR indices')
    if not (len(t) == len(ids) == len(rf_t) == len(rf_ids) == len(dt)):
        raise ValueError('different RF/DR lengths')
    if not all(np.isfinite(array).all() for array in (t, ids, rf_t, rf_ids, dt)):
        raise ValueError('nonfinite RF/DR keys')
    if np.any(np.diff(t) <= 0) or np.any(np.diff(ids) <= 0) or not np.array_equal(ids, rf_ids):
        raise ValueError('misordered, duplicate, or different RF/DR keys')
    time_error = float(np.max(np.abs(t - rf_t)))
    interval_error = float(np.max(np.abs(np.diff(t) - dt[1:]), initial=0.))
    if max(time_error, interval_error) > 1e-9:
        raise ValueError(f'RF/DR timing mismatch ({time_error=}, {interval_error=})')
    return dict(samples=len(t), max_rf_dr_time_error_s=time_error,
                max_dr_increment_error_s=interval_error, pose_keys_equal=True)


def paired_summary(values):
    values = np.asarray(values, dtype=float)
    if not len(values) or not np.isfinite(values).all():
        raise ValueError('invalid paired ratios')
    equal = np.isclose(values, 1.0, atol=1e-12, rtol=0)
    return dict(median=float(np.median(values)), worst=float(np.max(values)),
                improved=int(((values < 1) & ~equal).sum()),
                worsened=int(((values > 1) & ~equal).sum()), same=int(equal.sum()))


def acceptance(conditions):
    """Apply the decision only to a complete, matched A3 matrix at t >= 30 s."""
    full = [row for row in conditions if row['channel'] == 'Full']
    los = [row for row in conditions if row['channel'] == 'Native LoS']
    groups = {}
    for row in full:
        groups.setdefault((row['case'], row['bias']), []).append(row)
    m0 = [rows for (case, _), rows in groups.items() if case.endswith('_m0')]
    protected = [row for row in full if row['case'].endswith('_m45') or row['case'].startswith('R5_aB_')]
    total = sum(row['n'] for row in conditions)
    pooled_coverage = sum(row['n'] * row['pose_coverage95'] for row in conditions) / total
    pooled_nees = sum(row['n'] * row['pose_nees'] for row in conditions) / total
    checks = {}
    for ref in ('BB_ORIG', 'S4'):
        h, xy = f'h_ratio_{ref}', f'xy_ratio_{ref}'
        wins = sum(bool(np.median([row[h] for row in rows]) < 1 - 1e-12 and
                        np.median([row[xy] for row in rows]) < 1 - 1e-12) for rows in m0)
        worst = max(row[h] for rows in m0 for row in rows)
        checks[ref] = dict(simultaneous_improved=int(wins), denominator=len(m0), worst_heading=worst,
                           condition1=len(m0) == 24 and wins >= 18 and worst <= 1.10,
                           condition2=all(max(row[h], row[xy]) <= 1.05 for row in protected))
    gates = dict(condition1=all(row['condition1'] for row in checks.values()),
                 condition2=all(row['condition2'] for row in checks.values()) and all(
                     max(row['h_ratio_R0'], row['xy_ratio_R0']) <= 1.05 for row in los
                     if row['case'].endswith('_m45') or row['case'].startswith('R5_aB_')),
                 condition3=all(row['h_ratio_R0'] <= 1.10 and
                                (row['bias'] != 'L2' or row['bias_rmse_ratio_R0'] <= 1.0) for row in los),
                 condition4=pooled_coverage >= .70 and pooled_nees <= 3.0 and
                            all(row['late_pose_coverage95'] > 0 for row in conditions),
                 condition5=all(abs(row['final_bias_deg_s']) <= min(.005, 2 * row['final_bias_sigma_deg_s'])
                                for row in conditions if row['bias'] == 'B0'))
    transition = ('TRACK_B_ADDITIONAL_GAIN' if all(gates.values()) else
                  'TRACK_B_RESIDUAL_FAILURE' if gates['condition4'] and gates['condition5'] and not gates['condition1']
                  else 'STOP_TRACK_A_NOT_ADOPTED')
    return dict(gates=gates, by_control=checks, pooled_pose_coverage95=pooled_coverage,
                pooled_pose_nees=pooled_nees, track_transition=transition)
