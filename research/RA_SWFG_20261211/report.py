"""Matched scores, distributions and acceptance gates."""

from collections import defaultdict
from itertools import product
from math import isfinite
from statistics import median

import numpy as np

from research.DRSD_EKF_20261211.metrics import accurate_guard, paired_summary, score


GRAPH_STAGES = ('B1', 'B2', 'B3')
METRICS = dict(h='heading_rmse_deg', xy='xy_rmse_m', bias_rmse='bias_rmse_deg_s')
PREVIOUS = {'B2': 'B1', 'B3': 'B2'}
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


def _graph_scores(trace, mask):
    alpha = np.asarray(trace.alpha_corr)[mask]
    information = np.asarray(trace.lambda_min_rdr)[mask]
    elapsed = np.asarray(trace.solve_time_ms)[mask]
    if not all(np.isfinite(values).all() for values in (alpha, information, elapsed)):
        raise ValueError('nonfinite graph diagnostics')
    if np.any(alpha < 1) or np.any(information < 0) or np.any(elapsed < 0):
        raise ValueError('invalid correlation scale, information or elapsed time')
    return dict(alpha_corr_median=float(np.median(alpha)), alpha_corr_max=float(np.max(alpha)),
                lambda_min_rdr_p10=float(np.quantile(information, .1)),
                solve_time_ms_median=float(np.median(elapsed)))


def score_condition(D, estimates, stages, starts, *, certified_controls=None):
    """Score one aligned condition and all within-condition comparisons."""
    controls = _controls(D['channel'])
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
            if stage in GRAPH_STAGES:
                row.update(_graph_scores(estimates[arm], mask))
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
    if 'median_joint_risk' in row:
        return row['median_joint_risk']
    h, xy = row[f'h_ratio_{ref}'], row[f'xy_ratio_{ref}']
    return max(h, xy) if h is not None and xy is not None else None


def _max_or_none(values):
    return max(values) if all(value is not None for value in values) else None


def _median_or_none(values):
    return median(values) if all(value is not None for value in values) else None


def _gates(rows, guards, *, late_zero=None, guard_by_seed=None):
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
    if late_zero is None:
        late_zero = sum(row['late_pose_coverage95'] == 0 for row in rows)
    b0_passed = sum(
        row['median_bias_risk'] <= 1. if 'median_bias_risk' in row
        else abs(row['final_bias_deg_s']) <= min(.005, 2 * row['final_bias_sigma_deg_s'])
        for row in b0)
    b0_worst = max(abs(row['final_bias_deg_s']) for row in b0)
    departures = _departures_totals([row for row in guards if row['control'] == 'BB_ORIG' and row['channel'] == 'Full'])
    candidate, baseline = departures['candidate_own_departure_rate'], departures['baseline_own_departure_rate']
    departure_difference = candidate - baseline if candidate is not None and baseline is not None else None
    aggregation = 'equal-weight condition means'
    if guard_by_seed is not None:
        departure_difference = _median_or_none([row['own_departure_rate_difference'] for row in guard_by_seed])
        departures.update(own_departure_rate_difference_seed_median=departure_difference, by_seed=guard_by_seed)
        aggregation = 'equal-weight condition means of seed medians, late-zero counts all seeds'

    gates = dict(
        condition1=simultaneous >= 18 and _known(max_h0, limit=1.10),
        condition2=over45 <= 3 and _known(max_45, limit=1.15) and _known(max_r5b, limit=1.05),
        condition3=los_over <= 4 and _known(los_median, limit=1.05) and _known(l2_median, limit=1.25),
        condition4=coverage >= .70 and nees_mean <= 3.5 and nees_median <= 3. and late_zero == 0,
        condition5=b0_passed >= 10 and b0_worst <= .01 and _known(departure_difference, limit=TOL),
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
                consistency=dict(aggregation=aggregation, conditions=len(rows),
                                 pose_coverage95_mean=coverage, pose_nees_mean=nees_mean,
                                 pose_nees_median=nees_median, late_zero_coverage=late_zero),
                full_b0=dict(conditions=len(b0), passed=b0_passed, worst_abs_final_bias_deg_s=b0_worst),
                full_accurate_state=departures,
                residual_diagnostic_conditions=sorted(failed_protected) if diagnostics_due else [])


def _bias_risk(row):
    error = abs(row['final_bias_deg_s'])
    limit = min(.005, 2 * row['final_bias_sigma_deg_s'])
    return error / limit if limit > 0 else (float('inf') if error else 0.)


