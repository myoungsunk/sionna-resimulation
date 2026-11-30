# VERIFY-HC-001: initial heading capture and the correlation structure of s / range (draft v0, 2026-11-30)

Repository `myoungsunk/sionna-resimulation`, branch `research/fg-v1-test-20261128`, folder `research/FG_V1_20261128`.
Status: **plan, not run**. The open decisions are in §9.

---

## 1. Background

### 1.1 Where the FG-V1 work stands

| stage | content | key commit | result files |
|---|---|---|---|
| 2 | variance M1 and correlation model C0s (L 0.127 m, Lψ 19.3°), N1–N6 LORO | `303cc0aa` | `results/STAGE2_CORR.json`, `STAGE2_FROZEN_PARAMS.json` |
| 3 | E (inflation) vs A (GM state), information ratio 0.93–0.96, so E is the main method | `f7e60887` | `results/STAGE3_INFO.json` |
| 4–5 | Snowball P1–P3: T0/T1′/T1/T3 × EKF/FG; P3 heading-offset axis: at −15° EKF was late 28/60 vs FG 0/60 | `5fb15264`, `daf3993b` | `results/stage45/`, README §14 |
| U | structure S1/U0 (Fable reply 3): 10-station μ, distance variances, per-channel E correlation, regime, σ_α0 floor | `88c2b8cf` | `results/STAGEU_MODEL.json` |
| U1 | range ρ-space bias (σ_b 0.038 m, L2 2.2–3.1 m), by E (U1) or as a GM state (U1A) | `7a700aa5` | `results/STAGEU1_RANGE_BIAS.json` |
| corr | correlation existence check T1–T5 (GitHub Actions run 46366886053) | `12476ba8`, `0724f97a` | `results/corr_check/` |
| U P1 | S-GM v2 G1: **FAIL 2/6** at the preregistered 1.3 (kept); post-hoc 1.51 gives 5/6 | `ae58214f`, `96d02abe` | `results/STAGEU_SUMMARY_sgm2_B0.json`, `STAGEU_SNOWBALL_MANIFEST_G1_OVERRIDE_*.json` |
| U P2 | FG/EKF × {T1, U0, U+krig, U1, U1A}, 600 runs. R0 60/60. U1/U1A clear S1/S2; A fails only on N3 heading; M2 (yaw accuracy) fails | `96d02abe` | `results/STAGEU_SUMMARY_neval_B0.json`, `results/stageU/neval/` |

### 1.2 Data used

| data | path (repo) | note |
|---|---|---|
| N1–N6 RT observations (z, logP, fp_tap, truth pose) | `research/G1_PACKET_EKF_20261114/CHAR_002/S2_EKF/INTEGRITY_DIAG_001/dist_unc_m8/lut_replace/block_v2/sweep_only/paper1_v1/n1n6_snowball/OBSERVATION_FEATURES.csv.gz` | 6,389 packets. z does not depend on the seed (max difference 0). |
| N packets (odometry, x0, P0) per condition × seed | `packets_n/{B0,L2_GYRO_ARW}/seed{10..29}/N*_partial.npz` (gitignored, regenerated) | manifest `results/stage2/N_PACKETS_MANIFEST.json` (246 SHA); `code/stage2_prep_packets_check.py --regenerate` |
| truth | `packets_n/truth/N*.npz` | same manifest |
| 200-station sweep (36 yaws, 10° steps) | `.../dist_unc_m8/step3_sweep/dev_02/code/SWEEP_FEATURES.csv.gz`, `KRIGE_PARAMS.json` | 5 rows y = −0.45 / −0.3 / 0 / 0.3 / 0.45, x step 0.45 m |
| FFD observation model | `native/` (`code/setup.sh`; LP ±45 banks, 2 × 248 MB, LFS from `research/g1-sweep-heading-floor-spec-20261113`) | h_FFD at the N truth poses is precomputed in `results/corr_check/N_HFFD.csv.gz` |
| surrogate grid | `sur/ffd_grid.npz` (not committed; `gen_grid.py`) | used for S-GM data and estimator only (near-anchor error 0.23 σ_s, so not used for N evaluation) |

Code:
- estimators: `code/fgu.py` (EKF/FG, U providers), `code/fgx.py` (T1 path)
- runners: `code/stageU_run.py`, `code/stageU_ekf_screen.py`, `code/stageU_summary.py`, `code/snowball_stageU.sh`
- analysis: `code/corr_check.py`

### 1.3 Facts this plan starts from

1. **Initial heading error by seed** (x0 − truth; the seed decides it, identical on every route; P0 σ = 5°):

   | seed | 10 | 11 | 12 | 13 | **14** | **15** | 16 | 17 | 18 | 19 |
   |---|---|---|---|---|---|---|---|---|---|---|
   | error (°) | −2.4 | −2.0 | −1.1 | +1.9 | **−13.6** | **−7.6** | −4.3 | −6.8 | +1.8 | −2.8 |

   Odometry yaw drift over the first 200 packets is ≤ 0.26° for every seed.

