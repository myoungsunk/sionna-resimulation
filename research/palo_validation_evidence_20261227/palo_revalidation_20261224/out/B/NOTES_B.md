# Lane B notes (Round 9, a676f5d6) - reproduction complete

## Input locations (all from the repository; nothing missing; no server or Drive data used)
Layout `W\out\B\work` mirrors the original `/home/user/work` (paths rewritten, see `path_changes.diff`; set-up in `tools/`).
| role | source commit : path | local |
|---|---|---|
| filter code | fd350ad : research/awpl_meas_ekf_bc2_20261211 (route_start_times.csv replaced by the r30 one) | work/code_r30 (pristine code: work/stage/code) |
| Round 9 scripts | a676f5d6 : research/awpl_r30_m4_sweep_20261214 | work/round9/scripts/r9 |
| B, C2 drives + raw sweep (rf_probes_r5.csv, yaw_points.csv) + reference map | b2438d92 (data/b-c2-r13-20261211) | work/stage/inputs |
| EQ5 sweep fits/points | a5b3b7e (analysis/awpl-station-sweep-eq5-20261209) | work/stage/eq5 |
| R30 six drives, rf_txn exports | 2b1037f (data/r30-rf-raw-20261213) + map copied from B/C2 (same sha256 as r30-map-reference branch) | work/r30_root |
| gate9 five drives A1_R19B A2_R19B A2_R20 S1_R18 S2_R18 | f9ed2d0 (data/short-routes-20261211), F6_execute_E1 content; rf_txn CSVs regenerated with fd350ad rf_txn_export_sr.py | work/sr_root |
`station_fits_eq5_20261209.csv` (76dbd698) is byte-identical to `station_fits.csv` (a5b3b7e), sha256 598c9468...

## Derived caches, not stored in the repository, rebuilt here
- `bc2_work/sweep_txn.pkl` : `python sweep.py` (per-txn sweep table)
- `{bc2,r30,sr}_work/mapicp_<run>.pkl` : `short_routes/mkscans.py <run>` then `mapicp.py <run>` (LiDAR map-ICP reference trajectory; `tools/truth.sh`)

## Environment that works
Windows Python 3.13.15, NumPy 2.2.4, pandas 2.2.3, SciPy 1.15.2, run from Git Bash with `W\out\B\tools\bin` first in PATH (python3 shim, PYTHONUTF8=1), OMP_NUM_THREADS=1.
WSL Ubuntu-22.04 has no pandas/pip/venv and /mnt/d is slow, so it is not used.
Env vars: EQ5_DATA=work/stage/eq5, WORK=work/bc2_work, BC2_ROOT=work/stage/inputs. Export with core.autocrlf=false.
Command: `cd work/round9; python3 -B scripts/r9/gate9.py`; `bash runners/run9.sh <run>` (output work/r30_work/out/ekf_r9_<run>.csv, log work/r30_work/r9_<run>.txt).

## Sweep map
`PALO-sweep-map.reconstructed.csv`: every guide section 03 count, pose number and merge centre matches (`parity_part_map.csv`).

## How Round 9 works (run9.py, sub.py)
**Selection.** `positions()` orders stations by dx; with merge=True the four hard-coded `PAIRS` become one group each -> P22 (26 sweeps kept, not one per group). `subsets()`: S26 = 26 singles; T2/T3/T4 = P22 groups whose index i satisfies (i-11) % k == 0 (11 = dx 0, campaign_p012/P001); LUT5 = five hard-coded sweeps. So T2 = groups 1,3..21; T3 = 2,5,8,11,14,17,20; T4 = 3,7,11,15,19. The extra sweep in T2/T3/T4 is the second member of a merged group (19 in T2 and T4, 20 in T3).
**LUT5 is not a subset of T4**: it uses dx -3.00, -1.20, 0, 1.23, 3.05.

**What is re-estimated per subset** (`make_ST`, `loso_sub`, `Model4`):
- M4 coefficients c0,a,b: least squares of pose-mean s on [1, cos2psi, sin2psi], poses of all members pooled.
- M5 coefficients e0,ea,eb: NOT refitted; they are the mean over members of the stored 36-direction eq.(5) fits. A 9-direction M5 needs a new eq.(5) fit (`station_sweep_eq5.py`, a5b3b7e).
- Range b0,b1: least squares of (station median range - geometry, h=1.568 m) on [1, cos(el)]. The median uses all sweep transactions of all members, both pair legs; the drive filter uses pair leg A only.
- R_ss per |dx| zone (<0.8, 0.8-2, >=2 m): leave-one-model-point-out mean square of pose s + SIG_SP^2. Merged pairs are left out together (one row).
- R_rr per zone: leave-one-model-point-out mean square of per-transaction range residuals.
- An empty zone takes the largest other zone value (`zone_ms`).

**What is NOT re-estimated (information from the full sweep that stays in every reduced design):**
- SIG_SP = 0.0906 (constant in model.py, from all 899 poses).
- kappa `sweep` = 7.803: residual pairs of all 26 sweeps against leave-one-out M5. Hard-coded.
- kappa `own` and `heldout` both use `Model(ST,'M5')`, ST = all 26 sweeps.

