# Lane A notes for the section 07 follow-up (nothing below is implemented)

Line numbers refer to `code/run_compare.py` (RC) and `code/kernel_multi.py` (KM) at 7a82dd8d.

## 1. How inputs are read
- `coefficients.json`: KM 20-29 reads it once at import from the fixed path `c6_snapshot/`. It becomes module globals AX1, AY1, H, SEEDS, GATE, COV, GRID, B0, B1. RC also uses `km.COV` / `km.GRID` directly (RC 121) for E1 noise.
- `stations_22.csv`: RC 172 reads it once at import from a fixed path into the global MODEL.
- On Windows (spawn) every worker re-imports both modules. Globals changed in `main()` do NOT reach workers, so the design must travel inside the job spec.
- RC 173 `DATA` also depends on the design: residuals `res`, `s_std`, `s_lag1` and hence the synthetic noise come from MODEL and B0/B1. Decision needed: keep the noise truth fixed at the original C6 model for all designs (recommended; otherwise each design gets different noise) and change only the filter coefficients.

## 2. Layout index / noise seed coupling
- E1/E2: `specs()` RC 166 sets realisation = layout number, so rnd_i only ever sees noise i. Seeds are [drive, 1, real, anchor] (E1), [drive, 2, real, anchor] (E2 NLOS), [drive, 3, real] (E2 s noise). They do not contain the layout, so crossing needs only a second loop in `specs()`.
- E0, and the residual part of E2: "noise" is a circular time shift of the A1 residual. `shift_for()` RC 105 seeds it with [drive, 7, layout number, anchor]. The realisation index is ignored. Crossing E0/E2 therefore needs `shift_for` to take the noise index instead of the layout number.
- line/stagger use only realisation 0 and the fixed shift j*n//4 (RC 104); they need the same 8 noise sets.
- With noise index i replacing the layout number, the diagonal (rnd_i, noise i) reproduces the stored rnd runs exactly. That is the regression check. The stored line/stagger shifts are not on this grid; keep them as an extra "noise = original" case.
- E0 one-anchor and Dual-LP runs are pure measurement: a single realisation, no noise replicate exists.
- `summarize.py` hard-codes the pairing (`rr = i`) and pools the diagonal. It must pair on the same noise index.

## 3. Slot budget and s mode
- Ranging epochs = rows with a finite range (0.6 s). Budget = round robin, anchor j used when epoch index % K == j (RC 127). Rate = all K anchors at each ranging epoch.
- s_all = s at every RF row. s_rng = s set to NaN off the ranging epochs (RC 136-137). Set through spec[6].
- `slots_per_s` counts finite measurements over the drive duration, not air time. Dropouts are not charged (Zigzag has 3). There is no record of reservations, attempts, reception, filter acceptance per slot, waiting time or packet duration in this package. True air time cannot be computed from it; only "equal transaction slots" can.
- Loop has s at 4724 of 4728 rows and at 2348 of 2351 ranging epochs; Zigzag has all.

## 4. Changes needed for the supplementary run
1. Design paths: pass a design ID -> (stations csv, coefficients json); build model and filter constants per design inside the job; add coefficient sha256 and s mode to the result key. Restrict the Table I assertion (RC 206-213) to the original design. Check difference 0 for the original design first.
2. Crossing: noise index as its own spec field (section 2), 8 layouts x 8 noise, plus line/stagger x 8.
3. Equal air time as main analysis: already budget vs s_rng, in slots. Per-link fixed rate = the existing rate schedule, reported separately.
4. Joint degradation: E2 draws range NLOS and s noise independently, and a range dropout does not drop s. Needed: (a) range-only, (b) joint, with one shared blockage state driving range bias, s noise and dropout of both. The magnitudes are assumptions; the package has no measured joint statistics.
5. Common tag bias and per-link bias: add constants in `ranges()`. Values are assumptions.
6. C4 include/exclude: C4 is a Stage 5 candidate site of 64173c59. No layout here contains it; the coordinates must come from that commit.
7. Outside measured range: V_r knots end at 2.65 m (last bin edge 3.3 m), and `np.interp` holds V_r constant beyond. The drives stay within 2.09 m (Loop) and 2.57 m (Zigzag) of A1. Many added anchors are more than 3.3 m away for 20-50 % of ranging epochs (line anchor 4: 80 % Loop, 86 % Zigzag). Flag these rows as extrapolated.
8. Metrics for replay.csv: the kernel returns only |position error| and heading error. The 2 m work point needs ex, ey and headings; 2-sigma exceedance needs P. Both must be returned from KM 125-126. Failure rate also needs the 1 s grid and output-age rule.
9. Anchor selection/hand-over with preserved covariance: absent. All K anchors are fixed for the whole run.
10. Interpolated slope: `StationModel.hs` interpolates np.gradient values at the stations. This is not the derivative of the piecewise-linear value it returns. It is forced to 0 outside the station span. Numerical comparison was not run.

## 5. Runtime
- Measured: 464 runs in 135 s with 4 workers on this PC while other lanes were running (stored run: 166 s).
- Crossed set, one design: 8 x 8 x K(2,3,4) x 2 schedules x 3 environments x 2 drives = 2304; line/stagger x 8 noise = 576; one-anchor/Dual-LP and DR = 104. Total 2984 runs, about 15 min at 4 workers by linear scaling. Each extra noise condition (joint degradation, bias) adds about one third of that. Multiply by the number of designs only for Dual-LP runs if the range coefficients stay fixed.
