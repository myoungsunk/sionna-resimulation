def run_s2_and_optional_ekf_v7(stage: Path, out_dir: Path, run_stage_map: dict[str, str],
                               model_df: pd.DataFrame, zone_df: pd.DataFrame, skip_ekf: bool = False):
    with TemporaryDirectory(prefix="cir_v7_proto_", dir=out_dir) as tmp_dir:
        work = Path(tmp_dir)
        code = stage / "code"
        for pkl in (stage / "work").glob("*.pkl"):
            shutil.copyfile(pkl, work / pkl.name)
        (work / "out").mkdir(exist_ok=True)
        os.environ.update(
            BC2_ROOT=str(stage / "inputs"), BC2_WORK=str(work), WORK=str(work),
            SR_ROOT=str(stage / "short_inputs"), SR_WORK=str(work), EQ5_DATA=str(stage / "eq5"),
        )
        os.environ.pop("TRUTH_DELTA", None)
        sys.path[:0] = [str(code), str(code / "rs")]
        import common_rs
        from ekf_v2 import GATE, SEEDS
        assert GATE == 10.83 and list(SEEDS) == list(range(10, 30))

        adapt(common_rs,next(iter(run_stage_map)))
        cont_ekf = None if skip_ekf else build_cont_ekf(common_rs)
        coeff = model_df.set_index(["calibration", "station"])
        zone = zone_df.set_index(["calibration", "model", "zone"])
        policies = {}
        for m in METHODS:
            st26 = common_rs.ST.copy(deep=True)
            st26[COEFFICIENTS] = coeff.loc[m].loc[st26.station, COEFFICIENTS].to_numpy(float)
            st22 = merge_26_to_22_stations(st26)
            for model in MODELS:
                zsub = zone.loc[(m, model)].loc[list(ZONES)]
                rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
                policies[m, model] = {"geom22": common_rs.Model4(st22, model, "elev"), "rss": rss}

        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        for run_id, stage_run in run_stage_map.items():
            assert stage_run in common_rs.STARTS.index
            common_rs.use_run(stage_run)
            u, truth, base_x = common_rs.load_run(stage_run)
            v7_df = pd.read_csv(out_dir / f"rf_txn_{run_id}_v7.csv")
            v7_ok = v7_df.loc[v7_df["ok"].eq(True)].copy() if "ok" in v7_df.columns else v7_df.copy()
            if len(v7_ok) == len(base_x) and np.array_equal(v7_ok["txn"].to_numpy(), base_x["txn"].to_numpy()):
                obs_mat = v7_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
            else:
                v7_idx = v7_ok.drop_duplicates("txn").set_index("txn")
                obs_mat = v7_idx.reindex(base_x["txn"].to_numpy())[[f"s_{m}" for m in METHODS]].to_numpy(float)

            check_timeline(run_id,u,truth,base_x,obs_mat,v7_ok)
            # S2 Open-Loop residuals (st22, M5) with Zone AND Cross-Pol Null slices!
            xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            z_arr = common_rs.zidx(xx - common_rs.AXd)
            s_prim_col = obs_mat[:, 0]
            is_xpol = np.abs(s_prim_col) > XPOL_NULL_S_THRESH

            slice_defs = [
                ("all", np.ones(len(z_arr), dtype=bool)),
                ("near", z_arr == 0),
                ("mid", z_arr == 1),
                ("far", z_arr == 2),
                ("xpol_null", is_xpol),
                ("balanced", ~is_xpol),
                ("far_xpol_null", (z_arr == 2) & is_xpol),
                ("near_mid_xpol_null", (z_arr < 2) & is_xpol),
            ]
            for i_m, m in enumerate(METHODS):
                res = obs_mat[:, i_m] - policies[m, "M5"]["geom22"].hs(xx, psi)[0]
                v_m = np.isfinite(res)
                for sl_lbl, sl_mask in slice_defs:
                    sel = v_m & sl_mask
                    paired = sel[1:] & sel[:-1]
                    rho = float(np.corrcoef(res[:-1][paired], res[1:][paired])[0, 1]) if paired.sum() > 2 else np.nan
                    rms_s = float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else np.nan
                    s2_rows.append({
                        "run": run_id, "method": m, "slice": sl_lbl, "n_txn": int(sel.sum()),
                        "rms": rms_s,
                        "mean_res": float(np.mean(res[sel])) if sel.any() else np.nan,
                        "lag1_corr": rho,
                    })

            validate_s2(s2_rows)
            if skip_ekf:
                continue

            # Fixed C7_fixed & C6_matched EKF (R2, M5)
            end_t = min(float(base_x.t.max()), float(truth.t.max()))
            r2_t0 = float(dict(common_rs.bases(stage_run, base_x, truth))["R2"])
            rrr_c6 = KAPPA_R_SWEEP * common_rs.RR["elev"]
            rss_prim = policies["PRIMARY", "M5"]["rss"]
            for mi, m in enumerate(METHODS):
                obs_df = base_x.assign(s=obs_mat[:, mi])
                pol = policies[m, "M5"]
                for reg, rss_use in (("C7_fixed", rss_prim), ("C6_matched", pol["rss"])):
                    per, _, _, (tt, h, xy, ne) = cont_ekf(
                        U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2",
                        t0=r2_t0, t1=end_t, rss=rss_use, rrr=rrr_c6, dyf=DYF,
                        variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=True,
                    )
                    check(run_id,m,reg,per,tt,h,xy,ne)
                    l60 = (tt - tt[0]) > (tt[-1] - tt[0] - 60.0)
                    h_rmse = np.sqrt(np.mean(h ** 2, axis=0))
                    l60_rmse = np.sqrt(np.mean(h[l60] ** 2, axis=0))
                    xy_cm = 100.0 * np.sqrt(np.mean(xy ** 2, axis=0))
                    ne_m = np.mean(ne, axis=0)
                    ekf_summ_rows.append({
                        "run": run_id, "basis": "R2", "regime": reg, "model": "M5", "method": m,
                        "head_rmse_med_deg": float(np.median(h_rmse)),
                        "head_rmse_max_deg": float(np.max(h_rmse)),
                        "last60_rmse_med_deg": float(np.median(l60_rmse)),
                        "n_seeds_last60_gt6": int(np.sum(l60_rmse > 6.0)),
                        "xy_rmse_med_cm": float(np.median(xy_cm)),
                        "nees3_med": float(np.median(ne_m)),
                    })
                    for si, sd in enumerate(per.seed.to_numpy(int)):
                        ekf_seed_rows.append({
                            "run": run_id, "basis": "R2", "regime": reg, "model": "M5", "method": m,
                            "seed": int(sd), "head_rmse_deg": float(h_rmse[si]),
                            "xy_rmse_cm": float(xy_cm[si]), "nees3": float(ne_m[si]), "last60_rmse_deg":float(l60_rmse[si]),
                        })

        return pd.DataFrame(s2_rows), pd.DataFrame(ekf_summ_rows), pd.DataFrame(ekf_seed_rows)
