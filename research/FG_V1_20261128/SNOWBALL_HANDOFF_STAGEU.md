# Snowball handoff — Stage U (structure S1 / U0, Fable reply 3)

Branch `research/fg-v1-test-20261128`, folder `research/FG_V1_20261128`. Earlier stages: `SNOWBALL_HANDOFF_STAGE4_5.md`.

## 1. What this run tests

U0 is a factor graph for spatial transfer. Its environment means come from K = 10 sweep stations only. Its per-channel uncertainty depends on distance, and each channel has its own time correlation. A heading-bias floor is added at the output. Every parameter for route X comes from the LORO fold that leaves X out; nothing is fitted on X.

| part | U0 |
|---|---|
| mean | `mu_s = a0 + a2 cos2psi + b2 sin2psi` (world psi), `mu_r` = station mean. Both are interpolated in rho over the 10 stations. |
| variance | `sigma_r` in 4 rho bins (0/1.5/3/6 m); `sigma_s,geo` = exp(piecewise-linear log variance in elevation) |
| time correlation | E method per channel, `kappa = (1+phi)/(1-phi)`, `phi <= 0.99`, Delta = odometry distance since the last *used* packet. Range: `phi_r = exp(-Delta/L_r)`. s: `phi_s = exp(-Delta g(rho)/L_s0)` with `g = rho/sqrt(rho^2+dz^2)`. |
| regime | `dP = logP - (c0 + c1 log10 r)`, 2-state HMM forward filter outside the graph. If P(NLOS) > 0.2, s is not used and the range variance becomes `max(9 sigma_r^2, 0.15^2)`. |
| output floor | `P + sigma_alpha0^2 g g^T` with `g = (-(y-a_y), x-a_x, 1)`. `sigma_alpha0` = 0.695 deg, the standard error of the K-station mean heading bias. |

**U1 (added after the EKF screen, §5b).** U1 adds a range spatial-bias term to U0. The term is correlated in ρ-space, not in path distance: φ = exp(−Δρ/L2), Δρ = Σ|Δρ| at the predicted poses.
- Variance σ_b² comes from a K = 10 station LOSO: σ_b = 0.038 m.
- L2 ≈ 2.2–3.1 m is fitted per fold on the training routes (truth only there).
- Parameters: `results/STAGEU1_RANGE_BIAS.json` (from `code/stageU1_fit.py`).
- **U1:** the bias term enters by E inflation in R_r.
- **U1A:** the bias term is a unit GM state b (h_r += σ_b b). The b keys are excluded from relinearization, which is exact because every factor is linear in b.
- The short ρ term (U1+ρ) was screened and changes nothing, so it is not run here.

Arms (see `code/fgu.py`):
- **T1**: the stage 4–5 main arm, run through the same code path. It reproduces the P2 T1F runs.
- **U0**: the structure above.
- **U−κr**: range white.
- **U−near**: 3 range bins and a constant `L_s`.
- **U−reg**: no regime filter.
- **U+dψ**: adds `-|Δψ|/L_psi` to `phi_s`, with `L_psi` 19.3°.
- **U+krig**: U0 with the dense-sweep kriging means. This is the reference.
- **U1, U1A**: see above.

U−q was dropped because the fitted c(q) is flat: all 1 after elevation normalization.

Parameters: `results/STAGEU_MODEL.json` (from `code/stageU_fit.py`).

## 2. Run

```bash
git pull
cd research/FG_V1_20261128/code
bash snowball_stageU.sh 96 "P0 P1 P2"        # default set
# optional, only if asked:  bash snowball_stageU.sh 96 "P3"
```

| phase | content | runs | estimate (Snowball) |
|---|---|---|---|
| P0 | packets SHA check, surrogate grid, reproduction of 5 local EKF smoke runs (rel 1e-9) | 5 | < 2 min |
| P1 | S-GM v2: synthetic z from the U0 structure (sur h, no mean), N1–N6 × seeds 10–19 × B0; FG {U−κr, U−near, U0, T1} + EKF {U0, T1} | 360 | ~10 CPU-h |
| P2 | N-eval (FFD h, frozen RT z), N1–N6 × seeds 10–19 × B0; FG + EKF of {U1A, U+krig, U1, T1, U0} | 600 | ~60 CPU-h |
| P3 (opt.) | FG ablations {U−κr, U−near, U−reg, U+dψ} on B0, plus {T1, U0} on L2_GYRO_ARW | 480 | ~45 CPU-h |

