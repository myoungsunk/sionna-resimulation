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
- Gyro scale fitted on the whole run against truth is 1.008 (B) / 1.012 (C2); correcting it does not reduce heading error (out/heading_attribution.csv). Q uses ARW 0.06 deg/sqrt(s) + 1% scale.
- k5 = R x5, the sim's predefined diagnostic.

## LiDAR path check (fig1)
The jitter in the late corridor of the kit's `lidar_estimate` is x slip in its scan fit, not robot motion: beyond drive x 4 m the kit fit has x information hxx 0.1-0.3, while map ICP has Hxx 15-34, scan-to-scan x jitter 0.3-1.4 cm (kit 4-7.5 cm), residual RMS 4 mm. Direct end-wall ranging and wheel odom agree with map ICP. y, yaw and the lap-2 lateral drift (y 0.42 to 0.58 m) are real.

## Why the RF heading is poor (diag/, out/heading_attribution.csv)
Variants of the s-only EKF (H2s, M5) at the same truth trajectory, heading RMSE deg (kappa 5 / kappa 1):

| run | measured s | s = h(truth) + packet noise | s = h(truth) + measured residual, time-shuffled | measured s, gyro scale corrected |
|---|---|---|---|---|
| B full | 5.5 / 8.8 | 2.8 / 2.0 | 1.6 / 3.3 | 4.7 / 8.3 |
| B lap1 | 7.6 / 11.8 | 2.4 / 2.1 | 1.7 / 2.8 | 6.8 / 11.4 |
| C2 full | 3.4 / 4.1 | 1.9 / 1.4 | 1.9 / 1.3 | 3.5 / 4.1 |

1. The s model error is a fixed function of pose, not noise. 72% (B) / 59% (C2) of the residual variance is in the slow part (15-txn mean), and the pose-binned residual repeats across laps (corr 0.85-0.90). The same residual magnitude shuffled in time gives 1.6 deg; in its real order 5.5 deg. Consecutive txns share the same error, so the filter cannot average it out and NEES runs far above 3.
2. The error is already present at the sweep stations. The pose-mean s departs from c0 + a cos2psi + b sin2psi by 0.22 RMS in-sample (packet noise contributes about 0.02); adding 1psi and 4psi terms only reaches 0.19. The residual decorrelates within 10-20 deg of psi (lag-1 autocorr 0.37, lag-2 -0.12), a fine angular ripple a low-order model cannot hold. LOSO (0.215) is about equal to in-sample, so station spacing is not the limit. (out/station_harmonics.txt)
3. Geometry of B. a >> b, so s is near its extremum at psi = 0/180 deg, the corridor direction. Along the corridor |ds/dpsi| has median 0.30 vs 0.60 across (C2 median 1.40). B drives along the corridor 72% of the time, so the same s error becomes a median heading bias of 16 deg along vs 9 deg otherwise (C2 8 / 5). This is why B is worse than C2.
4. Lateral offset contributes in B only. The drive runs at |dy| 0.35-0.6 m while the sweep line is at |dy| < 0.03 m. B residual RMS rises 0.15 -> 0.23 with |dy|, but a dy correction fitted on one run does not transfer to the other (B -> C2: 0.232 -> 0.266).

## Dead reckoning vs absolute heading (diag/odom_traj.py, out/odom_traj_summary.csv, out/fig3)
Start pose aligned to truth. A = /odom pose (wheel distance + IMU yaw), B = wheel distance + integrated /odom angular rate, C = wheel distance + truth heading.

| run | path | A XY RMSE / final | B XY RMSE / final | C XY RMSE / final | A heading final |
|---|---|---|---|---|---|
| B full (835 s) | 28.5 m | 21.9 / 50.5 cm | 17.5 / 40.9 cm | 4.9 / 4.9 cm | -11.6 deg |
| B lap1 (460 s) | 16.3 m | 10.7 / 19.4 cm | 10.0 / 17.3 cm | 3.5 / 0.3 cm | -6.4 deg |
| C2 full (426 s) | 14.3 m | 26.0 / 56.7 cm | 25.8 / 57.6 cm | 7.0 / 9.5 cm | +11.2 deg |

With an exact heading the remaining error is wheel distance only, about 0.2-0.7% of the path.

