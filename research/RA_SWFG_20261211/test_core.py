import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from research.RA_SWFG_20261211.factors import frontend, pol_factor, range_factor
from research.RA_SWFG_20261211.weighting import (
    correlation_scale, estimate_from_anchor, huber_loss, pol_loss, polarization_scale,
)


class CoreTests(unittest.TestCase):
    def test_factor_derivative_and_range_offset(self):
        pose = np.array([3., -2., .4])
        anchor = np.array([1., 1.])
        offset = -.53
        residual, jac = range_factor(pose, 4., anchor, .7, offset)
        self.assertAlmostEqual(residual, 4. - np.sqrt(13.49) - offset)
        for i, step in enumerate(np.eye(3) * 1e-6):
            plus = range_factor(pose + step, 4., anchor, .7, offset)[0]
            minus = range_factor(pose - step, 4., anchor, .7, offset)[0]
            self.assertAlmostEqual((plus - minus) / 2e-6, jac[i], places=8)
        observed = lambda x: (np.sin(x[2] + np.pi / 4), np.array([0, 0, np.cos(x[2] + np.pi / 4), 0]))
        _, pol_jac = pol_factor(pose, .2, observed)
        self.assertAlmostEqual(pol_jac[2], -np.cos(.4 + np.pi / 4))

    def test_frontend_independence_and_bitwise_invariance(self):
        r = (4., np.array([1., 0., 0.]))
        s = (.3, np.array([0., 0., -1.]))
        expected = np.float64(.3).tobytes()
        for alpha in (1., 2., 4.):
            for mu in (1., 20.):
                pol_loss(s[0] ** 2 / (alpha * (.04 * alpha) ** 2), 2 * alpha, kernel='gnc_gm', mu=mu)
                range_result, pol_result = frontend(r, s)
                self.assertFalse(range_result.accepted)
                self.assertTrue(pol_result.accepted)
                self.assertEqual(np.float64(pol_result.nis).tobytes(), expected)
        range_result, pol_result = frontend((-1.5, r[1]), (-1., s[1] * .001))
        self.assertTrue(range_result.accepted and pol_result.accepted)
        _, pol_result = frontend(r, (0., np.zeros(3)))
        self.assertFalse(pol_result.accepted)

    def test_mad_active_even_before_correlation_has_enough_pairs(self):
        ids = np.arange(8)
        residual = np.full(8, .2)
        mad, stat, variance = polarization_scale(
            ids, residual, np.ones(8, dtype=bool), nominal=.01, tau_v=2.5, alpha_max=15., rho_max=.90)
        self.assertEqual((stat.alpha, stat.pairs), (1., 7))
        self.assertAlmostEqual(mad, 1.4826 * .2)
        self.assertAlmostEqual(variance, mad ** 2)

    def test_range_dr_reference_and_degenerate_fallback(self):
        frames = np.arange(31)
        readings = 5 * np.sin(frames / 10)
        admitted = np.ones(len(frames), dtype=bool)
        calls = []

        def solve(iterations):
            calls.append(iterations)
            return np.zeros((len(frames), 3))

        for value in (.5, .01):
            estimate, degenerate = estimate_from_anchor(
                frames, readings, admitted, lambda p: p[0], solve,
                np.c_[readings, np.zeros((len(frames), 2))], pol_nominal=1.,
                lambda_min=value, lambda_threshold=.1, tau_v=2., alpha_max=10.,
            )
            self.assertEqual(degenerate, value < .1)
            if degenerate:
                self.assertEqual(estimate.alpha, 1.)
            else:
                self.assertGreater(estimate.alpha, 1.)
        self.assertEqual(calls, [3])

    def test_energy_gate_cap_and_real_frame_adjacency(self):
        frames = np.arange(75)
        z = np.linspace(-1., 1., len(frames))
        admitted = np.ones(len(frames), dtype=bool)
        weak = correlation_scale(frames, .1 * z, admitted, tau_v=2, alpha_max=15)
        self.assertGreater(weak.rho, .9)
        self.assertEqual(weak.alpha, 1.)
        strong = correlation_scale(frames, 8 * z, admitted, tau_v=2, alpha_max=15)
        self.assertEqual(strong.alpha, 15.)
        gapped = correlation_scale(frames, z, frames % 2 == 1, tau_v=2, alpha_max=15)
        self.assertEqual((gapped.alpha, gapped.pairs, gapped.rho), (1., 0, None))
        offset_ids = correlation_scale(2 * frames, z, admitted, tau_v=2, alpha_max=15)
        self.assertEqual(offset_ids.pairs, 0)

    def test_robust_cost_matches_irls_derivative(self):
        for kernel in ('cauchy', 'gnc_gm'):
            for floor in (0., .05):
                for s in (.1, 10., 1000.):
                    kwargs = dict(kernel=kernel, mu=4., weight_floor=floor)
                    _, weight = pol_loss(s, 1.5, **kwargs)
                    plus = pol_loss(s + 1e-5, 1.5, **kwargs)[0]
                    minus = pol_loss(s - 1e-5, 1.5, **kwargs)[0]
                    self.assertAlmostEqual(weight, (plus - minus) / 2e-5, places=7)
                    self.assertGreaterEqual(weight, floor)
        self.assertEqual(huber_loss(1.), (1., 1.))
        self.assertEqual(huber_loss(25.), (18.75, .5))

    def test_json_numpy_scalar_round_trip_and_nonfinite_rejection(self):
        from research.RA_SWFG_20261211.preflight import json_write

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.json'
            json_write(path, dict(flag=np.bool_(True), integer=np.int64(3), number=np.float32(.5)), {})
            self.assertEqual(json.loads(path.read_text()), dict(flag=True, integer=3, number=.5))
            with self.assertRaises(ValueError):
                json_write(path, dict(number=np.float32(np.nan)), {})


if __name__ == '__main__':
    unittest.main()
