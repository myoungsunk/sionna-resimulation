# Paper 1 (AWPL) figures and tables, 2026-12-14

All numbers come from the CSVs in `sources/`. The suffix of each file name is the commit of
`myoungsunk/sionna-resimulation` it was copied from. Regenerate everything with

    python3 make_figs.py sources out

`out/check_numbers.txt` recomputes every number of the 12/11 interim PDF from these CSVs.

## Origin CSV format
One header line, no comment lines, UTF-8, wide (one column = one series). Units are in the column name
(`_deg`, `_m`, `_cm`, `_s`); `s`, `eta`, `s0` are dimensionless. Import in Origin with
File > Import > CSV and set the first line as Long Name.
The PNG (600 dpi), PDF and SVG next to each CSV show the intended IEEE look:
single column 3.5 in, Times-metric serif 8 pt, inward ticks on all sides, grey = DR, red = proposed (H2), dashed = 30 deg initial error.

## Figure numbering (manuscript version 3 numbering)
Fig. 1 (system concept) and Fig. 2 (geometry) are drawn by hand; there is no data for them here.

| Folder | Manuscript place | What it shows | Source |
|---|---|---|---|
| fig03_s_vs_heading | Fig. 3, Sec. II | s vs robot heading at the station directly below the anchor (d = 0 m, station p012/P001). Curves: ideal (3) with rho = 1, psi_a = 0 deg; practical (4) with the eq. (5) parameters fitted to the measured sweep (eta 0.798, psi0 7.7 deg, s0 -0.037) and to the ray tracing sweep (eta 0.978, psi0 -0.2 deg). Points: measured and ray tracing s at each sweep heading. | station_sweep_points, station_fits (a5b3b7e) |
| fig04_params_vs_offset | Fig. 4, Sec. II | eta and psi0 vs horizontal offset d (ray tracing): closed form (5) LoS, fit of (4) LoS, fit all paths first path, fit all paths total power. Measured fit is also in the CSV (not plotted). theta = atan(abs(d) / 1.568 m). | closed_vs_fit_vs_meas_by_distance (256373d) |
| fig05_tracks | new, Sec. IV setup | Corridor plan (map frame) with tracks B and C2, anchor and sweep stations. | rf_points_B / rf_points_C2 (b2438d9), station_positions (a5b3b7e) |
| fig06_heading_rmse_bar | new, Sec. IV (PDF p.1 Fig. 1) | Heading RMSE, H0 / H1 / H2, (a) ray tracing (b) measured. H1 on track B is clipped at 12 deg and labelled (dagger: all 20 seeds take the mirror solution). | table2 below |
| fig07_heading_err_vs_time | new, Sec. IV (PDF p.2 Fig. 2) | Median (20 seeds) absolute heading error vs time, DR and dual-LP + range, initial error 0 and 30 deg; (a) C2 (b) B. | exp_series_median_abs_heading_err (046f949) |
| figS1_init_heading_recovery | optional | Last-60 s heading RMSE vs initial heading error 0/10/30/90 deg, with seeds within 10 deg. | exp1_init_heading (bb29c83) |
| figS2_heading_bound | optional | Per-packet heading bound vs horizontal distance: dual-LP, tag PDoA, two tags (0.1 m position error). | HEADING_BOUND_PER_PACKET (91bda81) |
| table1_zones | Table I | Three incidence-angle zones: LOSO rms of s and R_ss (M4 station model, M5 closed form), range LOSO rms with the elevation bias model. | zone_table (f2294ba), range_geometry_v4 (cb75fe8) |
| table2_heading_rmse | new table, Sec. IV (PDF p.1 Table 1) | Heading and xy RMSE of H0/H1/H2, ray tracing and measured, and the reduction in %. | SWBC_EKF_SUMMARY cond B0 (cee5b45), ekf_v2_summary H0 (6fdf9f1), ekf_v4_summary rbias = elev, full drive (cb75fe8) |
| table3_comparisons | new table (PDF p.2 Table 2) | Unknown initial heading, ZUPT, per-packet bound, low-cost IMU. | exp1_init_heading, exp4_imu_grade (bb29c83), ZUPT_COMPARE_SUMMARY I10 (91bda81), HEADING_BOUND_PER_PACKET (91bda81) |

## Settings behind the Sec. IV numbers (as in the 12/11 PDF)
- Measured: tracks B (836 s) and C2 (426 s), truth = LiDAR scan-to-map ICP, median of 20 seeds, current rx-level calibration.
- Measured Table 2: no ZUPT; range bias model beta(theta_el) = 0.843 + 0.305 cos(theta_el) m; kappa_s from lag-1 autocorrelation; R_ss inflated by the abs(dy) factor 1 / 1.68 / 1.27.
- Table 3 and Fig. 7: ZUPT on, H2 = M5 closed form with kappa_s.
- Ray tracing: condition B0 (gyro ARW 0.015 deg/sqrt(s)).

## Things to fix or decide before submission
1. The PDF Table 1 mixes two s models: measured H2 for B is M5 (closed form, 3.88 deg) but for C2 it is M4 (station model, 3.33 deg). With M5 on both, C2 is 3.51 deg. The CSV keeps both (`Meas_H2_M5_heading_deg`).
2. Table 2 (measured) is no ZUPT, Table 3 and Fig. 7 are ZUPT on. State it in the text or rerun one way.
3. Manuscript III-B describes M4 interpolation and a per-sweep range bias; the PDF numbers use the elevation bias model beta(theta_el). Align the text.
4. kappa_s and the abs(dy) factor are estimated on the same drives (in-sample).
5. The PDF Fig. 2 caption drift rates (C2 1.43, B 0.77 deg/min) are not reproduced exactly from the median series (line fit 1.42 and 0.69). Check how they were computed.
6. Fig. 5 uses the kit LiDAR positions, which jitter beyond x = 6 m (scan slip). The map ICP truth paths are not in the repository (mapicp_{run}.pkl only in the work folder). Replace when exported.
7. Later commits 2a29a78 and fd350ad use a different start (R2) and give slightly different numbers (B H2 3.68, DR 5.02). The PDF and these files use the P01 start.
