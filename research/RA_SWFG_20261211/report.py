"""Matched seed-0 scores, distributions and diagnostic acceptance gates."""

from collections import defaultdict
from itertools import product
from math import isfinite
from statistics import median

import numpy as np

from research.DRSD_EKF_20261211.metrics import BIAS_DEG_S, accurate_guard, lag1, paired_summary, score
from research.RA_SWFG_20261211.sliding import STAGES as GRAPH_STAGES


METRICS = dict(h='heading_rmse_deg', xy='xy_rmse_m', bias_rmse='bias_rmse_deg_s')
PREVIOUS = {'B2_v3': 'B1_v3', 'B2_v3_cap15': 'B2_v3', 'B3_v3': 'B2_v3'}
TOL = 1e-12


def _controls(channel):
    if channel == 'Full':
        return ('BB_ORIG', 'S4', 'DR', 'A1')
    if channel == 'Native LoS':
        return ('R0', 'DR', 'A2')
    raise ValueError(f'unknown channel {channel}')


def _ratio(numerator, denominator):
    return numerator / denominator if denominator > 0 else None


def _rate(departures, eligible):
    return departures / eligible if eligible else None


def _condition(row):
    return dict(case=row['case'], channel=row['channel'], bias=row['bias'], seed=int(row['seed']))


def _key(row):
    return tuple(_condition(row).values())


def _graph_scores(trace, mask):
    alpha = np.asarray(trace.alpha_corr)[mask]
    information = np.asarray(trace.lambda_min_rdr)[mask]
    elapsed = np.asarray(trace.solve_time_ms)[mask]
    mad = np.asarray(trace.sigma_mad)[mask]
    if not all(np.isfinite(values).all() for values in (alpha, information, elapsed, mad)):
        raise ValueError('nonfinite graph diagnostics')
    if np.any(alpha < 1) or np.any(information < 0) or np.any(elapsed < 0):
        raise ValueError('invalid correlation scale, information or elapsed time')
    rho = np.asarray(trace.alpha_rho)[mask]
    sigma = np.sqrt(np.asarray(trace.pol_effective_variance))
    if not np.isfinite(sigma).all() or np.any(sigma <= 0):
        raise ValueError('invalid effective polarization standard deviation')
    finite_rho = rho[np.isfinite(rho)]
    return dict(pass1_mad_median=float(np.median(mad)),
                pass1_rho_median=float(np.median(finite_rho)) if len(finite_rho) else None,
                sigma_eff_median=float(np.median(sigma[mask])), sigma_eff_max=float(np.max(sigma[mask])),
                sigma_eff_run_max=float(np.max(sigma)),
                yaw_step_clipped_cnt=int(np.sum(trace.yaw_step_clipped_count[mask])),
                alpha_corr_median=float(np.median(alpha)), alpha_corr_max=float(np.max(alpha)),
                sigma_mad_median=float(np.median(mad)),
                anchor_exact_rows=trace.observer_evaluations['anchor']['exact_rows'],
                lambda_min_rdr_p10=float(np.quantile(information, .1)),
                solve_time_ms_median=float(np.median(elapsed)))


