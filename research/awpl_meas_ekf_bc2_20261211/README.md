# Measured B / C2 (R13, 2026-12-11): station-sweep model EKF

Runs the SWB-C EKF that was verified in simulation (`swbc_ekf_rss_verify.py`) on the measured B and C2 drives, with the observation model fitted on the measured station sweep.

## Inputs (versions)
- Drive data: branch `data/b-c2-r13-20261211` (commits d0d5d30, maps at b2438d9), folder `data/b_c2_r13_20261211`.
- Station sweep fit: branch `analysis/awpl-station-sweep-eq5-20261209` (a5b3b7e), `data/station_fits.csv` (source=meas) and `data/station_sweep_points.csv`; raw per-txn probes from `station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv`.
- Truth: scan-to-map ICP of every LDS scan on `maps/REFERENCE_MAP_STATIC_20261203/reference_map_points.npz` (`mapicp.py`). Yaw = map-ICP yaw minus a per-run constant delta (median over the first 1 m; B 2.24 deg, C2 2.54 deg; laser mount yaw).

## Run
```
export BC2_ROOT=<path to data/b_c2_r13_20261211>
export EQ5_DATA=<path to research/awpl_station_sweep_eq5_20261209/data>
export WORK=<scratch dir>
python sweep.py      # per-txn sweep table
python mapicp.py     # truth (slow, ~10 min per run)
python wallx.py && python wallx2.py   # end-wall ranging check
python run_all.py    # EKF, writes out/*.csv
python figs.py       # out/fig1, out/fig2
```
`load.py` parses rosbag topics with the repo's `ekf_export/bagread` from the data branch.

## Observation model
- s = (P_A - P_B)/(P_A + P_B) per txn from first-path power, same definition as the sweep (recomputed sweep s vs stored: corr 0.9998).
- M4 (SWB-C): per station c0 + a cos2psi + b sin2psi, linear in signed dx. M5: same with eq.(5) s0/eta/psi0 fits.
- Range: sqrt(dx^2+dy^2+HZ^2) + rbias(dx), HZ 1.168 m from station medians.
- R by zone |dx| <0.8 / 0.8-2 / >=2 m from leave-one-station-out RMS plus packet variance (`out/zone_table.csv`).

## Results (median of 20 seeds, init error 0.1 m / 3 deg) - `out/ekf_summary.csv`
| run | arm | heading RMSE deg | XY RMSE cm |
|---|---|---|---|
| B full (836 s) | H0 DR | 5.86 | 28.4 |
| | H1 +range | 28.2 (all seeds mirror) | 83.4 |
| | H2s +s M4 k5 | 3.74 | 16.9 |
| | H2 +range+s M5 | 4.83 | 22.6 |
| B lap1 | H0 | 2.81 | 21.9 |
| | H2 M5 | 6.64 | 11.9 |
| C2 full | H0 | 7.73 | 33.0 |
| | H2 M4 | 3.65 | 18.6 |
| | H2 M4 k5 | 3.55 | 17.2 |

NEES is well above 3 in every RF arm (consistency fails, as in the sim).

## Differences from the sim
- Real noise only, nothing injected. Measured LOSO R_ss (0.055-0.089) is larger than the sim's.
- Per-txn s residual is time-correlated (lag-1 autocorr 0.80 B, 0.73 C2); the EKF assumes white.
- Range in the drive is ~0.1 m shorter than the sweep model (median residual -0.108 m B, -0.078 m C2); on B this pushes heading through the lateral coupling and H1 diverges.
- Gyro scale error ~2% (first 90 deg turn: gyro 89.5 vs LiDAR 91.3); Q uses ARW 0.06 deg/sqrt(s) + 1% scale.
- k5 = R x5, the sim's predefined diagnostic.

## LiDAR path check (fig1)
The jitter in the late corridor of the kit's `lidar_estimate` is x slip in its scan fit, not robot motion: beyond drive x 4 m the kit fit has x information hxx 0.1-0.3, while map ICP has Hxx 15-34, scan-to-scan x jitter 0.3-1.4 cm (kit 4-7.5 cm), residual RMS 4 mm. Direct end-wall ranging and wheel odom agree with map ICP. y, yaw and the lap-2 lateral drift (y 0.42 to 0.58 m) are real.