- Default P0–P2 takes about 70 CPU-h, roughly 45–60 min wall at 96 processes. U1A FG is about 2.3× a U0 FG run (N1 local: 568 s vs 249 s), so N6 U1AF runs are the longest at about 30 min each. Jobs are sorted longest first.
- P1 (S-GM v2) generates data without the ρ-space bias, so it checks the U0 implementation only. For U1A the implementation evidence is the agreement between its EKF and FG versions.
- Rerunning resumes; outputs are never overwritten.

**Return.** Commit and push these:
- `results/stageU/{sgm2,neval}/*.json`
- `results/STAGEU_SUMMARY_*.json`
- `results/STAGEU_SNOWBALL_MANIFEST_*.json`
- `results/stageU/logs/{jobs_*.txt,P*_summary.log,FAILED.txt}`

Do not commit `traces/`. Keep the traces on Snowball.

## 3. Compute reduction (yesterday's stage 4–5 run took about 6 h)

- **Design trims, which do not change any result:**
  - The A arm (T3, 36.8 min per FG run) is gone.
  - Ablations are first screened with the EKF locally (§5).
  - FG on Snowball runs only T1, U0 and U+krig plus the S-GM v2 check.
  - Seeds 10–19 only. Stage 4–5 showed that 10 seeds give the same FG-vs-FG verdicts.
  - B0 only. B0 and L2 route means correlated 0.89–0.97.
- **Tested and NOT adopted, because they change results** (see `results/stageU/COMPUTE_REDUCTION_TESTS.json`):
  - **Relinearization window** (old poses excluded from relinearization via `noRelinKeys`). W = 100 is 2.9–3.8× faster. But on N6 it changes log ANEES by −0.041, which is 29 % of δ.
  - **Trilinear surrogate h in the estimator.** It is 22× faster per call. But the near-anchor s error has a median of 0.23 σ_s.
- Exactness check: lag ∞ with full relinearization (W none) reproduces the stage 4–5 Snowball T1F ANEES to 1e-11 on N1 and N6.

## 4. Preregistered judgment (`code/stageU_summary.py`; δ = ln 1.15, route level = mean over seeds, k/6 routes)

| id | rule |
|---|---|
| R0 | T1F via fgu reproduces the stage 4–5 T1F ANEES (rel < 1e-9) for every pair |
| G1 (P1) | S-GM v2 U0F raw: ANEES ≤ 3.9 and radial / tangential / heading 1-dof NEES ≤ 1.3 in ≥ 5/6 routes. Otherwise STOP (implementation or model). |
| M1 | U0F − T1F log ANEES (floor) ≤ −δ in ≥ 4/6 routes |
| M2 | ln(yaw RMSE U0F / T1F) ≤ δ in ≥ 4/6 routes |
| S1 (Fable stop) | candidate (U0F, U1F, U1AF) radial NEES > 1.3 in ≥ 4/6 routes → the range model is wrong |
| S2 (Fable stop) | candidate − U+krigF log ANEES > δ in ≥ 4/6 routes → the structure depends on the dense sweep |
| A | absolute targets per candidate: ANEES ≤ 3.9, coverage ≥ 0.90, heading NEES ≤ 1.3 (floor) |
| M1/M2 (U1, U1A) | same as for U0, plus log ANEES and position-RMSE ratio vs U0F |
| ablations (P3) | arm − U0F > δ in ≥ 4/6 routes → the removed part is needed; < −δ → it is harmful |

## 5. Local pre-results (already in the repo)

These come from the EKF screen, `results/stageU/ekf_screen_B0{a,b}.json`: all 7 arms, N1–N6, seeds 10–19, B0. Values are route means over 10 seeds, using the floor version.

| route | ANEES T1 | ANEES U0 | ANEES U+krig | radial NEES U0 | heading NEES U0 | yaw RMSE T1 / U0 (deg) |
|---|---|---|---|---|---|---|
| N1 | 41.2 | 7.26 | 9.86 | 3.25 | 0.81 | 0.58 / 0.65 |
| N2 | 6.41 | 3.50 | 1.79 | 1.88 | 0.51 | 0.86 / 1.04 |
| N3 | 13.2 | 6.79 | 3.82 | 2.95 | 1.53 | 1.40 / 1.00 |
| N4 | 11.5 | 5.33 | 2.10 | 1.81 | 0.58 | 1.31 / 1.86 |
| N5 | 7.50 | 4.31 | 2.24 | 2.95 | 0.19 | 0.77 / 0.61 |
| N6 | 7.87 | 3.62 | 3.07 | 2.23 | 0.91 | 1.86 / 1.79 |