## EKF v2 (ekf_v2.py, run_v2.py, out/ekf_v2_summary.csv)
Changes asked for on 2026-12-11, and what the data said for each:
- **Range:** HZ fixed at the measured 1.568 m, rbias(dx) = station median minus geometry (0.88 to 1.16 m), plus a range-bias state (sigma0 0.1 m). The bias state settles at -0.10 to -0.14 m.
  - Consecutive txns alternate pair legs. Leg B range is noisier and slowly varying: residual std 0.22 m (B) / 0.15 m (C2), same-leg lag-1 autocorr 0.81 / 0.60. Leg A: 0.13 / 0.07 m. v2 uses leg A only (`out/range_leg.txt`).
  - Range-only (H1) on B full / lap1 still diverges. The same residuals shuffled in time give 4.6 deg (`out/range_synth.txt`), so the cause is a range error tied to pose, not its size.
- **kappa_s:** set separately from range.
  - Variant A: kappa_s = (1+rho)/(1-rho) from the lag-1 autocorr, 8.3 (B) and 6.3 (C2). These are in-sample values.
  - Variant B: a pose-indexed s-error state instead. It is Gauss-Markov in travelled distance (L_d 0.2 m) and heading change (L_psi 10 deg), with 70% of the s variance in the state and 30% white (`out/resid_corr_len.txt`).
- **R_ss(dx,|dy|):** zone LOSO variance times a |dy| factor of 1 / 1.68 / 1.27 for |dy| < 0.15 / 0.15-0.35 / >= 0.35 m. The factor is pooled from both drives (in-sample) and is applied to the variance only, with no mean correction.
- **Q:** no stationary Allan variance is possible. Each bag has under 3 s standing still, and /imu wz is exactly 0 while standing still and 43% of the time while driving, i.e. a deadband.
  - Instead, the gyro-minus-mapICP heading Allan deviation while driving was fitted as angle white noise + ARW + RRW (`out/gyro_allan.txt`).
  - Fit: angle white noise 0.06-0.07 deg, ARW 0.065 (B) / 0.092 (C2) deg/sqrt(s), RRW <= 0.0003 deg/s/sqrt(s). Run-constant bias +0.017 / -0.028 deg/s.
  - v2 uses ARW 0.08, gyro bias sigma0 0.03 deg/s, RRW 0.0003.
- **Truth yaw reference (`out/yaw_ref.txt`):**
  - Map-ICP yaw per-scan noise is 0.04 deg. The map axes match the far end wall and both side walls within 0.12 deg.
  - The truth uses mapICP yaw minus delta (2.24 / 2.54 deg, kit yaw reference). Over B, (mapICP - kit) moves from 2.25 to 1.0 deg.
  - A constant psi offset fitted from s at truth poses: C2 gives +0.6 deg (90% -1.0..+2.5) against the current truth and -2.1 (-3.5..0) against raw mapICP. So the sweep psi follows the kit reference, about 2 deg off the walls.
  - B cannot resolve it (90% interval about +-4 deg along the corridor). A residual ψ0 bias of about +-1.5 deg is not pinned down.

Heading RMSE deg / XY RMSE cm (median of 20 seeds); v1 numbers are from out/ekf_summary.csv:

| run | H0 | v1 best H2 | v2 H2 M5 A | v2 H2 M5 B | v2 H2s M4 B (NEES) |
|---|---|---|---|---|---|
| B full | 5.86 / 28.4 | 4.83 / 22.6 (M5) | 3.84 / 15.8 | 8.22 / 22.7 | 12.9 / 46.9 (24) |
| B lap1 | 2.81 / 21.9 | 6.64 / 11.9 (M5) | 3.44 / 14.7 | 4.32 / 17.2 | 13.4 / 42.9 (19) |
| B lap2 | 2.51 / 20.1 | 3.23 / 21.1 (M4 k5) | 5.58 / 26.4 | 4.88 / 22.6 | 6.8 / 25.5 (4.9) |
| C2 full | 7.73 / 33.0 | 3.55 / 17.2 (M4 k5) | 3.35 / 15.6 | 3.32 / 14.4 | 2.99 / 16.3 (3.6) |

- Leg-A range is the largest single gain on B.
- The pose-indexed s state makes C2 consistent (NEES 3.6). On B it is worse along the corridor: heading barely changes there, so the s-error state and psi trade against each other.

