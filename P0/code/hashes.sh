# P0가 읽은 주요 입력, 실행한 스크립트, 만든 결과의 sha256. 저장소 루트에서: bash research/.../P0/code/hashes.sh
set -u; P=research/pol_heading_causal_20261221/P0; A=artifacts; I=$A/EKF3_P0_VERIFY_20261013_01a132b7/checkout/research/EKF3_INDEPENDENT_20261013/diagnostics
M=meas_ffd_ekf_results; Z=deliverables/AWPL_3ZONE_GITHUB_20261210/payload; S=$A/AWPL_STATION_SWEEP_EQ5_20261209_git
{ echo "# 입력"; sha256sum "/c/Users/Myoungsun Kim/Downloads/PAPER1_AWPL_STATION_ANALYSIS_20261207.zip" deliverables/AWPL_Station_Sweep_1_Measurement_RT_20261209.zip deliverables/AWPL_Station_Sweep_2_FFD_20261209.zip deliverables/AWPL_0[12]_FFD_*.zip $S/LP_*_bank.npz $S/research/*/data/*.csv $Z/forward_replay_inputs/* $Z/results/predictions.csv \
  $M/sim_anchor_rot_feasibility/rt_cache/{static_899,dynamic_*}/{POSES,FEATURES}.csv $A/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212/{B,C2}/{H_full.npy,H_LoS.npy,POSES.csv} \
  $M/phase1_inputs/bc2/ekf_export/rf_txn_*.csv $M/phase1_inputs/bc2/station_sweep/DATA_FUSION_20261206/*.csv $M/phase1_inputs/reference_precompute/mapicp_*.pkl $M/phase2_short_cache/*/{rf_txn_*,truth,controls}.csv $M/phase1_*/meas_parity.json \
  $A/EKF3_H3_OFFLINE_20261014_01a1380d/STAGE2_01/{INPUT_MANIFEST.json,REVIEW_02/CASE_SEED_METRICS.csv} $A/EKF3_D6_D9_PARITY_FIX/D9_7CASE/D9_RECURSIVE_FUSION_METRICS.csv $A/EKF3_M1_FOLLOWUP_20261013/RF_FULL/*.csv $A/EKF3_ROBUST_FUSION_20261013/M0/MANIFEST.json
  echo "# 실행한 기존 스크립트"; sha256sum $S/research/*/code/station_sweep_eq5.py $Z/run_station_transfer_3zone.py $Z/run_station_transfer.py meas_ffd_forward.py $A/EKF3_H3_OFFLINE_20261014_01a1380d/{h3_offline,run_full,run_stage2}.py $I/d6_d9_common.py $I/d9_quality_aware_fusion.py $I/robust_fusion/followup/rf_components.py
  echo "# P0 실행기"; sha256sum $P/code/*
  echo "# P0 결과"; find $P/runs -type f -not -name 'SHA256SUMS.txt' | sort | xargs -d '\n' sha256sum
  echo "# P0 문서"; sha256sum $P/*.md; } > $P/runs/SHA256SUMS.txt
