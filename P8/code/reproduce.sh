# 기존 유효 결과 phase1_bc2_parallel 재현. 저장소 루트에서: bash research/pol_heading_causal_20261221/P8/code/reproduce.sh
set -eu; export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf8; M=D:/SLAM_bot/meas_ffd_ekf_results; O=D:/SLAM_bot/research/pol_heading_causal_20261221/P8/runs; K=D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git
for v in "old_172d9465 $M/local_dev/run_measured_ffd_ekf.py" "now_eab6df8e D:/SLAM_bot/run_measured_ffd_ekf.py"; do set -- $v
  python -B $2 --phase 1 --runs B,C2 --out $O/repro_$1 --bc2-root $M/phase1_inputs/bc2 --analysis-root $M/phase1_inputs/analysis --eq5-data $K/research/awpl_station_sweep_eq5_20261209/data --sweep-3zone-dir D:/SLAM_bot/deliverables/AWPL_3ZONE_GITHUB_20261210/payload --corridor-zip D:/SLAM_bot/deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip --bank257 $K/LP_plus45_bank.npz $K/LP_minus45_bank.npz --prepared-reference $M/phase1_inputs/reference_precompute --workers 6
  for f in stageA_openloop_metrics stageB_ekf_summary stageB_ekf_bootstrap stageB_init_heading; do cmp $O/repro_$1/$f.csv $M/phase1_bc2_parallel/$f.csv && echo "$1 $f SAME" || echo "$1 $f DIFF"; done
done
