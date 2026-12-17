def _drive_agg(mat: np.ndarray) -> np.ndarray:
    mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
    a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
    b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
    return np.round((a - b) / (a + b), 5)

s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
