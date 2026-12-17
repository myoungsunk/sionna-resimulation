# CIR and EKF · v7, coverage and covariance comparisons

This supplement continues [v5, v6 and R30](../cir_ekf_v5_v6_20261215) from [594510c](https://github.com/myoungsunk/sionna-resimulation/commit/594510c02f5365feb3c820e97be60ca1f4b52831). The [first B and C2 archive](../cir_ekf_b_c2_20261215) and the [C6 replay](../c6_polarization_b_c2_20261215) retain their original paths.

## Results, code and data

| Study | Results | Implementation and intermediate data |
| --- | --- | --- |
| v6 comparison on R5 and eight drives | [Report](outputs/CIR_v6_analysis/00_v6_KO.md) · [Tables](outputs/CIR_v6_analysis) | [Analysis](work/analyze6) |
| v7 polarimetric processing | [Prototype results](outputs/cir_v7_proto_out) · [Report](outputs/CIR_v7_analysis/00_v7_KO.md) | [Extraction and EKF](work/v7) · [Analysis](work/analyze7) |
| Port timing and firmware interpretation | [Timing comparison](outputs/CIR_port_timing/port_timing_KO.md) | [Checks](work/clocks) |
| StrongGuide and RX backoff at five alpha values | [Report](outputs/CIR_v7_alpha/00_alpha_KO.md) · [R5 and drive tables](outputs/CIR_v7_alpha) | [Study and calibration](work/alpha7) |
| Measured 95% coverage across methods | [Report](outputs/CIR_coverage95/final.md) · [Per seed](outputs/CIR_coverage95/per_seed.csv) | [Per-epoch arrays and kernels](work/coverage) |
| F6 simulated RF on R13 B Loop and C2 Zigzag | [Report](outputs/SIM_coverage95/final.md) · [Tables](outputs/SIM_coverage95) | [Replay](work/simcov) · [Station inputs](inputs/F6_RF_PACKAGE_20261210) |
| Calibration and integrity metrics | [Definitions and sources](outputs/integrity_metrics_KO.md) · [Calibration](outputs/integrity_calibration.csv) | [Calculations](work/integrity) |
| C6 PRIMARY and StrongGuide at alpha zero | [Report](outputs/CIR_integrity8/final.md) · [Diagnostics](outputs/CIR_integrity8) | [Residual and innovation records](work/integrity8) |
| C0 and C6 with posterior covariance held fixed | [Report](outputs/CIR_C0_C6/final.md) · [Drive comparisons](outputs/CIR_C0_C6/by_drive.csv) | [Analysis](work/c0c6) · [Contract](work/c0c6/contract.md) |

## Check a checkout

Run from the repository root with Git LFS, Python 3.11 or newer, and NumPy for the optional numeric check.

```sh
git lfs pull --include="research/cir_ekf_v7_coverage_20261217/**" --exclude=""
python -B research/cir_ekf_v7_coverage_20261217/scripts/verify_snapshot.py --numeric
```

The verifier hashes all published files listed in [SHA256SUMS](SHA256SUMS) and checks seed membership in seven tables. With `--numeric` it reads the 16 C0/C6 PRIMARY files under `work/coverage/<drive>-main-1`. It pairs the time grid `t`, error vectors `e` and posterior covariance blocks `P3` for the same drive, seed and epoch, then checks all four error and covariance combinations against the archived 95% hit counts. It reads NumPy arrays with pickling disabled and leaves the EKF outputs untouched.

## Inputs and provenance

- The earlier archives supply the original measurement packages and prepared R5, R13 and R30 inputs. See the [coverage lock](work/coverage/lock.json) and [R30 source revision](https://github.com/myoungsunk/sionna-resimulation/tree/1690fb5b0ded3da3ac2642715ceac0dfb3cae6d8).
- The [F6 study manifest](work/simcov/study.json) records the RF input digests. The trajectory files are already at [94526b1 on the F6 data branch](https://github.com/myoungsunk/sionna-resimulation/tree/94526b1c9f8a255ea54c5729649500a8e7245869). The expected local checkout name under `inputs` is `F6_MEASTRAJ_RT_GITHUB_20261213`. Only the six referenced files of the separate stationary package are included here. Its own checksum list describes the larger source package.
- [sources.json](sources.json) maps expanded ZIP deliveries, duplicate input caches retained in the first archive, and original hashes for copies edited for publication. Numeric tables, figures and binary data preserve their source bytes. Host paths and process metadata were removed or replaced with relative paths and stable labels. The F6 input root can be set with `CIR_F6_ARTIFACTS`. Hashes embedded in historical run records apply to the original execution copies.
- The archived experiment scripts document the original workspace, pinned revisions, local governance files and job manager. Some launch and aggregation scripts require that environment and the original run logs. The verification script above runs directly on this supplement. Process registries, private logs, editorial drafts and rendering previews are excluded.

## Interpretation

The eight drives comprise two R13 and six R30 records. Seeds 10 through 29 vary initialization on the same records. Five R30 records missed the timing alignment criterion. The F6 experiment reuses measured motion inputs with simulated radio observations, simultaneous ports and no added receiver noise. The fixed-covariance comparison swaps saved posterior blocks during evaluation only. Coverage and consistency diagnostics alone cannot establish operational safety or a probability of missed alarms. These records document research self-checks. Method adoption and independent validation remain separate decisions.

