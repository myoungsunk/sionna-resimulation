"""Causal, sparse fixed-lag LM for the three RA-SWFG interventions."""

from dataclasses import dataclass
from functools import lru_cache
from time import perf_counter

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import LinearOperator, eigsh, splu

from research.RA_SWFG_20261211.factors import frontend
from research.RA_SWFG_20261211.marginal import marginalize
from research.RA_SWFG_20261211.weighting import pol_loss, polarization_scale


STAGES = ('B1_v3', 'B2_v3', 'B2_v3_cap15', 'B3_v3')


@dataclass(frozen=True)
class SolverConfig:
    window_nodes: int
    r_nom: float
    s_nom: float
    dr_covariance: object
    lambda_threshold: float
    range_offset: float = 0.
    delta_s: float = 2.
    tau_v: float = 2.5
    alpha_max: float = 15.
    rho_max: float = .90
    max_iter: int = 10
    joint_pass_iterations: int = 6
    sigma_cap: float = .20
    sigma_cap_sensitivity: float = .15
    yaw_step_rad: float = np.deg2rad(3.)
    bias_step_rad_s: float = np.deg2rad(.02)
    range_limit: float = 1.5
    pol_limit: float = 1.
    range_sigma_floor: float = .10
    delta_r: float = 2.
    j_eps: float = 1e-3
    weight_floor: float = .05
    pol_relinearize_m: float = 0.
    pol_relinearize_rad: float = 0.
    bias_scale: float = 1.

    def __post_init__(self):
        positive = (self.r_nom, self.s_nom, self.lambda_threshold, self.delta_s,
                    self.range_limit, self.pol_limit, self.range_sigma_floor, self.delta_r, self.bias_scale, self.sigma_cap,
                    self.sigma_cap_sensitivity, self.yaw_step_rad, self.bias_step_rad_s)
        nonnegative = (self.j_eps, self.pol_relinearize_m, self.pol_relinearize_rad)
        if (not np.isfinite((*positive, *nonnegative, self.range_offset, self.tau_v, self.alpha_max,
                             self.rho_max, self.weight_floor)).all() or min(positive) <= 0 or min(nonnegative) < 0 or
            self.window_nodes < 2 or not 1 <= self.joint_pass_iterations <= 6 or not 6 <= self.max_iter <= 10 or
            not self.s_nom <= self.sigma_cap_sensitivity ** 2 <= self.sigma_cap ** 2 or
            self.tau_v <= 1 or self.alpha_max < 1 or not 0 <= self.rho_max < 1 or not 0 <= self.weight_floor <= 1):
            raise ValueError('invalid RA-SWFG configuration')
        cov = np.asarray(self.dr_covariance, dtype=float)
        if cov.shape != (3, 3) or not np.isfinite(cov).all() or not np.allclose(cov, cov.T):
            raise ValueError('DR covariance must be a finite symmetric 3x3 body-frame matrix')
        np.linalg.cholesky(cov)

    @property
    def range_variance(self):
        return max(self.r_nom, self.range_sigma_floor ** 2)


@dataclass
class Replay:
    X: np.ndarray
    P: np.ndarray
    range_used: np.ndarray
    pol_used: np.ndarray
    pol_nis: np.ndarray
    pol_residual: np.ndarray
    alpha_corr: np.ndarray
    lambda_min_rdr: np.ndarray
    solve_time_ms: np.ndarray
    degenerate: np.ndarray
    marginal: dict
    gate_invariance: dict
    alpha_rho: np.ndarray
    alpha_energy: np.ndarray
    alpha_pairs: np.ndarray
    lm_iterations: np.ndarray
    observer_evaluations: dict
    pol_posterior_residual: np.ndarray
    sigma_mad: np.ndarray
    pol_effective_variance: np.ndarray
    yaw_step_clipped_count: np.ndarray
    bias_step_clipped_count: np.ndarray
    max_accepted_yaw_step_rad: np.ndarray
    max_accepted_bias_step_rad_s: np.ndarray


def _wrap(values):
    value = (values + np.pi) % (2 * np.pi) - np.pi
    return np.where(value == -np.pi, np.pi, value)


def _minus(a, b):
    difference = a - b
    difference[..., 2] = _wrap(difference[..., 2])
    return difference