def _five_seed_gates(rows, guards, seeds):
    by_condition = defaultdict(list)
    for row in rows:
        by_condition[row['case'], row['channel'], row['bias']].append(row)
    collapsed = []
    for group in by_condition.values():
        first = group[0]
        combined = {**first, 'seed': 'median'}
        for field in ('pose_coverage95', 'pose_nees', 'h_ratio_BB_ORIG', 'h_ratio_R0', 'bias_rmse_ratio_R0'):
            if field in first:
                combined[field] = _median_or_none([row[field] for row in group])
        if first['channel'] == 'Full':
            combined['median_joint_risk'] = _median_or_none([_risk(row, 'BB_ORIG') for row in group])
        if first['bias'] == 'B0':
            combined['final_bias_deg_s'] = median(abs(row['final_bias_deg_s']) for row in group)
            combined['median_bias_risk'] = median(_bias_risk(row) for row in group)
        collapsed.append(combined)

    protection = [row for row in guards if row['control'] == 'BB_ORIG' and row['channel'] == 'Full']
    departure_by_seed = []
    for seed in seeds:
        totals = _departures_totals([row for row in protection if row['seed'] == seed])
        candidate, baseline = totals['candidate_own_departure_rate'], totals['baseline_own_departure_rate']
        difference = candidate - baseline if candidate is not None and baseline is not None else None
        departure_by_seed.append(dict(seed=seed, **totals, own_departure_rate_difference=difference))
    late_zero = sum(row['late_pose_coverage95'] == 0 for row in rows)
    result = _gates(collapsed, guards, late_zero=late_zero, guard_by_seed=departure_by_seed)
    diagnostic_keys = {(case, 'Full', bias) for case, bias, _ in result['residual_diagnostic_conditions']}
    result['residual_diagnostic_conditions'] = sorted(
        (row['case'], row['bias'], row['seed'])
        for key in diagnostic_keys for row in by_condition[key]
        if not _known(_risk(row, 'BB_ORIG'), limit=1.05))
    return result


def summarize(rows, guards, config):
    """Require the complete frozen seed-0 or five-seed matrix before aggregation."""
    starts = sorted({int(row['start_s']) for row in rows})
    final_seeds = config['final_seeds']
    seeds = sorted({int(row['seed']) for row in rows})
    if seeds != [0] and seeds != final_seeds:
        raise ValueError(f'incomplete execution seeds: {seeds}')
    multiseed = seeds == final_seeds
    expected = set(product((f'{r}_a{a}_m{m}' for r, a, m in product(('R2', 'R4', 'R5'), 'AB', (0, 45))),
                           ('Full', 'Native LoS'), ('B0', 'L0', 'L1', 'L2'), seeds))
    by_window = {}
    by_seed = {str(seed): {str(start): {} for start in starts} for seed in seeds}
    if starts != [30, 40, 140]:
        raise ValueError(f'incomplete score windows: {starts}')
    for start in starts:
        by_window[str(start)] = {}
        for stage in GRAPH_STAGES:
            trials = [row for row in rows if row['start_s'] == start and row['stage'] == stage]
            observed = {tuple(_condition(row).values()) for row in trials}
            paired = [row for row in guards if row['start_s'] == start and row['stage'] == stage]
            refs = {(*key, control) for key in expected
                    for control in (*_controls(key[1]), *((PREVIOUS[stage],) if stage in PREVIOUS else ()))}
            paired_keys = {(*_condition(row).values(), row['control']) for row in paired}
            if len(trials) != len(observed) or observed != expected or len(paired) != len(paired_keys) or paired_keys != refs:
                raise ValueError(f'incomplete or duplicate scores or guards: {stage}, {start}')
            if multiseed:
                for seed in seeds:
                    by_seed[str(seed)][str(start)][stage] = _gates(
                        [row for row in trials if row['seed'] == seed],
                        [row for row in paired if row['seed'] == seed])
                by_window[str(start)][stage] = _five_seed_gates(trials, paired, seeds)
            else:
                by_window[str(start)][stage] = _gates(trials, paired)
    scores, departures = _distributions(rows, guards)
    candidates = ('B2', 'B3')
    seed0 = by_seed['0'] if multiseed else by_window
    provisional = [stage for stage in candidates if seed0['30'][stage]['passed']]
    decision = dict(track_transition='PENDING_FIVE_SEED_ADOPTION', primary_start_s=30, diagnostics_by_start_s=by_window,
                    seed0_candidates_passing_all=provisional, required_final_seeds=final_seeds,
                    missing_final_seeds=sorted(set(final_seeds) - set(seeds)))
    if multiseed:
        passing = [stage for stage in candidates if by_window['30'][stage]['passed']]
        decision.update(track_transition='ADOPT_TRACK_B' if passing else 'STOP_TRACK_B_NOT_ADOPTED',
                        five_seed_candidates_passing_all=passing, diagnostics_by_seed=by_seed,
                        aggregation='matched-seed condition medians; mean and worst across conditions; '
                                    'all seed-condition late-zero counts; median paired own departure-rate difference')
    return dict(paired_distribution=scores, accurate_state_distribution=departures, decision=decision)
