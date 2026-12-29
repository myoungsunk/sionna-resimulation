# F6 RT comparison on the ideal grid

[Four P1 configurations on one plot](Fig3_ideal.png) · [PDF](Fig3_ideal.pdf) · [Curve data](Fig3_ideal.csv) · [Grid overlap](GRID_OVERLAP.csv)

All coordinates here are relative to the physical scene anchor. Every location has one complete sweep at 0, 10, …, 350 degrees. The geometric midpoint and body heading are shared across configurations. Positive yaw is counterclockwise from world +x.

|Directory|Offsets in m|Positions|Poses per configuration|Configurations|
|---|---|---:|---:|---|
|[P1](P1/)|x = −3 to +3, step 0.30, y = 0|21|756|A, B, B_co, C|
|[P2a](P2a/)|x = −0.30 to +0.30, step 0.02, y = 0|31|1,116|A, B, C|
|[P2b](P2b/)|x = +1.20 to +1.80, step 0.02, y = 0|31|1,116|A, B, C|
|[P3](P3/)|P1 x at y = −0.30 and +0.30|42|1,512|A, B, C|
|[Office](Office/)|Office E, P1 offsets, x = 2 to 8, y = 2.2 in scene coordinates|21|756|A, B, C|
|[P1_1GHz](P1_1GHz/)|F6 P1, 6.0 to 7.0 GHz, 513 bins|21|756|A, B, C|

The six requested comparisons contain 18,036 configuration–pose records, including repeated grid coordinates across sets. P1 adds 756 B_co records as an orientation control. Use the relative offsets in the channels or CSV for joins across scenes and the local zero-based pose_id within a set. P1, Office and P1_1GHz have the same heading sequence. P2a and P2b have 2 cm spacing.

## Which Fig. 3 comparison?

The [manuscript sampling](../P1_R5/) uses actual positions and yaw, including repeated attempts. The [original centered-grid check](../grid_replay.csv) gave mean absolute first-path and total-power contrast departures from LoS of 0.01250593 and 0.10069736 for A. The manuscript sweep gives 0.01323852 and 0.09610598. The uniform grid therefore misses the original total-power check at the requested precision. The initial stop is preserved in the parent README. This separate ideal-grid run follows the subsequent instruction to compare the configurations on the regular grid. A at P1 reuses the verified original ideal channels with additional pose metadata. No measured positions, yaw adjustments or station repeats enter these curves.

The plot follows the Fig. 3 fit in gate.py. For each sweep, fit the normalized difference (P1 − P2)/(P1 + P2) to a constant, cos(2ψ) and sin(2ψ). The plotted η is the magnitude of the last two coefficients. For the two-element pairs, the same statistic uses front and rear powers. It does not measure phase-difference heading accuracy. The inset expands the vertical scale for the paired antennas.

## Geometry and file conventions

- The F6 anchor is (5.3564, 0, 1.800) m. Office E uses (5.0, 2.2, 1.800) m. The tag is at 0.232 m. All 42 Office meshes retain their original material bindings. See [Office checks](Office/office_check.json) and [scene provenance](office_source/office_provenance.md).
- A has co-located LP+ and LP−. B uses two LP+ elements at body yaw. TX0 faces down, which places the original LP+ receive pattern near cross-polarization at yaw zero directly below the anchor. The auxiliary B_co rotates each B pattern by −90° about its own phase center for the co-polar control. C uses two RHCP elements. For each pair, the front and rear are at ±11.55 mm along body x. Coupling is disabled. The same geometry at opposite heading with front/rear exchange is traced once and projected separately for each heading.
- In each set, poses.csv gives the midpoint and heading. Each configuration has a two-row-per-pose CSV with linear powers and phase in radians. The channel NPZ holds complex H_full and H_los as [pose, frequency, element], complex CIR as [pose, delay, element], and fp_index and fp_amp at a common detection tap. The Hann-windowed IFFT uses fourfold padding. The stronger peak across ports selects the detection port and its first sample reaching 30% of that peak sets the tap. The first-path multipath power uses the full minus LoS complex amplitude at that same tap.
- The paths NPZ stores center-frequency interactions and coefficients at 6.5 GHz. For A, amplitudes have two columns per path. For the pairs, element_id 0/1 denotes front/rear and path_id is local to an endpoint. Interaction strings retain event order and surface names. The full frequency response is stored independently. The path table describes the center bin only.
- Standard frequency bins span 6.2504–6.7496 GHz at 1.95 MHz spacing. Wideband uses 6–7 GHz at 1.953125 MHz spacing. Each run_info.json records the initial node count. The original adaptive solver refines path transitions and falls back to individual bins on incompatible path sets. For B and C direct_elements.json lists the fallback element indices. F6 solver inputs and scene are in the parent directory. The wideband pattern banks come from the same 123 HFSS inputs. See [pattern hashes](wide_source/BANK_MANIFEST.json).
- SHA256SUMS in each set covers data and run_info.json. From this folder, run python -B verify_release.py with NumPy to check hashes, coordinates, both elements, channels, CIR, taps, CSV summaries, LoS distances and coherent path reconstruction. Run python -B fig3_ideal.py with NumPy and Matplotlib to regenerate the figure. The external solver and antenna banks are only required for retracing.

## Verification

The [offline checks](VERIFY.txt) cover every configuration in every set. The six shared F6 offsets gave identical full channels, direct channels and detected tap indices for each of the three configurations and all 36 headings. Re-evaluating the center frequency on the 1 GHz band gave maximum absolute full-channel differences of 6.12e−9 for A, 4.12e−9 for B and 3.30e−9 for C. These runs use different frequency grids for adaptive tracing. See [wideband source and channel checks](P1_1GHz/wide_status.json). The raw hash list covers 1,533 projected files on Snowball.

The physical labels, sampling and solver configuration define the comparison. Heading estimators, K-factor estimates and spatial-correlation fits are separate analyses under §10 of the original request.