def _body_increment(poses, bias, wheel, gyro, dt):
    """Vectorized frozen sinc-arc transition in body coordinates and its derivatives."""
    a = gyro - bias * dt
    half = .5 * a
    small = np.abs(a) < 1e-4
    a_small = a[small]
    c = np.empty_like(a)
    dc = np.empty_like(a)
    c[small] = 1 - a_small ** 2 / 24 + a_small ** 4 / 1920 - a_small ** 6 / 322560
    dc[small] = -a_small / 12 + a_small ** 3 / 480 - a_small ** 5 / 53760
    h = half[~small]
    c[~small] = np.sin(h) / h
    dc[~small] = (h * np.cos(h) - np.sin(h)) / (2 * h * h)
    u = np.column_stack((np.cos(half), np.sin(half)))
    up = np.column_stack((-u[:, 1], u[:, 0]))
    co, si = np.cos(poses[:-1, 2]), np.sin(poses[:-1, 2])
    rotation = np.stack((np.column_stack((co, si)), np.column_stack((-si, co))), axis=1)
    local = (rotation @ (poses[1:, :2] - poses[:-1, :2])[..., None])[..., 0]
    residual = np.column_stack((local - (wheel * c)[:, None] * u, _wrap(np.diff(poses[:, 2]) - a)))
    right = np.zeros((len(wheel), 3, 3))
    right[:, :2, :2] = rotation
    right[:, 2, 2] = 1.
    left = -right.copy()
    left[:, :2, 2] = np.column_stack((local[:, 1], -local[:, 0]))
    j_bias = np.column_stack(((wheel * dt)[:, None] * (dc[:, None] * u + .5 * c[:, None] * up), dt))
    return residual, left, right, j_bias


def _range_rows(poses, z, anchor, height, offset):
    d = poses[:, :2] - anchor
    distance = np.sqrt(np.sum(d * d, axis=1) + height * height)
    if np.any(distance == 0):
        raise ValueError('range model undefined at zero anchor separation')
    return z - distance - offset, np.column_stack((-d / distance[:, None], np.zeros(len(poses))))


class _PolarizationCache:
    """Exact SourceFFD predictions with optional same-branch Jacobian reuse."""

    def __init__(self, observer, spec, n, config):
        self.observer, self.spec = observer, spec
        self.state = np.full((n, 3), np.nan)
        self.jac_state = np.full((n, 3), np.nan)
        self.branch = np.zeros((n, 2), dtype=int)
        self.jac_branch = np.zeros_like(self.branch)
        self.prediction = np.empty(n)
        self.derivative = np.empty((n, 3))
        self.max_distance = config.pol_relinearize_m
        self.max_angle = config.pol_relinearize_rad
        self.prediction_rows = self.jacobian_rows = self.reused_rows = self.branch_refresh_rows = 0
        self.max_reused_distance = self.max_reused_angle = 0.

    def _refresh(self, ids, poses, subset, *, gradient):
        for start in range(0, len(subset), 64):
            batch = subset[start:start + 64]
            selected, points = ids[batch], poses[batch]
            h, jac, diagnostics = self.observer.batch(points, self.spec, gradient=gradient,
                                                      return_diagnostics=True)
            self.state[selected], self.prediction[selected] = points, h[:, 1]
            branch = np.column_stack((diagnostics['tap'], diagnostics['strong_port']))
            self.branch[selected] = branch
            if gradient:
                self.derivative[selected] = jac[:, 1, :3]
                self.jac_state[selected], self.jac_branch[selected] = points, branch
        if gradient:
            self.jacobian_rows += len(subset)
        else:
            self.prediction_rows += len(subset)

    def predict(self, ids, poses):
        changed = np.flatnonzero(np.any(self.state[ids] != poses, axis=1))
        self._refresh(ids, poses, changed, gradient=False)
        return self.prediction[ids]

    def evaluate(self, ids, poses, *, exact=False):
        delta = _minus(poses, self.jac_state[ids])
        distance, angle = np.linalg.norm(delta[:, :2], axis=1), np.abs(delta[:, 2])
        changed = np.any(poses != self.jac_state[ids], axis=1)
        refresh = changed if exact else (~np.isfinite(distance) | (distance > self.max_distance) |
                                         (angle > self.max_angle))
        self._refresh(ids, poses, np.flatnonzero(refresh), gradient=True)
        self.predict(ids, poses)
        branch_changed = ~refresh & np.any(self.branch[ids] != self.jac_branch[ids], axis=1)
        self._refresh(ids, poses, np.flatnonzero(branch_changed), gradient=True)
        self.branch_refresh_rows += int(branch_changed.sum())
        reused = changed & ~refresh & ~branch_changed
        self.reused_rows += int(reused.sum())
        self.max_reused_distance = max(self.max_reused_distance, float(np.max(distance[reused], initial=0.)))
        self.max_reused_angle = max(self.max_reused_angle, float(np.max(angle[reused], initial=0.)))
        return self.prediction[ids], self.derivative[ids]

    def diagnostics(self):
        return dict(exact_rows=self.jacobian_rows + self.prediction_rows, affine_rows=0,
                    exact_prediction_only_rows=self.prediction_rows, exact_jacobian_rows=self.jacobian_rows,
                    reused_jacobian_rows=self.reused_rows, branch_refresh_rows=self.branch_refresh_rows,
                    max_reused_jacobian_distance_m=self.max_reused_distance,
                    max_reused_jacobian_heading_rad=self.max_reused_angle)


