def run_s2_and_ekf_v6(stage: Path, out_dir: Path, run_stage_map: dict[str, str],
                      model_df: pd.DataFrame, zone_df: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with TemporaryDirectory(prefix="cir_v6_ekf_", dir=out_dir) as tmp_dir:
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
        cont_ekf = build_cont_ekf(common_rs)
        coeff = model_df.set_index(["calibration", "station"])
        zone = zone_df.set_index(["calibration", "model", "zone"])

        policies = {}
        kappa_ratio_map = {}
        for model in MODELS:
            kap_prim_sw = float(zone.loc[("PRIMARY", model, "near"), "kappa_s_sweep"])
            for m in METHODS:
                st26 = common_rs.ST.copy(deep=True)
                st26[COEFFICIENTS] = coeff.loc[m].loc[st26.station, COEFFICIENTS].to_numpy(float)
                st22 = merge_26_to_22_stations(st26)
                zsub = zone.loc[(m, model)].loc[list(ZONES)]
                rss = zsub["loso_s_rms"].to_numpy(float) ** 2 + zsub["sigma_p"].to_numpy(float) ** 2
                kap_m_sw = float(zsub["kappa_s_sweep"].iloc[0])
                k_ratio = (KAPPA_S_BASE * (kap_m_sw / kap_prim_sw)) if (np.isfinite(kap_m_sw) and np.isfinite(kap_prim_sw) and kap_prim_sw > 0) else KAPPA_S_BASE
                kappa_ratio_map[m, model] = k_ratio
                policies[m, model] = {
                    "geom26": common_rs.Model4(st26, model, "elev"),
                    "geom22": common_rs.Model4(st22, model, "elev"),
                    "rss": rss,
                    "kappa_s_ratio": k_ratio,
                }

        s2_rows, ekf_summ_rows, ekf_seed_rows = [], [], []
        c0_controls = {}

        for run_id, stage_run in run_stage_map.items():
            assert stage_run in common_rs.STARTS.index
            common_rs.use_run(stage_run)
            u, truth, base_x = common_rs.load_run(stage_run)
            v6_df = pd.read_csv(out_dir / f"rf_txn_{run_id}_v6.csv")
            v6_ok = v6_df.loc[v6_df["ok"].eq(True)].copy() if "ok" in v6_df.columns else v6_df.copy()
            if len(v6_ok) == len(base_x) and np.array_equal(v6_ok["txn"].to_numpy(), base_x["txn"].to_numpy()):
                obs_mat = v6_ok[[f"s_{m}" for m in METHODS]].to_numpy(float)
            else:
                v6_idx = v6_ok.drop_duplicates("txn").set_index("txn")
                obs_mat = v6_idx.reindex(base_x["txn"].to_numpy())[[f"s_{m}" for m in METHODS]].to_numpy(float)

            check_timeline(run_id,u,truth,base_x,obs_mat,v6_ok)
            # S2 Open-Loop drive residuals
            xx, yy, psi = (np.interp(base_x.t, truth.t, truth[v]) for v in ("x", "y", "yaw"))
            z_arr = common_rs.zidx(xx - common_rs.AXd)
            for i_m, m in (enumerate(METHODS) if ctrl else []):
                for model in MODELS:
                    for g_lbl, g_key in (("st22", "geom22"), ("st26", "geom26")):
                        res = obs_mat[:, i_m] - policies[m, model][g_key].hs(xx, psi)[0]
                        v_m = np.isfinite(res)
                        for j, zlbl in enumerate((*ZONES, "all")):
                            sel = v_m & (z_arr == j) if zlbl != "all" else v_m
                            paired = sel[1:] & sel[:-1]
                            rho = float(np.corrcoef(res[:-1][paired], res[1:][paired])[0, 1]) if paired.sum() > 2 else np.nan
                            rms_z = float(np.sqrt(np.mean(res[sel] ** 2))) if sel.any() else np.nan
                            kap_d = (1.0 + rho) / (1.0 - rho) if (np.isfinite(rho) and rho < 0.999) else np.nan
                            s2_rows.append({
                                "run": run_id, "stage_run": stage_run, "grid": g_lbl, "model": model,
                                "method": m, "zone": zlbl, "n_txn": int(sel.sum()),
                                "rms": rms_z,
                                "mean_res": float(np.mean(res[sel])) if sel.any() else np.nan,
                                "lag1_corr": rho,
                                "eff_corr_var": (rms_z ** 2) * kap_d if (np.isfinite(rms_z) and np.isfinite(kap_d)) else np.nan,
                            })

            # Bases (R2 + box for R13 B/C2, or upstream bases for R30)
            row_st = common_rs.STARTS.loc[stage_run]
            end_t = min(float(base_x.t.max()), float(truth.t.max()))
            if run_id in ("B", "C2"):
                r2_t0 = dict(common_rs.bases(stage_run, base_x, truth))["R2"]
                box_t0 = float(row_st.p01_mono) + BOX_OFFSET[run_id]
                lap_b = float(row_st.p01_mono) + B_LAP_BOUNDARY if run_id == "B" else None
                eval_bases = [("R2", float(r2_t0), end_t, None), ("box", float(box_t0), end_t, lap_b)]
            else:
                raw_b = list(common_rs.bases(stage_run, base_x, truth))
                eval_bases = [(bn, float(bt0), end_t, None) for bn, bt0 in raw_b if float(bt0) < end_t - 10.0]

            # C0 baseline control on PRIMARY
            assert [r[0] for r in eval_bases]==['R2','box' if run_id in ['B','C2'] else 'P01']
            if ctrl:
                b0_name, b0_t0, b0_t1, _ = eval_bases[0]
                p_pol = policies["PRIMARY", "M5"]
                per_c0, _, _, (_, _, _, ne0) = cont_ekf(
                    U=u, X=base_x.assign(s=obs_mat[:, 0]), Tr=truth, model=p_pol["geom26"],
                    arm="H2", t0=b0_t0, t1=b0_t1, rss=p_pol["rss"], rrr=common_rs.RR["elev"],
                    dyf=DYF, variant="A", kappa_s=KAPPA_S_BASE, zupt=True, s_far_off=False, cont_r=False,
                )
                c0_controls[run_id] = {
                    "basis": b0_name,
                    "C0_PRIMARY_head_med_deg": round(float(np.median(per_c0.head_rmse)), 4),
                    "C0_PRIMARY_xy_med_cm": round(float(100.0 * np.median(per_c0.xy_rmse)), 2),
                    "C0_PRIMARY_nees3": round(float(np.median(np.mean(ne0, axis=0))), 2),
                }

            rrr_c6 = KAPPA_R_SWEEP * common_rs.RR["elev"]
            for bname, t0_b, t1_b, lap in eval_bases:
                if bname!=target_basis:continue
                segs = [("full", t0_b, t1_b, False)]
                if lap is not None:
                    segs += [("lap1", t0_b, lap, True), ("lap2_partial", lap, t1_b, False)]
                for model in target_models:
                    rss_prim = policies["PRIMARY", model]["rss"]
                    for mi, m in enumerate(METHODS):
                        obs_df = base_x.assign(s=obs_mat[:, mi])
                        pol = policies[m, model]
                        reg_defs = (
                            ("C6_matched", pol["rss"], KAPPA_S_BASE),
                            ("C7_fixed",   rss_prim,   KAPPA_S_BASE),
                            ("C6_kratio",  pol["rss"], pol["kappa_s_ratio"]),
                        )
                        for reg, rss_use, kap_use in reg_defs:
                            per, _, _, (tt, h, xy, ne) = cont_ekf(
                                U=u, X=obs_df, Tr=truth, model=pol["geom22"], arm="H2",
                                t0=t0_b, t1=t1_b, rss=rss_use, rrr=rrr_c6, dyf=DYF,
                                variant="A", kappa_s=kap_use, zupt=True, s_far_off=False, cont_r=True,
                            )
                            check_seed(run_id,bname,model,m,reg,per,tt,h,xy,ne)
                            print(run_id,bname,model,m,reg,len(tt),flush=True)
                            for seg, lo, hi, excl in segs:
                                w_m = (tt >= lo) & ((tt < hi) if excl else (tt <= hi))
                                hw, xyw, new, tw = h[w_m], xy[w_m], ne[w_m], tt[w_m]
                                l60 = (tw - tw[0]) > (tw[-1] - tw[0] - 60.0)
                                h_rmse = np.sqrt(np.mean(hw ** 2, axis=0))
                                l60_rmse = np.sqrt(np.mean(hw[l60] ** 2, axis=0))
                                xy_cm = 100.0 * np.sqrt(np.mean(xyw ** 2, axis=0))
                                ne_m = np.mean(new, axis=0)
                                q25h, medh, q75h = np.percentile(h_rmse, [25, 50, 75])
                                ekf_summ_rows.append({
                                    "run": run_id, "stage_run": stage_run, "basis": bname, "segment": seg,
                                    "regime": reg, "kappa_s_used": round(float(kap_use), 4),
                                    "model": model, "method": m, "n_eval_txn": int(len(tw)),
                                    "head_rmse_med_deg": float(medh),
                                    "head_rmse_iqr_deg": float(q75h - q25h),
                                    "head_rmse_max_deg": float(np.max(h_rmse)),
                                    "head_max_abs_med_deg": float(np.median(np.max(np.abs(hw), axis=0))),
                                    "last60_rmse_med_deg": float(np.median(l60_rmse)),
                                    "n_seeds_last60_gt6": int(np.sum(l60_rmse > 6.0)),
                                    "xy_rmse_med_cm": float(np.median(xy_cm)),
                                    "xy_rmse_max_cm": float(np.max(xy_cm)),
                                    "nees3_med": float(np.median(ne_m)),
                                })
                                if seg == "full":
                                    np.testing.assert_allclose(h_rmse,per.head_rmse,rtol=0,atol=1e-11)
                                    np.testing.assert_allclose(xy_cm,100*per.xy_rmse,rtol=0,atol=1e-11)
                                    for si, sd in enumerate(per.seed.to_numpy(int)):
                                        ekf_seed_rows.append({
                                            "run": run_id, "stage_run": stage_run, "basis": bname,
                                            "regime": reg, "model": model, "method": m, "seed": int(sd),
                                            "head_rmse_deg": float(h_rmse[si]),
                                            "last60_rmse_deg": float(l60_rmse[si]),
                                            "xy_rmse_cm": float(xy_cm[si]),
                                            "nees3": float(ne_m[si]),
                                        })

        s2_df = pd.DataFrame(s2_rows)
        summ_df = pd.DataFrame(ekf_summ_rows)
        seed_df = pd.DataFrame(ekf_seed_rows)
        return {
            "c0_controls": c0_controls,
            "kappa_s_ratio_M5": {m: round(float(kappa_ratio_map[m, "M5"]), 4) for m in METHODS},
        }, s2_df, summ_df, seed_df
