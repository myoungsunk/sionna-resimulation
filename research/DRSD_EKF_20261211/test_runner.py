"""Tests for campaign admission, timeline alignment, and the five decision gates."""

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from metrics import acceptance, audit_alignment
from run_track_a import expected_keys, manifest_check


CONFIG = dict(routes=['R2', 'R4', 'R5'], anchors=['A', 'B'], mounts_deg=[0, 45],
              channels=['Full', 'Native LoS'], biases=['B0', 'L0', 'L1', 'L2'], seeds=[0])


class RunnerTests(unittest.TestCase):
    def test_incomplete_and_duplicate_input_cannot_admit_campaign(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'inputs.json'
            case = dict(case='R2_aA_m0', channel='Full', bias='B0', seed=0)
            path.write_text(json.dumps(dict(conditions=[case, case])), encoding='utf-8')
            _, report = manifest_check(path, CONFIG)
            self.assertEqual(report['status'], 'BLOCKED')
            self.assertEqual(len(report['missing_conditions']), 95)
            self.assertTrue(any(row.get('duplicate') for row in report['input_errors']))

    def test_audit_identifies_shift_or_timestamp_error(self):
        ids = np.arange(5)
        t = ids * .2
        dt = np.r_[0., np.diff(t)]
        self.assertTrue(audit_alignment(t, ids, t, ids, dt)['pose_keys_equal'])
        with self.assertRaises(ValueError):
            audit_alignment(t, ids, t, ids + 1, dt)
        with self.assertRaises(ValueError):
            audit_alignment(t, ids, t + .2, ids, dt)

    def test_decision_requires_protected_los_xy_and_bias(self):
        rows = []
        for case, channel, bias, seed in sorted(expected_keys(CONFIG)):
            rows.append(dict(case=case, channel=channel, bias=bias, seed=seed, n=42,
                             h_ratio_BB_ORIG=.8, xy_ratio_BB_ORIG=.8, h_ratio_S4=.8, xy_ratio_S4=.8,
                             h_ratio_R0=1., xy_ratio_R0=1., bias_rmse_ratio_R0=1.,
                             pose_coverage95=.8, late_pose_coverage95=.7, pose_nees=2.5,
                             final_bias_deg_s=.001, final_bias_sigma_deg_s=.001))
        passed = acceptance(rows)
        self.assertTrue(all(passed['gates'].values()))
        self.assertEqual(json.loads(json.dumps(passed)), passed)
        chosen = next(row for row in rows if row['case'] == 'R5_aB_m45' and row['channel'] == 'Native LoS' and row['bias'] == 'B0')
        chosen['xy_ratio_R0'] = 1.06
        chosen['final_bias_deg_s'] = .004
        result = acceptance(rows)
        self.assertFalse(result['gates']['condition2'])
        self.assertFalse(result['gates']['condition5'])
        self.assertEqual(result['track_transition'], 'STOP_TRACK_A_NOT_ADOPTED')


if __name__ == '__main__':
    unittest.main()
