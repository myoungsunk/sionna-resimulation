# Dual-port CIR and EKF replay · 2026-12-15

This directory contains the measured and simulated CIR exports, diagnostics, six v4 observation series, and two EKF sensitivity studies for R13 B (Loop) and C2 (Zigzag). The parent revision is [the mW recalibration archive](https://github.com/myoungsunk/sionna-resimulation/tree/d74370a5bcdcb331b400d5a2402add79b313534d/research/awpl_rxlevel_recal_mw_20261213).

## Start here

Use Git LFS. GitHub source archives may contain pointers. On Windows, choose a short checkout path and enable long paths if needed. To fetch just this research directory from a shell:

```sh
git lfs install
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 --single-branch --branch analysis/cir-ekf-b-c2-20261215 https://github.com/myoungsunk/sionna-resimulation.git cir
cd cir
git lfs pull --include="research/cir_ekf_b_c2_20261215/**"
cd research/cir_ekf_b_c2_20261215
python -X utf8 scripts/verify_snapshot.py
```

The checksum check needs Python 3.11 or newer. The original environment used CPython 3.13.15 on Windows. For the input checks and replay, install the pinned packages in a virtual environment. The EKF loads archived pandas pickle files. Use the input check only with a trusted checkout.

```sh
python -m pip install -r requirements.txt
python -B -X utf8 scripts/verify_snapshot.py --load-inputs
python -B -X utf8 work/ready/start/load_cir.py
```

## Directory map

| Location | Contents |
| --- | --- |
| [work/ready/start](work/ready/start) | Six 128-row examples, array schema and reader |
| [work/ready/sim](work/ready/sim) | R2 and R5 simulated Full and same-frame Native LoS, with source URLs |
| [work/ready/meas](work/ready/meas) | Measured R5 station sweep, C2, absorber 03 and reflection 02. Raw slots, timestamps, FP indices and source keys |
| [work/src](work/src) | Original R5/R30 archive, both bench archive parts and R13 B/C2 tag captures. R30 was not evaluated here |
| [work/diag](work/diag) | Receiver diagnostics, calibration, PRIMARY masks and R5 pose labels |
| [work/pose](work/pose) | B and C2 measurement positions and source checksums |
| [outputs/cir_v4_B](outputs/cir_v4_B) | B I/Q and diagnostics in inputs, v4 observations and results. Includes [direct comparison](outputs/cir_v4_B/07_B_C2_comparison.csv) |
| [outputs/cir_v4_out](outputs/cir_v4_out) | C2 v4 results. Use the clock-preserving [C2 inputs](work/v4/ekf_input) for replay |
| [outputs/ekf_v3_ablation_out](outputs/ekf_v3_ablation_out) | Eight range variance and correlated error settings, summaries, per-seed rows, traces, checks |
| [outputs/ekf_v3_continuity_out](outputs/ekf_v3_continuity_out) | Nine grid and variance settings, Jacobian samples, summaries, per-seed rows, B traces, checks |
| [outputs/CIR_v2_analysis](outputs/CIR_v2_analysis) | Earlier comparisons, figures and Korean notes |
| [stage](stage) | Frozen upstream EKF code, sweep and ICP caches, input logs and EQ5 fitter |
| [sources.json](sources.json) | Input revisions, Git blobs, LFS object IDs, hashes before path normalization |
| [SHA256SUMS](SHA256SUMS) | Digests of every file in this directory except the digest list itself |

The full NPZ files are also available together in [work/gemini_full](work/gemini_full). Equal LFS object IDs reuse the same bytes. B was added later and has a separate [input folder](outputs/cir_v4_B/inputs). Generated ZIP wrappers from the original exchanges are represented by their contents. Historical ZIP names and checksums in outputs describe those exchanges. Per-stage notes describe the data available at that stage. Labels and masks for later experiments supersede earlier provisional notes.

## Reproduce the two EKF studies

Run from this directory. Choose fresh output directories. These commands use the same observations and zone tables for both routes. Keep ABL_PART, CONT_PART, ABL_PARITY_ONLY and CONT_PARITY_ONLY unset. Leave the archived outputs untouched.

```sh
python -B -X utf8 work/abl/ekf_v3_ablation.py --stage stage --r5-dir work/v4/ekf_input --b-dir work/v4b/run --c2-dir work/v4/ekf_input --out-dir replay/ablation
python -B -X utf8 work/cont/ekf_v3_model_continuity_test.py --stage stage --r5-dir work/v4/ekf_input --b-dir work/v4b/run --c2-dir work/v4/ekf_input --out-dir replay/continuity
```

Compare numerical fields by run, basis, segment, config, model, arm, method and seed as applicable. The archived reports also contain post-run checks, timings and provenance added during assembly. The original build partitioned work by route, basis and model. Serial replay can change row order. The supplied drafts are preserved as `as_supplied.py` in each study. Use the named scripts above for the executed versions.

The ablation covers both M4 and M5 in all eight H2 settings. All selected trace transactions are retained. Each B box lap uses its own attempted updates for NIS and rejection rates. C0 and C4 in the continuity study reproduce the corresponding S0 and S1 matched baselines. The checks are recorded in the two 04 JSON reports.

## Earlier analyses and source code

- [Original export and pairing](work/make_measured.py), [simulation conversion](work/make_sim.py), [diagnostic export](work/diag_export.py) and [CIR reader](work/load_cir.py).
- [First analysis](work/cir_tracks_123_and_pack_fixed.py), [v2](work/cir_tracks_134_v2.py), [v3](work/cir_measured_upperbound_v3.py). Each accepts `--cir-dir work/gemini_full --diag-dir work/diag --out-dir <new-directory>`. Results are in the three gemini folders under outputs.
- [v4 R5 and C2 extraction](work/v4/cir_v4_extract_and_fit.py), [C2 filter](work/v4/cir_v4_run_ekf_c2.py), [B extraction](work/v4b/extract_b.py), [B filter](work/v4b/replay_b.py) and [B trace arrays](work/v4b/R2). For v4 extraction the archived fitter is in `stage/eq5/eq5_code.zip`. The C2 EKF input restores all 34 original transaction fields to preserve nanosecond precision. See [the comparison](work/v4/extraction_checked.json).
- The original export, preparation, plotting and worker utilities are historical references. Some depend on the original capture layout, governance files, external source downloads or process manager. The EKF commands above start from prepared tables and require none of those services. Machine-specific roots in selected helpers and manifests were replaced with relative locations. The package checksums cover the published copies.

## Interpretation

B and C2 are each one partial R13 recording. The 20 seeds change initialization only. B includes a partial second lap. R2 and box differ in both initialization time and the scoring interval. The R5 sweep supplies 26,090 common transactions over 895 eligible poses. B has 2,695 usable s observations and C2 has 1,407 before windowing. R2 evaluates 2,316 B and 1,375 C2 transactions including range-only cases.

The 22-point grid merges neighboring x locations less than 5 cm apart. This also refits the elevation range bias. The continuous variance is piecewise linear. Only C8 uses PCHIP for the s-model coefficients. The 6.98 multiplier was specified for the comparison. Its exact derivation depends on residual centering. The [range check](work/abl/range_check.json) records the tested conventions. Neither measured route has same-frame Native LoS labels. These files record offline comparisons and implementation self-checks. No method has been adopted by this upload.

