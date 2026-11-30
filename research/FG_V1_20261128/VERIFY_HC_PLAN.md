# VERIFY-HC-001: initial heading capture and the correlation structure of s / range (draft v2, 2026-11-30)

Repository myoungsunk/sionna-resimulation, branch research/fg-v1-test-20261128, folder research/FG_V1_20261128. Status: plan, not run; implementation part 1 is pushed (5d971132). v2 revises v1 after the implementer's review; the changes are listed in §10 and the open items in §9.

## 1. Background
### 1.1 Where the FG-V1 work stands

| stage | content | key commit | result files |
|---|---|---|---|
| 2 | variance M1 and correlation model C0s (L 0.127 m, Lψ 19.3°), N1–N6 LORO | 303cc0aa | results/STAGE2_CORR.json, STAGE2_FROZEN_PARAMS.json |
| 3 | E (inflation) vs A (GM state), information ratio 0.93–0.96, so E is the main method | f7e60887 | results/STAGE3_INFO.json |
| 4–5 | Snowball P1–P3: T0/T1′/T1/T3 × EKF/FG; P3 heading-offset axis: at −15° EKF was late 28/60 vs FG 0/60 | 5fb15264, daf3993b | results/stage45/, README §14 |
| U | structure S1/U0 (Fable reply 3): 10-station μ, distance variances, per-channel E correlation, regime, σ_α0 floor | 88c2b8cf | results/STAGEU_MODEL.json |
| U1 | range ρ-space bias (σ_b 0.038 m, L2 2.2–3.1 m), by E (U1) or as a GM state (U1A) | 7a700aa5 | results/STAGEU1_RANGE_BIAS.json |
| corr | correlation existence check T1–T5 (GitHub Actions run 46366886053) | 12476ba8, 0724f97a | results/corr_check/ |
| U P1 | S-GM v2 G1: FAIL 2/6 at the preregistered 1.3 (kept); post-hoc 1.51 gives 5/6 | ae58214f, 96d02abe | results/STAGEU_SUMMARY_sgm2_B0.json, STAGEU_SNOWBALL_MANIFEST_G1_OVERRIDE_*.json |
| U P2 | FG/EKF × {T1, U0, U+krig, U1, U1A}, 600 runs. R0 60/60. U1/U1A clear S1/S2; A fails only on N3 heading; M2 (yaw accuracy) fails | 96d02abe | results/STAGEU_SUMMARY_neval_B0.json, results/stageU/neval/ |
| V impl 1 | fgv.py (5 s-treatment arms, several GM states), S-Ag lengths, stageV_run.py; P2 regression and 13 smoke modes passed | 5d971132 | results/STAGEV_S_LENGTHS.json |

### 1.2 Data used

| data | path (repo) | note |
|---|---|---|
| N1–N6 RT observations (z, logP, fp_tap, truth pose) | research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz | 6,389 packets. z does not depend on the seed (max difference 0). |
| N packets (odometry, x0, P0) per condition × seed | packets_n/{B0,L2_GYRO_ARW}/seed{10..29}/N*_partial.npz (gitignored, regenerated) | manifest results/stage2/N_PACKETS_MANIFEST.json (246 SHA); code/stage2_prep_packets_check.py --regenerate |
| truth | packets_n/truth/N*.npz | same manifest |
| 200-station sweep (36 yaws, 10° steps) | .../dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz, KRIGE_PARAMS.json | 5 rows y = −0.45 / −0.3 / 0 / 0.3 / 0.45, x step 0.45 m |
| FFD observation model | native/ (code/setup.sh; LP ±45 banks, 2 × 248 MB, LFS from research/g1-sweep-heading-floor-spec-20261113) | h_FFD at the N truth poses is precomputed in results/corr_check/N_HFFD.csv.gz |
| surrogate grid | sur/ffd_grid.npz (not committed; gen_grid.py) | used for S-GM data and estimator only (near-anchor error 0.23 σ_s, so not used for N evaluation) |


Code:

estimators: code/fgu.py (EKF/FG, U providers), code/fgx.py (T1 path)
runners: code/stageU_run.py, code/stageU_ekf_screen.py, code/stageU_summary.py, code/snowball_stageU.sh
analysis: code/corr_check.py
### 1.3 Facts this plan starts from
Initial heading error by seed (x0 − truth; the seed decides it, identical on every route; P0 σ = 5°):

