# C6 EKF with the fixed-offset range model

This release records the AWPL **PRIMARY** runs on R30 Loop and C2 Zigzag.
Both start at the box. The filter uses the measured first-path polarization
observable with the original PRIMARY calibration. There is no additional CIR
purification. The [configuration](coefficients.json) and the
[22-station table](calibration/stations_22.csv) specify the model used in the replay.

## Table I comparison

The entries are medians of per-seed RMSEs over 20 identical initializations
(seeds 10 through 29, standard deviations 0.1 m per coordinate and 3 degrees).
The [Table I data](results/Table_I_kr716.csv) use degrees and centimetres.

| Trajectory | Method | Heading (deg) | Position (cm) |
| --- | --- | ---: | ---: |
| R30 Loop | H0, DR | 12.67 | 39.3 |
| R30 Loop | H1, DR + range | 40.35 | 102.6 |
| R30 Loop | H2, DR + range + s | 5.36 | 18.0 |
| C2 Zigzag | H0, DR | 6.51 | 23.7 |
| C2 Zigzag | H1, DR + range | 5.33 | 22.0 |
| C2 Zigzag | H2, DR + range + s | 2.03 | 11.0 |

The final run uses **7.16**. In the comparison files, `kr716` labels this
configuration. `kr698` and `Table_I_*` denote historical controls.
[Paired seeds](results/paired_seeds.csv) preserve unrounded values.
[H1 to H2](results/H1_to_H2.csv) uses unrounded medians.

## Reproduction

Use Git LFS for the eight NPZ files. These commands use a sparse checkout
of this directory on a machine with Git LFS installed.

```sh
git lfs install
git clone --filter=blob:none --depth 1 --sparse --branch analysis/awpl-c6-range-error-20261217 https://github.com/myoungsunk/sionna-resimulation.git c6-paper
cd c6-paper
git sparse-checkout set research/awpl_c6_range_error_20261217
git lfs pull --include="research/awpl_c6_range_error_20261217/**"
cd research/awpl_c6_range_error_20261217
python -m pip install -r requirements.txt
python -B code/verify.py --files
python -B code/calibrate.py
python -B code/verify.py
```

The reference environment used Python 3.13.15, NumPy 2.2.4 and pandas 2.2.3
on Windows. `--files` checks the materialized files against SHA256SUMS.
The default replay checks the calibration, all six cases, per-seed metrics,
Table I rounding, Fig. 6 time series, gate counts and archived error arrays.
Use `python -B code/verify.py --strict` for exact arrays and internal hashes.
Floating-point differences between platforms may change hashes.
The [strict replay log](evidence/replay_check.json) reports the actual checks.
The code reads only this directory. The following optional commands verify
all RF sampling offsets at each stride and render Fig. 6 in a new directory.

```sh
python -B code/verify.py --rate 1
python -B code/verify.py --rate 2
python -B code/verify.py --rate 4
python -B code/verify.py --rate 7
python -B code/verify.py --rate 10
python -m pip install matplotlib==3.11.1
python -B code/plot_fig6.py ../c6-fig6-output
```

## Measurement and error models

Let $d=\sqrt{(x-x_a)^2+(y-y_a)^2}$ and $\ell=\sqrt{d^2+H^2}$ with $H=1.568$ m.
The range model is

$$h_r=\ell+b_0+b_1\sin^2\theta+b_r, \qquad \sin^2\theta=d^2/\ell^2.$$

- The static offset $b_0=0.8813$ m equals the nadir median 2.4493 m minus 1.568 m. It is fixed before the fit.
- The only fitted range coefficient is $b_1=0.3258013397600511$ m. Least squares uses the 22 station medians with the intercept held fixed. The filter estimates a separate time-varying range bias $b_r$.
- Survey coordinates use the anchor at (5.3586, 0.0156) m. The drive input frame uses (3.3109063368029705, 0.00988567283302538) m. Rounded drawing coordinates must not replace these values in the replay.

For $u=x-x_a$, the polarization model is

$$h_s=c_0(u)+a(u)\cos(2\psi)+b(u)\sin(2\psi).$$

