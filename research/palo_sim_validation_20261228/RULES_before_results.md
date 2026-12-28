# Rules fixed before results: B0, B1, B3, A2, A3, A5 (2026-12-28, approved by MSK 15:01 KST)
Work record of the runs, not a document for circulation. No result of the runs below was seen when this was written. ALREADY SEEN (so not blind): measured errors of all eight drives; RT s + measured range results (Loop 2.60, Zigzag 2.64 ...); stored A3/A5 values with the old kappas.

COMMON. PRIMARY power calibration, 22 stations, both kappas corrected (kapset.py formula, path of each drive's odometry), 20 filter seeds (10-29), start = data start, NIS gate 10.83, no ZUPT, RMSE at radio epochs, value of a drive = median over seeds (then over noise sets). Eight drives: Loop, B, b_seam055, c2a, c2s, Zigzag, c2orig, c2t. No CURRENT runs. The 192 routes stay closed.
Tolerance: heading max(0.5 deg, 15 % of measured); position max(3 cm, 15 % of measured).

## B0 sim-to-real gate
Unchanged measured parts: gyro, wheel odometry, reference track, time stamps and missing samples. (So DR is identical by construction and says nothing.)
s worlds:  S1 = RT first-path s at every pose (confirmed mounting) + white packet noise 0.070; station model, V_s, rho parameters refitted from the RT sweep with the same noise.
           S2 = S1 geometry + what the STATION SWEEP shows RT misses: per-station harmonic difference measured-RT (c0,a,b interpolated in dx, same for every y) + pose-fixed remainder as a Gaussian field conditional on the sweep, covariance v exp(-dpsi/Lpsi) exp(-d/Lx) fitted to the sweep + in-pose packet deviations resampled from the sweep by distance zone. The sweep of this world IS the measured sweep, so the filter uses the measured 22-station calibration.
           S0 = measured s (for attribution only).
range worlds: R0 = measured range. R1 = slant range + b0 + b1 sin2 + pose-fixed error (Gaussian field conditional on the sweep, same form) + in-pose packet deviations resampled by zone + one constant per drive ~ N(0, sigma_rep), sigma_rep = scatter between repeated sweep visits of the same station. Filter range calibration = measured sweep.
Nothing is tuned on the drives. 20 noise sets.
VERDICT world = S2 x R1 (fully synthetic radio). B0 PASSES if (1) Loop AND Zigzag are inside the tolerance in heading AND position for DR+range AND for DR+range+s; (2) the order of the three arms in heading equals the measured order on Loop and Zigzag; (3) heading of DR+range+s is inside the tolerance on >= 6 of 8 drives. Otherwise NOT PASSED.
The same three tests are printed for S1xR0, S1xR1, S2xR0 as information; passing one of those is not passing B0.
Secondary, not a pass: is the measured value inside the 5-95 % range of the 20 noise sets (20-seed medians)?
ATTRIBUTION if not passed: replace one part at a time by the measured one (S0xR1 = only range synthetic, S2xR0 = only s synthetic). The part whose replacement alone moves a drive outside the tolerance is named; if both do, both; if neither alone does, "only together". Per drive listing.

## B1 observability
State x,y,psi,b_g,b_r in units 0.1 m, 0.1 m, 1 deg, 0.1 deg/s /10 (=0.01 deg/s), 0.1 m. Gramian sum of (H Phi)' R^-1 (H Phi) along the reference track, R = V (no kappa: rank does not depend on it). Singular values = sqrt of eigenvalues. Numerical null: < 1e-6 of the largest. Windows 10, 30, 90 s and whole. Arms DR, DR+range, DR+range+s with measured and with RT station model.
MSK's rank table has not arrived. My derivation, written before the numbers (whole track): DR 0. DR+range: general motion 4 with null = rotation about the anchor; straight line passing beside the anchor 4; straight line exactly under the anchor 3; turning in place 1. DR+range+s: general motion 5; line beside the anchor 5; line under the anchor 4; turning in place 4. The comparison with MSK's table is done when it arrives.
Initial-state tests: start at (a) T_pi = position and heading turned 180 deg about the anchor, (b) mirror = position and heading mirrored about the polarisation axis at the start (psi0 of the measured station model), (c) heading only mirrored. Drives: all eight, measured s and range; and S1xR0 (5 noise sets). 20 seeds. Seed classes by heading error RMSE in the last half: truth (< 10 deg), alias (< 10 deg from the transformed track; for a), other. "s removes the ambiguity" for a start type if >= 16/20 seeds are truth on Loop and on Zigzag.

## B3 y dependence
RT sweep, confirmed mounting, y offset 0, +-0.2, +-0.4, +-0.6 m, dx = -3.3 ... 3.0 step 0.3 (22), 36 headings = 5544 poses, noise free. Per position s0 (mean), eta (2psi amplitude), psi0.
Filter: RT s (S1) and measured range on the eight drives, 5 noise sets, x-only table (y=0 column) against the (x,y) table, same grid, same R.
"y may be ignored" if median |psi0(x,y)-psi0(x,0)| over |y| <= 0.4 is <= 3 deg AND the mean heading gain of the (x,y) table over the eight drives is <= 0.5 deg. Secondary (exploratory): measured s with the measured station model plus the RT y-difference.

## A2 initial heading limit (measured)
Loop and Zigzag, initial heading offset 0,3,5,10,15,20,30,45,60,75,90 deg, both signs, + the usual 3 deg / 0.1 m seed noise. P0 of heading 3 deg as in the paper (main); P0 = max(3, offset) (secondary). Starts: data (main), box (secondary). Arms DR+range and DR+range+s. Converged seed = last-half heading RMSE < 10 deg. Limit for a sign = first offset where < 50 % of seeds converge (linear interpolation). Prediction from the candidate spacing 2|D| and pi-2|D|, D = psi - psi0 at the start: limit |D| toward the axis, 90-|D| away from it. CONFIRMED if |limit - prediction| <= 10 deg for both signs on both drives.

## A3 ablation (measured, eight drives)
{first-path, total received power} x {e_r(theta) on: b0+b1 sin2 | off: one constant fitted to the stations} x {kappa 1 | old lag-one | corrected}; everything (coefficients, V, kappa) refitted from the sweep for each cell. Total power = receive level through the inverse PRIMARY receive-level curve, same reception averaging as first path. A factor HAS an effect if the mean over the eight drives differs by >= 0.5 deg and >= 6/8 have the same sign, judged on DR+range+s with the other factors at the default (first path, e_r on, corrected kappa); the other cells and DR+range are printed.

## A5 consistency (measured, eight drives)
NEES of (x,y,psi), expected 3: consistent if inside 1.5-6 (factor two). NIS expected 1 with kappa-inflated R is below 1 by construction, so the test is the THINNED filter: keep one in round(kappa) updates of each sensor with R = V (kappa 1), mean over 10 offsets. Consistent if the NIS mean is inside 0.5-2. Both kappa sets printed.