Predicted from the EKF screen:
- **M1:** pass, 6/6.
- **S1:** fires, 6/6. Radial NEES is 1.8–3.3, and 1.6–5.4 in the near bins.
- **S2:** fires, 5/6 (N2–N6).

Ablations from the EKF screen:
- U−κr is worse in 6/6 routes, so the range correlation is needed.
- U−near is worse in 4/6 routes.
- U−reg is about neutral.
- U+dψ ≈ U0, so Δψ is not needed.

Smoke runs: `results/stageU_smoke_local/`.
- S-GM v2 U0F on N1 and N6 has ANEES 2.6 / 2.1. Heading NEES on N1 is 1.31, a borderline case.
- N-eval EKF vs FG for U0: Δlog ANEES +0.11 (N1) and −0.02 (N6).

## 5b. U1 EKF screen (`results/stageU/ekf_screen_U1{a,b}.json`, same design; floor)

| route | ANEES U0 / U1 / U1A | radial NEES U0 / U1 / U1A | heading NEES U0 / U1 / U1A | pos RMSE (m) U0 / U1 / U1A |
|---|---|---|---|---|
| N1 | 7.26 / 4.91 / 4.10 | 3.25 / 1.79 / 1.36 | 0.81 / 0.70 / 0.69 | 0.091 / 0.107 / 0.097 |
| N2 | 3.50 / 2.82 / 2.23 | 1.88 / 1.19 / 0.98 | 0.51 / 0.68 / 0.59 | 0.076 / 0.108 / 0.091 |
| N3 | 6.79 / 2.39 / 2.44 | 2.95 / 2.49 / 1.43 | 1.53 / 7.94 / 4.10 | 0.076 / 0.114 / 0.094 |
| N4 | 5.33 / 1.77 / 1.87 | 1.81 / 0.55 / 0.60 | 0.58 / 0.40 / 0.44 | 0.155 / 0.130 / 0.131 |
| N5 | 4.31 / 1.62 / 2.51 | 2.95 / 0.80 / 1.32 | 0.19 / 0.24 / 0.23 | 0.065 / 0.066 / 0.073 |
| N6 | 3.62 / 1.96 / 2.05 | 2.23 / 0.76 / 0.75 | 0.91 / 1.73 / 1.26 | 0.128 / 0.172 / 0.155 |

- **S1:** no longer fires. U1 has radial NEES > 1.3 in 2/6 routes; U1A in 3/6 (N1 1.36, N3 1.43, N5 1.32).
- **S2:** no longer fires (1/6 for both).
- **A:** ANEES ≤ 3.9 holds in 5/6 routes (N1 fails). Heading NEES fails on N3 (7.94 for U1, 4.10 for U1A) and on N6 for U1 and U1A (1.73 / 1.26 > 1.3).
- **New cost:** less range information makes position RMSE 20–50 % worse on N2, N3 and N6. U1A loses less than U1.
- **s persistent bias: checked, not found.** Standardized s residuals on N (K-table μ_s) at path separation > 0.4 m are uncorrelated (|corr| ≤ 0.1 in every |Δρ| × |Δψ| cell with enough pairs), and route means are −0.08 to +0.18 σ. No s analogue of the range ρ-bias is needed.
- **The N3/N6 heading failures are one seed (seed 14), an EKF initial-capture failure.** N3 heading NEES by seed: U1 [0.2, 0.5, 0.5, 0.5, **75.7**, 0.5, 0.3, 0.5, 0.5, 0.4], recovery_k None. T1 fails the same seed (48.8). Median heading NEES is ≤ 0.86 for every arm and route. Less range information slows the capture (U0 recovers at k 416, U1A at 1062). Stage 4–5 P3 showed FG does not have this failure, so P2 FG decides it.

## 6. Deviations from the Fable spec (documented in the code)

1. **L_r and L_s0** come from the integral scale of the odometry-difference variogram (κ_eff = 1 + 2Σρ(k), lags 1–10, sill = mean γ(15), γ(20)), not from an exponential fit. Increments are standardized by the fold's distance model.
   - Results: L_r 0.038–0.051 m (κ 2.1–2.7), L_s0 0.19–0.20 m (κ ≈ 11.5).
   - The single-exponential fit gave κ_r ≈ 1.6, which is inconsistent with the lags.
2. **NLOS emission** is N(−1.2, σ_dP,LOS²) with equal variance, so the single-packet likelihood ratio is 1 at the 6 dB threshold. It is provisional because N has no NLOS. The s drop rate on N is 3–7 %.
3. **U−q** is dropped (c(q) flat).
4. **Floor:** it is reported for every arm, including T1, next to the raw covariance.