Each sweep fits the three coefficients to pose-level PRIMARY values. Consecutive
sweeps separated by less than 0.05 m along the signed axis are averaged,
giving 22 physical stations from 26 sweep records. The filter interpolates
the coefficients and their station gradients separately. It clamps values at
the endpoints and sets the spatial derivative to zero there and outside the grid.

$$\mathbf R(d)=\operatorname{diag}[\kappa_r V_r(d),\kappa_s V_s(d)].$$

The [variance table](calibration/variance_knots.csv) uses linear interpolation
in horizontal distance at 0.40, 1.40 and 2.65 m with constant endpoint values.
The diagonal covariance allows sequential scalar updates, range first and
polarization second, with a normalized innovation squared threshold of 10.83.
The five active states are $x,y,\psi,b_g,b_r$. The original kernel retains one
inactive array slot. Zero-velocity updates are off.

### Calibration details

All fitted radio parameters and both lag factors come from stationary R5 data.
The held-out unit in the variance calculation is one of the 26 **visits**.
[Conditional range residuals](calibration/station_residuals_22.csv) separately
hold out each of the 22 merged stations with $b_0$ fixed.

- $V_r$ uses 26,283 transaction-level squared range residuals. Each fold refits the slope on the remaining visits. The direct range and geometry in `inputs/range_for_Vr.csv` reproduce the original sweep transaction table.
- $V_s$ adds the squared median within-pose packet standard deviation (0.0700539755944 before squaring) to the pose-level mean squared held-out polarization residual. Both variance estimates group visits by absolute longitudinal offset with boundaries at 0.8 and 2.0 m.
- The station table and the range correlation use the pose coordinates in `inputs/poses.csv`. The archived transaction table for $V_r$ has different lateral offsets at P007 through P010. These source-specific coordinates are preserved to reproduce the archived calculation.
- For each channel, the lag-one Pearson correlation $c_1$ pools adjacent retained residuals within each pose, ordered by transaction index. The factor is $(1+c_1)/(1-c_1)$. The range channel uses valid A-leg measurements and the full static fit. The polarization channel subtracts the held-out prediction from each transaction.

| Channel | Observations | Poses | Adjacent pairs | Lag-one correlation | Computed factor | Applied |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Range | 12,983 | 895 | 12,088 | 0.7549669762 | 7.1621651186 | 7.16 |
| Polarization | 26,090 | 895 | 25,195 | 0.7950113856 | 8.7566394390 | 8.76 |

## Files and units

- `inputs/Loop.npz` and `inputs/Zigzag.npz` contain `U[t, ds, wz]` (s, m, rad/s), `txn` (transaction IDs), `X[t, s, range_direct_m]`, `Tr[t, x, y, yaw]` (s, m, m, rad) and `win[start,end]` in seconds. Direct range is available on leg A and gated to (0.5, 15) m. The reference trajectory provides initialization and scoring.
- `results/series/` contains seed-level CSVs (heading in degrees, position RMSE in **metres**), NPZs (`t` in seconds, signed `h` in degrees, `p` in **centimetres**) and JSONs with internal hashes. Epochs index rows and seeds index columns.
- [Fig. 6](figures/Fig6.pdf) shows signed heading errors. The same seed is used for all three arms on each route, chosen at the lower median of H2 heading RMSE (Loop 19, Zigzag 18).
- [Update frequency](results/rate/update_rates.csv) varies RF sampling through `(txn // 2) % stride == offset`. Odometry, gyro and time remain fixed. Equivalent speed describes sampling distance only. The [rate replay](evidence/rate_replay_check.json) checks 960 H2 seed cases including the full rate.
- [Provenance](evidence/source.json) identifies the parent commit, input and script hashes. [Original verification](evidence/original_verification.json) records the historical work directory, including controls. [Original scripts](evidence/original_code) preserve that layout for reference and depend on the historical workspace. Two local paths in `prepare.py` now use `R30_STAGE_DIR` and `EKF_REFERENCE_DIR`. Use [code](code) for a standalone replay from the included inputs.
- The parent tree retains the [CIR and EKF archive](../cir_ekf_b_c2_20261215), [later CIR tests](../cir_ekf_v5_v6_20261215) and [PRIMARY recalibration](../awpl_rxlevel_recal_mw_20261213). This release starts at the exported stationary measurements and drive arrays. No hardware or raw ROS extraction is required for verification.
