"""Reference solves for Schur priors, FEJ updates, and covariance blocks."""

import unittest

import numpy as np

from marginal import covariance_block, marginalize


class MarginalTests(unittest.TestCase):
    def test_schur_matches_batch_when_live_factors_are_counted_once(self):
        # First column is the departing state. Last column is a shared bias.
        old_J = np.array([[2., 0., 0.], [-1., 1., .3], [.1, -.2, 1.]])
        old_r = np.array([1., -2., .5])
        live_J = np.array([[0., 3., .2], [0., 0., .7]])
        live_r = np.array([4., -1.])
        prior = marginalize(old_J.T @ old_J, old_J.T @ old_r, [0., 0., 0.], [0])
        self.assertEqual(prior.retained_indices, (1, 2))
        self.assertTrue(prior.is_positive_definite)
        self.assertGreater(prior.minimum_eigenvalue, 0)
        H, g = prior.normal_equations([0., 0.])
        J = live_J[:, 1:]
        estimate = -np.linalg.solve(H + J.T @ J, g + J.T @ live_r)
        batch = np.linalg.lstsq(np.vstack((old_J, live_J)), -np.r_[old_r, live_r], rcond=None)[0]
        np.testing.assert_allclose(estimate, batch[1:], atol=1e-12, rtol=0)
        doubled = -np.linalg.solve(H + 2 * J.T @ J, g + 2 * J.T @ live_r)
        self.assertGreater(np.linalg.norm(estimate - doubled), 0.1)

    def test_fej_wraps_heading_and_freezes_reference(self):
        ref = np.array([np.pi - .025, 0.])
        prior = marginalize([[3., 1.], [1., 2.]], [.25, 0.], ref, [1], heading_indices=[0])
        ref[0] = 0.
        H, g = prior.normal_equations([-np.pi + .025])
        self.assertEqual(prior.heading_indices, (0,))
        np.testing.assert_allclose(H, [[2.5]], atol=1e-14)
        np.testing.assert_allclose(g, [.25 + 2.5 * .05], atol=1e-14)
        self.assertFalse(prior.reference.flags.writeable)
        self.assertFalse(H.flags.writeable)

    def test_singular_information_is_not_inflated(self):
        prior = marginalize([[1., 1.], [1., 1.]], [1., 1.], [0., 0.], [0])
        self.assertEqual(prior.minimum_eigenvalue, 0.)
        self.assertFalse(prior.is_positive_definite)
        np.testing.assert_array_equal(prior.information, [[0.]])
        with self.assertRaises(np.linalg.LinAlgError):
            covariance_block(prior.information, [0])
        with self.assertRaises(np.linalg.LinAlgError):
            marginalize([[0., 0.], [0., 1.]], [0., 0.], [0., 0.], [0])
        with self.assertRaises(np.linalg.LinAlgError):
            marginalize([[1., 2.], [2., 1.]], [0., 0.], [0., 0.], [0])

    def test_covariance_block_matches_full_inverse_in_requested_order(self):
        rng = np.random.default_rng(0)
        J = rng.normal(size=(15, 7))
        H = J.T @ J
        indices = [4, 3, 5, 6]
        expected = np.linalg.solve(H, np.eye(len(H)))[np.ix_(indices, indices)]
        block = covariance_block(H, indices)
        np.testing.assert_allclose(block, expected, atol=1e-12, rtol=0)
        np.testing.assert_array_equal(block, block.T)
        self.assertGreater(np.linalg.eigvalsh(block)[0], 0.)

        prior = marginalize(H, np.zeros(7), np.zeros(7), [2, 0, 1], heading_indices=[2, 5])
        self.assertEqual(prior.retained_indices, (3, 4, 5, 6))
        self.assertEqual(prior.heading_indices, (2,))
        self.assertIs(prior.is_positive_definite, True)
        retained_covariance = covariance_block(prior.information, [1, 0, 2, 3])
        np.testing.assert_allclose(retained_covariance, expected, atol=1e-12, rtol=0)


if __name__ == '__main__':
    unittest.main()