| seed | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 |
|---|---|---|---|---|---|---|---|---|---|---|
| error (°) | −2.4 | −2.0 | −1.1 | +1.9 | −13.6 | −7.6 | −4.3 | −6.8 | +1.8 | −2.8 |

Odometry yaw drift over the first 200 packets is ≤ 0.26° for every seed.
Heading failures (by heading NEES) appear only on N3 and N6, and depend on the arm (P2, recovery k = first index of 50 consecutive packets with |yaw error| ≤ 2°):
N3 seed 14:

| arm | T1 | U0 | U+krig | U1 | U1A |
|---|---|---|---|---|---|
| FG recovery k | 110 | 99 | 86 | 258 | 250 |
| EKF recovery k | 750 | 416 | 815 | none | 1062 |

N3 seed 15: U0F and U1AF are normal (k = 24). U1F (k 258, heading NEES 31.2) and T1F (k 109, heading NEES 11.6) fail.
N6 seed 14: every arm recovers slowly (FG k 176–218, heading NEES 2.1–2.7).
The s error is a (position, yaw) field (results/corr_check/).
The yaw variable is adopted in 6/6 routes, Lψ ≈ 0.43 rad. Direct sweep measurement gives 0.24 rad; radial Lρ 0.41 vs 0.37 m.
Same-yaw revisits give 0.56–0.67, but only N3 has such pairs.
In RT there is no time component.
The E method is overconfident even when the model is exact: S-GM v2 G1 passed 2/6 at the 1.3 threshold, and EKF and FG show the same.
Recovery k is not a consistency measure (P2, U1A, 10 seeds × 6 routes; results/stageU/neval/). With "failure = recovery k > 100" (the v1 definition), U1AF fails in 17/60 runs, but most of them are consistent:

| route | runs with k > 100 (FG) | their k | their run-mean heading NEES (raw) |
|---|---|---|---|
| N2 | 3/10 | 108–157 | 1.8–2.7 |
| N3 | 1/10 (seed 14) | 250 | 35.9 (floor 21.0) |
| N4 | 7/10 | 120–249 | 0.3–1.3 |
| N6 | 6/10 | 141–252 | 2.9–5.4 |

Recovery k measures when the yaw error enters 2°, that is accuracy and convergence speed. The one run with a clearly inconsistent heading is N3 seed 14 (EKF: 82.5). N6 seed 14 is mild (FG 5.4 raw, 2.5 floor; EKF 10.7). N3 seed 15 is normal for U1AF. Fact 2 above is stated in heading NEES, not in k.
With the K = 10 station mean the s residual has a long tail (results/STAGEU_MODEL.json, per fold). The standardized residual correlation at lags 1–5 is 0.80–0.83 / 0.68–0.73 / 0.60–0.65 / 0.54–0.58 / 0.50–0.53. An exponential through lag 1 gives 0.37 at lag 5, so one GM component does not fit. (With the dense 200-station kriging mean the lag-5 value was 0.17.) The arms therefore carry different lengths:

| source | position length (m) | yaw length (rad) | per-step φ at 4 cm |
|---|---|---|---|
| S-E, S-Ad (L_s0, matched to the integral scale, κ 11.0–11.9) | 0.19–0.20 | — | 0.83–0.84 |
| S-Ag-S (static sweep) | 0.37 | 0.24 | 0.90 |
| S-Ag-L (drive fit per fold, results/STAGEV_S_LENGTHS.json) | 0.38–0.44 | 0.46–0.62 | 0.90–0.91 |

The P2 regression reproduces locally (implementation part 1, 5d971132): S-E vs P2 U1AE rel 1e-13–1e-14; FG 200 packets difference 0; T1F 1e-11.
Measured FG cost of a linear GM state: U1A is 2.3× U0F when the state keys are excluded from relinearization (not the 10× of the T3 record). One full-route N6 U1AF run takes about 30 min; N1's first 300 packets take 13 % of its full-route time.
## 2. Purpose and significance

The remaining failure of the best structure (U1A) is the heading on N3 for seed 14, with a milder case on N6 seed 14 (§1.3 fact 5). The target failure is the FG result (U1AF, N3 seed 14: heading NEES 35.9). This verification decides whether that failure belongs to the error model, which correlation modeling can fix, or to initialization and observability, which needs a separate mechanism such as a mirror-solution test or multiple hypotheses. The answer sets the next step:


