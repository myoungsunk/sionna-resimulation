# Snowball handoff — VERIFY-HC-001 (plan `VERIFY_HC_PLAN.md` v2)

Branch `research/fg-v1-test-20261128`, folder `research/FG_V1_20261128`. The plan (v2) is the source of every rule; this file only says how to run it.

## 1. Run order

There are three stops. Commit and push after each one.

```bash
git pull
cd research/FG_V1_20261128/code
bash snowball_stageV.sh 96 "P0 V0"   # stop 1: gate. Read results/STAGEV_SUMMARY_V0.json
bash snowball_stageV.sh 96 "V1"      # stop 2: commit results/STAGEV_V3_CASES.json (+ V1 outputs) before V23
bash snowball_stageV.sh 96 "V23"     # stop 3: V2/V3, H1/H2/H7, STAGEV_SUMMARY.json
```

**P0.**
- Checks the packets (SHA) and the surrogate grid.
- Regression: S-E (EKF, full route) must reproduce the P2 U1AE ANEES on N1/N3/N6 to rel < 1e-9.
- Reproduction of the 7 local smoke runs in `results/stageV_smoke_local/` (EKF and FG, nominal / perm / control / sgm3) to rel < 1e-9.
- Any failure → stop.

**V0 gate** (`STAGEV_SUMMARY_V0.json`):
- `gate.failure_definition_ok` must be true. This is the false-failure rate of the primary failure definition on S-Ad own-model runs (FG, floor), and it must be ≤ 5 %. If it is false, stop: V1–V3 wait for a re-registered definition (plan §4).
- `arms.*.H5_passed` is H5. A failed H5 does not stop V1 for S-white / S-E, but S-Ad / S-Ag results are uninterpretable without it (plan §7).

**V1 → V23.** `STAGEV_V3_CASES.json` is written by `stageV_summary.py v1`. It fixes the V2/V3 cases and must be committed before V23 starts. If `v3_run` is false (no S-E FG failing cell), skip V23; H2 stays undecided.

## 1b. After the V0 H5 failure (user decision 2026-11-30, `results/STAGEV_DEVIATION_V0_H5_20261130.json`)

Run V1–V3 with S-white and S-E only. Every rule is unchanged; H5 stays failed and H3b is undecided.

```bash
VARMS="S-E S-white" bash snowball_stageV.sh 96 "V1"    # 664 jobs (FG nmax 400 + EKF), then commit STAGEV_V3_CASES.json
VARMS="S-E S-white" bash snowball_stageV.sh 96 "V23"
```

## 2. Jobs

| phase | jobs | content |
|---|---|---|
| V0 | 1,320 | sgm3 (surrogate h, full route) × N1–N6 × seeds 10–19 × {S-Ad, S-Ag-S, S-Ag-L} × {F, E} × {judged (range w white), control (x0 = truth, P0 1 cm / 0.5°), original model}; plus cross runs (S-Ad on S-Ag-L data and the reverse, w white) |
| V1 | 1,636 | neval (FFD), seed 10, nmax 400: Δ −15…+15° step 2.5° × P0 {5°, 15°} × 5 arms × {F, E} × 6 routes; x0 = truth baseline (60); swap check (16) |
| V23 | ≤ (cases) × 2 est × (5 arms × 4 V2 variants + 3 arms × (5 B × 20 draws + flip)) | the failing cases, the Δ = 0 controls and the N3/N6 seeds 14/15 extras from STAGEV_V3_CASES.json |

**Wall time.** It is not fixed in advance (plan §6). Use V0 to measure the per-arm FG time first (the `wall_s_mean` field). If V23 is too long, cut in this order: first drop the extras, then go from 20 draws to 10. Neither changes a rule.

## 3. Return

Commit and push:
- `results/stageV/{sgm3,neval}/*.json`
- `results/STAGEV_SUMMARY_V0.json`, `STAGEV_SUMMARY_V1.json`, `STAGEV_V3_CASES.json`, `STAGEV_SUMMARY_V23.json`, `STAGEV_SUMMARY.json`
- `results/STAGEV_SNOWBALL_MANIFEST_*.json`
- `results/stageV/logs/{jobs_*.txt,*_summary.log,FAILED.txt}`

Do not commit `traces/`.

## 4. Implementation notes (plan v2 §7)

**Code** (`fgu.py` untouched):

| file | content |
|---|---|
| `fgv.py` | 5 s-treatment arms; several unit GM states with keys excluded from relinearization (exact) |
| `stageV_run.py` | one run, every option of the plan |
| `stageV_summary.py` | v0 / v1 / v23 / final |
| `stageV_fit.py` → `STAGEV_S_LENGTHS.json` | S-Ag lengths |
| `stageV_prep.py` → `STAGEV_MIRROR.json`, `stageV_prep/DENSE_HFFD.csv.gz` | mirror angles; dense-RT h_FFD for V5 |
| `stageV_v5.py` | V5; GitHub Actions workflow `fgv1-verify-v5.yml`, triggered by a push of `actions/V5_RUN` |

**Failure** (primary): `floor.fail` = heading NEES (floor) > 10.83 for ≥ 50 consecutive packets.
- Secondary fields: `nh_ma50_max`, `nh_lock_max` (3.84), `recovery_k_c`.
- `yaw_err_deg_first400` is the trace for V4.

**V3 draws:** the standardized s error of the whole route, cut into blocks of B and drawn in random order. The run then sees the first 400 packets, and the result is rescaled by σ_s at the destination.

**Mirror angle** (`STAGEV_MIRROR.json`), θ_m(K) for K = 100 / 200 / 400:

| route | θ_m (°) | ΔJ |
|---|---|---|
| N1 | 61.9 | 0 at K 100 and 200 |
| N2 | none | — |
| N3 | +11.4 | 0 at K 100 and 200; gone by K 400 |
| N4 | 3.9 | 0 up to K 400 |
| N5 | 15.8 | 8.7 at K 100 |
| N6 | −10.9 | 0.4 at K 100 |

**Local pipeline test** (EKF, N3 / N6, 2 seeds, 2 draws). The whole chain v0 → v1 → cases → v23 → final ran without error. These numbers are EKF and not verdicts:
- N3 S-E fails at Δ = −10…−15°, and recovers at Δ ≥ −7.5° and at every positive Δ.
- N6 S-E fails at −12.5 and −15°.
