def export_drive_v7_csv(run_id: str, x: dict, d: dict, tpl_model: dict, selfcals: dict,
                        params: dict, hw_BA_ns: float, frozen_scale: float,
                        base_csv: Path | None, out_dir: Path) -> dict:
    use_idx = np.where(d["primary_used"].astype(bool))[0]
    has_u = x["has_cir"][use_idx]
    rep_u = x["repeat_port"][use_idx].astype(np.int64)
    txn_u = x["txn"][use_idx].astype(np.int64)
    beg_u = x["begin_us"][use_idx].astype(np.int64)
    s_prim_ref = d["s_PRIMARY"][use_idx].astype(np.float64)

    dbm_map, ext_stats = extract_6_methods_v7(x, d, use_idx, tpl_model, selfcals, params, hw_BA_ns, frozen_scale=frozen_scale)

    def _drive_agg(mat: np.ndarray) -> np.ndarray:
        mw = np.where(has_u & np.isfinite(mat), np.power(10.0, mat / 10.0), np.nan)
        a = np.where((rep_u == 0) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 0] + mw[:, 2]), mw[:, 0])
        b = np.where((rep_u == 1) & np.isfinite(mw[:, 2]), 0.5 * (mw[:, 1] + mw[:, 2]), mw[:, 1])
        return np.round((a - b) / (a + b), 5)

    s_vecs = {m: _drive_agg(dbm_map[m]) for m in METHODS}
    prim_err = float(np.nanmax(np.abs(s_vecs["PRIMARY"] - s_prim_ref))) if len(use_idx) else None

    out_csv_path = out_dir / f"rf_txn_{run_id}_v7.csv"
    if base_csv is not None and base_csv.is_file():
        base_df = pd.read_csv(base_csv)
        out_df = base_df.iloc[:, :min(BASE_DRIVE_COLS_N, len(base_df.columns))].copy()
        key_to_row = {(int(r.txn), int(r.begin_us)): idx for idx, r in enumerate(out_df.itertuples(index=False)) if pd.notna(r.begin_us)}
        common_v = np.ones(len(use_idx), dtype=bool)
        for m in METHODS:
            common_v &= np.isfinite(s_vecs[m]) & (np.abs(s_vecs[m]) <= 1.0)
        for m in METHODS:
            out_df[f"s_{m}"] = np.nan
        out_df["s_common_valid"] = False
        for i_loc in range(len(use_idx)):
            bi = key_to_row.get((int(txn_u[i_loc]), int(beg_u[i_loc])), -1)
            if bi < 0 or not common_v[i_loc]: continue
            if "ok" in out_df.columns and str(out_df.at[bi, "ok"]).lower() != "true": continue
            for m in METHODS:
                out_df.at[bi, f"s_{m}"] = float(s_vecs[m][i_loc])
            out_df.at[bi, "s_common_valid"] = True
        n_joined = int(out_df["s_common_valid"].sum())
        import csv
        assert n_joined==len(use_idx) and prim_err<2e-6
        with base_csv.open(encoding='utf-8-sig',newline='') as fr,out_csv_path.open('w',encoding='utf8',newline='') as fw:
            reader=csv.reader(fr);wr=csv.writer(fw,lineterminator='\n')
            assert next(reader)==base_df.columns.tolist() and len(base_df.columns)==BASE_DRIVE_COLS_N
            wr.writerow(out_df.columns)
            for orig,extra in zip(reader,out_df.iloc[:,BASE_DRIVE_COLS_N:].itertuples(index=False,name=None),strict=True):
                wr.writerow(orig+['' if pd.isna(val) else val for val in extra])
    else:
        stand = pd.DataFrame({"txn": txn_u, "begin_us": beg_u, **{f"s_{m}": s_vecs[m] for m in METHODS}})
        stand["s_common_valid"] = np.all([np.isfinite(s_vecs[m]) for m in METHODS], axis=0)
        n_joined = int(stand["s_common_valid"].sum())
        stand.to_csv(out_csv_path, index=False)

    return {
        "out_csv": str(out_csv_path),
        "extraction": {**ext_stats, "primary_txn_repro_max_err": prim_err, "common_valid_rows": n_joined},
    }
