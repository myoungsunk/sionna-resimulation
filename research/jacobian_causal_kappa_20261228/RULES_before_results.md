# Rules fixed before results: consistent derivative of the station model, causal stop detector, online kappa (2026-12-28)
Asked by MSK (18:10 KST): check the Jacobian of the polarisation observation model (EKF, observability, information), causal stop detection and online kappa (A6, adaptive system).
Work record of the runs. Common settings as in sim_validation_20261228/RULES_before_results.md: PRIMARY power calibration, 22 stations, M4, DYF off, NIS gate 10.83, both kappas corrected, start = data start, 20 seeds (10-29), RMSE at radio epochs, value of a drive = median over seeds, eight measured drives. No CURRENT runs, the 192 routes stay closed, no robot drive. Every range outside 0.5-15 m is dropped in the filter AND in every kappa.
ALREADY SEEN when this was written: all old results of the eight drives (DR 9.92, DR+range 8.04, DR+range+s 2.90 deg), old A6, old B1/B5, old policy results; step 1 of this task (derivative comparison at the reference poses, results/j1.log: 17,931 packets, opposite sign 21.7 %, rms difference .39 per m, exact slope .54 per m). NOT seen: any filter, observability, stop or kappa result with the changes below.

## Kernel
kernj.py = kernz.py with options. With derivative 'table', constant whole-drive kappa and the old stop mask it must give the old heading and position to 1e-6; otherwise nothing below is run.

## Step 2. derivative
table  = as used until now (np.gradient at the stations, interpolated).
exact  = slope of the straight line between the two stations that the evaluated model uses. MAIN: the model stays as it is and only the derivative changes.
hermite = other consistent pair: cubic Hermite curve through the same station values with the np.gradient slopes, and its own derivative. Model and derivative both change. SECOND.
zero   = no spatial derivative (only the heading derivative). Shows how much the term matters at all. INFORMATION only.
Arms DR, DR+range, DR+range+s on the eight drives. DR and DR+range do not contain the term, so they must not change.
A drive CHANGES if |new - old| of the heading median is > .5 deg or > 15 % of the old value (larger of the two, the tolerance of B0), position 3 cm or 15 %.
Conclusions tested again with the old criteria: (a) order of the three arms in the 8-drive mean; (b) s better than DR and than DR+range on how many of eight drives, heading and position; (c) 95 % bootstrap interval over drives of the paired gain excludes 0.
Observability and information, table against exact: (i) b1.py windows 10/30/90 s/whole, rank and smallest singular value; (ii) b1full.py, the four rows of MSK's table with the MATCH criteria written in RULES_B1full_B5; windows with rank <= 1 have no single null direction and are left out of the angle statistics (their number is printed); (iii) b1ref.py, T_pi and reflection rejection with measured data; (iv) b5rank.py, the row range+s; (v) heading standard deviation from the whole-drive information matrix (5 states, prior of the filter, no process noise).

## Step 3. A6 with a causal stop detector
Same condition as A6: wheel step 0 and |gyro| < .5 deg/s, held for 1 s. CAUSAL: the flag goes up only at the first sample where the condition has held for 1 s, uses samples up to now, and goes down at the first sample that breaks it. Nothing before the flag is touched. So each stop loses its first second. MAIN hold 1 s. SECOND: hold .5 s and 2 s. Update sd .03 deg/s main, .36 deg/s (ARW size) second, as in A6. Start offsets 3, 5, 10 deg as in A6.
Old criteria kept: ZUPT HELPS a filter if heading RMSE falls by >= .5 deg. s IS NEEDED BEYOND ZUPT if DR+range+s without ZUPT is >= .5 deg better than DR+ZUPT and than DR+range+ZUPT on Loop, and on >= 6/8 drives. Derivative 'table' and whole-drive kappa here, so that only the detector changes.

## Step 4. online kappa
Formula and rho parameters (whole station sweep) unchanged. rho(j,k) between packet j and the packet k before it, from the odometry up to j.
whole  = as until now: 1 + 2/n * sum over all pairs of the finished drive.
online = MAIN: the same sum over the packets received so far, divided by their number, recomputed at every packet. Nothing else is assumed; it starts at 1 and grows during the first 30 s.
online+start = as online, but not below 'sweep' during the first 30 s. SECOND.
local  = 1 + 2 * sum over the last 30 s before this packet only. SECOND.
others = constant, mean of the whole-drive kappas of the other seven drives (known before the drive). SECOND.
sweep  = constant from the station sweep alone, no drive: rho parameters with a straight path at .03 m/s. SECOND.
Both s and range kappa are changed the same way. A drive CHANGES as defined in step 2. ONLINE KAPPA IS GOOD ENOUGH if the 8-drive mean heading of DR+range+s rises by <= .5 deg, no drive changes for the worse, and conclusions (a), (b), (c) hold. NEES of heading and position (expected 3) printed for overconfidence.
Policies (which s to leave out: diag, turn, both; definitions of palo_policy_kappa_fixed_20261228, their decisions already use only the past .5 s) with online kappa: 'all' = online kappa of all s packets, 'kept' = online over the packets kept so far, per seed. Measured drives only, criteria M1-M4 of that plan (M4: 20 rolls of the leave-out pattern). The virtual criteria V1-V4 are not repeated, so no policy can be called better here; only "still not better" or "measured criteria passed, virtual ones open".

## Combined run
exact derivative + online kappa + causal ZUPT (1 s, .03 deg/s), and the same without ZUPT, all arms, eight drives. The A6 judgement, conclusions (a)-(c) and the policy judgement (derivative exact, online kappa, no ZUPT) are repeated on it.
The settings fixed for the paper are not replaced. Old values stay beside the new ones and MSK decides.