## EKF v3: range geometry with a wrong tag height (comparison only) (run_v3.py, out/ekf_v3_summary.csv, out/range_geometry_v3.csv)
**Not the result to use.** MSK confirmed on 2026-12-11 that the tag antenna is 0.232 m above the floor (anchor 1.8 m, 1.568 m measured from P012 to the tag antenna), so h = 1.568 m and the v2 geometry stands.
The 0.40-0.53 m tag height below came from an earlier range-only fit, not from a measurement. The distance-dependent range excess (0.91 m at nadir to 1.13 m at 25 deg elevation, with h = 1.568) is an elevation-dependent antenna delay or a range scale error, not height.
The section is kept as a sensitivity check: with the per-station bias table the EKF hardly depends on h; with one bias from P012 at h = 1.568 the sweep range is still 25 cm long beyond |dx| = 2.5 m and B full H2 M5 gets 5.75 deg.
Heights given on 2026-12-11: anchor 1.8 m above the floor, tag antenna 0.40-0.53 m, so the anchor-tag vertical gap h is 1.27-1.40 m (mid 1.335 m).
These do not agree with the 1.568 m measured at P012: 1.8 - 1.568 = 0.232 m, which is the tag height (z_m) in the RT comparison file.
If h is 1.27-1.40 m, a 1.568 m straight-line distance at P012 needs a 0.66-0.92 m horizontal offset. The heights or the 1.568 m need checking.

Two range-bias models, everything else as v2 (H0 and H2s use no range and are unchanged):
- `table`: rbias(dx) = sweep median range - sqrt(dx^2 + dy^2 + h^2), per station (an elevation-dependent antenna delay).
- `const`: one bias from P012, b = r_med(P012) - h (1.18 / 1.11 / 1.05 m for h = 1.27 / 1.335 / 1.40).

With one bias from P012, the sweep range beyond |dx| = 2.5 m is still +8 / +12 / +15 cm long (+25 cm at h = 1.568), so the delay grows as elevation drops.

Heading RMSE (deg) / XY RMSE (cm), h = 1.335 m:

| Segment | Best arm | table | const (P012) | v2 (h 1.568, table) | H0 |
|---|---|---|---|---|---|
| B full | H2 M5 kappa_s | 3.46 / 15.0 | 3.96 / 14.9 | 3.84 / 15.8 | 5.86 / 28.4 |
| B lap1 | H2 M5 kappa_s | 3.39 / 14.2 | 3.80 / 14.4 | 3.44 / 14.7 | 2.81 / 21.9 |
| B lap2 | H2 M4 pose state | 4.02 / 17.9 | 4.07 / 20.9 | 4.06 / 20.6 | 2.51 / 20.1 |
| C2 | H2 M4 kappa_s | 3.16 / 15.7 | 3.06 / 15.6 | 3.15 / 16.1 | 7.73 / 33.0 |

- With the per-station table, h between 1.27 and 1.40 m changes heading by 0.1 deg or less; the table absorbs the height.
- With one P012 bias the result depends on h: B lap1 H2 M5 is 2.52 deg at h = 1.27 and 4.97 deg at 1.40.
- H1 (range only) on B still diverges for every h and bias model (25-50 deg).

## EKF v4: h = 1.568 m with a range-bias model instead of the per-station table (run_v4.py, out/ekf_v4_summary.csv, out/range_geometry_v4.csv)
Geometry: anchor 1.8 m, tag antenna 0.232 m, h = 1.568 m (confirmed). With h fixed, the sweep range minus geometry grows from 0.91 m at nadir to 1.13 m at 25 deg elevation.
Range-bias models (fit to all 26 sweep stations, leg A range in the EKF as before):

| Model | Parameters | Sweep station rms | Mean residual, abs(dx) > 2.5 m |
|---|---|---|---|
| table (v2) | rbias per station | 0 (in-sample) | 0 |
| const (P012) | b = 0.881 m | 17.9 cm | +24.6 cm |
| elev | b = 0.843 + 0.305 cos(el) m, el = elevation angle | 3.1 cm | +1.6 cm |
| scale | r = 1.119 d + 0.750 m | 3.8 cm | -1.8 cm |

Elevation model and range scale cannot be told apart with one anchor height.

Heading RMSE (deg) / XY RMSE (cm), H2 M5 kappa_s (the best B arm in v2); table reproduces v2 exactly:

| Segment | table (v2) | const | elev | scale | H0 |
|---|---|---|---|---|---|
| B full | 3.84 / 15.8 | 5.75 / 19.3 | 3.88 / 14.5 | 4.41 / 14.8 | 5.86 / 28.4 |
| B lap1 | 3.44 / 14.7 | 9.01 / 22.8 | 2.33 / 12.1 | 2.42 / 13.5 | 2.81 / 21.9 |
| B lap2 | 5.58 / 26.4 | 10.02 / 45.9 | 5.26 / 18.5 | 5.91 / 24.2 | 2.51 / 20.1 |
| C2 | 3.35 / 15.6 | 3.24 / 18.1 | 3.51 / 16.5 | 3.43 / 19.0 | 7.73 / 33.0 |

- Two parameters in elevation replace the 26-station table with no loss on B full or C2, and B lap1 heading (2.33 deg) beats dead reckoning (2.81 deg) for the first time.
- Best per segment with elev: B lap2 H2 M4 pose-indexed state 4.09 / 13.4; C2 H2 M4 kappa_s 3.33 / 16.5.
- H1 (range only) on B still diverges (elev 30.8 deg full, 19.3 deg lap1). NEES of H2 stays above 10 on B, so the filter is still overconfident there.

## v5 experiments (v4 geometry: h = 1.568 m, elevation range bias; ZUPT on for every arm)

Shared code: `v5common.py` (run_ekf5 = run_ekf2 + settable initial heading + zero-rate update), `still.py` (standstill = odom position unchanged and no nonzero /cmd_vel within 0.5 s; B 13 s, C2 11 s).
ZUPT: measured rate = gyro bias + white noise at standstill. The measured /imu gyro reads exactly 0 at standstill (driver), so with the measured gyro ZUPT pins the bias at 0. It changes H0 not at all, and H2s pose on B a lot (12.9 to 6.7 deg). Runs without ZUPT are kept as `*_noZUPT.csv`.

### Exp 1: unknown initial heading (`exp_init.py`, `out/exp1_init_heading.csv`)
Only the filter's initial heading changes: error +-10/30/90 deg, sign alternating over 20 seeds, initial sigma = that error. Median over seeds.

| run, init error | H0 last 60 s | H2 M5 kappa last 60 s | H2s pose last 60 s | H2 M4 pose last 60 s |
|---|---|---|---|---|
| C2, 10 | 10.4 | 1.9 (20/20 under 10 deg after 50 s) | 1.8 | 2.8 |
| C2, 30 | 30.3 | 1.7 (20/20 after 67 s) | 1.3 (20/20 after 69 s) | 2.1 (20/20 after 45 s) |
| C2, 90 | 90.3 | 76.4 (10/20 converge, 10 lock 180 deg off) | 74.2 (10/20) | 31.6 (10/20) |
| B lap1, 30 | 30.3 | 5.4 (18/20 after 39 s) | 3.7 (20/20 after 307 s) | 12.0 (9/20) |
| B full, 30 | 30.3 | 9.2 (10/20) | 13.9 (1/20) | 4.6 (20/20 after 582 s) |

- H0 keeps the initial error (no observation of absolute heading).
- 90 deg is the worst case for s, which sees 2*psi: half the seeds converge, the other half stay near 90 or lock 180 deg off.
- H1 (range only) does not hold heading on B (26-30 deg even at 0 init error).

### Exp 2: heading error vs time (`exp_time.py`, `out/exp2_error_vs_time.csv`, `out/exp2_error_vs_time.png`)
Median |heading error| over 20 seeds, init heading known. H0 drift = linear fit after 60 s. H2 bound = p95 of its median |e|. Crossover = H0 passes that bound for good.

| run (length) | H0 drift | arm | H2 bound p95 | crossover observed (fit) |
|---|---|---|---|---|
| C2 (426 s) | 1.43 deg/min, 11.8 deg at end | H2s pose | 4.3 | 107 s (89 s) |
| | | H2 M5 kappa | 5.8 | 147 s (152 s) |
| | | H2 M4 pose | 5.7 | 146 s (151 s) |
| B full (835 s) | 0.77 deg/min, 10.5 deg at end | H2 M5 kappa | 6.9 | 602 s (565 s) |
| | | H2s pose | 13.0 | not in data (fit 1044 s) |
| | | H2 M4 pose | 16.1 | not in data (fit 1283 s) |

B is the longest drive here (about 14 min). The 20-30 min drive needs a new recording.

