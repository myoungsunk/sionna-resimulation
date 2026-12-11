# Paper 1 (AWPL) figure drafts: measured B / C2 drives (2026-12-11)

Single-column (3.5 in) drafts drawn from the measured B (rectangular loop) and C2 (zigzag) drives. `python make_figures.py` reads `data/` and rewrites `figures/` (numpy, pandas, matplotlib).

| File | Shows | Status |
|---|---|---|
| `figures/fig5_tracks_draft.png` | Corridor plan: anchor, 26 centre-line sweep stations, B and C2 paths | Draft. Path is the kit LiDAR estimate; its jitter beyond x = 6 m is x slip in the kit scan fit, not robot motion. Redraw with map-ICP truth. |
| `figures/fig6_heading_error_vs_time.png` | Seed-median heading error vs time, DR (H0) and Dual-LP + range (H2 M5 kappa_s), initial heading error 0 and 30 deg | Uses the series as exported. |
| `figures/fig6alt_init_heading_draft.png` | Last-60 s heading RMSE vs initial heading error (0/10/30/90 deg), with seeds (of 20) ending within 10 deg | Alternative to Fig. 6; can become one row of the results table. |

## Read-out of Fig. 6 (from `data/exp_series_median_abs_heading_err.csv`)

| Run, initial error | DR, last 60 s median (deg) | Dual-LP + range, last 60 s median (deg) | Dual-LP last time at or above 10 deg |
|---|---|---|---|
| C2, 0 deg | 11.6 | 1.8 | never (max 6.0) |
| C2, 30 deg | 30.3 | 1.7 | 64 s |
| B, 0 deg | 10.4 | 6.7 | 759 s (max 10.6) |
| B, 30 deg | 30.3 | 9.2 | 777 s |

On B the Dual-LP curve stays near DR until about 500 s and rises to about 10 deg near 750 s; B is not a clean win.

## Data and provenance

| File | Source |
|---|---|
| `data/exp_series_median_abs_heading_err.csv` | branch `analysis/awpl-meas-ekf-bc2-20261211`, commit `046f949`, `research/awpl_meas_ekf_bc2_20261211/out/` (written by `exp_series.py`) |
| `data/exp1_init_heading.csv` | same branch and folder (written by `exp_init.py`, commit `bb29c83`) |
| `data/rf_points_B.csv`, `data/rf_points_C2.csv` | branch `data/b-c2-r13-20261211`, commit `b2438d9`, `data/b_c2_r13_20261211/FLOOR_TILE_MAP_20261211/` (P01 frame; map frame = x + 2.0477, y + 0.0057) |
| `data/station_positions.csv` | first row per station of `station_sweep_points.csv`, branch `analysis/awpl-station-sweep-eq5-20261209`, `research/awpl_station_sweep_eq5_20261209/data/` |

Arm for every Dual-LP curve: H2 M5 kappa_s, h = 1.568 m, elevation-dependent range bias, ZUPT on, 20 seeds. File hashes are in `SHA256SUMS.txt`. Drawn 2026-12-11 with `python make_figures.py`.