| finding | what follows |
|---|---|
| correlated e_s causes or lengthens the lock-in (H2/H3) | s also moves from E to exact handling (GM state or differencing) with a geometry index → structure U2 |
| the failure remains with e_s removed (V2 screen fails) | correlation modeling cannot fix it; the capture problem is handled separately (initialization, mirror test) |
| e_s removal recovers, but white errors of the same variance (V3 block 1) still fail | the cause is the error magnitude together with the initial error, not the correlation. Neither a correlation model nor a mirror mechanism explains it → variance and prior calibration |
| P0 σ = 15° removes the failure in every arm (H6) | prior mismatch (the −13.6° offset is 2.7 σ of P0 = 5°), not the error model |
| the locked heading error equals the route's mirror rotation angle (H7) | mirror capture → two-hypothesis handling (v2) |
| exact handling passes G1 at 1.3 (H5) | confirms that the G1 failure was the E approximation; the post-hoc 1.51 is no longer needed |


For the papers and the measurement plan:

An integrity claim needs the cause of its remaining failure, not only its frequency.
In RT the "time correlation" is the sampling of a spatial field. What real measurement must separate (time vs space vs yaw) is defined here (V6), and that sets the TB3 protocol.
## 3. Hypotheses

| id | hypothesis | experiments |
|---|---|---|
| H1 | the failure needs the e_s field of the first part of the route (with the initial error); it is not an observability failure | V2 (screen: only a failure is decisive), V3 block 1 |
| H2 | the correlation of e_s (same-sign persistence) causes the lock-in, at fixed variance | V3 |
| H3 | how s is handled sets the outcome: (a) down-weighting, S-white vs S-E; (b) approximation vs exact, S-E vs S-Ad | V1 |
| H4 | the static sweep kernel predicts the drive correlation (a sweep-only kernel transfers to driving) | V5 |
| H5 | exact GM handling of s passes S-GM G1 at the preregistered 1.3 | V0 |
| H6 | the failure is a prior mismatch: it disappears when P0 covers the initial error | V1 (P0 axis) |
| H7 | the lock-in is a capture by the mirror solution | V4 |


H4: that the short correlation is the path sampling of a static field is already a fact in RT, because z is seed-invariant and a deterministic function of the pose (§1.2). What is open, and what real measurement needs, is whether the station sweep alone predicts the correlation seen while driving.

## 4. Arms and definitions

The range part is U1A in every arm (best in P2). Only the s treatment changes. The arms are implemented in code/fgv.py; fgu.py is left untouched so that P2 stays reproducible.


| arm | s treatment |
|---|---|
| S-white | κ = 1 |
| S-E | current U1A: E, φ_s = exp(−Δd g(ρ)/L_s0) |
| S-Ad | GM state b_s, same φ_s as S-E |
| S-Ag-S | GM state b_s, geometry index φ_s = exp(−Δpos/L_pos − |Δψ|/L_psi), lengths from the static sweep (the measurement-transferable source) |
| S-Ag-L | same as S-Ag-S, lengths fitted per LORO fold on the N training routes |
| (S-Dd) | measurement differencing with the S-Ad φ; after V0, see §7 step 3 |

S-Ag is not a field kernel. φ is multiplied step by step along the path, so the index is path length and a revisit is treated as independent.
S-Ad vs S-Ag is not a one-factor comparison. Besides the Δψ term, the position length differs by about 2× (0.19–0.20 vs 0.37–0.44 m, §1.3 fact 6). Only S-E vs S-Ad (same φ) isolates approximation vs exact.
S-Ag-S vs S-Ag-L is the transfer test: L_pos agrees (0.37 vs 0.38–0.44 m), L_psi differs by 2–2.6× (0.24 vs 0.46–0.62 rad).
Estimator: FG is primary in V1–V3, because the target failure is an FG result and EKF and FG fail differently on the same case (§1.3 facts 2 and 5; P3: 28/60 vs 0/60 at −15°). EKF runs the same cases as a secondary result.

Reference arms: T1 and U1A from P2. They are not rerun.

Definitions

