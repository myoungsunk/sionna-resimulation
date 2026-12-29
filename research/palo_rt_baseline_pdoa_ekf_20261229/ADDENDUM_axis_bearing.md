# Addendum: does the response axis turn with the bearing? (2026-12-29)

Question: the rotation sensitivity of the contrast carries the factor (1 - d chi / d phi). Is this factor near 1 (axis fixed) or near 0 (axis turning with the bearing) in ray tracing and in the measured drives?

Inputs (read only): `data/F6_BASELINE_COMPARE_RT_20261229/Ideal/P3` (branch `data/f6-baseline-compare-rt-20261229`, commit 68ba23e) and `research/palo_wcl_theory_20261229/input/replay.zip` (branch `analysis/palo-wcl-theory-20261229`, commit 7aaa809). Record of the cells as run: `analysis_record_axis_bearing.ipynb` (`<inputs>/p3` and `<inputs>/replay` are those two sources unpacked).

## Ray tracing and closed forms

- `results/closed_form_axis_vs_rt_p3_locations.csv`: 2-psi fit of LoS-only and first-path contrast at 42 locations, with three ideal predictions.
- `results/closed_form_axis_vs_rt_p3_pairs.csv`: equal-radius pairs (u, -0.3) to (u, +0.3); axis change divided by rotation angle.
- `results/closed_form_axis_model_fit_to_rt_los.csv`: fit of each ideal model with a free constant offset.

Equal-radius secant: RT LoS -0.10 to +0.09, RT first path -0.14 to +0.17 (correlation of the two 0.96). Hertzian dipole received on ideal horizontal axes 0.05 to 0.79 (rmse to RT LoS 0.540); Huygens source on horizontal axes 0.02 to 0.54 (0.347); Huygens source received by Huygens ports exactly 0 (0.068; axis equal to the source axis within 1e-14 deg on a 6 m x 6 m grid). None of the ideal models explains the RT LoS axis map (constant axis: rms 5.15 deg; dipole 6.90; Huygens to horizontal 5.78): the RT axis drifts about 13 deg from u = -3 m to +3 m and by 0.3 to 3.1 deg between v = -0.3 and +0.3 m.

## Measured drives

- `results/measured_axis_bearing_slope_by_recording.csv`, `results/measured_axis_bearing_slope_sensitivity.csv`.

Model: 22-station coefficients evaluated at the signed radius; axis advanced by beta x (bearing from the centreline). Least squares on 18,078 contrasts at the LiDAR reference poses, r >= 0.5 m, 30-s block bootstrap. Check of conventions: per-recording mean RMSE 0.2333 (three coefficients) and 0.3000 (shared response), equal to the stored values of the other package.

Recordings with equal weight: beta = -0.02 (95% interval -0.12 to 0.06); RMSE 0.251 at beta = 0 and 0.477 at beta = 1. Per recording -0.32 to +0.12; every interval excludes 1; four exclude 0 (Loop, Box, Zigzag, C2-orig). With r >= 1.0 m the pooled estimate is -0.20 (-0.40 to -0.02).

## Limits

A LiDAR heading error proportional to the bearing cannot be told from beta. Lateral range |v| <= 0.6 m; one corridor, one installation. The closed forms are ideal patterns; the Table I and win-rate numbers of the other package were not recomputed here.

## Correction

An earlier chat suggestion (Huygens anchor with horizontal receive axes, d chi / d phi = (1-cos)^2/(1+cos^2) at 45 deg) is numerically right as a formula but does not describe this system; see the rmse above.