def score_condition(D, estimates, stages, starts, *, certified_controls=None):
    """Score one aligned condition and all within-condition comparisons."""
    controls = _controls(D['channel'])
    if 'B1_v2' in estimates:
        controls += ('B1_v2',)
    if set(estimates) != set(stages) or not set(controls).issubset(estimates):
        raise ValueError(f'missing or inconsistent estimates for {D["case"]}')
    label = _condition(D)
    rows, guards = [], []
    for start in starts:
        mask = D['t'] >= start - 1e-9
        scores = {arm: score(D, trace, start) for arm, trace in estimates.items()}
        if certified_controls is not None:
            for arm, fields in scores.items():
                if stages[arm] == 'B0':
                    canonical = certified_controls[start, arm]
                    if canonical['n'] != fields['n']:
                        raise ValueError(f'certified B0 sample count mismatch {label} {arm}')
                    scores[arm] = {field: canonical[field] for field in fields}
        for arm, stats in scores.items():
            stage = stages[arm]
            if (stage != 'B0' and stage != arm) or stage not in ('B0', *GRAPH_STAGES):
                raise ValueError(f'unexpected arm/stage pair {arm}/{stage}')
            if any(value is not None and not isfinite(value) for value in stats.values()):
                raise ValueError(f'nonfinite scores {label} {arm}')
            row = {**label, 'start_s': int(start), 'stage': stage, 'arm': arm, **stats}
            available_range = mask & np.isfinite(D['z'][:, 0])
            row['range_accept_rate'] = (float(estimates[arm].range_used[available_range].mean())
                                        if available_range.any() else None)
            row['bg_zscore'] = _ratio(abs(stats['final_bias_deg_s'] - BIAS_DEG_S[D['bias']]),
                                      stats['final_bias_sigma_deg_s'])
            if stage in GRAPH_STAGES:
                row.update(_graph_scores(estimates[arm], mask))
            elif arm == 'B1_v2' and certified_controls is not None:
                for column in ('alpha_corr_median', 'alpha_corr_max', 'sigma_mad_median', 'anchor_exact_rows',
                               'lambda_min_rdr_p10', 'solve_time_ms_median'):
                    row[column] = certified_controls[start, arm][column]
            posterior = getattr(estimates[arm], 'pol_posterior_residual', None)
            if posterior is not None:
                row['pol_posterior_residual_lag1'] = lag1(posterior, mask & estimates[arm].pol_used)
            comparisons = (*controls, *((PREVIOUS[arm],) if arm in PREVIOUS else ()))
            for ref in comparisons:
                if ref not in scores or scores[ref]['n'] != stats['n']:
                    raise ValueError(f'unmatched score samples {label} {arm} {ref}')
                for metric, column in METRICS.items():
                    row[f'{metric}_ratio_{ref}'] = _ratio(stats[column], scores[ref][column])
                if stage not in GRAPH_STAGES:
                    continue
                counts = accurate_guard(D, estimates[ref], estimates[arm], start)
                own_rate = _rate(counts['candidate_own_departures'], counts['candidate_previously_accurate'])
                base_rate = _rate(counts['baseline_departures'], counts['eligible'])
                guards.append({**label, 'start_s': int(start), 'stage': stage, 'control': ref, **counts,
                               'baseline_previously_accurate': counts['eligible'],
                               'baseline_own_departures': counts['baseline_departures'],
                               'baseline_own_departure_rate': base_rate, 'candidate_own_departure_rate': own_rate})
            rows.append(row)
    return rows, guards


def _groups(row):
    route, anchor, mount = row['case'].split('_')
    common = row['channel'], int(mount[1:]), row['start_s']
    yield (*common, 'mount', 'all', 'all', 'all')
    yield (*common, 'route', route, 'all', 'all')
    yield (*common, 'route_seed', route, 'all', row['seed'])
    yield (*common, 'geometry_seed', route, anchor[1:], row['seed'])


def _group_label(group):
    return dict(zip(('channel', 'mount_deg', 'start_s', 'scope', 'route', 'anchor', 'seed'), group))


def _stats(items, *, ratio):
    kept = [(value, row) for value, row in items if value is not None]
    columns = dict(pairs=len(kept), median=None, worst=None, worst_case=None, worst_bias=None, worst_seed=None,
                   improved=0, worsened=0, same=0)
    if not kept:
        return columns
    values = [value for value, _ in kept]
    worst = max(kept, key=lambda pair: pair[0])[1]
    if ratio:
        columns.update(paired_summary(values))
    else:
        improved = sum(value < -TOL for value in values)
        worsened = sum(value > TOL for value in values)
        columns.update(median=median(values), worst=max(values), improved=improved, worsened=worsened,
                       same=len(values) - improved - worsened)
    return {**columns, 'worst_case': worst['case'], 'worst_bias': worst['bias'], 'worst_seed': worst['seed']}


def _departures_totals(rows):
    names = ('eligible', 'baseline_departures', 'candidate_departures',
             'baseline_previously_accurate', 'baseline_own_departures',
             'candidate_previously_accurate', 'candidate_own_departures')
    totals = {name: sum(row[name] for row in rows) for name in names}
    return {**totals,
            'baseline_own_departure_rate': _rate(totals['baseline_own_departures'], totals['baseline_previously_accurate']),
            'candidate_own_departure_rate': _rate(totals['candidate_own_departures'], totals['candidate_previously_accurate'])}