2. **Failures appear only on N3 and N6, and depend on the arm** (P2, recovery k = first index of 50 consecutive packets with |yaw error| ≤ 2°):
   - N3 seed 14:

     | arm | T1 | U0 | U+krig | U1 | U1A |
     |---|---|---|---|---|---|
     | FG recovery k | 110 | 99 | 86 | 258 | 250 |
     | EKF recovery k | 750 | 416 | 815 | none | 1062 |

   - N3 seed 15: U0F and U1AF are normal (k = 24). U1F (k 258, heading NEES 31.2) and T1F (k 109, heading NEES 11.6) fail.
   - N6 seed 14: every arm recovers slowly (FG k 176–218, heading NEES 2.1–2.7).

3. **The s error is a (position, yaw) field** (`results/corr_check/`).
   - The yaw variable is adopted in 6/6 routes, Lψ ≈ 0.43 rad. Direct sweep measurement gives 0.24 rad; radial Lρ 0.41 vs 0.37 m.
   - Same-yaw revisits give 0.56–0.67, but only N3 has such pairs.
   - In RT there is no time component.

4. **The E method is overconfident even when the model is exact:** S-GM v2 G1 passed 2/6 at the 1.3 threshold, and EKF and FG show the same.

## 2. Purpose and significance

The single remaining failure of the best structure (U1A) is the heading on N3/N6 for seeds 14/15. This verification decides whether that failure belongs to the **error model**, which correlation modeling can fix, or to **initialization and observability**, which needs a separate mechanism such as a mirror-solution test or multiple hypotheses. The answer sets the next step:

| finding | what follows |
|---|---|
| correlated e_s causes or lengthens the lock-in (H2/H3) | s also moves from E to exact handling (GM state or differencing) with a (Δψ, Δρ) kernel → structure U2 |
| the field itself, not its correlation, causes it (H1 only) | correlation modeling cannot fix it; the capture problem is handled separately (initialization, mirror test) |
| exact handling passes G1 at 1.3 (H5) | confirms that the G1 failure was the E approximation; the post-hoc 1.51 is no longer needed |

For the papers and the measurement plan:
- An integrity claim needs the cause of its remaining failure, not only its frequency.
- In RT the "time correlation" is the sampling of a spatial field. What real measurement must separate (time vs space vs yaw) is defined here (V6), and that sets the TB3 protocol.

## 3. Hypotheses

| id | hypothesis | experiments |
|---|---|---|
| H1 | the failure is caused by the e_s field of the first part of N3/N6 (with the initial error), not by the filter structure | V2 |
| H2 | the time order of e_s (same-sign persistence) causes the lock-in, at fixed variance | V3 |
| H3 | how strongly s is down-weighted (κ, correlation model) sets the recovery time | V1 |
| H4 | the short s correlation is the path sampling of the static (position, yaw) field | V5 |
| H5 | exact GM handling of s passes S-GM v2 G1 at the preregistered 1.3 | V0 |

## 4. Arms

The range part is U1A in every arm (best in P2). Only the s treatment changes.

| arm | s treatment | new? |
|---|---|---|
| S-white | κ = 1 | trivial |
| S-E | current U1A: E, φ_s = exp(−Δd g(ρ)/L_s0) | existing |
| S-Ad | GM state b_s, same φ_s as S-E | new |
| S-Ag | GM state b_s with a field kernel φ_s = exp(−Δpos/Lρ − \|Δψ\|/Lψ), Lρ and Lψ fitted on the training routes (LORO) | new |
| (S-Dd) | measurement differencing with the S-Ad φ | optional, §9 |

Reference arms: T1 and U1A from P2. They are not rerun.

## 5. Experiments (preregistered rules)

**V0 — implementation and H5** (S-GM v2, surrogate h, N1–N6 × seeds 10–19)
- Run S-Ad and S-Ag on data generated by their own models.
- Rule: G1 as preregistered, with 1.3 and 3.9 in ≥ 5/6 routes. Fail → stop; no post-hoc threshold.

**V1 — H3** (N-eval, FFD h, seed 10, routes N1–N6)
- Initial heading offset −15…+15° in 2.5° steps (13 values) × 4 arms.
- Metric: recovery k; final yaw RMSE.
- Rule: H3 supported if, at offsets |Δ| ≥ 7.5°, recovery k differs between S-white and S-E by > 2× in ≥ 4/6 routes.

**V2 — H1** (seeds 14, 15 × N3, N6; also seeds 10 and 17 as controls)
- Variants, all evaluated with FFD h:
  1. original z
  2. z_s := h_s(truth) + μ_s (e_s removed)
  3. z_r := h_r(truth) + μ_r (e_r removed)
  4. both removed
