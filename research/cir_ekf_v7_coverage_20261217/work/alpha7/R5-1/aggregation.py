def _r5_agg(mat: np.ndarray) -> np.ndarray:
    M = np.round(mat, 4)
    a = np.where(rep_r5 == 0, 0.5 * (M[:, 0] + M[:, 2]), M[:, 0])
    b = np.where(rep_r5 == 1, 0.5 * (M[:, 1] + M[:, 2]), M[:, 1])
    return np.tanh((a - b) * math.log(10.0) / 20.0)

pose_to_idx: dict[int, list[int]] = {}
for i_loc, pr_i in enumerate(pr_r5):
    if pr_i >= 0: pose_to_idx.setdefault(int(pr_i), []).append(i_loc)

method_pose_s = {m: {} for m in METHODS}
method_pose_std = {m: {} for m in METHODS}
method_txn_by_pose = {m: {} for m in METHODS}
for m in METHODS:
    sv = _r5_agg(r5_dbm_map[m])
    for pr_i, idxs in pose_to_idx.items():
        v = sv[idxs]; v = v[np.isfinite(v)]
        if len(v) >= 15:
            method_pose_s[m][pr_i] = float(np.mean(v))
            method_pose_std[m][pr_i] = float(np.std(v, ddof=1))
            method_txn_by_pose[m][pr_i] = v

