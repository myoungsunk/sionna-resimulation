"""Targeted tests for the fixed-prior gate, stage ordering and Joseph update."""

from dataclasses import replace
from math import pi
from struct import pack
import unittest

import numpy as np

from update import UpdateConfig, polarization_gate, scalar_update, sequential_update


H_RANGE = np.array([1.0, 0.0, 0.0, 0.0])
H_POL = np.array([1.0, 0.0, 1.0, 0.0])


def range_model(x):
    return float(x[0]), H_RANGE


def pol_model(x):
    return float(x[0] + x[2]), H_POL


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros(4)
        self.P = np.eye(4)
        self.config = UpdateConfig(r_nom=1.0, s_nom=1.0, delta_r=1.0, delta_s=1.5)

    def test_same_prior_a1_gate_is_bitwise_invariant(self):
        innovations = (-6.0, -2.0, 0.125, 2.0, 6.0)
        masks, packed_nis, posteriors = [], [], []
        for variance_factor in (1.0, 2.0, 4.0):
            mask, bits, states = [], [], []
            for residual in innovations:
                nis, accepted = polarization_gate(
                    residual, H_POL, self.P, self.config.s_nom, self.config.gamma_s
                )
                mask.append(accepted)
                bits.append(pack("!d", nis))
                if accepted:
                    updated, _ = scalar_update(
                        self.x, self.P, H_POL, residual, 0.75 * variance_factor
                    )
                    states.append(updated)
            masks.append(mask)
            packed_nis.append(bits)
            posteriors.append(states)
        self.assertEqual(masks[0], [False, True, True, True, False])
        self.assertEqual(masks[0], masks[1])
        self.assertEqual(masks[0], masks[2])
        self.assertEqual(packed_nis[0], packed_nis[1])
        self.assertEqual(packed_nis[0], packed_nis[2])
        self.assertFalse(np.array_equal(posteriors[0], posteriors[1]))
        self.assertFalse(np.array_equal(posteriors[0], posteriors[2]))

    def test_range_update_survives_polarization_rejection(self):
        pol_linearization = []

        def record_pol_prior(x):
            pol_linearization.append(x.copy())
            return pol_model(x)

        result = sequential_update(
            self.x, self.P, 1.0, 10.0, range_model, record_pol_prior, self.config
        )
        self.assertTrue(result.range.accepted)
        self.assertEqual(result.range.nis, 0.5)
        self.assertEqual(result.range.weight, 0.5)
        self.assertEqual(result.range.effective_variance, 2.0)
        self.assertEqual(result.polarization.reason, "nis")
        self.assertIsNone(result.last_pose)
        np.testing.assert_allclose(result.x, [1 / 3, 0, 0, 0])
        np.testing.assert_allclose(result.P, np.diag([2 / 3, 1, 1, 1]))
        np.testing.assert_array_equal(pol_linearization[0], result.x)

    def test_range_gate_precedes_weight_and_polarization_is_independent(self):
        result = sequential_update(
            self.x, self.P, 4.0, 1.0, range_model, pol_model, self.config
        )
        self.assertEqual(result.range.reason, "nis")
        self.assertEqual(result.range.nis, 8.0)
        self.assertIsNone(result.range.weight)
        self.assertTrue(result.polarization.accepted)

    def test_polarization_gate_precedes_cauchy_and_update_inflation(self):
        config = replace(self.config, alpha_corr=2.0)
        result = sequential_update(
            self.x, self.P, None, 2.0, range_model, pol_model, config,
            s_update_variance=12.0
        )
        self.assertEqual(result.polarization.nis, 4 / 3)
        self.assertAlmostEqual(result.polarization.weight, 27 / 43)
        self.assertAlmostEqual(result.polarization.effective_variance, 24 * 43 / 27)
        inflated = sequential_update(
            self.x, self.P, np.nan, 5.0, range_model, pol_model, config,
            s_update_variance=1000.0
        )
        self.assertEqual(inflated.range.reason, "missing")
        self.assertEqual(inflated.polarization.reason, "nis")
        self.assertEqual(inflated.polarization.nis, 25 / 3)
        self.assertIsNone(inflated.polarization.weight)

    def test_acceptance_updates_history_at_intermediate_pose_only(self):
        result = sequential_update(
            self.x, self.P, 1.0, 1.0, range_model, pol_model, self.config
        )
        self.assertTrue(result.polarization.accepted)
        np.testing.assert_array_equal(result.last_pose, [1 / 3, 0, 0])
        self.assertFalse(np.array_equal(result.last_pose, result.x[:3]))
        no_pol = sequential_update(
            result.x, result.P, None, np.nan, range_model, pol_model, self.config,
            last_pose=result.last_pose
        )
        self.assertEqual(no_pol.polarization.reason, "missing")
        np.testing.assert_array_equal(no_pol.last_pose, result.last_pose)

    def test_decimation_requires_both_small_and_wraps_heading(self):
        config = replace(self.config, d_corr=0.25, theta_corr=0.125)
        last_pose = np.array([0.0, 0.0, pi - 0.025])
        prior = np.array([0.0, 0.0, -pi + 0.025, 0.0])
        skipped = sequential_update(
            prior, self.P, None, pol_model(prior)[0], range_model, pol_model, config,
            last_pose=last_pose
        )
        self.assertEqual(skipped.polarization.reason, "decimation")
        np.testing.assert_array_equal(skipped.last_pose, last_pose)

        for prior in (np.array([0.25, 0, 0, 0]), np.array([0, 0, 0.125, 0])):
            result = sequential_update(
                prior, self.P, None, pol_model(prior)[0], range_model, pol_model,
                config, last_pose=np.zeros(3)
            )
            self.assertTrue(result.polarization.accepted)

        zero = sequential_update(
            self.x, self.P, None, 0.0, range_model, pol_model, self.config,
            last_pose=np.zeros(3)
        )
        self.assertTrue(zero.polarization.accepted)

    def test_sensitivity_guard_is_strict_and_preserves_range(self):
        weak = replace(self.config, j_min=1.01)
        rejected = sequential_update(
            self.x, self.P, 1.0, 0.5, range_model, pol_model, weak
        )
        self.assertTrue(rejected.range.accepted)
        self.assertEqual(rejected.polarization.reason, "low_sensitivity")
        self.assertEqual(rejected.polarization.heading_jacobian, 1.0)
        np.testing.assert_allclose(rejected.x, [1 / 3, 0, 0, 0])
        boundary = replace(weak, j_min=1.0)
        accepted = sequential_update(
            self.x, self.P, 1.0, 0.5, range_model, pol_model, boundary
        )
        self.assertTrue(accepted.polarization.accepted)

    def test_joseph_covariance_matches_information_form_and_is_psd(self):
        P = np.array([[3.0, 0.3, -0.15, 0.05],
                      [0.3, 2.0, 0.25, 0.0],
                      [-0.15, 0.25, 1.0, 0.125],
                      [0.05, 0.0, 0.125, 0.2]])
        H = np.array([0.7, -0.2, 0.3, 0.0])
        variance, residual = 0.4, 0.12
        state, covariance = scalar_update(self.x, P, H, residual, variance)
        information = np.linalg.inv(P) + np.outer(H, H) / variance
        expected = np.linalg.inv(information)
        np.testing.assert_allclose(state, np.linalg.solve(information, H * residual / variance))
        np.testing.assert_allclose(covariance, expected, atol=2e-15)
        np.testing.assert_array_equal(covariance, covariance.T)
        self.assertGreater(float(np.linalg.eigvalsh(covariance).min()), 0)


if __name__ == "__main__":
    unittest.main()