def _distributions(rows, guards):
    ratios, accurate = defaultdict(list), defaultdict(list)
    for row in rows:
        if row['stage'] not in GRAPH_STAGES:
            continue
        for key, value in row.items():
            if '_ratio_' in key:
                metric, reference = key.split('_ratio_', 1)
                for group in _groups(row):
                    ratios[(*group, row['arm'], reference, metric)].append((value, row))
    for row in guards:
        for group in _groups(row):
            accurate[(*group, row['stage'], row['control'])].append(row)

    score_rows, guard_rows = [], []
    for key, pairs in sorted(ratios.items()):
        group, (arm, control, metric) = key[:-3], key[-3:]
        stats = _stats(pairs, ratio=True)
        score_rows.append({**_group_label(group), 'arm': arm, 'control': control, 'metric': metric,
                           'ratio': f'{metric}_ratio_{control}',
                           'undefined_zero_control': len(pairs) - stats['pairs'], **stats})
    for key, pairs in sorted(accurate.items()):
        group, (stage, control) = key[:-2], key[-2:]
        matched = [(row['candidate_departures'] - row['baseline_departures'] if row['eligible'] else None, row)
                   for row in pairs]
        own = []
        for row in pairs:
            candidate, baseline = row['candidate_own_departure_rate'], row['baseline_own_departure_rate']
            own.append((candidate - baseline if candidate is not None and baseline is not None else None, row))
        for metric, comparisons in (('paired_departure_count_difference', matched), ('own_departure_rate_difference', own)):
            stats = _stats(comparisons, ratio=False)
            guard_rows.append({**_group_label(group), 'stage': stage, 'control': control, 'metric': metric,
                               'no_eligible_samples': len(pairs) - stats['pairs'], **stats, **_departures_totals(pairs)})
    return score_rows, guard_rows


def _known(value, *, limit):
    return value is not None and isfinite(value) and value <= limit


def _risk(row, ref):
    h, xy = row[f'h_ratio_{ref}'], row[f'xy_ratio_{ref}']
    return max(h, xy) if h is not None and xy is not None else None


def _max_or_none(values):
    return max(values) if all(value is not None for value in values) else None


def _median_or_none(values):
    return median(values) if all(value is not None for value in values) else None


