# Rules fixed before the re-scored results (2026-12-28, asked by MSK 18:10 KST: independence of samples and handling of controls)
Work record of the runs, not a document for circulation. Old files are kept. The 192 held-out routes stay closed. No robot drive.

ALREADY SEEN when this was written: the original rotation.csv (RMSE per drive over all 562 predictions), how often each scoring observation is reused (counts only), every stored summary of the policy comparison (report.txt, report_slope.txt, verdicts*.csv, including the printed block means of the 'inside' control for 'both'), and judge.txt of the 254 routes.
NOT SEEN: any rotation error after removing the overlap, any error by turning episode, the re-judged control items below, the 10,000-draw regression intervals.

## 1 Predicting s in another direction from the turning history
Original (pilot README, 24 Dec): three measured drives Loop, Zigzag, B. A prediction uses a past s and the present s and is scored on a later s within 10 s, 5 cm, 30-60 deg. It compared the RMSE of three predictions: hold the present s, cosine projection of the present s only ("one observation"), and the two-observation formula. It gave no pass line and no interval; its reading was "better than one observation on Loop and B, worse on Zigzag".
What the original does not settle, fixed here:
 a ONE PREDICTION PER SCORING OBSERVATION: of the predictions scored on the same later s, keep the one whose present s is the latest. Chosen by time only. Shown beside it: keep the earliest, equal weight inside each scoring observation, and the 2.5-97.5 % range of 1000 random picks.
 b INDEPENDENT BLOCK = turning episode: predictions whose [past, later] time spans overlap are joined. No s is shared between episodes. Episodes, not predictions, are resampled.
 c ERROR = RMSE over the kept predictions of a drive. Difference = one observation - two observations (positive: the two-observation formula is better). Also against holding the present s. 95 % interval = 10,000 resamples of episodes within a drive, percentile, seed 20261228.
 d VERDICT per drive: "better" or "worse" needs the interval on one side of 0 AND at least 6 episodes with the same sign in all but at most one of every six (sign count >= 5/6 of the episodes). Fewer than 6 episodes cannot reach two-sided 5 % even if all agree (2 x .5^5 = .0625), so such a drive is "cannot be judged" whatever the interval says. Otherwise "not settled".
 e ALL DRIVES: B repeats the Loop route (89-99 % overlap), so there are two routes, not three. No pooled verdict is given as confirmation; the pooled difference with episodes resampled within drives is printed.
 f ADDED CONTROL: the past s alone, projected to the later direction by the cosine (same information count as "one observation" but the older s). If the two-observation formula is not better than the better of the two single projections, combining is not what helps. Same episodes, same rule d.
 g EXTRA DRIVES, not in the original, printed apart and not used to change the verdict of 1d: b_seam055, c2a, c2s, c2t, c2orig (c2orig repeats Zigzag). Same code, same rules. They add episodes, not places: one corridor, one anchor.
 Measured range is not used by this test, so the .5-15 m window changes nothing here.

## 2 Leaving out part of s by driving state (policies diag, turn, both, axis, flat; s kappa from all or from the kept s)
Original rules: plan.py, plan2.py (28 Dec) and, before them, page 10 of the policy plan (24 Dec). Verdicts are recomputed from the stored per-route results; filters are not run again.
Differences found in how the control entered, by reading the code:
 i  The plan of 24 Dec compares 'both' on the fast in-place turns and the S curve (P0F, P45F, S) with a pattern shifted INSIDE the turning s, and turn - both on the zigzag. The 28 Dec run computed the inside control but judged only the control shifted over all s (V4, M4).
 ii GAIN is averaged over 8 route families, with 0 where a policy never acts. The control gain is averaged only over the families where it acts (NaN skipped). Different denominators.
 iii GAIN uses 20 random draws, the control 5 (40-44).
 iv On the measured drives M2 and M4 count 8 drives as 8 units although B repeats Loop and c2orig repeats Zigzag.
Correction, all reported old beside new:
 V4a the shift control over the same 8 families, 0 where nothing is left out (the control pattern is then the policy itself), draws 40-44, and the gain of the same draws printed beside it. Same pass line: T and P mean > 0, at least 5 of 6 blocks.
 V4b only for 'both': inside control, families P0F, P45F, S equally: T and P mean > 0, at least 5 of 6 blocks. AND zigzag: turn - both > 0, at least 5 of 6 blocks, taken as gain(both) - gain(turn), all 20 draws. diag, axis and flat have no inside control in either plan; for turn it is empty (everything in the pool is left out). There V4b is "not defined" and does not count.
 M2r, M4r: a repeated route counts once (mean of its two drives): 6 routes, at least 5 of 6 (same three quarters as 6 of 8). M4i for 'both': inside control, 5 of 6 routes. Mean of M1 also over the 6 routes. M3 unchanged (each drive).
 "Better than fixed" = V1, V2, V3, V4a, V4b if defined, M1, M2r, M3, M4r, M4i if defined (and X1 for axis, flat), for both kappa treatments.
 The 20 rolls and the 20 starts are never counted as samples. The unit is the block (RT) or the route (measured).
 Range window: the filter kernel already ignores measured ranges outside .5-15 m. Only the range kappa takes the times of all finite ranges; its change with the window is computed and printed.

## 3 254 short routes
Same routes.csv.gz, same model. The regression of the 110 mixed routes is repeated with 10,000 resamples of routes instead of 4,000 (rule 4 of 28 Dec), generator seed 1 used as in the original order; five other seeds show the sampling noise of the interval. Everything else in judge.py already used 10,000. Verdict 4 is read by its own words: inclination coefficient positive with an interval above 0 in both s worlds.
 Dependence that the original rule did not settle: the 40 zigzags/polylines/curves are generated independently, but the 30 zigzags are 15 mirror pairs or shared centres. Sensitivity: resample zigzags by (leg angle, centre) instead of by route. Shown beside, no verdict.