@lru_cache(maxsize=200)
def _layout(n):
    pose = np.arange(3 * n).reshape(n, 3)
    row = np.broadcast_to(pose[:, :, None], (n, 3, 3))
    col = np.broadcast_to(pose[:, None, :], (n, 3, 3))
    upper_row, upper_col = row[:-1], col[1:]
    bias = np.full(3 * n, 3 * n)
    rows = np.r_[row.ravel(), upper_row.ravel(), upper_col.ravel(), pose.ravel(), bias, 3 * n]
    cols = np.r_[col.ravel(), upper_col.ravel(), upper_row.ravel(), bias, pose.ravel(), 3 * n]
    return rows, cols


@dataclass
class _Window:
    ids: np.ndarray
    z: np.ndarray
    wheel: np.ndarray
    gyro: np.ndarray
    dt: np.ndarray
    range_mask: np.ndarray
    pol_mask: np.ndarray
    anchor: np.ndarray
    height: float
    sqrt_information_dr: np.ndarray
    cache: _PolarizationCache
    config: SolverConfig

    def range(self, poses):
        return _range_rows(poses, self.z[:, 0], self.anchor, self.height, self.config.range_offset)

    def polarization_residual(self, poses):
        return self.z[self.pol_mask, 1] - self.cache.predict(self.ids[self.pol_mask], poses[self.pol_mask])

    def polarization(self, poses, *, exact=False):
        pred, jac = self.cache.evaluate(self.ids[self.pol_mask], poses[self.pol_mask], exact=exact)
        return self.z[self.pol_mask, 1] - pred, -jac


def _prior_terms(prior, poses, bias):
    current = np.r_[poses[0], bias]
    delta = current - prior.reference
    delta[2] = _wrap(delta[2])
    information, gradient = prior.information, prior.gradient
    return information, gradient + information @ delta, float(delta @ (.5 * information @ delta + gradient))


@dataclass
class _Boundary:
    reference: np.ndarray
    information: np.ndarray
    gradient: np.ndarray

def _pol_kernel(squared, delta, mu, floor):
    """Vectorized weight and objective, including the matching linear tail."""
    scale = (mu or 1.) * delta ** 2
    if mu is None:
        knee = scale * (1 / floor - 1) if floor else np.inf
        t = np.minimum(squared, knee)
        cost, weight = scale * np.log1p(t / scale), scale / (scale + t)
    else:
        knee = scale * (1 / np.sqrt(floor) - 1) if floor else np.inf
        t = np.minimum(squared, knee)
        fraction = scale / (scale + t)
        cost, weight = t * fraction, fraction ** 2
    return cost + floor * (squared - t), np.maximum(floor, weight)


