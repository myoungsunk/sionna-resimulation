import unittest

import numpy as np
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import splu

from research.RA_SWFG_20261211.sliding import (
    STAGES, SolverConfig, _PolarizationCache, _body_increment, _profile_minimum, _scaled_step, replay,
)


def _step(x, ds, gyro, dt):
    """Independent scalar transition fixture using NumPy's normalized sinc."""
    a = gyro - x[3] * dt
    phi = x[2] + .5 * a
    value = x.copy()
    value[:2] += ds * np.sinc(a / (2 * np.pi)) * np.array([np.cos(phi), np.sin(phi)])
    value[2] = (x[2] + a + np.pi) % (2 * np.pi) - np.pi
    return value


def _transition(x, ds, gyro, dt):
    h = 1e-6
    J = np.column_stack([(_step(x + e, ds, gyro, dt) - _step(x - e, ds, gyro, dt)) / (2 * h)
                         for e in h * np.eye(4)])
    return _step(x, ds, gyro, dt), J, None


class _Observer:
    def batch(self, poses, spec, gradient=True, return_diagnostics=False):
        p = np.sin(poses[:, 2] + .05 * poses[:, 1])
        prediction = np.column_stack((np.zeros(len(p)), p))
        diff = np.zeros((len(p), 2, 4))
        diff[:, 1, 2] = np.cos(poses[:, 2] + .05 * poses[:, 1])
        diff[:, 1, 1] = .05 * diff[:, 1, 2]
        result = prediction, diff if gradient else None
        if return_diagnostics:
            return (*result, dict(tap=(poses[:, 1] > 0).astype(int), strong_port=np.ones(len(poses), int)))
        return result

    def model(self, pose, spec):
        h, j = self.batch(pose[None, :], spec)
        return h[0], j[0]