**The kappa leak.** `own_kappa(Tr,X)` interpolates the evaluation drive's map-ICP x and yaw at each transaction, evaluates the full-26 M5 model there, and turns the lag-1 correlation of (s - h) into kappa = (1+rho)/(1-rho). It therefore uses the reference trajectory and the whole evaluation drive (future included), and full calibration. Usable only for original reproduction. `heldout` = 12.119 uses the same formula on A1_R19B, A2_R19B, A2_R20, S1_R18, S2_R18 with x <= 6 m. None of these five are in the eight evaluation drives; they do use their own reference trajectories.

**Other use of reference data at evaluation.** Initial state = reference pose at t0 + N(0, 0.1 m), N(0, 3 deg), seeds 10-29. DYF is set to ones in run9, so the B/C2-derived |dy| factor is not used.

**Start point.** t0 = max(first ok transaction, first reference) - 0.5 s; full drive. This is 0.1-0.4 s after P01 for all eight drives (`tools/starts.py`), i.e. a P01 start. run9.py never reads route_start_times.csv, so the file mapping has no effect on run9 results. The Round 9 README line "common setting: R2" does not describe run9.py; R2 is used by run_var_r30.py.

**box, s_all, s_rng.** Not defined in Round 9 code. They belong to 7a82dd8d (awpl_dlp_vs_anchors_20261221): box start comes from `win` in c6_snapshot/inputs/{Loop,Zigzag}.npz; `s_series(..., mode)` in code/run_compare.py keeps s on all RF rows (s_all) or on ranging rows only (s_rng). Round 9 corresponds to s_all: s from every ok transaction (legs A and B), range set to NaN except on leg A (about half the transactions). C6 also uses kappa_r 7.16, kappa_s 8.76; Round 9 uses kappa_r = 1.

## Indexing the 36 directions
Index i = nominal_deg/10 (0-35) in station_sweep_points.csv (one row per station and i, no duplicates). `rf_dir` is P(i+1); a retry has suffix `_R<n>` (16 rows), so parse the number, or use nominal_deg. Use measured `psi_deg` in the fit (0.5-4.3 deg from nominal, median 2.2). For raw transactions use T.new_name + T.rf_dir.
7 x 9 subsampling: keep i % 4 == start, start = 0..3. `direction_coverage_36.csv` lists missing directions: 15 of 26 sweeps have 36/36. Within T3, campaign/P003 (dx -2.70) lacks i = 7-15 (7,7,7,6 directions for start 0..3), p013/P009 has 8,9,8,8, p019/P003 8,8,8,8; the other T3 sweeps have 9.

## Reproduction result
All 336 rows (8 drives x 42) equal the stored per_run files: max|diff| = 0 in every numeric column at the stored 4 decimals. gate9 output agrees with the stored log to print precision (largest difference 2e-15). gate9 rerun: kappa_sweep 7.803, kappa_heldout 12.119, equal to KSRC in run9.py; per drive 11.689, 16.059, 15.832, 9.275, 6.516.
Rebuilt inputs: the original mapicp_*.pkl, sweep_txn.pkl and the gate9 rf_txn_*.csv were not available. Rows that depend on them: all rerun drive rows and table 03 reruns, and gate9 lines 1-4, 11-21. All of them match, so no mismatch needs to be attributed to the rebuild. Unaffected by any rebuild: every `map ...` and `stored ...` row, and gate9 lines 5-10.

## Runtime (this PC, 8 drives in parallel, 1 thread each, other lanes also running)
42 filters x 20 seeds per drive: c2t 455 s, C2 462, c2orig 514, b_seam055 833, c2s 901, c2a 985, B 1006, b_loop3 1358 s. Truth rebuild 110-360 s per drive; gate9 under 90 s. These are contended times, roughly 11-32 s per filter configuration.

## Section 04 runs, feasibility with these data and code
| run | feasible | needs |
|---|---|---|
| A original regression | yes; Round 9 part done here | C6 PRIMARY is in 7a82dd8d c6_snapshot (Lane A) |
| B polarization effect only | yes | call run_ekf2 with Model4 whose `c` (b0,b1) and rrr come from one fixed design, and C0/A/B and rss from each design; H1 is then identical across designs |
| C real reduced design | yes | one pre-specified sweep per merged group; refit c0/a/b, b0/b1, R_ss, R_rr, SIG_SP and a kappa from the allowed sweeps only (gate9 kappa_sweep recipe on the subset); do not use `own`. T3 zone |dx|<0.8 has one model point, so its R comes from one held-out point |
| D 7 points x 9 directions | yes for M4 | filter S and T by i % 4; report missing directions (P003); M5 needs a new eq.(5) fit |
| E calibration alternatives | partly | few-point calibration: yes. Past-only online calibration: data exist, new code needed. Uncalibrated FFD: FFD-based s is not among Lane B inputs (station_fits `sim` rows are a simulated sweep, not a verified FFD model). Per-device factory calibration: no such measurement in the Lane B inputs |

The eight drives and the five gate9 drives have all been looked at before, so results on them are development evidence only.