failure (primary, a consistency measure): heading NEES (floor) > 10.83 for ≥ 50 consecutive packets. 10.83 is the χ²₁ 0.999 point.
The implementer proposed 3.84 on a 50-packet moving average. That threshold is not used for the verdict: the heading error is nearly constant over 50 packets (2 m), so a 50-packet average behaves like one χ²₁ draw, and a consistent filter exceeds 3.84 in about 5 % of independent windows. Over 10–25 windows per route the maximum would cross 3.84 in roughly 40–70 % of consistent runs.
The 3.84 moving-average statistic is still recorded and reported as a secondary column.
Calibration check: the false-failure rate of the primary definition on the V0 own-model runs of S-Ad is reported and must be ≤ 5 %. If it is not, V1–V3 stop until the definition is revised and re-registered.
recovery k (secondary, accuracy): first index of 50 consecutive packets with |yaw error| ≤ 2°. No recovery inside the window → k := window length (censored). It is compared with the route baseline, the k of the x0 = truth run of the same arm, because some routes have k ≈ 120–250 without any inconsistency (N4, §1.3 fact 5).
window: V1–V3 run with --nmax 400. The capture and its recovery lie inside this window, and FG cost grows faster than the packet count (§1.3 fact 8). Full-route results at offset 0 already exist in P2.
heading offset Δ (V1): absolute, x0 heading = truth + Δ. The seed's own initial heading error is replaced; the position part of x0 stays that of the seed.
## 5. Experiments (preregistered rules)

**V0 — implementation and H5 (S-GM, surrogate h, N1–N6 × seeds 10–19)**

Run S-Ad, S-Ag-S and S-Ag-L on data generated by their own models.
Judged runs use a white short range component w in both the generator and the estimator (--range-w-white). In P1 the G1 failure included radial failures (N2 1.50, N5 1.36), and w is still handled by E in every arm; with w as a path GM, a G1 failure could not be attributed to the s treatment. Runs with the original model (w = path GM) are reported, not judged.
Control: the same runs with x0 = truth and a small P0 (1 cm, 1 cm, 0.5°). It separates the initial transient and nonlinearity (N1 starts in the near range) from the s treatment.
Cross runs (S-Ad on S-Ag-L data and the reverse) are reported, not judged.
Rule: G1 as preregistered, with 1.3 and 3.9 in ≥ 5/6 routes. Fail → stop; no post-hoc threshold.
Reading a failure: control passes and nominal fails → initial transient, not the s treatment. Both fail → implementation or the exact model itself.
Also from V0: the false-failure rate of the failure definition (§4), and the FG timing per arm.

**V1 — H3, H6 (N-eval, FFD h, seed 10 odometry, routes N1–N6, nmax 400)**

Δ = −15…+15° in 2.5° steps (13 values) × 5 arms × P0 σ ∈ {5°, 15°}; plus the x0 = truth baseline per route and arm.
Seed 10 only: the odometry yaw drift is ≤ 0.26° for every seed (§1.3 fact 1), so the seeds differ in x0 only.
Metrics: failure; recovery k relative to the route baseline; yaw RMSE over the window; the heading error trace (for V4).
Rule H3a: supported if, at |Δ| ≥ 7.5° and P0 5°, S-white and S-E differ in ≥ 4/6 routes, where "differ" means a different failure status in at least one cell, or a recovery k ratio > 2× in the majority of cells. The direction is reported.
Rule H3b: the same rule for S-E vs S-Ad. This is the comparison that decides U2.
Rule H6: supported if every (route, Δ, arm) cell that fails at P0 5° does not fail at P0 15°.
Swap check (N3, N6; arm S-E): seeds 14 and 15 with the seed-10 initial heading error, and seed 10 with −13.6° and −7.6°. If the failure status does not follow the heading, the position part of x0 matters and the heading sweep is not a sufficient axis.

**V2 — observability screen (cases as selected for V3, nmax 400)**

Variants, all evaluated with FFD h:
original z
z_s := h_s(truth) + μ_s (e_s removed)
z_r := h_r(truth) + μ_r (e_r removed)
both removed
Variant 2 is an error-free s. Its recovery is expected for almost any filter and does not support H1 by itself.
Rule: if (2) still fails in a failing case → initialization and observability for that case. If (2) does not fail, block 1 of V3 is the control for H1.