class SlidingTests(unittest.TestCase):
    def test_batched_dr_gradient_tracks_each_variable(self):
        state = np.array([0., 1., .7, .2, 1.3, 1.1, .04])
        inputs = np.array([.35]), np.array([.24]), np.array([.2])

        def residual(v):
            return _body_increment(v[:6].reshape(2, 3), v[-1], *inputs)

        _, left, right, bias = residual(state)
        analytic = np.column_stack((left[0], right[0], bias[0]))
        numeric = np.column_stack([(residual(state + h)[0][0] - residual(state - h)[0][0]) / 2e-6
                                   for h in 1e-6 * np.eye(7)])
        np.testing.assert_allclose(analytic, numeric, atol=1e-9)

    def test_profile_profiles_out_position_and_normalizes_bias(self):
        rng = np.random.default_rng(99)
        J = rng.normal(size=(35, 19))
        H = J.T @ J
        q = np.r_[np.arange(2, 18, 3), 18]
        p = np.setdiff1d(np.arange(19), q)
        S = H[np.ix_(q, q)] - H[np.ix_(q, p)] @ np.linalg.solve(H[np.ix_(p, p)], H[np.ix_(p, q)])
        scale = np.array([1.] * 6 + [.05])
        expected = np.linalg.eigvalsh(S * scale[None, :] * scale[:, None])[0]
        actual = _profile_minimum(splu(csc_matrix(H)), 6, .05)
        self.assertAlmostEqual(actual, expected, places=10)

    def test_reuse_requires_same_branch_and_predictions_remain_exact(self):
        config = SolverConfig(12, .01, .005, np.eye(3), 1., pol_relinearize_m=.0025,
                              pol_relinearize_rad=np.deg2rad(.0625))
        observer = _Observer()
        cache = _PolarizationCache(observer, {}, 1, config)
        ids = np.array([0])
        start = np.array([[0., -.0001, .5]])
        cache.evaluate(ids, start, exact=True)
        same = start + [0., -.0001, .0001]
        value, _ = cache.evaluate(ids, same)
        np.testing.assert_array_equal(value, observer.batch(same, {})[0][:, 1])
        self.assertEqual(cache.reused_rows, 1)
        different = start + [0., .0004, .0002]
        value, jac = cache.evaluate(ids, different)
        h, J = observer.batch(different, {})
        np.testing.assert_array_equal(value, h[:, 1])
        np.testing.assert_array_equal(jac, J[:, 1, :3])
        self.assertEqual(cache.branch_refresh_rows, 1)

    def test_trust_region_scales_position_heading_and_bias_together(self):
        config = SolverConfig(12, .01, .005, np.eye(3), 1.)
        delta = np.array([.2, .3, np.deg2rad(8.), .5, .6, np.deg2rad(-4.), np.deg2rad(.1)])
        increment, yaw_clipped, bias_clipped = _scaled_step(delta, config)
        self.assertTrue(yaw_clipped and bias_clipped)
        self.assertLessEqual(np.max(np.abs(increment[2:-1:3])), config.yaw_step_rad)
        self.assertLessEqual(abs(increment[-1]), config.bias_step_rad_s)
        np.testing.assert_allclose(increment, .2 * delta)

    def test_causal_sliding_outputs_and_marginalization(self):
        n = 17
        t = np.arange(n) * .2
        ds, gy = np.r_[0., np.full(n - 1, .04)], np.r_[0., np.full(n - 1, .025)]
        dt = np.r_[0., np.full(n - 1, .2)]
        truth = np.zeros((n, 4))
        truth[0] = [1., 0., .5, 0.]
        for k in range(1, n):
            truth[k] = _step(truth[k - 1], ds[k], gy[k], dt[k])
        model = _Observer()
        anchor = np.array([0., 0., 1.])
        spec = dict(anchor=anchor, robot_z_m=0., mount_deg=0.)
        pol = model.batch(truth, spec)[0][:, 1]
        z = np.column_stack((np.linalg.norm(truth[:, :2] - anchor[:2], axis=1) ** 2 + 1., pol))
        z[:, 0] = np.sqrt(z[:, 0])
        D = dict(t=t, pose_id=np.arange(n), ds=ds, gy=gy, dt=dt, z=z, spec=spec,
                 x0=truth[0], P0=np.diag([.03, .03, .03, .005]))
        config = SolverConfig(12, .01, .005, np.diag([1e-4, 1e-4, 1e-5]), 1., max_iter=6)
        baseline = replay(D, model, _transition, config, 'B1_v3')
        for stage in STAGES:
            result = baseline if stage == 'B1_v3' else replay(D, model, _transition, config, stage)
            np.testing.assert_allclose(result.X, truth, atol=1e-10)
            np.linalg.cholesky(result.P)
            self.assertTrue(result.range_used.all() and result.pol_used.all())
            self.assertTrue(result.gate_invariance['passed'])
            self.assertEqual(result.gate_invariance['comparisons'], 2 * n)
            self.assertEqual(result.marginal['positive_definite'], 2 * (n - config.window_nodes))
            self.assertEqual(result.marginal['nonfinite'], 0)
            self.assertEqual(result.observer_evaluations['full']['affine_rows'], 0)
            np.testing.assert_array_equal(result.alpha_corr, np.ones(n))
            np.testing.assert_array_equal(result.pol_effective_variance, np.full(n, config.s_nom))
            self.assertTrue(np.all(result.max_accepted_yaw_step_rad <= config.yaw_step_rad + 1e-15))
            self.assertTrue(np.all(result.max_accepted_bias_step_rad_s <= config.bias_step_rad_s + 1e-15))
        through = 11
        partial = {key: value[:through] if isinstance(value, np.ndarray) and value.shape[0] == n else value
                   for key, value in D.items()}
        early = replay(partial, model, _transition, config, 'B1_v3')
        np.testing.assert_array_equal(early.X, baseline.X[:through])
        np.testing.assert_array_equal(early.P, baseline.P[:through])


if __name__ == '__main__':
    unittest.main()