- Rule: H1 supported if (2) recovers within k ≤ 100 in every failing case and (1) does not.
- If (2) still fails → initialization and observability.

**V3 — H2** (same cases as V2)
- Keep h(truth) + μ and replace e_s by:
  - (i) original
  - (ii) a within-ρ-bin permutation (same marginal, correlation destroyed)
  - (iii) a 50-packet block permutation (short correlation kept, long destroyed)
  - (iv) a sign-flipped field −e_s
- 20 permutations per variant.
- Rule: H2 supported if the failure rate in (ii) is ≤ half of (i) and (iii) sits between them.
- (iv) shows whether the direction of the field relative to the initial error matters.

**V4 — mechanism trace** (V2/V3 runs, no new runs)
- Heading-equivalent error δχ_k = e_s,k / (∂h_s/∂ψ)_k, with its moving average over the s integral scale.
- Compare against the estimated heading error during the capture (first 400 packets).
- Report correlation and lag. Descriptive, no threshold.

**V5 — H4** (analysis of existing data)
- Plot the drive correlations against Δψ and Δpos instead of the lag, over the static sweep kernel.
- Rule: H4 supported if the drive points lie within the sweep kernel's 95 % band for ≥ 70 % of the populated bins.

**V6 — measurement protocol** (definition only, not run here)
- TB3 sessions:
  - (a) static repeats at 3 stations × 60 s (time only)
  - (b) slow in-place rotation at the same stations (yaw only)
  - (c) the same route driven ≥ 3 times (revisits)
- Analysis: the same estimator as corr_check T1/T3. The time component is (a).

## 6. Execution

| part | estimator | where | runs (est.) | wall (est.) |
|---|---|---|---|---|
| V0 | FG + EKF, surrogate h | Snowball (FG); local or Actions (EKF) | 240 FG + 240 EKF | ~15 min at 96 proc |
| V1 | EKF | local VM or Actions | 13 × 4 × 6 = 312 | ~15 min on 2 cores |
| V2/V3 | EKF | local VM or Actions | 4 cases × (4 + 3 × 20 + 1) × 4 arms ≈ 1,040 | ~45 min on 2 cores |
| V2/V3 FG check | FG | Snowball | failing cases only, ≈ 100 | ~20 min |
| V4/V5 | analysis | Actions (no FFD needed) | — | minutes |

**GitHub Actions.** The EKF needs h_FFD at estimated poses, so the runner needs the native bundle.
- Use `actions/cache` keyed by the LFS oids of the two banks, so only the first run downloads 495 MB of LFS bandwidth.
- Use a matrix over routes for parallel jobs.
- V4/V5 need no FFD; they run like the corr_check workflow.

**Artifacts.** The Actions artifact host cannot be reached from the Claude session. Either the workflow commits its results to the branch (needs `contents: write`), or the user downloads them. Alternatively, keep the corr_check practice: reproduce locally and compare line by line.

## 7. Procedure and gates

1. **Implement** S-Ad / S-Ag / data variants in `fgu.py` and a new `stageV_run.py`.
   - Regression: U1A EKF and FG reproduce the P2 JSONs (rel < 1e-9).
   - Commit; local smoke references.
2. **V0** (gate). If it fails, stop and report. V1–V3 do not depend on it, but S-Ad/S-Ag results are uninterpretable without it.
3. **V5, V4 groundwork** (analysis only).
4. **V1, V2, V3** EKF.
5. **FG confirmation** of the V2/V3 cases on Snowball.
6. **Summary:** `results/STAGEV_SUMMARY.json` with the H1–H5 verdicts, and a decision on U2 or on separate capture handling.

Every output is written with `"x"` mode (never overwritten) and carries a manifest (argv, UTC, code and input sha256). Commits go only under `research/FG_V1_20261128` on `research/fg-v1-test-20261128`. A preregistered rule is not changed after results are seen; a deviation is recorded as in `STAGEU_SNOWBALL_MANIFEST_G1_OVERRIDE_*`.

## 8. Limits

- Seeds 14/15 are 2 initial conditions. V1 widens the initial-condition axis but only on seed 10 odometry.
- RT has no time noise. Every conclusion on "time" correlation is about the field sampled along the path until V6.
- Same-yaw revisits exist only on N3. Office RT (dense 5×, release `office-route-rf-5x-20261119`) is the candidate to add revisits.

## 9. Open decisions (to discuss before running)

1. Include S-Dd (differencing) now, or only after V0 shows S-Ad passes?
2. EKF parts on Actions with the cached FFD bundle, or on the local VM? Results come back either by a committing workflow or by a local line-by-line reproduction.
3. S-Ag kernel lengths: fitted per LORO fold on the N training routes, or taken from the static sweep (T2′, the measurement-transferable source)?
4. V1 seed: seed 10 only, or seeds 10–13 (×4 runs)?
5. Add Office RT to V3/V5 for more revisit pairs, or keep N only for this round?