### Exp 3: no gyro, wheel yaw only - not possible with this data (`diag/odom_source.py`, `out/odom_source_check.txt`)
The bag has no wheel-encoder topic (/scan, /odom, /cmd_vel, /tf_static, /imu only).
- /odom yaw = /imu orientation yaw + constant (std 0.0002 deg).
- /odom angular z = about 0.49 gyro(k) + 0.45 gyro(k-1) (corr 0.96, rest 0.5 dps): a gyro-derived rate, not a wheel one.
- /odom linear v is encoder-quantised (146-188 distinct v*dt values), so the wheels feed only translation.
A no-gyro run needs a recording with left/right wheel speeds or ticks (e.g. /joint_states).

### Exp 4: IMU grade sweep - SEMI-SYNTHETIC (`exp_imu.py`, `out/exp4_imu_grade_semisynthetic_*.csv`)
The measured result (first row of each block) comes first. Then datasheet noise is ADDED to the measured gyro, identically for all arms:
white rate noise at the rate noise density, plus one constant bias per realisation (4 realisations, sign alternating).
Filter ARW = hypot(0.08, density), bias sigma0 = hypot(0.03, bias). 'cal' = bias left after a start-up zero-rate calibration = datasheet bias change over temperature x 5 K (ADIS16470: in-run bias stability). 'uncal' = datasheet initial zero-rate offset tolerance.

| IMU (density dps/rtHz, cal / uncal bias dps) | source |
|---|---|
| ADIS16470 (0.008, 8 deg/h / -) | analog.com product page (in-run bias stability 8 deg/h, rate noise density 0.008) |
| BMI088 (0.014, 0.075 / 1) | BMI088 datasheet: TCO +-0.015 dps/K, offset +-1 dps |
| ICM-20948 (0.015, 0.25 / 5) | DS-000189 v1.3: ZRO TC +-0.05 dps/C, initial ZRO +-5 dps |
| MPU-6050 (0.005, 0.8 / 20) | MPU-6000/6050 PS: ZRO over -40..85 C +-20 dps (taken as 0.16 dps/K), initial ZRO +-20 dps |

Median heading RMSE (deg) over 4 realisations, ZUPT on:

| IMU | B full H0 / H2 M5 kappa / H2s pose | C2 H0 / H2 M5 kappa / H2s pose |
|---|---|---|
| measured | 5.9 / 3.8 / 6.7 | 7.7 / 3.5 / 3.0 |
| ADIS16470 cal | 6.0 / 3.8 / 6.6 | 7.7 / 3.5 / 3.0 |
| BMI088 cal | 8.8 / 5.0 / 12.2 | 7.8 / 3.5 / 3.0 |
| ICM-20948 cal | 15.8 / 5.2 / 8.1 | 7.8 / 4.3 / 3.6 |
| MPU-6050 cal | 44.8 / 5.3 / 7.9 | 12.7 / 7.2 / 6.0 |
| BMI088 uncal | 54.6 / 5.4 / 7.8 | 14.7 / 8.1 / 6.5 |
| ICM-20948 uncal | 53.0 / 6.6 / 7.8 | 43.2 / 11.6 / 9.9 |
| MPU-6050 uncal | 50.7 / 13.7 / 8.4 | 38.3 / 12.5 / 11.8 |

ZUPT here uses only 11-13 s of standstill, all the drive has. Without ZUPT H0 reaches 60-115 deg for the consumer grades (raw file, zupt = False).
The added bias is constant; real bias also walks with temperature, so these are not lab-grade predictions.

### Time series for plotting (`exp_series.py`, `out/exp_series_median_abs_heading_err.csv`)
Seed-median |heading error| (deg) vs time, same settings as Exp 1/2 (ZUPT on, 20 seeds). Columns: run, seg, init_err_deg (0 or 30), t_s, H0_deg, H2_M5_kappa_s_deg. B full 2699 rows (835 s), C2 full 1406 rows (426 s) per initial error. The 0 deg rows are the curves in `exp2_error_vs_time.png`.

