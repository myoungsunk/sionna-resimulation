# F6 P1 • manuscript station sweeps (R5)

Use the files **in this directory** for the comparison at the manuscript poses. The directory above preserves the earlier uniform-grid experiment and its failed gate. The two datasets differ in station positions, actual headings and row count.

## Sampling and acceptance

- The 21 nominal offsets (−3 to +3 m) contain 25 recorded sweeps and 864 rows. The repeated sweeps are kept. The source RF pose ID, attempt, measured map x/y and yaw are in reference_poses.csv. All configurations use the same row order. Join by pose_id. A source ID is not a zero-based array index.
- dx in the source CSV uses the survey origin 5.3586 m. The channel and summary dx_m use the actual RT anchor x=5.3564 m. The anchor is at (5.3564,0,1.8) m and the tag at z=0.232 m. For example, the +1.8 m label uses (7.1663, −0.0065) m with physical dx=+1.8099 m. Use nominal_dx_m only to pool repeats.
- A was freshly traced at 25 locations. 18 used the original adaptive solver. Seven used the original per-bin fallback when path sets varied. For all 25, the delay, angle, event, object, Jones matrices and frequency/visibility metadata match the archived rays exactly. The maximum absolute TX0 H_full and H_los differences were 1.431e−17 and 7.246e−16 or less.
- Fig. 3 uses a per-sweep least-squares intercept and second harmonic. Average complex coefficients across repeat sweeps within each nominal label before taking the magnitude. P1_R5_check.csv compares all 63 fits against fig.csv. The largest absolute difference on Snowball was 1.23e−15 or less. Mean absolute first-path and total deviations from LoS were 0.01323852 and 0.09610598. First path was closer at 21/21 labels. LoS versus the published ideal projection had mean absolute difference 0.00444410. See gate_A.log. These are RT reproduction checks.

## Element geometry

B and C use front and rear phase centers 11.55 mm either side of the measured midpoint along body x. Each endpoint has its own RT trace. The 23.10 mm baseline follows the recorded yaw. No mutual coupling is included.

| Prefix | RX patterns | Orientation |
| --- | --- | --- |
| A | Co-located LP + and − | Body yaw |
| B | Two copies of A's LP + | Body yaw |
| C | Two RHCP antennas | Body yaw |
| B_co | Auxiliary co-polar mounting of LP + | Body yaw minus 90° |

The original TX0 is flipped about world x. At ideal nadir and yaw 0 the installed + receive port is near cross-polar. B preserves this physical port orientation. B_co addresses the separate co-polar condition in the request by rotating each LP+ pattern by −90° at its phase center. The baseline stays along body x. The same ray geometry and Jones matrices serve all three baseline projections. The auxiliary projection repeats B as a consistency check. The closest manuscript station is slightly offset from nadir.

## Channel conventions

Each configuration has a CSV, a channel NPZ and a center-frequency path NPZ. The set label P1_R5 distinguishes manuscript sampling from the earlier ideal P1 grid. A uses the co-located +45° and −45° banks in that order. Anchor TX0 is the downward-facing +45° bank. The original antenna frame is frozen.

- H_full and H_los are complex [864,257,2] in ascending frequency. CIR is [864,1028,2]. Both ports share the zero-based fp_index from the first sample reaching 30% of the stronger element's own peak. fp_amp is complex [864,2]. See gate.py for the exact Hann taper and 4× IFFT normalization. The inherited grid is 6.2504 to 6.7496 GHz (1.95 MHz spacing, 499.2 MHz span).
- Powers are linear. P_los and P_mp_total are band means of squared magnitudes of H_los and H_full − H_los. P_mp_fp uses the complex residual at the same detected tap. fp_phase_rad is in radians. Each CSV contains 1,728 element rows.
- Path amplitudes include propagation phase at 6.5 GHz. Paths can vary across frequency. For A, one row per geometric path carries both port amplitudes in amp_re and amp_im. The interaction column lists ordered interactions and scene object names. n_bounce counts specular reflections. pose_index is zero-based within the NPZ.
- Run `python -B verify.py A B C B_co` to check the reference curves, channels, delays, path sums, first taps and summary tables. Scene, solver settings, bank digests and external runtime versions are recorded in run_info.json and the parent directory. Source scripts require the frozen external F6 runtime. The published arrays can be checked offline with NumPy.


## Indices and reproduction

For B, C and B_co, a path belongs to one element. Use (pose_index, element_id, path_id), where 0 is front and 1 is rear. The path IDs are local to each element. direct_elements.json lists the indices (2 × pose_index + element_id) that needed tracing every bin. Interactions contain ordered event and mesh names.

To regenerate in a fresh scratch directory, copy the scripts, fig.csv and reference_poses.csv there. Mount this work directory at /work with the parent scene_f6, M7_RT_CONFIG.json and run_f6_rt.py. Provide the hashed external F6 runtime on PYTHONPATH, the LP banks in the original source at /ref, the RHCP bank at /work/RHCP_bank.npz and the R5 archive at /original_r5. Work from /work.

1. Run trace.py with indices 0 through 24. Use direct.py on any path-set changes. Run audit_a.py on all 25 indices, aggregate_A.py and assemble.py A. Require the manuscript check to pass before B and C.
2. Create rays, bc and co. Run bc.py 1 0 and copol.py 1 0. For parallel tracing use disjoint residues with arguments worker_count worker_index and zero-based indices. Run assemble.py BC to package the data.
3. Use verify.py for offline validation. SHA256SUMS covers the packaged files including run_info.json. Use seal.py BC to generate a new inventory only after checking the outputs.
