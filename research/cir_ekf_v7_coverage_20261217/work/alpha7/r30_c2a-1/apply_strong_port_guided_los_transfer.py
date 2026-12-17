def apply_strong_port_guided_los_transfer(
    e_cfar: np.ndarray, t1_cfar: np.ndarray, poles_list: list[np.ndarray],
    Y_pb_all: np.ndarray, G_pb_all: np.ndarray, tpl_model: dict,
    fp_prim_u: np.ndarray, rep_u: np.ndarray, valid_p: np.ndarray,
    delta_BA_ns: np.ndarray, hw_BA_ns: float,
) -> tuple[np.ndarray, dict]:
    """
    For each transaction with valid ABA/BAB rx_hw midpoint delta_BA_ns:
      1) Identify strong port p* in {0 (A), 1 (B)} from port-mean fp_primary_dbm.
      2) Transfer strong port's LoS delay tau1(p*) into weak port's frame via:
           tau1_pred(B) = tau1(A) - (delta_BA_ns - hw_BA_ns) / TS_NS   (if A is strong)
           tau1_pred(A) = tau1(B) + (delta_BA_ns - hw_BA_ns) / TS_NS   (if B is strong)
      3) Refit weak port(s) using D = [d(tau1_pred), {d(tau_m) : tau_m >= tau1_pred + 0.55}],
         with tiny multipath-only ridge (0.02) only for sub-1.2-tap MP poles.
    """
    n_use = e_cfar.shape[0]
    L = tpl_model["L"]
    k_rel = tpl_model["k_rel"]
    e_sg = e_cfar.copy()

    n_applied = n_exc = 0
    n_xpol_applied = 0
    tau_diff_list, pred_diff_list = [], []

    for i in range(n_use):
        d_ns = float(delta_BA_ns[i])
        if not np.isfinite(d_ns):
            continue
        slip_ns = d_ns - hw_BA_ns
        if abs(slip_ns) > DELTA_RX_MAX_ABS_NS:
            continue
        slip_taps = slip_ns / TS_NS

        # Port slots: A_slots and B_slots
        a_slots = [0, 2] if (rep_u[i] == 0 and valid_p[i, 2]) else [0]
        b_slots = [1, 2] if (rep_u[i] == 1 and valid_p[i, 2]) else [1]
        if not (all(valid_p[i, s] for s in a_slots) and all(valid_p[i, s] for s in b_slots)):
            continue

        fpA = float(np.nanmean([fp_prim_u[i, s] for s in a_slots]))
        fpB = float(np.nanmean([fp_prim_u[i, s] for s in b_slots]))
        if not (np.isfinite(fpA) and np.isfinite(fpB)):
            continue

        t1A = float(np.nanmean([t1_cfar[i, s] for s in a_slots]))
        t1B = float(np.nanmean([t1_cfar[i, s] for s in b_slots]))
        if abs(fpA - fpB) < 2.0 and np.isfinite(t1A) and np.isfinite(t1B):
            # Diagnostic check on balanced high-SNR pairs: compare measured (t1B - t1A) vs -slip_taps
            tau_diff_list.append(t1B - t1A)
            pred_diff_list.append(-slip_taps)

        if fpA >= fpB:
            strong_slots, weak_slots = a_slots, b_slots
            t1_strong = t1A
            t1_weak_pred = t1_strong - ALPHA * slip_taps
        else:
            strong_slots, weak_slots = b_slots, a_slots
            t1_strong = t1B
            t1_weak_pred = t1_strong + ALPHA * slip_taps

        if np.isfinite(t1_weak_pred): independent(t1_weak_pred,t1_strong,fpA,fpB,d_ns,hw_BA_ns,ALPHA)
        if not np.isfinite(t1_weak_pred) or t1_weak_pred < -2.5 or t1_weak_pred > 3.5:
            continue

        GUIDED[i]=True
        n_applied += 1
        if abs(fpA - fpB) >= 7.5:
            n_xpol_applied += 1

        for ws in weak_slots:
            gi = i * 3 + ws
            dt_k = poles_list[gi]
            mp_poles = dt_k[dt_k >= t1_weak_pred + STRONG_GUIDE_MIN_MP_GAP] if dt_k.size else np.empty(0)
            all_poles = np.r_[t1_weak_pred, mp_poles]
            G_p = G_pb_all[gi]
            Y_p = Y_pb_all[gi]
            try:
                D = G_p[:, None] * np.exp(-1j * 2.0 * np.pi * k_rel[:, None] * all_poles[None, :] / L)
                Gram = D.conj().T @ D
                g00 = float(np.real(Gram[0, 0]))
                for j in range(1, Gram.shape[0]):
                    if (all_poles[j] - t1_weak_pred) < STRONG_GUIDE_CLOSE_GAP:
                        Gram[j, j] += STRONG_GUIDE_CLOSE_RIDGE * g00
                coef = np.linalg.solve(Gram, D.conj().T @ Y_p)
                e_sg[i, ws] = float(abs(coef[0]) ** 2)
            except Exception:
                n_exc+=1

    # Empirical clock-vs-MP delay alignment verification on balanced poses
    align_audit = {"n_balanced_pairs": len(tau_diff_list)}
    if len(tau_diff_list) >= 20:
        td = np.array(tau_diff_list); pd_a = np.array(pred_diff_list)
        ok_a = (np.abs(td) < 2.0) & (np.abs(pd_a) < 2.0)
        if ok_a.sum() >= 20:
            corr = float(np.corrcoef(td[ok_a], pd_a[ok_a])[0, 1])
            slope = float(np.cov(td[ok_a], pd_a[ok_a])[0, 1] / (np.var(pd_a[ok_a]) + 1e-12))
            resid_rms = float(np.sqrt(np.mean((td[ok_a] - ALPHA * pd_a[ok_a]) ** 2)))
            raw_rms = float(np.sqrt(np.mean(td[ok_a] ** 2)))
            align_audit.update({"n_after_2tap_mask":int(ok_a.sum()),
                "corr_tauDiff_vs_negSlip": round(corr, 4),
                "slope": round(slope, 4),
                "tauDiff_rms_before_clock_taps": round(raw_rms, 4),
                "tauDiff_rms_after_clock_taps": round(resid_rms, 4),
            })

    diag = {
        "hw_BA_ns_used": round(float(hw_BA_ns), 4),
        "n_txns_guided": n_applied, "n_exception":n_exc,
        "pct_txns_guided": round(100.0 * n_applied / max(n_use, 1), 2),
        "n_xpol_null_txns_guided": n_xpol_applied,
        "clock_alignment_audit": align_audit,
    }
    return e_sg, diag