def _normal(window, poses, bias, prior, *, alpha=1., mu=None, floor=0., use_pol=False, exact_pol=False):
    n = len(poses)
    r, J0, J1, Jb = _body_increment(poses, bias, window.wheel, window.gyro, window.dt)
    W = window.sqrt_information_dr
    r = (W @ r[..., None])[..., 0]
    J0, J1, Jb = W @ J0, W @ J1, W @ Jb[..., None]
    costs = float(np.sum(r * r))
    diagonal, cross_bias, gradient = np.zeros((n, 3, 3)), np.zeros((n, 3, 1)), np.zeros((n, 3, 1))
    J0t, J1t, Jbt = J0.swapaxes(1, 2), J1.swapaxes(1, 2), Jb.swapaxes(1, 2)
    diagonal[:-1] += J0t @ J0
    diagonal[1:] += J1t @ J1
    upper = J0t @ J1
    cross_bias[:-1] += J0t @ Jb
    cross_bias[1:] += J1t @ Jb
    gradient[:-1] += J0t @ r[..., None]
    gradient[1:] += J1t @ r[..., None]
    bias_info = float(np.sum(Jb ** 2))
    bias_grad = float(np.sum((Jbt @ r[..., None])))

    rn, Jr = window.range(poses)
    mask = window.range_mask
    rv = window.config.range_variance
    u = rn[mask] / np.sqrt(rv)
    mag = np.abs(u)
    delta = window.config.delta_r
    weight = delta / np.maximum(delta, mag)
    costs += float(np.sum(np.where(mag <= delta, u ** 2, 2 * delta * mag - delta ** 2)))
    row = Jr[mask]
    diagonal[mask] += (weight / rv)[:, None, None] * row[:, :, None] * row[:, None, :]
    gradient[mask, :, 0] += (weight * rn[mask] / rv)[:, None] * row
    if use_pol:
        pn, Jp = window.polarization(poses, exact=exact_pol)
        sv = alpha * window.config.s_nom
        loss, weight = _pol_kernel(pn ** 2 / sv, window.config.delta_s, mu, floor)
        costs += float(np.sum(loss))
        mask = window.pol_mask
        diagonal[mask] += (weight / sv)[:, None, None] * Jp[:, :, None] * Jp[:, None, :]
        gradient[mask, :, 0] += (weight * pn / sv)[:, None] * Jp

    ph, pg, pc = _prior_terms(prior, poses, bias)
    diagonal[0] += ph[:3, :3]
    cross_bias[0, :, 0] += ph[:3, 3]
    gradient[0, :, 0] += pg[:3]
    bias_info += ph[3, 3]
    bias_grad += pg[3]
    rows, cols = _layout(n)
    values = np.r_[diagonal.ravel(), upper.ravel(), upper.ravel(), cross_bias.ravel(), cross_bias.ravel(), bias_info]
    hessian = coo_matrix((values, (rows, cols)), shape=(3 * n + 1, 3 * n + 1)).tocsc()
    return .5 * costs + pc, hessian, np.r_[gradient.ravel(), bias_grad]


def _objective(window, poses, bias, prior, *, alpha, mu, floor):
    dr = _body_increment(poses, bias, window.wheel, window.gyro, window.dt)[0]
    dr = (window.sqrt_information_dr @ dr[..., None])[..., 0]
    r = window.range(poses)[0][window.range_mask] / np.sqrt(window.config.range_variance)
    mag, delta = np.abs(r), window.config.delta_r
    r_cost = np.sum(np.where(mag <= delta, r ** 2, 2 * delta * mag - delta ** 2))
    p = window.polarization_residual(poses)
    p_cost = np.sum(_pol_kernel(p ** 2 / (alpha * window.config.s_nom), window.config.delta_s, mu, floor)[0])
    return .5 * (np.sum(dr * dr) + r_cost + p_cost) + _prior_terms(prior, poses, bias)[2]


def _scaled_step(delta, config):
    yaw = float(np.max(np.abs(delta[2:-1:3])))
    bias = abs(delta[-1])
    yaw_clipped, bias_clipped = yaw > config.yaw_step_rad, bias > config.bias_step_rad_s
    fraction = min(1., config.yaw_step_rad / yaw if yaw_clipped else 1.,
                   config.bias_step_rad_s / bias if bias_clipped else 1.)
    return delta * fraction, yaw_clipped, bias_clipped


