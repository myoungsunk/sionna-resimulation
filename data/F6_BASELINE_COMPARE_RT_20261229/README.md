# F6 dual-LP baseline comparison | A P1 | §7 STOP

**Disposition: FAIL for the prescribed centered grid.** The historical channels reproduce Fig. 3. No baseline configuration B or C, extensions, heading estimates, K or correlation estimates are included.

## Reproduction at the registered resolution

The entries below are means over 21 offsets of the absolute difference in fitted contrast relative to the LoS contrast. The manuscript targets are 0.013 and 0.096 to three decimals.

| Geometry | Yaw and attempt weights | First path | Total power |
|---|---|---:|---:|
| Archived R5 positions | R5 observed | 0.01323852 | 0.09610598 |
| Exact P1 coordinates | R5 observed | 0.01353572 | 0.10140458 |
| Exact P1 coordinates | 36 uniform | 0.01250593 | 0.10069736 |

The ideal P1 grid rounds to 0.013 and **0.101**. Its fitted LoS differs from the nominal pattern projection by at most 0.00001146 (mean 0.00000055). Replaying the original channels matches all 63 fitted values within 2e-14. See fig.csv, reference_original.csv, grid_original_yaw.csv and grid_replay.csv. Columns paper_los, paper_fp and paper_total are the reference, los, first and total are replay values. The last two columns are absolute deviations within the replay.

The old 21 labels pool 25 sweeps (864 records) at actual positions with measured headings. The manuscript dx labels use a survey origin of 5.3586 m. The F6 RT anchor is at 5.3564 m. Actual positions deviate from the requested grid by up to 55.2 mm longitudinally and 19.4 mm laterally. At nominal +1.8 m the sweep used (7.1663, -0.0065) m, versus (7.1564, 0) m. Total contrast is 0.899408 in the archive, 0.801650 at the grid point using the old angles, and 0.800975 with uniform headings. The geometry change with the old angles accounts for +0.005299 in the aggregate absolute total gap. Resampling the same grid to uniform headings contributes -0.000707. This is a sequential contrast, not a universal sensitivity or an attribution to one wall. At +3 m only 27 headings were available, explaining why LoS harmonic fits at that station also differ. The archive and grid should remain separate datasets.

## Reading the data

* A_P1.npz — pose index 36*i+j, dx=-3+0.3*i m and heading 10*j degrees. Channel axes are pose, ascending frequency, HFSS tag port (+, -). TX0 is the original down-facing LP_plus45. CIR uses the same order with delay in place of frequency. fp_index is zero based, shared by the ports. fp_amp holds both complex samples. eta_projected uses every eighth frequency and 5-degree yaw increments.
* A.csv — two rows per pose in NPZ order. Linear powers. P_los and P_mp_total are band means of squared magnitudes of H_los and H_full minus H_los respectively, with subtraction before squaring. P_mp_fp uses the complex difference at the same detected tap. Phase is in radians.
* A_P1_paths.npz — one row per pose and path at 6.5 GHz. amp_re and amp_im have two columns (+, -) with propagation phase included. path_id is local to the pose. interaction lists ordered events and mesh names. n_bounce counts specular reflections. Paths can vary with frequency. Use the wideband channels for CIR work.
* A_000 through A_016 and exact_017 through exact_020 are pre-pattern ray records. For the last four positions the path set changed across frequency, so each of the 257 bins was traced directly. Earlier positions use the original adaptive node method. Objects 1..24 follow scene_f6/SCENE.json material_bindings in order. Event codes 0, 1 and 4 denote padding, reflection and refraction.
* The frozen frequency bank is centered at 6.5 GHz with 257 bins at 1.95 MHz spacing (499.2 MHz endpoint span). A Hann window and 1028-point IFFT scaled by 257 reproduce the archived detector. The first sample reaching 30% of the stronger port's peak sets the common index. Contrast is the magnitude of the fitted second harmonic with a free intercept. Repeats are averaged in coefficient space before taking the magnitude.
* run_info.json records input and output hashes. SHA256SUMS also covers run_info.json. The scene includes the original provisional material assumptions. M7_RT_CONFIG.json describes the inherited solver. project.py evaluates antenna responses from the saved Jones matrices for all yaws.

## Checks and provenance

Run `python verify.py` in this directory with NumPy. It checks the grids, CIR, first taps, both center-bin channel sums, path counts, reflection counts, all summary powers and phases, the 21 fits and archive parity. Run `sha256sum -c SHA256SUMS` with a binary-safe checkout.

The Snowball scripts use the frozen external F6 runtime and antenna banks listed by hash in run_info.json. Mount this directory at /work and the pattern source at /ref, with run_f6_rt and its dependencies on PYTHONPATH. In a fresh work copy run compare.py for indices 0..16, fallback.py for 17..20, then project.py. For the archive control, gate.py reads the original R5 H_full.npy and H_LoS.npy mounted at /original_r5. reference_poses.csv contains only the required pose metadata. For the sampling control, run control.py with start and exclusive end indices (0 21), then gate.audit('grid_original_yaw', np.loadtxt('control_00.txt')). No measurements are needed by verify.py.

## Follow-up constraints

B can reuse the + pattern, but TX0 flips about x. At dx=dy=0 and yaw=0 the minus port receives 16.81 dB more LoS power than plus. Specify the physical port or the co-polar condition before tracing B. The RHCP bank has matching frequency bins and finite complex fields. Office E permits x=2..8 m at y=2.2 m with an adjusted mounting height. No Office propagation was run.
