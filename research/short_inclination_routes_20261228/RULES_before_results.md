# Rules fixed before results: short routes with many path inclinations, inside RT (2026-12-28, asked by MSK 16:34 KST)
Work record of the runs, not a document for circulation. No s value or error of the routes below was seen when this was written.
ALREADY SEEN: 48 earlier short routes (straight along the corridor: s adds nothing; 45 deg zigzag 3.67 -> 3.03 deg), eight measured drives, policies axis/flat/diag on both, off-centreline RT sweep.
B0 did not pass, so NO value below may be quoted as measured performance. Only comparisons inside RT, and a conclusion counts ONLY IF BOTH s WORLDS AGREE IN DIRECTION.
Set-up identical to B2 (same code; Zigzag of B2 reproduced to .0008 deg before this was written): W1 = RT first-path s + white packet noise .070, station model refitted from the RT sweep (10 calibration noise sets); W2 = W1 geometry + station-sweep measured-RT harmonics + pose-fixed residual field + resampled packets, measured PRIMARY calibration. Range synthetic, the same in both. Corrected kappas from each route's own path, 22 stations, no ZUPT, gate 10.83. Start error .1 m and 3 deg (1 sigma), gyro G1, wheel 1 %. s every .3 s, range every .6 s. 200 runs per route; all arms share the same noise. No CURRENT. The 192 held-out routes are not opened; new seeds 20261229.
Inclination = angle between the path and the corridor axis, folded to 0-90 deg.

## Routes
A  straight lines, 24 inclinations (-82.5 ... 90 in 7.5 deg steps) x 6 centres (dx = +-.7, +-1.5, +-2.4 m, y = 0), travel direction alternates. Three versions of every line, so length, time and distance do not change with inclination:
   A1 1 m once in 33 s (main), A2 the same 1 m six times back and forth, heading kept, 198 s (time and driven length x6, same places), A3 the middle .5 m once in 33 s (half the length, same time).
Z  zigzags of 4 legs x .75 m, leg inclination +-15, 30, 45, 60, 75 deg, turn in place 5.8 deg/s at each corner, 6 each (centre dx -1.6, 0, 1.6; two mirror images).
P  40 random polylines (3-6 segments of .35-1 m, random directions, turn in place), C 40 random smooth curves (1.5-3.5 m). All within |dx| <= 3.0, |y| <= .5 m.
Speed .0303 m/s everywhere except A3.

## Arms
DR; DR+range; DR+range+s (all s used); s left out within 7.5 deg of 0/90/180/270 deg ("axis"); s left out where the model slope is below sin15 = .26 of the largest at that place ("flat"); s left out within 7.5 deg of the 45 deg directions ("diag"). Range is never left out. kappa is not recomputed for the leave-out arms (it changed nothing before).

## Numbers and judgement
Value = heading RMSE over the radio epochs of a run, averaged over 200 runs. Unit of inference = route. 95 % interval = bootstrap over routes, 10,000.
1 s HELPS at an inclination (A1; folded, 12 routes per bin, 6 at 0 and 90) if gain = (DR+range) - (all s) has mean >= .3 deg (a tenth of the start error), interval above 0, and >= 75 % of the routes positive, in W1 and W2. "No real effect" if |mean| < .1 in both. Else "small or unclear". Same table for A2 and A3.
2 LEAVING OUT MATTERS for a rule if |mean change against all s| >= .1 deg with the same sign in both worlds and the interval excludes 0, on (a) the A1 bins where the rule removes more than half of the s, (b) the same for A2 and A3, (c) all Z, P, C routes together. Else "does not matter".
3 INCLINATION, NOT SOMETHING ELSE: Spearman correlation between the bin gain and |sin 2(inclination)| >= .7 in A1, A2 and A3 separately, in both worlds. Distance: gain at the three centre distances printed for 0-15, 37.5-52.5 and 75-90 deg.
4 MIXED ROUTES (Z, P, C): regression over routes of gain on mean |sin 2psi| along the path, log time, driven length, mean distance and turned angle (standardised). Inclination carries over if its coefficient is positive with a bootstrap interval above 0 in both worlds.
Position RMSE printed beside heading, no verdict. Final heading error printed.
EXPECTED (written before running): gain follows sin^2 2(psi-psi0): largest near 45 deg, about nothing at 0 and 90, minimum shifted by the few degrees of psi0; at 1 m a gain of .5-1 deg at 45 deg from a start error of 3 deg (about 2-4 independent s errors in the path). axis and flat change < .1 deg because the filter already gives such s almost no weight; diag loses most of the gain at 45 deg.