def _gates(rows, guards):
    full = [row for row in rows if row['channel'] == 'Full']
    mount0 = [row for row in full if row['case'].endswith('_m0')]
    mount45 = [row for row in full if row['case'].endswith('_m45')]
    protected = [row for row in full if row['case'].startswith('R5_aB_')]
    los = [row for row in rows if row['channel'] == 'Native LoS']
    b0 = [row for row in full if row['bias'] == 'B0']

    risks0 = [_risk(row, 'BB_ORIG') for row in mount0]
    simultaneous = sum(_known(risk, limit=1 - TOL) for risk in risks0)
    max_h0 = _max_or_none([row['h_ratio_BB_ORIG'] for row in mount0])
    risks45 = [_risk(row, 'BB_ORIG') for row in mount45]
    over45 = sum(not _known(risk, limit=1.05) for risk in risks45)
    max_45 = _max_or_none(risks45)
    max_r5b = _max_or_none([_risk(row, 'BB_ORIG') for row in protected])
    los_h = [row['h_ratio_R0'] for row in los]
    los_over = sum(not _known(ratio, limit=1.10) for ratio in los_h)
    los_median = _median_or_none(los_h)
    l2_median = _median_or_none([row['bias_rmse_ratio_R0'] for row in los if row['bias'] == 'L2'])
    coverage = sum(row['pose_coverage95'] for row in rows) / len(rows)
    nees = [row['pose_nees'] for row in rows]
    nees_mean, nees_median = sum(nees) / len(nees), median(nees)
    late_zero = sum(row['late_pose_coverage95'] == 0 for row in rows)
    b0_passed = sum(abs(row['final_bias_deg_s']) <= min(.005, 2 * row['final_bias_sigma_deg_s']) for row in b0)
    b0_worst = max(abs(row['final_bias_deg_s']) for row in b0)
    departures = _departures_totals([row for row in guards if row['control'] == 'BB_ORIG' and row['channel'] == 'Full'])
    candidate, baseline = departures['candidate_own_departure_rate'], departures['baseline_own_departure_rate']

    gates = dict(
        condition1=simultaneous >= 18 and _known(max_h0, limit=1.10),
        condition2=over45 <= 3 and _known(max_45, limit=1.15) and _known(max_r5b, limit=1.05),
        condition3=los_over <= 4 and _known(los_median, limit=1.05) and _known(l2_median, limit=1.25),
        condition4=coverage >= .70 and nees_mean <= 3.5 and nees_median <= 3. and late_zero == 0,
        condition5=b0_passed >= 10 and candidate is not None and baseline is not None
        and candidate <= baseline + TOL,
    )
    failed_protected = {
        (row['case'], row['bias'], row['seed']) for row in (*mount45, *protected)
        if not _known(_risk(row, 'BB_ORIG'), limit=1.05)
    }
    diagnostics_due = not gates['condition2'] and all(gates[key] for key in gates if key != 'condition2')
    return dict(gates=gates, passed=all(gates.values()),
                full_0=dict(conditions=len(mount0), simultaneous_improved=simultaneous, worst_heading_ratio=max_h0),
                full_45=dict(conditions=len(mount45), either_ratio_gt_1p05=over45, worst_ratio=max_45),
                full_r5_b=dict(conditions=len(protected), worst_ratio=max_r5b),
                native_los=dict(conditions=len(los), heading_ratio_gt_1p10=los_over, median_heading_ratio=los_median,
                                l2_bias_rmse_ratio_median=l2_median,
                                undefined_heading_ratios=sum(value is None for value in los_h)),
                consistency=dict(aggregation='equal-weight condition means', conditions=len(rows),
                                 pose_coverage95_mean=coverage, pose_nees_mean=nees_mean,
                                 pose_nees_median=nees_median, late_zero_coverage=late_zero),
                full_b0=dict(conditions=len(b0), passed=b0_passed, worst_abs_final_bias_deg_s=b0_worst),
                full_accurate_state=departures,
                residual_diagnostic_conditions=sorted(failed_protected) if diagnostics_due else [])


