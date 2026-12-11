"""Schur boundary priors and covariance extraction for the local MAP solver."""

from dataclasses import dataclass

import numpy as np


def _symmetric(information):
    matrix = np.asarray(information, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not matrix.size:
        raise ValueError('information must be a nonempty square matrix')
    if not np.isfinite(matrix).all():
        raise ValueError('information must be finite')
    scale = np.max(np.abs(matrix))
    if np.max(np.abs(matrix - matrix.T)) > 64 * np.finfo(float).eps * scale:
        raise ValueError('information must be symmetric')
    return 0.5 * matrix + 0.5 * matrix.T


def _indices(values, size, *, allow_empty=False):
    indices = np.asarray(tuple(values))
    if indices.size == 0 and allow_empty:
        return np.empty(0, dtype=int)
    if (indices.ndim != 1 or not indices.size or indices.dtype.kind not in 'iu'
            or np.any(indices < 0) or np.any(indices >= size)
            or len(np.unique(indices)) != len(indices)):
        raise ValueError('indices must be distinct integers within the state')
    return indices


def _solve_spd(matrix, rhs):
    root = np.linalg.cholesky(matrix)
    return np.linalg.solve(root.T, np.linalg.solve(root, rhs))


@dataclass(frozen=True)
class FEJPrior:
    """Frozen quadratic in retained coordinates, with local heading indices.

    The caller maps retained_indices to the live window columns after a slide.
    The prior's Hessian and reference gradient remain fixed across iterations.
    """

    retained_indices: tuple[int, ...]
    heading_indices: tuple[int, ...]
    reference: np.ndarray
    information: np.ndarray
    gradient_at_reference: np.ndarray
    minimum_eigenvalue: float
    is_positive_definite: bool

    def normal_equations(self, retained_state):
        """Return H and the current gradient H @ wrapped_delta + g_ref."""
        state = np.asarray(retained_state, dtype=float)
        if state.shape != self.reference.shape or not np.isfinite(state).all():
            raise ValueError('retained state must be finite and match the prior')
        delta = state - self.reference
        headings = list(self.heading_indices)
        angles = (delta[headings] + np.pi) % (2 * np.pi) - np.pi
        delta[headings] = np.where(angles == -np.pi, np.pi, angles)
        return self.information, self.gradient_at_reference + self.information @ delta


def marginalize(information, gradient, reference, eliminate, *, heading_indices=()):
    """Eliminate coordinates from the quadratic with H @ delta + g = 0.

    Supply the undamped normal equations of the previous prior and factors
    incident to the departing node. Linearize these factors at reference and
    freeze their weights there. Retained-only live factors stay in the graph
    and must be excluded here so their information is counted once.

    heading_indices uses the input state columns. A rank-deficient resulting
    prior is returned as-is with is_positive_definite=False. A singular
    eliminated block or significantly indefinite prior raises LinAlgError.
    """
    H = _symmetric(information)
    size = len(H)
    g, x = np.asarray(gradient, dtype=float), np.asarray(reference, dtype=float)
    if g.shape != (size,) or x.shape != (size,) or not np.isfinite([g, x]).all():
        raise ValueError('gradient and reference must be finite vectors of the same state size')
    dropped = _indices(eliminate, size)
    headings = _indices(heading_indices, size, allow_empty=True)
    retained = np.setdiff1d(np.arange(size), dropped)
    if not retained.size:
        raise ValueError('the prior must retain at least one coordinate')

    cross = H[np.ix_(dropped, retained)]
    solved = _solve_spd(H[np.ix_(dropped, dropped)], np.column_stack((cross, g[dropped])))
    removed = cross.T @ solved[:, :-1]
    original = H[np.ix_(retained, retained)]
    prior_H = original - removed
    prior_H = 0.5 * prior_H + 0.5 * prior_H.T
    prior_g = g[retained] - cross.T @ solved[:, -1]
    if not np.isfinite(prior_H).all() or not np.isfinite(prior_g).all():
        raise ValueError('resulting marginal prior must be finite')
    minimum = float(np.linalg.eigvalsh(prior_H)[0])
    scale = max(np.max(np.abs(original)), np.max(np.abs(removed)))
    tolerance = 64 * np.finfo(float).eps * scale
    if minimum < -tolerance:
        raise np.linalg.LinAlgError('Schur prior has negative information')
    prior_x = x[retained]
    for array in (prior_H, prior_g, prior_x):
        array.setflags(write=False)
    local_headings = tuple(i for i, index in enumerate(retained) if index in headings)
    return FEJPrior(tuple(map(int, retained)), local_headings, prior_x, prior_H, prior_g,
                    minimum, bool(minimum > tolerance))


def covariance_block(information, indices):
    """Extract an ordered block of the inverse of the undamped SPD Hessian."""
    H = _symmetric(information)
    columns = _indices(indices, len(H))
    rhs = np.zeros((len(H), len(columns)))
    rhs[columns, np.arange(len(columns))] = 1.0
    block = _solve_spd(H, rhs)[columns]
    return 0.5 * block + 0.5 * block.T
