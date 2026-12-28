# B0 and the RT part of B5 (step 3) repeated with the new default filter (MSK 19:38 KST: "두 가지 이어서 돌리기"), 2026-12-28
REPEAT WITH A CHANGED FILTER; THE EARLIER VERDICTS HAVE BEEN SEEN. B0 not passed (heading of DR+range+s 4.22 synthetic against 2.90 deg measured, 2/8 drives inside; only s synthetic 1/8, only range synthetic 6/8, so named cause = synthetic s). B5 step 3: anchor-side AoA 1.77 deg better than s (2.65 RT only, 4.20 RT + measured remainder), tag-side AoA 2.39 no conclusion, two tags .16 m s better, .30 m no conclusion. Also seen: measured drives with the new filter (DR 9.92, DR+range 7.99, DR+range+s 2.93) and B5 step 2 with it. NOT seen: any synthetic s with the new filter; AoA with bias added in RT.

## Filter
default_setting.py of jacobian_causal_kappa_20261228: derivative = slope of the straight line between stations of the model that is evaluated; constant kappa from a station sweep (straight path, .03 m/s); no ZUPT; range window .5-15 m; everything else as before. Stored RT s with 33 frequencies; no new ray tracing. The 192 routes stay closed.

## Which sweep (world definitions unchanged, RULES_before_results.md of sim_validation_20261228)
Those rules already say it for s: "S1: station model, V_s, rho parameters refitted from the RT sweep", "S2: the sweep of this world IS the measured sweep, so the filter uses the measured 22-station calibration". So MAIN:
 S1 (RT s + white packet noise): station model, V_s AND kappa_s from the RT sweep of the same noise set. RT s is read with the RT-based station model only.
 S2 (RT + everything the measured station sweep shows RT to miss): station model, V_s and kappa_s (39.97) from the measured sweep. At the stations this world equals the measured sweep, so this IS its matching model; an RT-only model would be the mismatched one. No run reads pure RT s with the measured model.
 S0 (measured s): measured sweep. Range in every world: measured-sweep model, kappa_r 32.42.
SENSITIVITY (no verdict from it): kappa_s exchanged, S1 with 39.97 and S2 with the kappa of the RT sweep; station models stay as above.

## B0
Same random numbers, 20 noise sets, tolerance max(.5 deg, 15 %) and max(3 cm, 15 %), three tests in the world S2xR1, attribution by exchanging one part. Measured side = the measured drives with the SAME new filter. "Synthetic s is still the cause" if S2xR0 (only s synthetic) leaves fewer drives inside in heading than S0xR1 (only range synthetic) and S0xR1 alone would meet test 3 (>= 6/8).

## B5 step 3
s against anchor-side AoA, tag-side AoA, two tags (.16, .30 m) on RT; measured odometry and range; same noise draws; baselines choose the best kappa of 1, 10, 40 on the 8-drive mean; verdict rule as before (95 % bootstrap interval of the paired gain without 0 and >= 6/8), conclusion only if the two s worlds S1xR0 and S2xR0 agree; medians over seeds, then draws.
(a) the three old levels (raw + noise, array calibrated on the sweep + noise, calibrated without noise). Main = raw + noise: the polynomial array calibration diverges off the line (known).
(b) NEW: RT direction error + noise 2.45 deg + angle-dependent bias of 0, .77, 1, 1.55, 2, 3, 4, 5, 6.05 deg rms (smooth random function, 3 harmonics, own random stream so the noise draws stay the same), R = noise + bias variance. Two tags: the bias levels of the sweep (0 to 8.4 cm by angle; +-1, 2, 4 cm constant). The 5.21 deg level is not used. Because (b) never existed with the old filter, it is run with the old filter too, so that old and new stand side by side.
Literature span of the anchor-side bias: about .8 to 3.3 deg rms within +-45 deg.
RT has no mutual coupling and no RX chain mismatch, so its own direction error is optimistic for AoA; no absolute accuracy claims while B0 is not passed.
