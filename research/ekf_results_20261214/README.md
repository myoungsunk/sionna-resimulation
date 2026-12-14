# Table I EKF results (box start), 2026-12-14

Per-seed time series and RMSE for the Paper 1 (AWPL) Table I runs. These were exported from the original run outputs (`rvbox_<run>.pkl`), not re-run, so the numbers are the ones behind Table I.

## Settings

| Item | Value |
|---|---|
| Routes | Loop = `b_loop3_rf` (data branch `data/r30-rf-raw-20261213`), Zigzag = `C2` (data branch `data/b-c2-r13-20261211`) |
| Start | yellow box: Loop at the end of the straight entry (first x > 1.25 m), Zigzag at the first vertex |
| s model | M4, DYF off (`dyf=np.ones(3)`), 26 stations (S26) |
| s calibration | PRIMARY recal: `s_PRIMARY` per transaction, κ_s = 8.76 (`inputs/sweep_cal.pkl`, `CALS['PRIMARY']`) |
| Range | port A leg only (`pair_leg == 'A'`), elevation-dependent range model |
| Arms (paper names) | H0 = DR (odometry only), H1 = DR + range, H2 = DR + range + PRIMARY s (proposed, κ_s = 8.76). Updates per arm: `ekf_v2.py` line 39, `ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm in ('H2','H2s') else [])`; the `kappa_s=1.0` that `rvbox.py` passes to H0/H1 is unused there |
| Seeds | 10–29 (20 seeds, `ekf_meas.SEEDS`) |
| Filter code | `research/awpl_meas_ekf_bc2_20261211/` (`run_v4.py`, `ekf_v2.py`, `load.py`, `truth.py`, `model.py`, …), identical to the code used; last change to `run_v4.py` in commit `cb75fe8ff` |

Note: the docstring of `scripts/rvbox.py` still says "CURRENT" from an earlier version; the code itself uses `CALS['PRIMARY']` and `s_PRIMARY` for H2.

## Check against Table I (median over 20 seeds)

`rmse_check.csv`:

| Route | Arm | Heading RMSE (°) | Table I (°) | Position RMSE (cm) |
|---|---|---|---|---|
| Loop | H0 | 12.67 | 12.67 | 39.3 |
| Loop | H1 | 112.26 | 112.3 | 223.8 |
| Loop | H2 | 5.26 | 5.26 | 18.7 |
| Zigzag | H0 | 6.51 | 6.51 | 23.7 |
| Zigzag | H1 | 5.59 | 5.59 | 22.2 |
| Zigzag | H2 | 2.06 | 2.06 | 15.3 |

## Files

- `ekf_timeseries_Loop.csv`, `ekf_timeseries_Zigzag.csv`: one seed per route, all three arms side by side. The seed is the one whose **H2** heading RMSE is closest to the 20-seed H2 median: **Loop seed 19** (5.21°), **Zigzag seed 15** (2.06°). The same seed is used for H0 and H1, so those rows are not their own medians (see `ts_seed_*` columns in `rmse_check.csv`).
  - `t_s`: seconds from the box start.
  - `dx_gt_m`, `dy_gt_m`: ground truth in the anchor frame (dx = x_drive − 3.311 m, dy = y_drive − 0.010 m; same frame as `awpl_paper1_fixed_20261214/fig04a`).
  - `yaw_gt_deg`: ground-truth yaw.
  - `<arm>_dx_est_m`, `<arm>_dy_est_m`, `<arm>_yaw_est_deg`: EKF estimate (= truth + error).
  - `<arm>_herr_deg`: heading error (estimate − truth, wrapped), `<arm>_exy_m`: position error magnitude.
- `ekf_timeseries_<route>_allseeds.csv.gz`: all 20 seeds × 3 arms, long format (`arm, seed, t_s, ex_m, ey_m, herr_deg`). Truth at the same `t_s` is in the single-seed file.
- `rmse_per_seed.csv`: heading and position RMSE for every route × arm × seed (`ts_seed = 1` marks the exported seed).
- `rmse_check.csv`: medians, Table I values, and the exported seed's RMSE.
- `scripts/rvbox.py`, `scripts/runrv.sh`: the run that produced `rvbox_<run>.pkl` (`bash runrv.sh b_loop3_rf`, `bash runrv.sh C2`). Paths point to the original work directory; set them to your checkout (`CODE` = `research/awpl_meas_ekf_bc2_20261211`, `s_<run>.csv` = `research/awpl_r30_m4_followup_20261214/out/recal/per_run/`, route start times = `research/awpl_r30_m4_sweep_20261214/inputs/route_start_times_fd350ad.csv` and `research/awpl_meas_ekf_bc2_20261211/short_routes/route_start_times.csv`).
- `scripts/export_ts.py`: `python -I export_ts.py <dir with rvbox_*.pkl> <out dir>` writes the CSVs here.
- `inputs/sweep_cal.pkl`: the sweep calibration (CURRENT / PRIMARY / SENS) read by `rvbox.py`; summary in `research/awpl_r30_m4_followup_20261214/out/recal/sweep_cal_summary.csv`.

The `rvbox_<run>.pkl` files themselves (7.3 MB and 1.9 MB) are not included; the all-seed CSVs carry the same arrays.
