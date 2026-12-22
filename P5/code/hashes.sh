# P5 입력, 스크립트, 결과의 sha256. 저장소 루트에서: bash research/pol_heading_causal_20261221/P5/code/hashes.sh
set -eu; D=research/pol_heading_causal_20261221; P=$D/P5; K=artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git; Z=deliverables/AWPL_3ZONE_GITHUB_20261210/payload
{ echo "# 입력"; sha256sum $D/P0/runs/pose_levels/pose_levels_899.csv meas_ffd_ekf_results/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/rf_probes_r5.csv deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip $K/LP_*_bank.npz $K/research/awpl_station_sweep_eq5_20261209/data/station_fits.csv $Z/results/fitted_knots.csv
  echo "# 호출한 기존 코드"; sha256sum meas_ffd_forward.py
  echo "# P5 스크립트"; sha256sum $P/code/*
  echo "# P5 결과와 문서"; find $P/results $P/figures -type f -not -name SHA256SUMS.txt | sort | xargs -d '\n' sha256sum; sha256sum $P/RESULTS_KO.md; } > $P/results/SHA256SUMS.txt
