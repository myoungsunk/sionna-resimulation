def batched_mp_cfar_and_poles(segs: np.ndarray, rx_vals: np.ndarray, nvar_vals: np.ndarray,
                              tpl_model: dict, valid_mask: np.ndarray,
                              cfar_gamma: float = CFAR_GAMMA, reg: float = REG_WIENER,
                              sv_rel: float = 0.12, m_max: int = 4, batch_size: int = 2048):
    """
    Runs Continuous-Template Joint FB-MP once per probe and returns:
      - e_v6   [M]: Exact V6_ContTpl_MP energy (0.25*max earliest pole)
      - e_cfar [M]: V7_CFAR_Only energy (calibrated GLRT T_m >= cfar_gamma earliest pole)
      - t1_cfar [M]: Selected CFAR LoS delay (taps)
      - poles_list (list of np.ndarray): All merged poles per probe (for Strong-Port Transfer)
      - Y_pb_all [M, K], G_pb_all [M, K]: Passband spectra (for weak-port LS refit)
    """
    M_tot, L = segs.shape
    pre = tpl_model["pre"]
    pb_idx, k_rel, h_idx = tpl_model["pb_idx"], tpl_model["k_rel"], tpl_model["h_idx"]
    K = len(pb_idx)

    e_v6 = np.full(M_tot, np.nan, dtype=np.float64)
    e_cfar = np.full(M_tot, np.nan, dtype=np.float64)
    t1_cfar = np.full(M_tot, np.nan, dtype=np.float64)
    poles_list: list[np.ndarray] = [np.empty(0, dtype=np.float64) for _ in range(M_tot)]
    Y_pb_all = np.zeros((M_tot, K), dtype=np.complex128)
    G_pb_all = np.zeros((M_tot, K), dtype=np.complex128)

    n_cfar_rescued = 0  # cases where CFAR picked an EARLIER pole than 0.25*max!
    n_total_ok = n_exc = n_empty = 0

    idx_v = np.where(valid_mask)[0]
    for s0 in range(0, len(idx_v), batch_size):
        chunk = idx_v[s0:s0 + batch_size]
        B = len(chunk)
        seg_c = segs[chunk]
        seg_w = np.zeros((B, L), dtype=np.complex128)
        seg_w[:, pre - 4:pre + 28] = seg_c[:, pre - 4:pre + 28]
        Y_pb = np.fft.fftshift(np.fft.fft(seg_w, axis=1), axes=1)[:, pb_idx]
        G_pb = interp_continuous_G_pb(rx_vals[chunk], tpl_model)
        Y_pb_all[chunk] = Y_pb
        G_pb_all[chunk] = G_pb

        g_max2 = np.max(np.abs(G_pb) ** 2, axis=1, keepdims=True)
        H_hat = Y_pb * np.conj(G_pb) / (np.abs(G_pb) ** 2 + reg * g_max2)
        Yh = H_hat[:, h_idx]
        Yfb = np.concatenate([Yh, np.conj(Yh[:, ::-1, ::-1])], axis=1)
        _, sv_b, vh_b = np.linalg.svd(Yfb, full_matrices=False)
        M_arr = np.clip(np.sum(sv_b > sv_rel * sv_b[:, 0:1], axis=1), 1, m_max)
        e_fb = np.sum(np.abs(seg_c[:, T3_SLICE]) ** 2, axis=1)

        for bi in range(B):
            gi = chunk[bi]
            try:
                Mk = int(M_arr[bi])
                W = vh_b[bi, :Mk, :].T
                z = np.linalg.eigvals(np.linalg.pinv(W[:-1, :]) @ W[1:, :])
                dt = (-np.angle(z) / (2.0 * np.pi)) * L
                keep = (np.abs(z) > 0.72) & (np.abs(z) < 1.38) & (dt >= -2.5) & (dt <= 24.0)
                if not np.any(keep):
                    n_empty+=1
                    e_v6[gi] = e_cfar[gi] = float(e_fb[bi])
                    t1_cfar[gi] = 0.0
                    continue
                dt_k = np.sort(dt[keep])
                merged = [dt_k[0]]
                for dk in dt_k[1:]:
                    if dk - merged[-1] >= POLE_MERGE_GAP:
                        merged.append(dk)
                dt_k = np.array(merged)
                poles_list[gi] = dt_k

                D = G_pb[bi][:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * dt_k[None, :] / L)
                coef, _, _, _ = np.linalg.lstsq(D, Y_pb[bi], rcond=None)
                amp = np.abs(coef)

                # --- V6_ContTpl_MP exact selection (0.25*max) ---
                sig_v6 = np.where((amp >= 0.25 * amp.max()) & (dt_k >= CFAR_TAU_MIN))[0]
                i0_v6 = int(sig_v6[0]) if len(sig_v6) else int(np.argmin(np.abs(dt_k)))
                e_v6[gi] = float(amp[i0_v6] ** 2)

                # --- V7_CFAR_Only selection (calibrated GLRT noise floor) ---
                nv = float(nvar_vals[gi])
                if np.isfinite(nv) and nv > 0.0:
                    gram = D.conj().T @ D
                    diag_inv = np.maximum(np.real(np.diag(np.linalg.pinv(gram))), 1e-18)
                    T_stat = (amp ** 2) / (float(L) * nv * diag_inv)
                    sig_cf = np.where((T_stat >= cfar_gamma) & (dt_k >= CFAR_TAU_MIN))[0]
                else:
                    sig_cf = sig_v6
                i0_cf = int(sig_cf[0]) if len(sig_cf) else i0_v6
                e_cfar[gi] = float(amp[i0_cf] ** 2)
                t1_cfar[gi] = float(dt_k[i0_cf])

                n_total_ok += 1
                if i0_cf < i0_v6:
                    n_cfar_rescued += 1
            except Exception:
                n_exc+=1
                e_v6[gi] = e_cfar[gi] = float(e_fb[bi])
                t1_cfar[gi] = 0.0

    diag = {
        "n_ok": n_total_ok, "n_exception":n_exc, "n_empty":n_empty,
        "cfar_rescued_earlier_pct": round(100.0 * n_cfar_rescued / max(n_total_ok, 1), 2),
    }
    return e_v6, e_cfar, t1_cfar, poles_list, Y_pb_all, G_pb_all, diag