def _optimize(window, poses, bias, prior, *, iterations, alpha=1., gnc=False, floor=0.):
    damping = 1e-3
    schedule = (20., 10., 5., 2.5, 1.25, 1.) if gnc else (None,)
    clipped_yaw = clipped_bias = 0
    max_yaw = max_bias = 0.
    current, mu = None, object()
    for step in range(iterations):
        next_mu = schedule[min(step, len(schedule) - 1)]
        if current is None or next_mu != mu:
            current = _normal(window, poses, bias, prior, use_pol=True, alpha=alpha,
                              mu=next_mu, floor=floor, exact_pol=step == 0)
            mu = next_mu
        cost, hessian, gradient = current
        diagonal = np.maximum(hessian.diagonal(), 1.)
        direction = splu(hessian + diags(damping * diagonal), permc_spec='MMD_AT_PLUS_A').solve(-gradient)
        increment, yaw_clipped, bias_clipped = _scaled_step(direction, window.config)
        clipped_yaw += int(yaw_clipped)
        clipped_bias += int(bias_clipped)
        accepted = False
        for _ in range(3):
            trial = poses + increment[:-1].reshape(-1, 3)
            trial[:, 2] = _wrap(trial[:, 2])
            trial_bias = bias + increment[-1]
            trial_cost = _objective(window, trial, trial_bias, prior, alpha=alpha, mu=mu, floor=floor)
            if np.isfinite(trial_cost) and trial_cost <= cost:
                poses, bias, current, accepted = trial, trial_bias, None, True
                max_yaw = max(max_yaw, float(np.max(np.abs(increment[2:-1:3]))))
                max_bias = max(max_bias, float(abs(increment[-1])))
                damping = max(1e-9, damping / 3)
                break
            increment *= .5
        if not accepted:
            damping *= 10
        elif mu == schedule[-1] and (cost - trial_cost) / max(1., abs(cost)) < 1e-6:
            break
    return poses, float(bias), (step + 1, clipped_yaw, clipped_bias, max_yaw, max_bias)


def _profile_minimum(lu, nodes, bias_scale):
    """Position-profiled Range+DR information, using the heading/bias inverse block."""
    n = 3 * nodes + 1
    ids = np.r_[np.arange(2, n - 1, 3), n - 1]
    units = np.ones(len(ids))
    units[-1] = bias_scale

    def multiply(v):
        rhs = np.zeros(n)
        rhs[ids] = v / units
        return lu.solve(rhs)[ids] / units

    if len(ids) < 5:
        inv_profile = np.column_stack([multiply(v) for v in np.eye(len(ids))])
        largest = np.linalg.eigvalsh(.5 * (inv_profile + inv_profile.T))[-1]
    else:
        operator = LinearOperator((len(ids), len(ids)), matvec=multiply, dtype=float)
        largest = eigsh(operator, k=1, which='LA', return_eigenvectors=False, tol=1e-6,
                        v0=np.linspace(1., 2., len(ids)))[0]
    if not np.isfinite(largest) or largest <= 0:
        raise np.linalg.LinAlgError('invalid heading/bias profile information')
    return float(1. / largest)


def _latest_covariance(lu, nodes):
    rows = 3 * nodes + 1
    rhs = np.zeros((rows, 4))
    rhs[-4:, :] = np.eye(4)
    cov = lu.solve(rhs)[-4:, :]
    return .5 * (cov + cov.T)


def _make_window(D, lo, hi, range_used, pol_used, W, cache, config):
    spec = D['spec']
    return _Window(np.arange(lo, hi + 1), D['z'][lo:hi + 1], D['ds'][lo + 1:hi + 1],
                   D['gy'][lo + 1:hi + 1], D['dt'][lo + 1:hi + 1],
                   range_used[lo:hi + 1], pol_used[lo:hi + 1],
                   np.asarray(spec['anchor'])[:2], float(spec['anchor'][2] - spec['robot_z_m']),
                   W, cache, config)


def _inverse_cholesky(covariance):
    return np.linalg.solve(np.linalg.cholesky(covariance), np.eye(len(covariance)))


def _initial_boundary(reference, covariance):
    W = _inverse_cholesky(covariance)
    return _Boundary(np.array(reference, copy=True), W.T @ W, np.zeros(4))


def diagnose_range_dr(D, poses, bias, config, range_mask=None):
    """Use the exact production observability scale on a standalone calibration window.

    The sliced dictionary must carry z, ds, gy, dt, spec and P0. The boundary
    prior is the provided P0 at the first supplied pose and bias. The heading
    and bias information profiles out positions. One normalized bias unit is
    config.bias_scale rad/s; a normalized heading unit is one radian.
    """
    poses = np.asarray(poses, dtype=float)
    n = len(poses)
    if poses.shape != (len(D['z']), 3) or n < 1:
        raise ValueError('calibration pose path and observations must align')
    if range_mask is None:
        range_mask = np.isfinite(D['z'][:, 0])
    W = _inverse_cholesky(np.asarray(config.dr_covariance, dtype=float))
    window = _make_window(D, 0, n - 1, range_mask, np.zeros(n, dtype=bool), W, None, config)
    prior = _initial_boundary(np.r_[poses[0], bias], D['P0'])
    _, H, _ = _normal(window, poses, bias, prior)
    return _profile_minimum(splu(H, permc_spec='MMD_AT_PLUS_A'), n, config.bias_scale)