def summarize(rows, guards, config, *, numerical_audits_passed):
    """Reduce the matched seed-0 matrix, without making a five-seed adoption claim."""
    starts = sorted({int(row['start_s']) for row in rows})
    expected = set(product((f'{r}_a{a}_m{m}' for r, a, m in product(('R2', 'R4', 'R5'), 'AB', (0, 45))),
                           ('Full', 'Native LoS'), ('B0', 'L0', 'L1', 'L2'), (0,)))
    by_window = {}
    if starts != [30, 40, 140]:
        raise ValueError(f'incomplete seed-0 score windows: {starts}')
    for start in starts:
        by_window[str(start)] = {}
        for stage in GRAPH_STAGES:
            trials = [row for row in rows if row['start_s'] == start and row['stage'] == stage]
            observed = {tuple(_condition(row).values()) for row in trials}
            paired = [row for row in guards if row['start_s'] == start and row['stage'] == stage]
            refs = {(*key, control) for key in expected
                    for control in (*_controls(key[1]), 'B1_v2', *((PREVIOUS[stage],) if stage in PREVIOUS else ()))}
            paired_keys = {(*_condition(row).values(), row['control']) for row in paired}
            if len(trials) != len(observed) or observed != expected or len(paired) != len(paired_keys) or paired_keys != refs:
                raise ValueError(f'incomplete or duplicate seed-0 scores or guards: {stage}, {start}')
            by_window[str(start)][stage] = _gates(trials, paired)
    scores, departures = _distributions(rows, guards)
    primary_full = [row for row in rows if row['start_s'] == 30 and row['channel'] == 'Full']
    rates = {}
    for stage in GRAPH_STAGES:
        cases = [row for row in primary_full if row['stage'] == stage]
        pol = _median_or_none([row['pol_accept_rate'] for row in cases])
        distance = _median_or_none([row['range_accept_rate'] for row in cases])
        rates[stage] = dict(conditions=len(cases), pol_accept_rate_median=pol,
                            range_accept_rate_median=distance,
                            passed=pol is not None and distance is not None and pol >= .90 and distance >= .98)
    caps = config['joint']['sigma_cap'], config['joint']['sigma_cap_sensitivity']
    adaptive = tuple(stage for stage in GRAPH_STAGES if stage != 'B1_v3')
    s2 = {}
    for stage in adaptive:
        full = [row for row in primary_full if row['stage'] == stage]
        los = [row for row in rows if row['start_s'] == 30 and row['channel'] == 'Native LoS' and row['stage'] == stage]
        cap = caps[stage == 'B2_v3_cap15']
        mad = median(row['sigma_mad_median'] for row in los)
        alpha = median(row['alpha_corr_median'] for row in los)
        no_inflation = [_condition(row) for row in full if row['alpha_corr_max'] <= 1.]
        cap_failures = [_condition(row) for row in full + los if row['sigma_eff_run_max'] > cap + TOL]
        s2[stage] = dict(native_los_count=len(los), full_count=len(full), native_los_mad_median=mad,
                         native_los_alpha_median=alpha, sigma_cap=cap, full_no_inflation=no_inflation,
                         cap_failures=cap_failures, passed=mad <= .03 and alpha <= 2.
                         and not no_inflation and not cap_failures)
    los = [row for row in rows if row['start_s'] == 30 and row['channel'] == 'Native LoS']
    frozen = {_key(row): row['heading_rmse_deg'] for row in los if row['arm'] == 'B1_v2'}
    b1 = [row for row in los if row['arm'] == 'B1_v3']
    heading = median(row['heading_rmse_deg'] for row in b1)
    solves = [row['solve_time_ms_median'] for row in b1]
    parity = [{**_condition(row), 'abs_difference_deg': abs(row['heading_rmse_deg'] - frozen[_key(row)])} for row in b1]
    disparity = [row for row in parity if row['abs_difference_deg'] > .02 + TOL]
    s3 = dict(passed=numerical_audits_passed and heading <= .12 and median(solves) <= 300. and not disparity,
              numerical_audits_passed=numerical_audits_passed, native_los_count=len(b1),
              b1_native_los_heading_median_deg=heading, solve_ms_median_of_condition_medians=median(solves),
              worst_condition_solve_ms_median=max(solves), conditions_over_300ms=sum(ms > 300. for ms in solves),
              v2_v3_los_heading_max_abs_difference_deg=max(row['abs_difference_deg'] for row in parity),
              v2_v3_los_heading_over_0p02_deg=disparity)
    smoke = dict(S1=rates, S2=s2, S3=s3)
    eligible = [stage for stage in adaptive if rates[stage]['passed'] and s2[stage]['passed'] and s3['passed']]
    provisional = [stage for stage in eligible if by_window['30'][stage]['passed']]
    pivot = [stage for stage in eligible if by_window['30'][stage]['gates']['condition3']
             and by_window['30'][stage]['gates']['condition4']
             and by_window['30'][stage]['full_0']['simultaneous_improved'] <= 19
             and not all(by_window['30'][stage]['gates'][key] for key in ('condition1', 'condition2'))]
    transition = 'STOP_TRACK_B_V3_DIAGNOSE'
    if provisional:
        transition = 'READY_FOR_FIVE_SEED_EXPANSION'
    elif pivot:
        transition = 'STOP_TRACK_B_V3_PIVOT_TO_A1_HYBRID'
    final_seeds = config['final_seeds']
    decision = dict(track_transition=transition, smoke_gates=smoke,
                    primary_start_s=30, diagnostics_by_start_s=by_window, pivot_eligible=pivot,
                    seed0_candidates_passing_all=provisional, required_final_seeds=final_seeds,
                    missing_final_seeds=sorted(set(final_seeds) - {0}))
    return dict(paired_distribution=scores, accurate_state_distribution=departures, decision=decision)