## Short-route drives, 2026-12-11 afternoon (`run_sr.py`, `truth_sr.py`, `short_routes/`, `out/ekf_sr_summary.csv`, `out/truth_sr_quality.csv`)
Data: branch `data/short-routes-20261211`, folder `data/short_routes_20261211/` (S1_R18, S2_R18, A1_R19B, A2_R19B, A2_R20, C2S_R20, B_SEAM055_R20). C2_NARROW and C2_STEEP were not on the branch.
Latest EKF as in v5: v4 geometry (h = 1.568 m, elevation range bias), ZUPT on every arm, 20 seeds, full drive (truth ∩ txn window).
All observation-model constants (station table, R_ss, R_rr, |dy| factor) are the station-sweep / B / C2 values; kappa_s = mean of the B and C2 values (7.31). Nothing was tuned on these runs.
The new drives are hardware revisions R18 / R19B / R20, while the station sweep and B/C2 are R13, so the s model is carried across revisions untested.
Truth: same scan-to-reference-map ICP. All 7 runs: no NaN, median rms 3.7-4.2 mm, inliers 0.94-0.96. Yaw offset delta 1.7-2.4 deg except S2_R18 at 0.20 deg, so S2 heading numbers may carry a ~2 deg truth offset.
RF tables: `short_routes/rf_txn_export_sr.py` (same columns as the B/C2 export, x_m/y_m blank). Scans: `short_routes/mkscans.py`, then `mapicp.py`.
Loader fix: A1_R19B and A2_R20 have one more /imu than /odom message; `ekf_meas.inputs` and `still.still_flags` now keep only stamps present in both (at most 3 dropped). B/C2 are unchanged (identical stamps).
A2_R20 kit y stays in -0.32..0 m, i.e. the y -0.3 plan, not y -0.5.

Heading RMSE (deg), seed median:

| run | path m | H0 DR | H1 range | H2s pose | H2 M5 kappa | H2 M4 pose |
|---|---|---|---|---|---|---|
| S1_R18 | 16.6 | 9.48 | 8.90 | 4.00 | 3.10 | 3.10 |
| S2_R18 | 4.3 | 3.15 | 4.11 | 3.16 | 4.50 | 4.27 |
| A1_R19B | 11.4 | 6.72 | 3.78 | 9.94 | 6.63 | 5.59 |
| A2_R19B | 5.1 | 3.89 | 3.97 | 6.05 | 7.30 | 6.12 |
| A2_R20 | 9.9 | 5.31 | 5.22 | 8.13 | 9.06 | 8.62 |
| C2S_R20 | 9.9 | 4.59 | 3.80 | 3.53 | 4.37 | 3.74 |
| B_SEAM055_R20 | 22.1 | 8.94 | 17.69 | 4.86 | 6.06 | 7.72 |
| (ref) B full, R13 | | 5.86 | | 6.75 | 3.77 | |
| (ref) C2 full, R13 | | 7.73 | | 2.97 | 3.50 | |

