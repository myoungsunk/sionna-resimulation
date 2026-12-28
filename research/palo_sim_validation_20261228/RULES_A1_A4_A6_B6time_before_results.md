# Rules fixed before results: A1, A4, A6 (measured) and B6 supplement at equal driving time (2026-12-28, approved by MSK 16:11 KST)
Common settings as in RULES_before_results.md (PRIMARY, both kappas corrected, 22 stations, data start, 20 seeds). Already seen: seed-median version of A1 with the old kappa (Loop slope .98, corr .99; Zigzag corr .39); drive results of the equally spaced 5 stations (mean 3.89, B 6.79); measured errors of the three arms; B6 on one pass of each path.

## A1 position error against d * heading error, DR+range, per seed
Epochs at least .5 m from the anchor. e_perp = position error along the circle about the anchor, compared with d*dpsi. Per seed: slope through the origin, correlation, rms of e_perp and of the remainder. A seed SHOWS the relation if slope is .8-1.2 and correlation >= .9. A drive shows it if >= 16/20 seeds do. Loop and Zigzag judged, the other six and the old kappa and the box start printed.

## A4 five stations: static hold-out and drives with the SAME stations
Sets: E5 = equally spaced (indices 3,7,11,15,19); S5 = stations nearest 0, +-1.2, +-3.0 m (the set of the earlier static fit). Everything refitted from the five stations. kappa rho parameters: from the five stations only (main), from the whole sweep (second).
Static = RMSE of pose s at the 17 unused stations, against leave-one-station-out RMSE with all 22. Drives = eight drives, heading and position.
FIVE ARE ENOUGH if static RMSE <= 1.15 x the 22-station value AND mean heading rise <= .5 deg AND heading and position below DR and below DR+range on >= 7/8 drives. 200 random 5-station sets (always with the nadir station) printed as spread.

## A6 ZUPT on the measured drives
Standstill = wheel step 0 and |gyro| < .5 deg/s for at least 1 s. Update: gyro reading = gyro bias, sd .03 deg/s (spread seen at stops) main; ARW-size sd second. Arms DR, DR+range, DR+range+s, each with and without ZUPT. Start heading offset 3 (seed noise only), 5, 10 deg (alternating sign by seed). Loop judged, all eight printed.
ZUPT HELPS a filter if heading RMSE falls by >= .5 deg. s IS NEEDED BEYOND ZUPT if DR+range+s without ZUPT is >= .5 deg better than DR+ZUPT and than DR+range+ZUPT on Loop, and on >= 6/8 drives.

## B6 supplement: speed at EQUAL driving time (inside RT, two s worlds as before)
Speeds .02, .1, .3, .5 m/s. Every run lasts as long as the .02 m/s pass of that path; faster runs go back and forth along the same path (reverse driving, heading kept) until that time is over. So gyro drift time and the number of radio updates are equal and only the speed (and the distance) differs. Yaw rate rule, noise, gyro G1, 20 x 20 runs as in B6. The pose-fixed s and range error repeats when a place is passed again.
Port B 32 ms after port A (main) and at the same moment (second), to separate the skew from the speed. Intervals .3 s (main) and 3 s (second).
SPEED HURTS at v if the 8-drive mean heading RMSE of DR+range+s is > 1 deg above .02 m/s in both worlds. SKEW MATTERS at v if skew minus no skew is > .5 deg in both worlds. s STILL HELPS at v if DR+range minus DR+range+s > 0 in the mean and on >= 6/8 drives in both worlds. Worlds that differ in direction: no conclusion.
