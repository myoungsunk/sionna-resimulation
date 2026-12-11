import unittest

import numpy as np
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import splu

from research.RA_SWFG_20261211.sliding import _body_increment, _profile_minimum, SolverConfig, replay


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
    def batch(self, poses, spec, gradient=True):
        p = np.sin(poses[:, 2] + .05 * poses[:, 1])
        prediction = np.column_stack((np.zeros(len(p)), p))
        diff = np.zeros((len(p), 2, 4))
        diff[:, 1, 2] = np.cos(poses[:, 2] + .05 * poses[:, 1])
        diff[:, 1, 1] = .05 * diff[:, 1, 2]
        return prediction, diff if gradient else None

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
        baseline = replay(D, model, _transition, config, 'B1_v2')
        for stage in ('B1_v2', 'B2_v2', 'B3_v2'):
            result = baseline if stage == 'B1_v2' else replay(D, model, _transition, config, stage)
            np.testing.assert_allclose(result.X, truth, atol=1e-10)
            np.linalg.cholesky(result.P)
            self.assertTrue(result.range_used.all() and result.pol_used.all())
            self.assertTrue(result.gate_invariance['passed'])
            self.assertEqual(result.gate_invariance['comparisons'], 2 * n)
            self.assertEqual(result.marginal['positive_definite'], 2 * (n - config.window_nodes))
            self.assertEqual(result.marginal['nonfinite'], 0)
            self.assertEqual(result.observer_evaluations['full']['affine_rows'], 0)
            np.testing.assert_array_equal(result.alpha_corr, np.ones(n))
        through = 11
        partial = {key: value[:through] if isinstance(value, np.ndarray) and value.shape[0] == n else value
                   for key, value in D.items()}
        early = replay(partial, model, _transition, config, 'B1_v2')
        np.testing.assert_array_equal(early.X, baseline.X[:through])
        np.testing.assert_array_equal(early.P, baseline.P[:through])


if __name__ == '__main__':
    unittest.main()
