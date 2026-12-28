# Rules fixed before results: B2, B6, B4 (2026-12-28, approved by MSK 15:30 KST: direction comparisons inside RT only)
B0 did not pass, so NO heading or position value below may be quoted as measured performance. Only "which is better" and "by paired difference inside RT". Already seen: B0/B1/B3 results; the diffraction check was started, its numbers not seen.
Filter = same equations as the paper (kernm.py equals kern.py to 0.0 on Zigzag). PRIMARY, corrected kappa (path of each run), 22 stations, no ZUPT.
Every run is done in two s worlds and a conclusion counts ONLY IF BOTH GIVE THE SAME DIRECTION, otherwise "no conclusion":
  W1 RT only: RT first-path s + white packet noise .070; station model, V_s, rho refitted from the RT sweep.
  W2 RT + residual: + station-sweep measured-RT harmonics + pose-fixed Gaussian field + resampled packets; measured calibration (world S2 of B0).
Range synthetic in both (sweep error field + resampled packets + constant per run .0095 m).
Trajectories: reference tracks of the eight drives, smoothed 1 s, rebuilt as an exact unicycle path; RT s recomputed on the rebuilt poses.
Odometry: true ds x (1 + N(0,1 %) per run) + white 1 %. Start error .1 m, 3 deg.

## B2 significance
8 trajectories x 4 gyro conditions x 3 arms x 200 runs; every run has its own start, odometry, gyro, s and range noise (W1: 10 calibration noise sets).
G1 ARW .015 deg/sqrt(s) + constant bias N(0,.01 deg/s); G2 ARW .060; G3 = G1 + scale error N(0,1 %); G4 = G1 + bias random walk 1e-4 deg/s/sqrt(s).
Unit of inference = trajectory (mean paired difference over its 200 runs); 200 runs are not independent drives. Bootstrap over trajectories, 10,000. Also over the 6 distinct routes (Loop and B are one route, Zigzag and c2orig are one route).
SIGNIFICANT if the 95 % interval excludes 0 AND >= 7/8 trajectories have the same sign, for DR+range minus DR+range+s in heading RMSE (main), position (second), and DR minus DR+range+s.
Ensemble NEES (expected 3) printed.

## B6 speed, update interval, body blockage
Same geometry, stops removed; speed .02, .1, .3, .5 m/s (yaw rate = speed/.144 m, at most 104 deg/s); one s transaction every .3, .6, 1.5, 3 s, range on every second one. Port A sampled at t, port B 32 ms later at its own pose. 20 radio noise sets x 20 start/gyro/odometry seeds, gyro G1. Base = .02 m/s, .3 s.
LIMIT = first cell where the 8-drive mean heading RMSE of DR+range+s is > 1 deg above the base, in both worlds.
"s still helps" in a cell if DR+range minus DR+range+s > 0 in the mean and on >= 6/8 drives, in both worlds.
Body: standing person (box .30 x .45 x 1.70 m, permittivity 35, conductivity 5 S/m) at y = 0, dx = -2, -1, +1, +2 m, one at a time, at the base cell. Diffraction on. Precondition: switching diffraction on without a body changes s by rms <= .02 on the drive poses; if not, the body result is reported as not judged. Transactions with the tag closer than .4 m to the person are removed in the runs with AND without the person. Extra range error = shift of the first-path threshold crossing against the run without a person. "Blockage hurts" if the mean of DR+range+s rises by > 1 deg in both worlds; "s still helps" as above.

## B4 transfer to the Office
Office scene of 2026-10/11 (10 x 12 m, anchor 5, 2.2, 2.65 m, tag height .45 m), routes O01, O02, O03; these are not among the 192 corridor test routes. Confirmed antenna mounting, corridor solver options. My rebuild equals the stored Office RT (s rms .037 over 35 stations with the stored mounting; median .007).
Calibration procedure copied unchanged: the same 895 sweep poses relative to the anchor (22 stations, |dx| <= 3.3 m on the x line through the anchor), same fit, same V and rho rules, model depends on dx only.
Arms: DR, DR+range, +s with the Office's own calibration, +s with the corridor RT calibration. 20 radio noise sets x 20 seeds, gyro G1, .3 s transactions, 0.2 m/s as planned. W2: residual field with the corridor statistics, drawn once jointly for sweep and route poses of each noise set. Range calibration known (same b0, b1), extra error = first-path crossing of all paths against the direct path alone.
PASS if +s with the Office's own calibration beats DR+range in heading on 3/3 routes and by >= .5 deg in the mean, in both worlds. Epochs within 3.3 m horizontally of the anchor and beyond are also printed separately.