XY RMSE (cm): S1 24.2 / 21.5 / 17.8 / 16.7 / 16.5; S2 17.4 / 20.7 / 15.9 / 23.3 / 21.0; A1 34.8 / 16.5 / 51.6 / 26.4 / 20.0; A2_R19B 14.8 / 15.4 / 15.7 / 17.8 / 17.3; A2_R20 26.3 / 20.3 / 41.9 / 48.8 / 47.6; C2S 20.5 / 20.3 / 18.3 / 21.0 / 19.6; B_SEAM 34.6 / 44.4 / 28.3 / 17.0 / 20.9 (same arm order).
NEES (3-state, expected 3): H0 2.7-3.6 and H2s pose 2.7-6.4 on every run; H2 M5 kappa 7-63 and H1 up to 162 (B_SEAM) are overconfident.
Reading: on the long drives where DR drifts (S1, B_SEAM) every s arm beats DR by 4-6 deg, as on B/C2. On the A runs (straight lines along x through the anchor's x, |y| <= 0.35 m) every s arm is worse than DR by 1-4 deg. S2 and C2S are within ~1 deg of DR.

### Checks on the short-route results (`diag/lagcheck.py`, `diag/scheck.py`, `out/sr_check_*.txt`)
- Same code on B/C2 (`run_sr.py` with the B/C2 data, `out/sr_check_repro_bc2.txt`): B H0 5.86 / H2s 6.75 / H2 M5 kappa 3.83, C2 7.73 / 2.97 / 3.47 deg. This matches v5 Exp 4 (ZUPT, measured gyro); M5 kappa differs by < 0.06 deg because kappa_s is the B/C2 mean here.
- Range residual vs truth geometry (`sr_check_range.txt`): bias +0.83..+0.97 m and MAD 5-11 cm on the new runs, vs +0.93 / +0.95 m and 9-12 cm on B / C2, so anchor position and frame match. The residual is nearly flat in time lag (+-2 s), so it does not pin the clock offset.
- s vs M5 model at the truth pose, |dx| < 2.5 m (`sr_check_s.txt`): corr 0.70-0.99, bias within +-0.07, slope 0.71-0.99 on the new runs, vs corr 0.95 / 0.74 on B / C2, so the s sign and scale carry over from R13 to R18-R20. Model |ds/dpsi| is also listed per run.

### Time series for the short-route drives (`exp_series_sr.py`, `out/exp_series_sr_median_abs_heading_err.csv`)
Same settings as `exp_series.py` (ZUPT on, 20 seeds, init error 0 or 30 deg) and as `run_sr.py` (kappa_s = B/C2 mean, full drive). One row per EKF step (0.3 s txn grid).
Columns: run, seg, init_err_deg, t_s, x_m, y_m, psi_true_deg (truth pose at that step, drive frame), dx_anchor_m (x - anchor x), range_zone (0: |dx| < 0.8 m, 1: < 2.0 m, 2: beyond; the zones of R_rr / R_ss),
ds_dpsi_M5_per_deg (|ds/dpsi| of the M5 model at the truth pose), and seed-median |heading error| in deg for H0_deg, H2_M5_kappa_s_deg and H2s_pose_deg.

### GT paths on the LiDAR map (`fig_paths_on_map.py`, `out/fig_paths_on_lidar_map.png`)
B, C2 and the seven short-route drives: GT (scan-to-map ICP) paths on `REFERENCE_MAP_STATIC_20261203` in the drive (P01) frame, anchor marked. Path length in each title includes the leg from P01 before the RF window.

### GT checks against the kit LiDAR fit and the raw /scan (`diag/gtcheck.py`, `diag/wallcheck.py`, `out/sr_check_gt_vs_kit.txt`, `out/sr_check_wall.csv`)
- GT vs the kit's own LiDAR fit (`lidar_estimate`): dx median -0.3..-2.6 cm, dy within 3 cm, p95 2-5 cm except the R18 x jumps after x 4 m (S1 21 cm, kit side; B 23 cm); trajectory rotation 0.0-0.7 deg; yaw after delta within 0.34 deg except S2 (+1.6 deg, see below).
- Raw /scan wall fits, no map (`sr_check_wall.csv`, B and C2 included): side walls y -1.0 / +0.97..0.99 m and end wall x 10.2 m in all nine runs; corridor axis in the map-ICP yaw frame +0.01..+0.13 deg; per-scan GT yaw minus wall yaw p95 0.46-0.73 deg; GT y minus wall y median -1.0..+0.7 cm (p95 dev 1.3-2.0 cm); GT x minus end-wall x median 0..-2.0 cm (p95 dev 2.2-5.2 cm).
- The EKF truth heading is map-ICP yaw minus delta (laser mount yaw, kit reference, as for B/C2), about 2 deg from the corridor axis. S2's delta from its first metre is 0.20 deg against 1.7-2.4 deg elsewhere; `truth.py` now takes `TRUTH_DELTA=full` (whole-drive median, 1.79 deg for S2; default unchanged). S2 rerun with it (`out/ekf_sr_summary_S2_R18_deltafull.csv`): H0 3.15, H2s pose 3.49, H2 M5 kappa 5.13 deg vs 3.15 / 3.16 / 4.50.

## Rerun from the route start (R2) and far-zone s gating (`RERUN_PLAN_ROUTE_START_20261211.md`; `run_rs.py`, `exp_series_rs.py`, `rs/`)
Run as the plan fixed it: start R2, inclusion = `route_complete` or >= 200 s after the start, v5 settings unchanged, kappa_s 7.31 for every run (B and C2 included), truth delta default (early) for every run.
Nine runs are on the data branches (B, C2, S1, S2, A1_R19B, A2_R19B, A2_R20, C2S, B_SEAM); the other eight in the plan table are not, so they are not run.

Start times (`rs/starts.py` -> `short_routes/route_start_times.csv`): step starts from `events.jsonl` ROUTE_PHASE (earliest DEPARTURE/MOTION `phase_started_mono` of the station), within 0.05 s of the plan table.
R13 B and C2 have no `events.jsonl`: step starts from /cmd_vel (header stamp minus wall_minus_mono; steps = command blocks separated by >= 2 s; start = first command - 0.09 s). On the seven short-route runs this proxy is within 0.04 s of `events.jsonl` at every R2; on B it gives 17:20:28.39 against the plan's 17:20:28.36.
New: C2 R2 17:54:23.41 (2026-12-10, entry 10.1 s), C2S R2 04:50:28.81 (entry 9.3 s). R1: B 17:20:01.75, A2_R20 04:17:49.82.
EKF time = mono s (bag header stamp - wall_minus_mono), the same clock as `events.jsonl`.
Start pose check (`out/rs_start_pose_check.csv`, truth at the start time): A2_R19B / A2_R20 R2 (x, y, psi) = (-0.02, -0.31, -0.1 deg) / (-0.02, -0.32, -0.5 deg); A1 (-0.03, +0.29, -0.1 deg); B R2 psi 0.9 deg, R1 psi 90.0 deg; A2_R20 R1 psi -89.7 deg; C2 R2 psi -26.6 deg; C2S R2 psi 12.2 deg (planned turn 12.5 deg).

H2-F (`rs/common_rs.py`): H2 with the s update skipped while the seed-median estimated |x - AXd| >= 2.0 m (range zone 2); range updates kept.

Heading RMSE (deg), seed median, R2 start (P01 in brackets). Included: B, C2, S1, A1, A2_R20, C2S, B_SEAM; diagnostic: S2 (56 s), A2_R19B (103 s).

| run | H0 | H1 | H2 | H2-F | H2s pose |
|---|---|---|---|---|---|
| B | 5.02 (5.86) | 29.16 | 3.68 (3.83) | 4.62 (7.25) | 7.07 |
| C2 | 7.47 (7.73) | 5.21 | 3.45 (3.47) | 3.53 (3.49) | 2.98 |
| S1_R18 | 7.16 (9.48) | 4.95 | 5.13 (3.10) | 5.13 (3.25) | 5.85 |
| A1_R19B | 5.07 (6.72) | 3.12 | 5.14 (6.63) | 3.79 (5.17) | 6.44 |
| A2_R20 | 4.09 (5.31) | 4.39 | 6.05 (9.06) | 5.43 (7.38) | 4.80 |
| C2S_R20 | 4.53 (4.59) | 3.92 | 4.19 (4.37) | 3.96 (3.90) | 3.52 |
| B_SEAM055_R20 | 7.76 (8.94) | 18.28 | 7.18 (6.06) | 7.18 (5.83) | 5.00 |
| S2_R18 (diag) | 2.91 (3.15) | 3.00 | 3.47 (4.50) | 3.47 (4.37) | 2.62 |
| A2_R19B (diag) | 3.47 (3.89) | 3.21 | 3.17 (7.30) | 3.19 (3.84) | 3.12 |

Last-60 s RMSE, P95, XY RMSE, NEES and mirror-seed counts are in `out/ekf_rs_summary.csv` (no mirror seed in H0/H2/H2-F/H2s on any run; H1 on B and B_SEAM 11-20).
Judgements (`rs/judge_rs.py` -> `out/rs_judgement.txt`, tie = within 0.5 deg):
- Q1: H2 worse than H0 on 1/7 included runs at R2 (A2_R20, +1.96 deg) and 1/7 at P01 (A2_R20, +3.75 deg); 4 better and 2 tied in both. Last 60 s: also 1/7 (A2_R20) at both starts. R1: A2_R20 still worse (+2.68), B better.
  The A2_R19B loss at P01 (+3.4) is gone at R2 (-0.3); S2 stays worse (+0.56) at R2.
- Q2: H2-F vs H2 at R2: better 2 (A1 -1.35, A2_R20 -0.62), worse 1 (B +0.94), tie 4. S1 and B_SEAM never enter the far zone after R2, so H2-F = H2 there.
  Adoption rule: A runs not worse than H0 fails (A2_R20 H2-F +1.34 over H0), and the turning-run loss <= 0.5 fails (B +0.94; last 60 s +2.64). Far gating is not adopted under the fixed rule.
Time series from R2 (`out/exp_series_rs_median_abs_heading_err.csv`): columns as `exp_series_sr` plus `basis` and `H2F_deg`, init error 0 and 30 deg; `t_s` is time since R2.