**V3 — H2 (arms S-white, S-E, S-Ad; nmax 400)**

Case selection (from V1, before any V3 run): with the consistency definition, the P2 seeds give one clear failing case (N3 seed 14), which is too few. The failing cases are taken from V1 instead: for each route, the failing cell (S-E, FG, P0 5°) with the smallest |Δ|, at most one per route. Controls: the same routes at Δ = 0. N3 and N6 with seeds 14 and 15 are run in addition and reported separately.
If V1 gives no failing cell for S-E, V3 is not run and H2 stays undecided.
Keep h(truth) + μ. Standardize u_k = e_s,k / σ_s(ρ_k) over the whole route, cut it into contiguous blocks of B packets, draw the blocks in random order, truncate to the 400-packet window, and rescale by σ_s at the destination. Drawing from the whole route keeps the draws distinct for large B (a 400-packet window holds fewer than three blocks of 150).
Block ladder: B ∈ {1, 5, 15, 50, 150}. 20 draws per B.
B = 1 destroys all correlation (white, same variance).
B = 150 (6 m) keeps the correlation and only redraws the realization.
Extra variants: (i) original, reported only; (iv) the sign-flipped field −e_s.
Rule (judged on S-E, FG, failing cases): H2 supported if the failure rate at B = 1 is ≤ half of the rate at B = 150, and the rate is non-decreasing in B within a tolerance of 2 runs.
The comparison is B = 1 against B = 150, not against (i). The failing cases were selected because they fail, so any redraw lowers their failure rate (regression to the mean); both ends of the ladder are redraws and carry the same bias.
If the failure rate at B = 150 is < 10 %, the ladder cannot separate the two ends; H2 is then undecided and the case is reported as realization-specific.
If the failure rate at B = 1 is > 0.5 → the magnitude row of §2.
Control cases: the rate of induced failures per B is reported.
(iv) shows whether the direction of the field relative to the initial error matters.

**V4 — mechanism trace, H7 (V1–V3 runs, no new runs)**

Heading-equivalent error δχ_k = e_s,k / (∂h_s/∂ψ)_k, with its moving average over the s integral scale. Compare against the estimated heading error during the capture. Report correlation and lag.
Mirror angle (definition). With the start position held by the prior and the path shape held by odometry, the free quantity is a rotation θ of the path about X_0. The mirror is the second minimum of the range-only cost over θ:
J_r(θ; K) = Σ_{k ≤ K} ( ‖X_0 + R(θ) q_k − a‖_3D − r_k )² / σ_r,k², with q_k the truth path relative to X_0, a the anchor, and r_k the range at the truth pose (error-free).
θ_m(K) = the local minimum of J_r other than θ = 0, scanned over −180…180° in 0.1° steps, for K = 100, 200, 400.
For a straight initial segment this is the reflection of the travel direction about the horizontal line through X_0 and the anchor: θ_m = wrap(2(β_0 − ψ_path)), β_0 = atan2(a_y − y_0, a_x − x_0). Both values are reported. (For R5 this gave −5.9°.)
The anchor-centred rotation is a continuous unobservable direction of range and odometry, not a discrete second solution, so it is not used as the mirror angle.
Report also J_r(θ_m; K) − J_r(0; K): when it grows with K the mirror is being rejected by range alone.
Rule H7: supported for a case if the heading error stays within 2° of θ_m(K) for ≥ 50 consecutive packets. The rest is descriptive.

**V5 — H4 and model fit (analysis of existing data)**

Plot the drive correlations against Δψ and Δpos instead of the lag, over the static sweep kernel.
Coverage first: the sweep spacing is 0.15 m at the smallest (y) and 0.45 m in x, while much of the drive correlation lives below 0.2 m. Report the share of drive-populated bins in which the sweep has actual pairs.
If the covered share of the position bins is < 50 %, the position axis uses the dense RT (0.005 m) as the static reference, and the sweep is judged on the yaw axis only.
Rule: H4 supported if the drive points lie within the static reference's 95 % band for ≥ 70 % of the covered bins. Extrapolated bins are shown but not counted.
Model-fit check (reported, no rule): the residual correlation at lags 1–50 against the correlation each arm implies (S-E/S-Ad, S-Ag-S, S-Ag-L). The K-station residual has a long tail that one GM component does not fit (§1.3 fact 6), so a pass of V0 on own-model data does not show that the model fits the N data.

