def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cir-dir", type=Path, required=True, help="Folder with absorber_03.npz, R5_sweep.npz, C2.npz")
    ap.add_argument("--diag-dir", type=Path, required=True, help="Folder extracted from CIR_diagnostics.zip")
    ap.add_argument("--b-cir-dir", type=Path, default=None, help="Optional folder containing B.npz and B_diag.npz")
    ap.add_argument("--r30-rfb5-root", type=Path, default=None, help="Optional R30_drive folder or CIR_RAW_R5_SWEEP_R30_DRIVE_20261214.zip")
    ap.add_argument("--r30-npz-dir", type=Path, default=None, help="Optional folder containing pre-converted r30_*.npz")
    ap.add_argument("--r30-csv-dir", type=Path, default=None, help="Optional folder containing R30 baseline rf_txn_*.csv")
    ap.add_argument("--manifest", type=Path, default=None, help="Optional JSON mapping per run: stage_run, base_csv")
    ap.add_argument("--stage", type=Path, default=None, help="Upstream baseline stage directory")
    ap.add_argument("--eq5-archive", type=Path, default=None, help="Optional AWPL_Station_Sweep_Measurement_RT_FFD_20261209.zip")
    ap.add_argument("--skip-ekf", action="store_true", help="Run fast open-loop R5 + S2 null/Far prototype only")
    ap.add_argument("--out-dir", type=Path, default=Path("./cir_v7_proto_out"))
    args = ap.parse_args()

    t_start = time.time()
    cir_dir = args.cir_dir.resolve()
    diag_dir = args.diag_dir.resolve()
    b_cir_dir = args.b_cir_dir.resolve() if args.b_cir_dir else None
    stage = args.stage.resolve() if args.stage else None
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    params = load_rx_params(diag_dir)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest else {}

    # 1. Bench absorber_03 continuous templates & differential self-cal
    print("[1/5] Building continuous templates & bench self-cal on absorber_03...")
    x_abs = load_pair(cir_dir / "absorber_03.npz")
    d_abs = align_diag_by_frame_id(x_abs, load_diag("absorber_03", len(x_abs["frame_id"]), [diag_dir]))
    tpl_model = build_continuous_absorber_templates(x_abs, d_abs)
    selfcals, bench_rep = fit_bench_selfcals_v7(x_abs, d_abs, tpl_model, params)

    # 2. Estimate hardware port delay offset hw_BA SOLELY from stationary R5_sweep Near balanced poses
    print("[2/5] Estimating December hardware delay hw_BA & extracting 6 v7 methods on R5_sweep...")
    x_r5 = load_pair(cir_dir / "R5_sweep.npz")
    d_r5 = align_diag_by_frame_id(x_r5, load_diag("R5_sweep", len(x_r5["frame_id"]), [diag_dir]))
    pose_df = pd.read_csv(diag_dir / "R5_pose_PRIMARY.csv")
    hw_info = estimate_r5_hardware_delay_offset_ns(x_r5, d_r5, pose_df, params)
    hwcheck(x_r5,d_r5,np.flatnonzero(d_r5["primary_used"]))
    assert hw_info["n_used"]>=50
    hw_BA_ns = float(hw_info["hw_BA_ns"])
    print(f"      R5 Near-balanced hw_BA = {hw_BA_ns:+.4f} ns (n={hw_info['n_used']}, ABA={hw_info['hw_BA_ABA_med_ns']}, BAB={hw_info['hw_BA_BAB_med_ns']})")

    use_r5 = np.where(d_r5["primary_used"].astype(bool))[0]
    rep_r5 = x_r5["repeat_port"][use_r5].astype(np.int64)
    pr_r5 = d_r5["primary_pose_row"][use_r5].astype(np.int64)
    r5_dbm_map, r5_ext_stats = extract_6_methods_v7(x_r5, d_r5, use_r5, tpl_model, selfcals, params, hw_BA_ns, frozen_scale=None)
    frozen_r5_scale = float(r5_ext_stats["scale_used"])
    print(f"      R5 Clock Alignment Audit: {r5_ext_stats['diag_strong_guide']['clock_alignment_audit']}")
    print(f"      R5 CFAR rescued earlier pole: {r5_ext_stats['diag_mp_cfar']['cfar_rescued_earlier_pct']}%")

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

    assert len(use_r5)==26090 and all(len(method_pose_s[m])==895 for m in METHODS)
    import pickle
    with (out_dir/'frozen.pkl').open('wb') as f:pickle.dump((tpl_model,selfcals,params,hw_BA_ns,frozen_r5_scale),f)
    used=pose_df.loc[pose_df.eligible_recal].copy()
    for m in METHODS:used['est_'+m]=used.pose_row.map(method_pose_s[m])
    used.to_csv(out_dir/'poses.csv',index=False)
    model_df, zone_df, null_far_df, r5_summary = fit_26_stations_and_null_far_loso(
        pose_df, method_pose_s, method_pose_std, method_txn_by_pose, stage, args.eq5_archive
    )
    model_df.to_csv(out_dir / "station_model_v7.csv", index=False)
    zone_df.to_csv(out_dir / "zone_table_v7.csv", index=False)
    null_far_df.to_csv(out_dir / "02_v7_r5_null_far_breakdown.csv", index=False)

    # 3. Extract R13 (B, C2) and R30 (6 drives)
    drive_reports, run_stage_map = {}, {}
    for run_id in ():
        npz_p = find_file(f"{run_id}.npz", [cir_dir, b_cir_dir, diag_dir])
        if npz_p is None: continue
        x_d = load_pair(npz_p)
        d_d = align_diag_by_frame_id(x_d, load_diag(run_id, len(x_d["frame_id"]), [diag_dir, b_cir_dir, cir_dir]))
        base_csv = find_base_txn_csv(run_id, run_id, stage, None, manifest.get(run_id))
        print(f"[3/5] Extracting 6 v7 methods on R13 '{run_id}'...")
        drive_reports[run_id] = export_drive_v7_csv(run_id, x_d, d_d, tpl_model, selfcals, params, hw_BA_ns, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = manifest.get(run_id, {}).get("stage_run", run_id)

    rfb5_map = discover_r30_rfb5_pieces(args.r30_rfb5_root.resolve()) if args.r30_rfb5_root else {}
    r30_runs = list(rfb5_map.keys())
    if not r30_runs and args.r30_npz_dir:
        r30_runs = sorted(p.stem.replace("_rf", "") for p in args.r30_npz_dir.resolve().glob("r30_*.npz") if not p.stem.endswith("_diag"))

    for run_id in r30_runs:
        mentry = manifest.get(run_id, {})
        x_r, d_r = None, None
        if args.r30_npz_dir:
            npz_p = next((p for p in (args.r30_npz_dir.resolve() / f"{run_id}.npz", args.r30_npz_dir.resolve() / f"{run_id}_rf.npz") if p.is_file()), None)
            if npz_p:
                x_r = load_pair(npz_p)
                d_r = align_diag_by_frame_id(x_r, load_diag(run_id, len(x_r["frame_id"]), [args.r30_npz_dir.resolve(), diag_dir]))
        if x_r is None and run_id in rfb5_map:
            blobs = _read_rfb5_bytes(args.r30_rfb5_root.resolve(), rfb5_map[run_id])
            x_r, d_r = load_drive_from_rfb5(run_id, blobs, params)
        if x_r is None: continue
        stage_run = mentry.get("stage_run", run_id.replace("r30_", "") + "_rf")
        base_csv = find_base_txn_csv(run_id, stage_run, stage, args.r30_csv_dir.resolve() if args.r30_csv_dir else None, mentry)
        print(f"[3/5] Extracting 6 v7 methods on R30 '{run_id}'...")
        drive_reports[run_id] = export_drive_v7_csv(run_id, x_r, d_r, tpl_model, selfcals, params, hw_BA_ns, frozen_r5_scale, base_csv, out_dir)
        run_stage_map[run_id] = stage_run

    # 4. S2 Residual Breakdown (Cross-Pol Null & Far) + Optional EKF
    s2_summary = {}
    if stage is not None and run_stage_map:
        print(f"[4/5] Running S2 Cross-Pol Null / Far breakdown {'(skipping EKF)' if args.skip_ekf else '+ C7_fixed/C6_matched EKF'}...")
        s2_df, ekf_summ_df, ekf_seed_df = run_s2_and_optional_ekf_v7(stage, out_dir, run_stage_map, model_df, zone_df, skip_ekf=args.skip_ekf)
        if len(s2_df):
            s2_df.to_csv(out_dir / "03_v7_drive_residuals_S2_null_far.csv", index=False)
            for sl in ("all", "near", "mid", "far", "xpol_null", "far_xpol_null", "near_mid_xpol_null"):
                ps = s2_df[s2_df["slice"] == sl].pivot(index="run", columns="method", values="rms")
                if "PRIMARY" in ps.columns and "V6_ContTpl_RXBackoff" in ps.columns:
                    s2_summary[sl] = {
                        m: {
                            "mean_pct_vs_PRIMARY": round(float(((ps[m] / ps["PRIMARY"] - 1.0) * 100.0).mean()), 2),
                            "mean_pct_vs_V6_RXBackoff": round(float(((ps[m] / ps["V6_ContTpl_RXBackoff"] - 1.0) * 100.0).mean()), 2),
                        }
                        for m in METHODS
                    }
        if len(ekf_summ_df):
            ekf_summ_df.to_csv(out_dir / "04_v7_ekf_summary.csv", index=False)
        if len(ekf_seed_df):
            ekf_seed_df.to_csv(out_dir / "05_v7_ekf_per_seed.csv", index=False)
    else:
        print("[4/5] Skipping S2/EKF (--stage omitted).")

    print("[5/5] Saving v7 prototype report...")
    report = {
        "total_elapsed_s": round(time.time() - t_start, 2),
        "methods": list(METHODS),
        "hyperparameters": {
            "cfar_gamma": CFAR_GAMMA, "strong_guide_min_mp_gap": STRONG_GUIDE_MIN_MP_GAP,
            "strong_guide_close_ridge": STRONG_GUIDE_CLOSE_RIDGE,
            "rx_backoff_center_width_dbm": [RX_BACKOFF_CENTER_DBM, RX_BACKOFF_WIDTH_DB],
            "xpol_null_s_thresh": XPOL_NULL_S_THRESH, "frozen_r5_scale": frozen_r5_scale,
        },
        "bench_absorber": bench_rep,
        "r5_hardware_delay_hw_BA": hw_info,
        "r5_extraction": r5_ext_stats,
        "r5_26station_models": r5_summary,
        "drives": drive_reports,
        "s2_pooled_null_far_summary": s2_summary,
    }
    (out_dir / "01_v7_polarimetric_proto_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Done in {report['total_elapsed_s']} s! Upload these files in {out_dir}:")
    for p in sorted(out_dir.glob("*")):
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KB)")
