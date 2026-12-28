CIR feature vs s residual quick check (2026-12-15). PRIMARY calibration only. Not committed.
Data: branch data/cir-r5-sweep-20261214 (R5 station sweep raw tag_raw.rfb5, matched to station_sweep_points_recal.csv by sha256, 899/899 poses, 895 with s_PRIMARY).
Own parser rfb.py (no vendor code run). fp_recal PRIMARY copied from research/awpl_rxlevel_recal_mw_20261213/recal.py.
Gates: my txn-mean pose s vs s_PRIMARY median |d| 0.0008; LOSO (dx-interp of other stations' PRIMARY c0,a,b) zone RMS 0.186/0.204/0.294 = Table I; per-txn lag-1 kappa 8.65 = paper.
Findings (results.txt):
 - Late/tail energy port difference (fp+11..60 taps): no relation to s residual (rho ~0). Earlier apparent correlations of excess delay/late-to-fp were leakage of the fp ratio (=s).
 - Leading-edge shape a[fp]/a[fp+1], a[fp+2]/a[fp+1] port difference: partial corr with residual given s 0.32/0.21.
 - LOSO-station linear bias correction, pose level: none .186/.204/.294 -> s-only .200/.187/.264 -> s+shape .181/.164/.233.
 - Per-txn features (runtime-like): .196/.218/.331 -> .197/.187/.272, lag-1 rho .793 -> .743, kappa 8.65 -> 6.77.
 - Variance-only (|e| vs CIR features, ML held-out): NLL -0.017 -> -0.027, far only; small.

Follow-up (12-15 ~06:10Z, MSK: methods to extract distortion and reflected-polarization info)
 - crb.py: CRB of dual-port 2-path first-path model (shared tau, Delta; complex alpha per port), absorber complex template tmpl_abs.pkl, 20 taps.
   SNR 31-37 dB, Delta 1.0 ns: std Delta 0.03-0.10 ns, |rho_A| 0.02-0.05, rho_A-rho_B 0.02-0.05 per probe; Delta 0.5 ns ~0.1-0.2. Geometry-fixed Delta ~30% better.
   -> noise is not the limit; template mismatch is (yesterday chi2/dof L3 8.7).
 - c2range.py: C2 (R13) range residual (range_a/b_direct - (d+b0+b1 rho/d)), lidar x_m,y_m, anchor (3.3109,0.0099), H 1.568, |e|<1 m.
   Shape vs residual after rho trend |spearman| <= 0.23. Blocked 5-fold CV RMS: leg A 0.093 -> 0.089 (own shape), leg B 0.175 -> 0.158.
   Caveat: TWR range depends on anchor-side CIR too (not in data); |c| features.