**V6 — measurement protocol (definition only, not run here)**

TB3 sessions:
(a) static repeats at 3 stations × 60 s, with and without people moving nearby (time only)
(b) slow in-place rotation at the same stations (yaw only)
(c) the same route driven ≥ 3 times (revisits): the repeatable part is the field, the rest is the time component
For (c), record the pass-to-pass pose repeat error. A repeat error of 2–3 cm decorrelates the half-wavelength (2.3 cm) structure between passes, so the field share is underestimated unless the attenuation is corrected.
Analysis: the same estimator as corr_check T1/T3. The time component is (a).
## 6. Execution

Estimator runs go on Snowball for throughput. The P2 regression also reproduces locally (§1.3 fact 7), so small runs and smoke tests may run on the local VM. V4/V5 need no FFD and run on GitHub Actions like the corr_check workflow.


| part | estimator | runs |
|---|---|---|
| V0 | FG + EKF, surrogate h, full route | judged (w white): 6 routes × 10 seeds × 3 arms × 2 estimators × (nominal + control) = 720; original model 360; cross 240 |
| V1 | FG + EKF, nmax 400 | 13 × 5 × 6 × 2 (P0) × 2 = 1,560; baseline 60; swap check 16 |
| V2 | FG + EKF, nmax 400 | ≤ 12 cases × 4 variants × 5 arms × 2 = ≤ 480 |
| V3 | FG + EKF, nmax 400 | ≤ 12 cases × (5 × 20 + 2) × 3 arms × 2 = ≤ 7,344; N3/N6 seeds 14/15 extra 4 × 102 × 3 × 2 = 2,448 |
| V4/V5 | analysis | — |


Wall time is not estimated here. The V0 timing per arm (§5) and a nmax-400 timing of one V1 cell per route set the estimate before V1–V3 start. If V3 exceeds the available time, the N3/N6 extra set is cut first, then the draws go from 20 to 10; neither changes a rule.

Artifacts. Snowball results are committed to the branch with their manifest, as in results/stage45/.

## 7. Procedure and gates
Implement (part 1 done, 5d971132): fgv.py (5 arms, several GM states, state keys excluded from relinearization, heading lock-in metrics), stageV_fit.py → results/STAGEV_S_LENGTHS.json, stageV_run.py (V0 generator, V2/V3 data variants, offset, swap, x0 = truth, P0, nmax, range-w-white). Regression passed (§1.3 fact 7); 13 smoke modes passed.
Remaining: the failure definition of §4 (10.83, 50 consecutive, floor), whole-route block draws for V3, the V3 case selection from V1, and the mirror angle of V4.
V0 (gate). If it fails, stop and report, using the control to name the cause. The calibration check of the failure definition is part of this gate.
S-Dd (only if S-Ad passes V0): on S-GM, S-Dd equals S-Ad within δ = ln 1.15 in ≥ 5/6 routes → S-Dd may replace S-Ad as the low-cost FG form in U2. It is not run in V1–V3.
V5, V4 groundwork (analysis only).
V1, FG and EKF. Then the V3 cases are fixed and committed before V2/V3 start.
V2, V3, FG and EKF.
Summary: results/STAGEV_SUMMARY.json with the H1–H7 verdicts, and a decision on U2 or on separate capture handling.

Every output is written with "x" mode (never overwritten) and carries a manifest (argv, UTC, code and input sha256). Commits go only under research/FG_V1_20261128 on research/fg-v1-test-20261128. A preregistered rule is not changed after results are seen; a deviation is recorded as in STAGEU_SNOWBALL_MANIFEST_G1_OVERRIDE_*.

## 8. Limits
V1 widens the heading axis on seed 10 odometry; the swap check tests whether the position part of x0 also matters.
The V3 cases come from an offset sweep, not from the natural distribution of initial errors. A rate in V3 is over field redraws within those cases, not over independent initial conditions.
The 400-packet window sees only the initial capture. A lock-in that starts later on the route is outside this verification.
EKF results are secondary. An EKF-only finding is not used for the U2 decision. (EKF smoke on N3 seed 14: it recovered with the seed-10 heading and with P0 15°, and stayed failed with e_s removed. Not a verdict.)
S-Ag is a path-indexed chain, not a field. No arm in this round uses revisit information.
One GM component does not fit the K-station s residual (§1.3 fact 6). If H3b is positive but the N evaluation still fails, a two-component model (short + long) is the next candidate; it is not in this round.
RT has no time noise. Every conclusion on "time" correlation is about the field sampled along the path until V6.
Same-yaw revisits exist only on N3. Office RT (dense 5×, release office-route-rf-5x-20261119) is left for the next round, so that the H2 verdict is not mixed with an environment change.
## 9. Decisions

