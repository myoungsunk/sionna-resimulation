# CIR v5 and v6 · R5 calibration and R13 / R30 EKF replay

This supplement keeps the [original B and C2 archive](../cir_ekf_b_c2_20261215) at its existing paths. The last upload was [b4209d8](https://github.com/myoungsunk/sionna-resimulation/commit/b4209d8d1e39ef1cbf40d0d8b30711d3edf6f5c7).

## Results and code

| Experiment | Results | Implementation and evidence |
| --- | --- | --- |
| R5, R13 B Loop and C2 Zigzag | [v5 tables](outputs/cir_v5_out) · [analysis and figures](outputs/CIR_v5_analysis) | [v5](work/v5) · [analysis](work/analyze5) |
| R13 with method-specific R5 κ_s | [B and C2](outputs/CIR_v5_kappa) | [replay](work/kappa5) |
| C6 with odometry, range and polarization | [H0, H1, H2](../c6_polarization_b_c2_20261215) | [paired checks and replay](../c6_polarization_b_c2_20261215/scripts) |
| First R30 v5 evaluation | [six runs](outputs/r30_blind_v5_out) | [code and map references](work/r30) · [claim review](work/r30/claim_review.md) |
| R30 with method-specific R5 κ_s | [tables and plots](outputs/R30_kappa_s) · [B Loop3](outputs/R30_kappa_s/08_B_Loop3_RMSE.png) | [replay](work/kappa30) |
| v6 on R5 and eight drives | [report and four CSVs](outputs/cir_v6_out) | [extraction](work/v6/cir_purification_v6.py) · [replay adapter](work/v6/replay6.py) · [aggregation](work/v6/combine6.py) |

The direct R5 experiments use the estimated κ_s for each method and model. The v6 ratio experiment uses 7.309 times the method estimate divided by the PRIMARY estimate for the same model. C6_matched and C7_fixed both use 7.309. The former uses the method's observation variance table and the latter uses the PRIMARY table.

R2 is the principal window. The other windows are box for R13 and P01 for R30. In v6 the summary table covers M5 and M4, including the B box segments. The public per-seed table includes only M5 full windows. The [job directories](work/v6) also contain M4 seed records. The same 20 initializations share each recording. Subsequent R30 comparisons reuse the six original records. The [replay notes](outputs/R30_kappa_s/06_replay_checks.json) document timing, incomplete drives and the use of LiDAR map estimates.

## Offline checks

Run from the repository root with Git LFS and Python 3.11 or newer. The checks read the published files without loading pickles or rerunning the filter.

```sh
git lfs pull --include="research/cir_ekf_v5_v6_20261215/**"
python -B research/cir_ekf_v5_v6_20261215/scripts/verify_snapshot.py
python -B research/c6_polarization_b_c2_20261215/scripts/check.py
```

## Inputs and provenance

- The [baseline archive](../cir_ekf_b_c2_20261215/README.md) contains the filter, dependencies, bench data, R5 sweep, CIR diagnostics and R13 inputs. Its CIR zip includes the R30 radio captures. The [R30 input revision](https://github.com/myoungsunk/sionna-resimulation/tree/1690fb5b0ded3da3ac2642715ceac0dfb3cae6d8) supplies the drive logs. The [input lock](work/r30/lock.json) records checksums and evaluation starts.
- The prepared [v5 calibration](work/v5/extract-1) and [v6 calibration](work/v6/cal-2) include the station coefficients and variance tables. Drive observations are in v5/extract-1 for R13, r30/*__extract-* for the six v5 R30 runs, and v6/*-ex-1 for all v6 runs under work. Repeated copies of the same transaction CSV in EKF scratch directories are omitted.
- The execution scripts and receipts document the original host layout. The job launchers depend on the local process manager and original directory layout. For the R30 source mapping, r30_input denotes the root containing ekf_export. The stand-alone [C6 replay](../c6_polarization_b_c2_20261215/README.md) documents its own command line.
- [SHA256SUMS](SHA256SUMS) covers the published files. [sources.json](sources.json) records original digests for copies with local paths or session fields removed. Hashes inside historical run records refer to the execution copies. Numeric tables and figures are unchanged. The checks establish archive integrity and agreement of saved medians with seed records. They do not establish independent validation or method adoption.

