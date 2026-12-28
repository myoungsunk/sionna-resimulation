# Second audit (MSK, 2026-12-28 20:10 KST): five of its eight points. Written before the recomputation
SEEN: every per-drive number and every verdict over eight drives; the audit's own statements. Seen while locating the causes: the stored NPZ hold the old variance share, their time stamps are ten seconds older than the fix in worlds.py; Loop with 4 anchors returns from the 180 deg start; the label problem of b3.log. NOT SEEN: any comparison with repeated routes joined, the real packet counts of A5.
1 B0. Corrected code (variance share taken before the Cholesky step overwrites S), same random numbers, old filter, all 20 noise sets, eight drives. Compare: field shares, the synthetic s and range of every packet, every filter output of b0.csv. Written to new files; the old NPZ stay.
2 180 deg start. Text search over the folders of this validation, all project files and all GitHub branches. No run.
4 REPEATED ROUTES (AoA, added anchors, two tags; measured and RT; old and new filter).
  Unit = route, as in sample_independence_recheck_20261228: B repeats Loop, c2orig repeats Zigzag; a repeated route counts once (mean of its two drives). 6 units instead of 8.
  Verdict: 95 % bootstrap interval of the paired gain (10,000 resamples of the 6 routes, percentile, seed 1 as before) without 0 AND at least 5 of 6 routes with that sign (5 = the same three quarters as 6 of 8, rounded up). RT: both s worlds must agree, as before.
  Baseline kappa (1, 10, 40) = best on the mean over the 6 routes (MAIN). Shown beside it: kappa kept from the 8-drive mean.
  Bias threshold "s better" = lowest bias level from which every higher level is "s better"; "baseline better" = highest level up to which every lower level is "baseline better". Crossing of the mean gain by linear interpolation.
  Six routes from one corridor and one anchor remain few: 5 of 6 equal signs happen by chance with p = .22 two-sided, so the interval carries the verdict.
  The same counting (6 of 8 drives) stands in B6 and A3; they are re-counted with the same unit (>= 5 of 6), from stored values.
6 A5. n_s, n_r = number of packets really left after thinning, and the number the filter really used (time inside the odometry). Filter values must stay the same.
7 B3. Summary of |d psi0| for |y| <= .4 m with and without the centre line, each labelled with what it contains. Pass line 3 deg as before.
