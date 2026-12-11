import unittest
from itertools import product
from types import SimpleNamespace

import numpy as np

from research.DRSD_EKF_20261211.metrics import BIAS_DEG_S
from research.RA_SWFG_20261211.report import GRAPH_STAGES, score_condition, summarize


def trace(n, bias, *, dx, heading, estimated_bias):
    X = np.tile([dx, 0., np.radians(heading), np.radians(BIAS_DEG_S[bias] + estimated_bias)], (n, 1))
    P = np.tile(np.eye(4) * .01, (n, 1, 1))
    return SimpleNamespace(X=X, P=P, pol_used=np.ones(n, dtype=bool), pol_residual=np.arange(n, dtype=float),
                           alpha_corr=np.ones(n), lambda_min_rdr=np.arange(n, dtype=float), solve_time_ms=np.ones(n))


def score_fixture():
    rows, guards = [], []
    for r, a, m, channel, bias in product(('R2', 'R4', 'R5'), 'AB', (0, 45), ('Full', 'Native LoS'), BIAS_DEG_S):
        D = dict(case=f'{r}_a{a}_m{m}', channel=channel, bias=bias, seed=0,
                 t=np.array([29.8, 30., 40., 140.]), z=np.ones((4, 2)), gt=np.zeros((4, 3)))
        baseline = trace(4, bias, dx=.05, heading=.5, estimated_bias=.002)
        graph = trace(4, bias, dx=.03, heading=.3, estimated_bias=.001)
        controls = ('BB_ORIG', 'S4', 'DR', 'A1') if channel == 'Full' else ('R0', 'DR', 'A2')
        estimates = {**dict.fromkeys(controls, baseline), **dict.fromkeys(GRAPH_STAGES, graph)}
        stages = {**dict.fromkeys(controls, 'B0'), **{stage: stage for stage in GRAPH_STAGES}}
        ablation, guard = score_condition(D, estimates, stages, (30, 40, 140))
        rows.extend(ablation)
        guards.extend(guard)
    return rows, guards


class ReportTests(unittest.TestCase):
    def test_zero_baseline_and_candidates_use_own_accurate_samples(self):
        D = dict(case='R2_aA_m0', channel='Full', bias='B0', seed=0, t=np.array([29.8, 30., 30.2]),
                 z=np.ones((3, 2)), gt=np.zeros((3, 3)))
        perfect = trace(3, 'B0', dx=0., heading=0., estimated_bias=0.)
        faulty = trace(3, 'B0', dx=0., heading=0., estimated_bias=.001)
        faulty.X[1:, 0] = .2
        baseline = {arm: perfect for arm in ('BB_ORIG', 'S4', 'DR', 'A1')}
        rows, guards = score_condition(D, {**baseline, 'B1': faulty},
                                       {**dict.fromkeys(baseline, 'B0'), 'B1': 'B1'}, [30])
        row = next(row for row in rows if row['arm'] == 'B1')
        self.assertIsNone(row['xy_ratio_BB_ORIG'])
        guard = next(guard for guard in guards if guard['control'] == 'BB_ORIG')
        self.assertEqual((guard['eligible'], guard['candidate_previously_accurate']), (2, 1))
        self.assertEqual((guard['candidate_departures'], guard['candidate_own_departures']), (2, 1))
        self.assertEqual(guard['candidate_own_departure_rate'], 1.)

    def test_seed_zero_is_diagnostic_and_protection_uses_either_metric(self):
        rows, guards = score_fixture()
        report = summarize(rows, guards, {'final_seeds': [0, 1, 2, 3, 4]})
        decision = report['decision']
        self.assertEqual(decision['seed0_candidates_passing_all'], ['B2', 'B3'])
        self.assertEqual(decision['track_transition'], 'PENDING_FIVE_SEED_ADOPTION')
        chosen = next(row for row in rows if row['case'] == 'R2_aA_m45' and row['channel'] == 'Full'
                      and row['start_s'] == 30 and row['stage'] == 'B2' and row['bias'] == 'B0')
        chosen['xy_ratio_BB_ORIG'] = 1.16
        updated = summarize(rows, guards, {'final_seeds': [0, 1, 2, 3, 4]})
        result = updated['decision']['diagnostics_by_start_s']['30']['B2']
        self.assertEqual(result['full_45']['either_ratio_gt_1p05'], 1)
        self.assertEqual(result['residual_diagnostic_conditions'], [('R2_aA_m45', 'B0', 0)])
        self.assertEqual(updated['decision']['seed0_candidates_passing_all'], ['B3'])

    def test_five_seed_acceptance_uses_paired_risk_and_counts_every_late_collapse(self):
        original_rows, original_guards = score_fixture()
        seeds = [0, 1, 2, 3, 4]
        rows = [dict(row, seed=seed) for seed in seeds for row in original_rows]
        guards = [dict(row, seed=seed) for seed in seeds for row in original_guards]
        config = {'final_seeds': seeds}
        decision = summarize(rows, guards, config)['decision']
        self.assertEqual(decision['track_transition'], 'ADOPT_TRACK_B')
        self.assertEqual(decision['five_seed_candidates_passing_all'], ['B2', 'B3'])
        self.assertEqual(decision['diagnostics_by_start_s']['30']['B2']['full_0']['conditions'], 24)

        protected = [row for row in rows if row['case'] == 'R5_aB_m45' and row['channel'] == 'Full'
                     and row['start_s'] == 30 and row['stage'] == 'B2' and row['bias'] == 'B0']
        for row in protected[:2]:
            row['h_ratio_BB_ORIG'] = 1.16
        for row in protected[2:4]:
            row['xy_ratio_BB_ORIG'] = 1.16
        late = next(row for row in rows if row['seed'] == 4 and row['start_s'] == 30 and row['stage'] == 'B3')
        late['late_pose_coverage95'] = 0.
        decision = summarize(rows, guards, config)['decision']
        self.assertEqual(decision['track_transition'], 'STOP_TRACK_B_NOT_ADOPTED')
        self.assertFalse(decision['diagnostics_by_start_s']['30']['B2']['gates']['condition2'])
        self.assertEqual(decision['diagnostics_by_start_s']['30']['B3']['consistency']['late_zero_coverage'], 1)
        with self.assertRaisesRegex(ValueError, 'incomplete or duplicate'):
            summarize([row for row in rows if row is not late], guards, config)


if __name__ == '__main__':
    unittest.main()