def _absorb(H, g, J, r):
    H += J.T @ J
    g += J.T @ r


def _depart(window, poses, bias, prior, first_poses, first_bias, first_pol_h, first_pol_j, *,
            use_pol, alpha, mu, floor):
    """Anchor the FEJ affine models at the marginalization state and freeze their weights."""
    ids = window.ids[:2]
    old_ref = first_poses[ids]
    bias_reference = first_bias[ids[1]]
    delta = _minus(poses[:2], old_ref).ravel()
    delta_b = bias - bias_reference
    H, g = np.zeros((7, 7)), np.zeros(7)
    h0, g0, _ = _prior_terms(prior, poses, bias)
    prior_columns = [0, 1, 2, 6]
    H[np.ix_(prior_columns, prior_columns)] = h0
    g[prior_columns] = g0
    r, left, right, j_bias = _body_increment(old_ref, bias_reference, window.wheel[:1], window.gyro[:1], window.dt[:1])
    J = np.column_stack((left[0], right[0], j_bias[0]))
    W = window.sqrt_information_dr
    _absorb(H, g, W @ J, W @ (r[0] + J @ np.r_[delta, delta_b]))
    if window.range_mask[0]:
        observed = window.z[:1, 0]
        args = observed, window.anchor, window.height, window.config.range_offset
        r0, jac = _range_rows(old_ref[:1], *args)
        rf, _ = _range_rows(poses[:1], *args)
        variance = window.config.range_variance
        huber_cutoff = window.config.delta_r
        weight = huber_cutoff / max(huber_cutoff, abs(rf[0]) / np.sqrt(variance))
        whitening = np.sqrt(weight / variance)
        vec = np.zeros((1, 7))
        vec[0, :3] = jac[0]
        _absorb(H, g, whitening * vec, whitening * (r0 + jac @ delta[:3]))
    if use_pol and window.pol_mask[0]:
        last, _ = window.cache.evaluate(ids[:1], poses[:1], exact=True)
        reading = window.z[0, 1]
        variance = alpha * window.config.s_nom
        _, weight = pol_loss(float((reading - last[0]) ** 2 / variance), window.config.delta_s,
                             kernel='cauchy' if mu is None else 'gnc_gm', mu=mu or 1., weight_floor=floor)
        whitening = np.sqrt(weight / variance)
        vec = np.zeros((1, 7))
        vec[0, :3] = -first_pol_j[ids[0]]
        residual = reading - first_pol_h[ids[:1]] + vec[:, :3] @ delta[:3]
        _absorb(H, g, whitening * vec, whitening * residual)
    schur = marginalize(H, g, np.r_[poses[:2].ravel(), bias], [0, 1, 2], heading_indices=[2, 5])
    summary = float(np.max(np.abs(schur.information - schur.information.T)))
    return _Boundary(schur.reference, schur.information, schur.gradient_at_reference), schur, summary


def _prediction(state, covariance, D, k, transition, body_covariance):
    co, si = np.cos(state[2]), np.sin(state[2])
    state, F, _ = transition(state, D['ds'][k], D['gy'][k], D['dt'][k])
    rotation = np.array([[co, -si, 0.], [si, co, 0.], [0., 0., 1.]])
    covariance = F @ covariance @ F.T
    covariance[:3, :3] += rotation @ body_covariance @ rotation.T
    return state, .5 * (covariance + covariance.T)