Settled:


| # | item | decision | reason |
|---|---|---|---|
| 1 | S-Dd | after V0, on S-GM only | nugget 0 / 0.072 / 0, so differencing is close to the GM state and adds no variables; correctness of S-Ad comes first |
| 2 | where to run | Snowball for throughput; local allowed for small runs; V4/V5 on Actions | the regression reproduces locally |
| 3 | S-Ag lengths | both, as two arms | L_psi 0.24 (sweep) vs 0.46–0.62 rad (drive) |
| 4 | V1 seed | seed 10 only, plus the swap check | odometry yaw drift ≤ 0.26° for every seed |
| 5 | Office RT | not in this round | keeps the H2 verdict free of an environment change |
| 6 | failure definition | heading NEES (floor) > 10.83 for ≥ 50 consecutive packets; recovery k secondary against the route baseline | k > 100 marks 17/60 U1AF runs, most of them consistent (§1.3 fact 5) |
| 7 | V0 judged runs | range w white in generator and estimator | isolates the s treatment from the radial part of the G1 failure |
| 8 | window | nmax 400 in V1–V3 | cost; the capture is inside the window |
| 9 | V1 offset | absolute (truth + Δ) | as implemented |
| 10 | V0 control P0, V3 tolerance | 1 cm / 1 cm / 0.5°; 2 runs of 80 | as proposed |
| 11 | code | separate module fgv.py | keeps fgu.py and P2 reproducible |


Still open before running:

The failure threshold: 10.83 sustained (this plan) or 3.84 on the moving average (implementer). The V0 calibration check decides whether 10.83 stands; 3.84 is expected to fail that check.
The mirror angle definition of V4 (rotation about X_0, second minimum of the range-only cost). No earlier formula exists in the repository other than the straight-line value used for R5.
The V3 case cap (one failing cell per route) and the order of cuts if time runs short (§6).
## 10. Changes

**v1 → v2 (after the implementer's review and implementation part 1, 5d971132)**

Failure is now a consistency measure (heading NEES sustained above 10.83), not recovery k > 100. Recovery k is secondary and is compared with a route baseline. §1.3 fact 5 gives the P2 counts.
V3 cases are selected from V1 instead of from seeds 14/15, because the consistency definition leaves one clear failing case in P2. Block draws come from the whole route. A rule for an uninformative ladder (B = 150 rate < 10 %) was added.
V0 judged runs use a white short range component; the original model is reported.
V1–V3 run on a 400-packet window. The offset is absolute.
The mirror angle of V4 is defined.
V5 reports the fit of each arm's implied correlation; §1.3 fact 6 and §4 record that the arms carry different lengths and that S-Ad vs S-Ag is not a one-factor comparison.
Corrections: the P2 regression reproduces locally; the cost of a linear GM state in FG is 2.3×, not 10×.
Implementation in fgv.py instead of fgu.py.

**v0 → v1**

FG is the primary estimator in V1–V3; EKF is secondary.
V2 is read as an observability screen. An error-free s cannot support H1 by its recovery.
V3 uses a block-length ladder and compares B = 1 with B = 150 instead of comparing with the original, to remove the regression-to-the-mean bias. Control cases were added. Permutation is done on the standardized error.
H4 was restated as the transfer of the sweep kernel; V5 reports sweep coverage and counts covered bins only.
V1: rule H3b (S-E vs S-Ad), the P0 axis (H6), censoring, and the swap check were added.
V4: the mirror angle overlay and H7 were added.
V0: the small-P0 control and cross runs were added.
S-Ag was split into S-Ag-S and S-Ag-L, and described as a path-indexed chain.
§2: three outcome rows were added (magnitude, prior mismatch, mirror capture).
V6: people present / absent in (a); pose repeat error in (c).
