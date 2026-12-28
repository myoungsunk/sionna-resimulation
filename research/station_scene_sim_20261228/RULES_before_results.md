# Rules, written before any new-scene result (2026-12-28, 17:02 KST)
Plan approved by MSK 2026-12-28 16:58 KST: "고친 계획대로 돌리기". Question: does "calibrate outside, not inside" survive a change of anchor height and drive range?

## Seen before writing this (not blind)
- Order gate already previewed in the base scene: RT s only, 8 drives, 5 noise sets, measured range (inner minus outer 1.07 deg full / 1.61 own, 8/8); RT + measured difference, 4 drives (c2t, c2orig, b_seam055, c2a), 5 noise sets, measured range (5.39 / 7.78, 4/4).
- Measured 8 drives: 3.72 / 5.36 deg, 8/8. b_seam055 is badly reproduced with the difference (22 stations 10.8 deg, measured 3.02).
- The 2.23 m anchor was traced once for timing and path length only. No s of any new scene was looked at.

## Scenes
Anchor z 1.8 / 2.23 / 2.73 m, tag z .232 m (H = 1.568 / 1.998 / 2.498), range k = .7 / 1 / 1.25 (1.25 only for the higher two): 8 scenes, base = 1.8 m, k 1. Corridor F6. For z 2.73 every vertex at z 2.7 (ceiling, wall tops) goes to 3.2 m; other scenes keep 2.7.
Drives: the 8 measured ones. x, y about the anchor and odometry ds times k; time, gyro, heading, missing epochs unchanged. The 26 sweep visits (22 stations) are scaled the same way. Variance knots, distance zones and the station merge gap times k. Lags, correlation-length bins and the 1.2 m rule of the kappa fit stay in metres.

## s conditions
q0 = pose at which the measured difference (measured - RT on the station sweep: harmonics per station, conditional Gaussian remainder, in-pose packet deviations) is read.
- rt    : RT s + white packet noise, sigma = measured in-pose sigma. No difference.
- angle : RT s + difference read at (dx, dy) * 1.568/H, i.e. at the same elevation angle.
- place : RT s + difference read at the same dx, dy in metres, dx held at the sweep ends beyond them.
In the base scene angle = place. The remainder is drawn once per noise set for the sweep and the drives cond. on it, so sweep and drive share one world.
Station model, V_s, kappa_s: always refitted to the simulated sweep of the SAME scene, condition and noise set. Every sweep and drive array carries its label (scene, condition, noise set) and the run aborts if they differ. Measured coefficients are never used.

## Range (same in all conditions)
Sweep range: measured residual of every packet carried to the scaled station, new geometry. Drive range: L + b0 + b1 sin^2 + range field read at the base pose + in-pose deviation + repeat offset (recipe of sim_validation b0.py). Range model, V_r, kappa_r refitted per scene.

## Filter
M4, PRIMARY, DYF off, gate 10.83, seeds 10-29, data start. 20 noise sets. Sets: DR, DR+range, 22 stations, nadir + symmetric pair j = 1..10. kappa from 22 stations ("full") and from the retained stations only ("own"). DR+range uses kappa_r of 22 stations. Value of a drive = median over noise sets of the 20-seed median heading RMSE.
Inner = mean of j 1-3 (.3-.9 m at k 1), outer = mean of j 6-10 (1.8-3.0 m at k 1). Fixed by station index, i.e. by share of the range.

## Gates (base scene; any failure: no new scene, measured data only)
1. RT: s of the new RT code against the stored RT (old mounting, 899 sweep poses) RMS <= .02; with the confirmed mounting equal to the RT s used today.
2. Order: conditions rt and angle, both kappas: inner worse than outer in >= 7 of 8 drives.
3. Code: base scene through the new code with measured s and range equals results/real_all.csv.gz of kappa_fixed_paper (j 1-10, 22 stations, DR, DR+range; full and own) within 1e-6 deg and cm. Label check shown to abort.

## Verdicts (per scene; must hold in all 3 conditions and both kappas)
A "outer better": inner minus outer >= .5 deg on the 8-drive mean AND > 0 in >= 6 of 8 drives.
B "worth calibrating": outer below DR and below DR+range in heading, on the 8-drive mean AND in >= 6 of 8 drives each. Position is reported next to it, no verdict.
C meaning of "outer": j* = first j whose 8-drive mean heading is no more than .5 deg above the lowest of all farther j (j = 10 if none). Over the scenes where A holds, relative spread (sd/mean) of d* in metres, elevation angle atan(d*/H), and share d*/3.3k. Smallest spread wins. "Cannot tell" if the winner is not the same in all 6 combinations, if fewer than 4 scenes (2 heights, 2 ranges) are left, or if j* = 1 in more than half of the scenes.
D difference to 22 stations: values only.
Without b_seam055: same numbers with 7 drives, >= 6 of 7. The verdict is the 8-drive one; if the two differ, both are reported.
Only scenes where a verdict holds may be used for it. No change of criteria and rerun.

## Not to be claimed
Simulated degree values, the 1.8 m boundary, "three stations are enough", the cause of the axis rotation.