def replay(D, observer, transition, config, stage):
    """Run causal Joint MAP with exact nonlinear acceptance and FEJ marginalization."""
    if stage not in STAGES:
        raise ValueError(f'invalid graph stage {stage}')
    adaptive = stage != 'B1_v3'
    gnc = stage == 'B3_v3'
    variance_cap = (config.sigma_cap_sensitivity if stage == 'B2_v3_cap15' else config.sigma_cap) ** 2
    n = len(D['t'])
    if n < 1 or not np.all(D['dt'][1:] > 0):
        raise ValueError('graph inputs must have positive time increments')
    spec = D['spec']
    full_cache = _PolarizationCache(observer, spec, n, config)
    X, P = np.empty((n, 4)), np.empty((n, 4, 4))
    r_used, p_used, degenerate = (np.zeros(n, bool) for _ in range(3))
    nis, residual, posterior_residual, rho, energy = (np.full(n, np.nan) for _ in range(5))
    alpha_series, lambda_series, elapsed = np.empty(n), np.empty(n), np.empty(n)
    mad_series, variance_series = np.zeros(n), np.empty(n)
    pair_counts, lm_iterations = np.zeros(n, int), np.zeros(n, int)
    fejp, fejb, fejh, fejj = np.empty((n, 3)), np.empty(n), np.empty(n), np.empty((n, 3))
    yaw_clipped, bias_clipped = np.zeros(n, int), np.zeros(n, int)
    yaw_step, bias_step = np.empty(n), np.empty(n)
    prior_full = _initial_boundary(D['x0'], D['P0'])
    prior_anchor = _initial_boundary(D['x0'], D['P0'])
    dr_covariance = np.asarray(config.dr_covariance, dtype=float)
    W = _inverse_cholesky(dr_covariance)
    poses_full = np.empty((0, 3))
    variance = config.s_nom
    lo = 0
    marg = dict(count=0, positive_definite=0, min_eigenvalue=None, asymmetry_max_abs=0., nonfinite=0)
    gate_checks = dict(priors=0, comparisons=0, mask_differences=0, bit_differences=0,
                       backend_multipliers=[1, 2, 4], guard_statistic='absolute_residual')
    for k in range(n):
        tick = perf_counter()
        if len(poses_full) == config.window_nodes:
            previous = _make_window(D, lo, k - 1, r_used, p_used, W, full_cache, config)
            prior_full, f_info, f_asym = _depart(previous, poses_full, bias_full, prior_full, fejp, fejb, fejh, fejj,
                                                use_pol=True, alpha=variance_scale, mu=1. if gnc else None, floor=floor)
            prior_anchor, a_info, a_asym = _depart(previous, poses_full, bias_full, prior_anchor,
                                                   fejp, fejb, fejh, fejj,
                                                   use_pol=False, alpha=1., mu=None, floor=0.)
            spectra = [f_info.minimum_eigenvalue, a_info.minimum_eigenvalue]
            if marg['min_eigenvalue'] is not None:
                spectra.append(marg['min_eigenvalue'])
            marg['min_eigenvalue'] = min(spectra)
            marg['count'] += 2
            marg['positive_definite'] += int(f_info.is_positive_definite) + int(a_info.is_positive_definite)
            marg['asymmetry_max_abs'] = max(marg['asymmetry_max_abs'], f_asym, a_asym)
            poses_full, lo = poses_full[1:], lo + 1
        if k:
            x_pred, p_pred = _prediction(X[k - 1], P[k - 1], D, k, transition, dr_covariance)
        else:
            x_pred, p_pred = D['x0'], D['P0']
        pose = x_pred[:3]
        fejp[k], fejb[k] = pose, x_pred[3]
        poses_full = np.vstack((poses_full, pose))
        range_row, range_j = _range_rows(pose[None], D['z'][k:k + 1, 0], np.asarray(spec['anchor'])[:2],
                                         spec['anchor'][2] - spec['robot_z_m'], config.range_offset)
        if np.isfinite(D['z'][k, 1]):
            prediction, derivative = full_cache.evaluate(np.array([k]), poses_full[-1:], exact=True)
            fejh[k], fejj[k] = prediction[0], derivative[0]
            pol_row = (D['z'][k, 1] - fejh[k], -fejj[k])
        else:
            pol_row = (np.nan, np.zeros(3))
        args = (range_row[0], range_j[0]), pol_row
        kwargs = dict(range_limit=config.range_limit, pol_limit=config.pol_limit, j_eps=config.j_eps)
        rd, pd = frontend(*args, **kwargs)
        r_used[k], p_used[k] = rd.accepted, pd.accepted
        residual[k] = pol_row[0]
        if pd.nis is not None:
            # Keep the historical NIS trace as a diagnostic, independent of admission.
            nis[k] = pol_row[0] ** 2 / (pol_row[1] @ p_pred[:3, :3] @ pol_row[1] + config.s_nom)
            gate_checks['priors'] += 1
            for scale, kernel in ((2., 'cauchy'), (4., 'gnc_gm')):
                backend_variance = max(config.s_nom, (scale * pd.nis) ** 2) * scale
                pol_loss(float(pol_row[0] ** 2 / backend_variance), config.delta_s * scale, kernel=kernel)
                range_match, match = frontend(*args, **kwargs)
                gate_checks['comparisons'] += 1
                gate_checks['mask_differences'] += int(match.accepted != pd.accepted)
                gate_checks['mask_differences'] += int(range_match.accepted != rd.accepted)
                gate_checks['bit_differences'] += int(np.float64(pd.nis).tobytes() != np.float64(match.nis).tobytes())
        window = _make_window(D, lo, k, r_used, p_used, W, full_cache, config)
        pass1_variance = float(np.clip(variance, config.s_nom, variance_cap)) if adaptive else config.s_nom
        poses_full, bias_full, first = _optimize(
            window, poses_full, float(x_pred[3]), prior_full, alpha=pass1_variance / config.s_nom,
            iterations=config.joint_pass_iterations if adaptive else config.max_iter)
        # Profile Range+DR at the joint solution without an anchor-only optimization.
        _, h_rdr, _ = _normal(window, poses_full, bias_full, prior_anchor)
        lam = _profile_minimum(splu(h_rdr, permc_spec='MMD_AT_PLUS_A'), len(window.ids), config.bias_scale)
        is_degenerate = lam < config.lambda_threshold
        floor = config.weight_floor if gnc and is_degenerate else 0.
        alpha, variance = 1., config.s_nom
        final = (0, 0, 0, 0., 0.)
        if adaptive:
            mask = window.pol_mask
            pass1_residual = np.full(len(mask), np.nan)
            pass1_residual[mask] = window.polarization_residual(poses_full)
            mad_series[k], estimate, raw_variance = polarization_scale(
                D['pose_id'][lo:k + 1], pass1_residual, mask, nominal=config.s_nom, tau_v=config.tau_v,
                alpha_max=config.alpha_max, rho_max=config.rho_max)
            alpha, pair_counts[k] = estimate.alpha, estimate.pairs
            if estimate.rho is not None:
                rho[k], energy[k] = estimate.rho, estimate.energy
            variance = min(raw_variance, variance_cap)
            poses_full, bias_full, final = _optimize(
                window, poses_full, bias_full, prior_full, iterations=config.joint_pass_iterations,
                alpha=variance / config.s_nom, gnc=gnc, floor=floor)
        variance_scale = variance / config.s_nom
        variance_series[k] = variance
        _, H, _ = _normal(window, poses_full, bias_full, prior_full, use_pol=True, alpha=variance_scale,
                          mu=1. if gnc else None, floor=floor, exact_pol=True)
        covariance = _latest_covariance(splu(H, permc_spec='MMD_AT_PLUS_A'), len(window.ids))
        np.linalg.cholesky(covariance)
        X[k], P[k] = np.r_[poses_full[-1], bias_full], covariance
        if p_used[k]:
            pred, _ = full_cache.evaluate(np.array([k]), poses_full[-1:], exact=True)
            posterior_residual[k] = D['z'][k, 1] - pred[0]
        alpha_series[k], lambda_series[k], degenerate[k] = alpha, lam, is_degenerate
        elapsed[k], lm_iterations[k] = 1000 * (perf_counter() - tick), first[0] + final[0]
        yaw_clipped[k], bias_clipped[k] = first[1] + final[1], first[2] + final[2]
        yaw_step[k], bias_step[k] = max(first[3], final[3]), max(first[4], final[4])

    gate_checks['passed'] = gate_checks['comparisons'] > 0 and not (
        gate_checks['bit_differences'] or gate_checks['mask_differences'])
    observer_evaluations = dict(full=full_cache.diagnostics(), anchor=dict(exact_rows=0),
                                max_accepted_yaw_step_rad=float(yaw_step.max()),
                                max_accepted_bias_step_rad_s=float(bias_step.max()))
    return Replay(X, P, r_used, p_used, nis, residual, alpha_series, lambda_series, elapsed, degenerate,
                  marg, gate_checks, rho, energy, pair_counts, lm_iterations,
                  observer_evaluations, posterior_residual, mad_series, variance_series,
                  yaw_clipped, bias_clipped, yaw_step, bias_step)
