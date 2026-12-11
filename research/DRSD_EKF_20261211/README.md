# DRSD-EKF · Track A

Question `DRSD-EKF-20261211`. The role is IMPLEMENTER. `track_a.yaml` records the source pins and research contract hashes. The experiment branch is based on the verified MB_VAR control-correction commit.

| Intervention | Implementation |
| --- | --- |
| A0 | Paired BB_ORIG, S4, DR, and R0 artifacts with source-specific replay evidence. BB_ORIG is also recomputed in the campaign. |
| A1 | Original MB_VAR mean, previous-posterior variance lookup and joint update. The joint decision replaces only the polarization measurement variance with the LORO nominal variance. The scalar polarization NIS and the joint decision are checked separately at the same prior. |
| A2 | The same motion input and frozen observer with independent range-first and polarization updates, using scalar nominal gates and Cauchy-weighted Joseph updates. |
| A3 | Adds the heading-Jacobian guard, spatial decimation and residual correlation correction. `A3_spatial_control` holds the other A3 settings fixed and disables only spatial decimation. |

The observer retains the recorded slant range geometry and range offset. Its preprocessing and frozen MB mean are unchanged on replay. A3 stores the post-range, pre-polarization pose when a polarization packet is accepted. A3 fits residual lag-1 correlation on admitted development innovations, using B0 per geometry, and takes the median across geometry cases. The correction is bounded below by one.

The outer test route is absent from every calibration step. Noise variances come from centered physical residuals of the other routes. The Cauchy range scale is the 90th percentile of absolute range residuals and the sensitivity guard is the 10th percentile of the absolute heading derivative. The grid minimizes the median, then worst, of the larger heading and XY ratios against DR. Development grid trials use zero mean to avoid reusing legacy donor fits that could include the held-out route. Evaluation Full means require route-excluded donor provenance. Seed 0 reproduces the archived motion control recipe.

The primary decision uses t ≥ 30 s, 3D `[x, y, heading]` NEES, and the last quarter of the scored duration for the zero-coverage check. Full results must meet both BB_ORIG and S4 thresholds. Native LoS uses R0, with the 5% protected-geometry limit for both heading and XY. Secondary scoring uses t ≥ 40 s and t ≥ 140 s. Guard counts use the previous control estimate to define matched eligible packets and additionally report candidate self-eligible counts.

## Run from the repository root

```powershell
python -B research/DRSD_EKF_20261211/test_update.py -v
python -B scripts/drsd_ekf.py verify --reflect <reflect-root> --rf-keys <BLOCK_C-metadata-root> --out <new-dir>
python -B scripts/drsd_ekf.py run --manifest <paired-input.json> --out <new-dir> --preflight
python -B scripts/drsd_ekf.py run --manifest <paired-input.json> --reflect <reflect-root> --out <new-dir>
```

Use a committed checkout. Fetch the legacy runtime with the historical `reflect_model/fetch_inputs.sh` layout and verify the pinned locks. For `verify`, add archived `CASES.json`, the three `INPUTS/timeline_*_Tnone.csv` files and each case `SAMPLES.json` from RF commit `047cce2acb244ec2d7badc563345ccdd1f48613f`. The bounded check verifies independent pose metadata and time keys. Original channel sample reconstruction is required in the full input receipt.

### Paired input format

- `conditions` in the manifest enumerates the 96 case, channel, bias and seed tuples. Each entry includes `case` such as `R2_aA_m0`, `channel` such as `Full`, `bias` such as `B0`, `seed`, and `data`, `a0`, `source_audit` objects with relative `path` and `sha256`.
- `data` is an NPZ with `t`, `pose_id`, `rf_t`, `rf_pose_id`, `z`, `gt`, `ds`, `gy`, `dt`, `x0`, `P0`, `R`, `mu_bb`, `mu_mb`, `anchor_xyz`, and `robot_z_m`. Units are SI and radians. Geometry comes from the archived source, and truth is used in scoring or development calibration.
- `a0` is an NPZ with `t` and `pose_id`, plus `<arm>_{X,P,range_used,pol_used,pol_nis,pol_residual}` for each required control. The BB_ORIG `<arm>_pol_nis` slot carries the source's joint NIS for parity.
- `source_audit` binds the `condition`, `data_sha256` and `a0_sha256`, records per-arm `control_parity`, `donor_training_routes` and `alignment` to verified original observation and control rows. A control case with no historical trace can use the pinned baseline recipe with a verified reference replay. The required fields are enforced in `run_track_a.source_audit`. R0 is the archived J4 with the original Native LoS observations, fixed measurement covariance, and frozen LUT. Track A uses zero donor means for Native LoS and the fixed J4 covariance as the source covariance in A1.

Execution refuses incomplete input matrices. Fit choices, comparators, seeds, and prior checks are recorded before the adoption decision. Track B begins only under one of the handoff's eligible Track A outcomes.

### Verify a completed Track A handoff

`python research/DRSD_EKF_20261211/verify_delivery.py --source RUN_DIR --inputs PAIRED_MANIFEST --raw-timing ORIGINAL_TIMING_JSON --recovered-decision DECISION_JSON --out NEW_DIR`

The verifier checks the four required outputs against the run manifest and tests RF pose ID and timestamp offsets on every paired condition. It packages the original metric and departure rows with the checked gate and timing results. The paired distributions report median, worst case and counts by mount, route and seed. Ratios compare matched scores, and departure differences compare counts on the shared reference-accurate frames. Undefined ratios and groups without eligible frames are counted explicitly. The delivery manifest pins both the experiment and reporting commits and retains the source run's exit status.
