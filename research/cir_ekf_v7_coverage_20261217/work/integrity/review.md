# CIR-INTEGRITY-METRICS-20261216
Question: Which metrics support an integrity claim in C6 and StrongGuide, and how far do the existing intervals go?
Scope: literature review plus descriptive checks on existing tables only. No filter runs, parameter changes, safety thresholds, adoption or independent audit. Repository context work/publish 594510c02f5365feb3c820e97be60ca1f4b52831. Local fallback governance SHA256 COMMON_CONTRACT.md a5cca7d8a8d5f20f4a89ea9b6509da0b8d7506626aac4a47fa1d27891ff5ebdb, ROLE_PROPOSER.md e7c4e6efa050448fc1624c9fe28c227b948631f189531ce75c7c6c0a695bc53e.
Evidence: sources linked at point of use in outputs/integrity_metrics_KO.md, primary literature and technical guidance for localization integrity, uncertainty diagnostics and interval scores. Transfer concepts only. Kernel inspection work/coverage/B-main-1/kernel.py: per-measurement NIS gate, not alert status. See prior reports in outputs/SIM_coverage95 and outputs/CIR_coverage95 for provenance and limitations.
Computation: compare.py reads four frozen table snapshots, checks fractions, matching runs, monotonicity and macro means, computes within-run mean absolute calibration gap (six equal weights in pp) and outside counts. 10 rows from 2 drives x 5 configurations. No duplicate independent-trial interpretation. Compare intervals by coverage, sharpness and accuracy. Exposure-based alert evaluation deferred until AL, declared validity, time to alert, alert traces and target risk are defined. No risk reduction inference from covariance calibration.
Input SHA256
SIM_coverage95/calibration.csv b2101dae52b33baad2e55933b9b6b9471cd190b5d4686559ad928cadaf453e60
SIM_coverage95/by_drive.csv 278f1799d5d123734202b9e1b2ef84ad8f71fdf497e610b39ba858ccd6b20850
CIR_coverage95/by_drive.csv dfacb4d9ef9d9f3f525cd396ad66afe6cda2695d4fc2bafad8b2e6d0c6e0e3b7
CIR_coverage95/summary.csv 0617ae64a2e33ce68b1885148650bc164b081939eb6c298899d5c6a1545a3b7f
