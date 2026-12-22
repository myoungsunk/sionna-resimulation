"""P7 closed forms for the scalar update e+ = (1-K) e- + K e_z. Errors in rad. Derivations: P7/derivation.md."""
import numpy as np


def worse_point(q, K):
    """|e+| > |e-| for q = e_z/e-, 0 < K <= 1."""
    return (q > 1) | (q < 1 - 2 / K)


def mse_post(K, P, M, C=0.0):
    """P = E e-^2, M = E e_z^2, C = E e- e_z."""
    return (1 - K)**2 * P + K**2 * M + 2 * K * (1 - K) * C


def k_limit(P, M, C=0.0):
    """Update worsens the mean square iff K > this value (0 when C >= P: every K > 0 worsens)."""
    return max(0.0, 2 * (P - C) / (P + M - 2 * C))


def gain_s(a, P, vhat):
    """Heading gain K = K_s a for filter variance P and assumed s variance vhat."""
    return a**2 * P / (a**2 * P + vhat)


def bias_limit(a, P, v, vhat):
    """|s bias| above which the linear update worsens the mean square (filter P correct); 0 if noise alone does it."""
    return np.sqrt(np.maximum(0, a**2 * P + 2 * vhat - v))


def worst_ratio(b, v):
    """max over a^2 P of MSE+/P when vhat = v and |b| > sqrt(v); reached at a^2 P = v (b^2-v)/(b^2+v)."""
    return (b**2 + v)**2 / (4 * b**2 * v), v * (b**2 - v) / (b**2 + v)


def nis_limit(D, PhatHt):
    """Per-state limit of E nu^2 / Shat above which one update worsens; D = P_true H^T - E[e- e_s] (second moments about 0). 2 when D = Phat H^T."""
    return 2 * D / PhatHt


def p_worse(K, P, M):
    """P(|e+| > |e-|), independent zero-mean Gaussian errors."""
    g = np.sqrt(M / P)
    return (np.arctan(g) + np.arctan(g / (2 / K - 1))) / np.pi


def ar1_f(rho, n):
    """Var(mean of n AR(1) samples) = R/n * F."""
    return (1 + rho) / (1 - rho) - 2 * rho * (1 - rho**n) / (n * (1 - rho)**2)


def ar1_static_ratio(rho, n, P, R):
    """True / believed posterior variance, constant state, n updates treated as white."""
    lam = n * P / (n * P + R)
    return 1 + lam * (ar1_f(rho, n) - 1)


def ar1_steady_ratio(rho, K):
    """Same ratio for a random-walk state in the steady state with gain K."""
    c = 1 - K
    return (c + (1 + c * rho) / (1 - c * rho)) / (1 + c)


def cumulative(e0, d0, b, K):
    """Sum over m>=0 of e_m^2(with) - e_m^2(without): d0 = immediate change, e0 = error without it, b = later constant bias."""
    return (2 * d0 * (e0 + b * (1 - K)) + d0**2) / (K * (2 - K))
