# Rules fixed before results: B1 (MSK's text of 16:24 KST) and B5 (MSK's text of 16:21 KST), 2026-12-28
ALREADY SEEN: whole-drive and 10/30/90 s rank of DR+range (4 of 5) and +s (5 of 5); T_pi start 0/20 back on 8 drives; reflection start Zigzag 20/20 back, Loop 0/20; station psi0 -25..+16 deg, amplitude .44..99; measured heading of DR+range+s 2.90 deg. NOT seen: singular vectors, straight and standstill windows, rejection times, per-segment reflection, anything with AoA or two tags.

## B1 part 1. W = sum Phi' H' R^-1 H Phi, Phi and H of the EKF, R = kappa V, truth trajectory
W3 = pose states (x, y, psi) only, units m and rad (compare with the hand table). W5 = with gyro bias and range bias (reported beside it). Two models: IDEAL (s0, a, b constant, no e_r) and REAL (22-station map, e_r).
"about 0": smallest / largest singular value of W3 <= 1e-10. "> 0": >= 1e-6. "drops": median smallest singular value of the Loop straight windows <= 1/10 of the median over Loop windows with >= 20 deg of rotation. "near xi" / "phi direction": angle <= 10 deg in (m, rad) space, median; both percentiles 10 and 90 printed. Range only: angle <= 1 deg in every window.
Windows 10 s. Loop straight: >= 90 % of the time |yaw rate| (1 s mean) < .5 deg/s, median |sin 2(psi - psi0)| <= .17, moving >= .1 m. Standstill: the 895 sweep poses, and real stops >= 3 s in the eight drives.
Each table row: MATCH if its criteria hold in REAL; if only in IDEAL, "matches the ideal model, not the real one" with the cause.
## B1 part 2. starts, exact truth against exact alias, same covariance (.1 m, 3 deg); 20 seeds for the whole drive, no seed noise for segments
Evidence = running sum over s and range of (nu^2/S + ln S)/2, alias filter minus truth filter (gated updates still counted). REJECTED at the first time the sum passes ln 1000 = 6.9 and stays above to the end. NIS difference printed too.
Data: (i) IDEAL filter and ideal data, (ii) REAL filter and data drawn from its own model with sd sqrt(V), (iii) measured.
T_pi: ideal expected |sum| < 1 to the end on 8/8 drives. REAL: time and distance to rejection reported, no pass line.
Reflection about psi_a = amplitude-weighted mean axis, restarted at every segment. Turning segment: same turn direction, |rate| > 1 deg/s, total >= 45 deg. Straight: |rate| < .5 deg/s for >= 10 s. MATCH if rejected in >= 80 % of turning and <= 20 % of straight segments (ideal; then real).
Final sentence (structural cause of Loop DR+range) supported only as far as row 1 plus the measured error along xi (A1) carry it.

## B5 step 1. pose rank for range only, tag AoA, anchor AoA, two tags, 2/3/4 anchors, s; moving, straight, standstill, W3 as above, REAL s map, rank = singular values > 1e-10 of the largest.
## B5 step 2. eight measured drives, measured DR and range; baseline observation computed from the LiDAR reference + error model. UPPER BOUND FOR THE BASELINE.
AoA enters as horizontal azimuth (anchor frame phi, tag frame beta). Error on the direction cosine is the array error, so azimuth error = array error x L/d (large under the anchor). At every s epoch (0.3 s).
 E0 ideal no error (R .5 deg). E1 noise 2.45 deg (DW3220 single shot, arXiv 2312.13672). E2 = E1 + angle-dependent bias, mean absolute 5.21 deg (same paper, 3 m, +-45 deg): random smooth function of the arrival angle, 3 harmonics [shape is an ASSUMPTION].
Two tags at +-D/2 on the robot axis, D .16 m and .30 m, second range as difference, at range epochs. E0 none (R .5 cm); E1 3 cm noise each (QM33120 datasheet Table 14); E2 + bias 5.91 cm rms per tag as smooth function of beta (mean after calibration, arXiv 2210.05888) [shape is an ASSUMPTION].
More anchors: staggered positions of the earlier study (1.311, .9), (5.311, -.9), (1.311, -.9), own range bias state. E1 3 cm Gaussian; E2 the measured range residual of the same drive shifted in time.
R of every baseline = error variance x kappa, kappa in 1, 10, 40; the BEST kappa of the 8-drive mean is used for the baseline (favours it). 10 noise draws x 20 seeds. s arm = measured s as is, 2.90 deg.
Conclusion "s better" / "baseline better" if the 8-drive mean paired difference in heading has a 95 % bootstrap interval without 0 and >= 6/8 drives agree; else none. If a baseline wins it is reported as such. T_pi start repeated for every arm with its best kappa.
## B5 step 3. RT at the measured epochs of the eight drives. Array: 3 elements in an L, half-wave spacing at 6.5 GHz (23 mm), same patch as today, first path = 1st bin over .3 of the maximum, phase at that bin; no mutual coupling and no chain mismatch (favours AoA). Tag receives with the stronger port. Each array calibrated on the 895 station-sweep poses by a 4th order polynomial (method of the DW1000 paper, DCOSS 2020); uncalibrated also printed. + noise 2.45 deg.
Second tag: RT first-path crossing at both tag positions + 3 cm noise each. Measured DR and range as in step 2.
Against s in TWO worlds of B0 (RT only; RT + measured residual), measured range. Conclusion only if both agree. No absolute accuracy claims (B0 failed). More anchors not repeated in RT (not in MSK's step 3).
## B5 step 4. elements, coherent RX chains, calibration, each with source or marked ASSUMPTION.
