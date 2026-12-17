def extract_6_methods_v7(x: dict, d: dict, use_idx: np.ndarray, tpl_model: dict, selfcals: dict,
                         params: dict, hw_BA_ns: float, frozen_scale: float | None = None) -> tuple[dict[str, np.ndarray], dict]:
    n_use = len(use_idx)
    c3 = np.concatenate([x["cir"], x["repeat_cir"][:, None, :]], axis=1)
    has_u = x["has_cir"][use_idx]
    fp_u = x["fp_index"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    rx_hw_u = _get_rx_hw_matrix(x, d, use_idx)
    rxp_u = d["rxpacc"][use_idx].astype(np.float64)
    rx_u = d["rx_dbm_uncorrected"][use_idx].astype(np.float64)
    corr_u = rx_corr_db_recal(rx_u, params)
    valid_p = has_u & np.isfinite(fp_u) & (rxp_u > 0)

    segs_u = np.zeros((n_use, 3, L_FFT), dtype=np.complex128)
    nvars_u = np.full((n_use, 3), np.nan, dtype=np.float64)
    for slot in range(3):
        segs_u[:, slot, :], nvars_u[:, slot] = extract_aligned_64_and_noise_batch(
            c3[use_idx, slot, :], fp_u[:, slot], valid_p[:, slot]
        )

    emp_scale = _compute_int3_scale(c3, use_idx, fp_u, valid_p, d)
    scale_use = float(frozen_scale) if (frozen_scale is not None and np.isfinite(frozen_scale)) else emp_scale

    def _e_to_unc(e_mat: np.ndarray) -> np.ndarray:
        out = np.full((n_use, 3), np.nan, dtype=np.float64)
        m = valid_p & np.isfinite(e_mat)
        out[m] = 10.0 * np.log10(np.maximum(e_mat[m] / scale_use, 1e-12) / (rxp_u[m] ** 2)) - 113.77
        return out

    dbm_prim = d["fp_primary_dbm"][use_idx].astype(np.float64) if "fp_primary_dbm" in d else (
        d["fp_dbm_uncorrected"][use_idx].astype(np.float64) + corr_u
    )

    t0 = time.time()
    e_v6_f, e_cf_f, t1_cf_f, poles_list, Y_pb_all, G_pb_all, diag_mp = batched_mp_cfar_and_poles(
        segs_u.reshape(-1, L_FFT), rx_u.reshape(-1), nvars_u.reshape(-1), tpl_model, valid_p.reshape(-1)
    )
    t_mp = time.time() - t0

    e_v6 = e_v6_f.reshape(n_use, 3)
    e_cf = e_cf_f.reshape(n_use, 3)
    t1_cf = t1_cf_f.reshape(n_use, 3)

    t0 = time.time()
    delta_BA_ns = compute_rx_hw_delta_BA_ns(rx_hw_u, rep_u, has_u)
    t_sg = time.time() - t0

    sc_v6 = apply_differential_selfcal(rx_u, selfcals["V6_ContTpl_MP"])
    sc_cf = apply_differential_selfcal(rx_u, selfcals["V7_CFAR"])

    dbm_v6 = _e_to_unc(e_v6) + corr_u - sc_v6
    dbm_cf = _e_to_unc(e_cf) + corr_u - sc_cf
    # Transaction-level port-symmetric Far RX backoff (identical to frozen v6)
    rx_A = np.where((rep_u == 0) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 0] + rx_u[:, 2]), rx_u[:, 0])
    rx_B = np.where((rep_u == 1) & np.isfinite(rx_u[:, 2]), 0.5 * (rx_u[:, 1] + rx_u[:, 2]), rx_u[:, 1])
    rx_pair = 0.5 * (rx_A + rx_B)
    w_rx_txn = 1.0 / (1.0 + np.exp(-np.clip((rx_pair - RX_BACKOFF_CENTER_DBM) / RX_BACKOFF_WIDTH_DB, -40.0, 40.0)))
    w_rx_txn = np.where(np.isfinite(w_rx_txn), w_rx_txn, 0.0)[:, None]

    dbm_v6_rxb = w_rx_txn * dbm_v6 + (1.0 - w_rx_txn) * dbm_prim
    def transfer():
        e_sg, diag_sg = apply_strong_port_guided_los_transfer(
            e_cf, t1_cf, poles_list, Y_pb_all, G_pb_all, tpl_model,
            dbm_prim, rep_u, valid_p, delta_BA_ns, hw_BA_ns
        )
        dbm_sg = _e_to_unc(e_sg) + corr_u - sc_cf

        dbm_sg_rxb = w_rx_txn * dbm_sg + (1.0 - w_rx_txn) * dbm_prim

        return dbm_sg,dbm_sg_rxb,diag_sg
    return [dbm_prim,dbm_v6,dbm_v6_rxb,dbm_cf],transfer,diag_mp,scale_use
