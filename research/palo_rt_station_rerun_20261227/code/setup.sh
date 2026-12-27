#!/bin/sh
# 입력을 고정된 커밋에서 새 작업 폴더로 모은다(원본 수정 없음). 저장소 루트에서: sh research/palo_rt_station_rerun_20261227/code/setup.sh /작업폴더
set -e; O=${1:?작업 폴더}; W=$O/w; P=$O/pv/research; V=$P/palo_validation_20261222; EV=$O/ev; mkdir -p "$W/c6" "$W/rf" "$P" "$EV"
A=64173c5963e5b76c51caf5c97ce2c1b4d1303408; X=research/palo_validation_20261222                                        # Stage 2-4
git archive $A $X/stage2/post $X/stage2/loop_rt/trace/LOOP_POSES.csv $X/stage3/scripts $X/stage4/gen | tar x -C "$O/pv"
git archive 7a82dd8df6574fa56567021a51cb35a731ef5f0e research/awpl_dlp_vs_anchors_20261221 | tar x -C "$W"
git archive 4d93b47201df945dcc59dcb9d58b0a3c440e5b20 research/awpl_heading_rmse_vs_axes_20261221 | tar x -C "$W"
git archive origin/claude/project-thread-9nxcuw research/awpl_rotation_info_20261221 | tar x -C "$W"
git archive origin/analysis/awpl-c6-range-error-20261217 research/awpl_c6_range_error_20261217/inputs research/awpl_c6_range_error_20261217/calibration | tar x -C "$W/c6"
D=research/cir_ekf_v7_coverage_20261217/inputs/F6_RF_PACKAGE_20261210/CENTERLINE_STATION_SWEEP; R=origin/analysis/cir-ekf-b-c2-20261215
git show $R:$D/H_full.npy | git lfs smudge > "$W/rf/H_full.npy"; git show $R:$D/POSES.csv > "$W/rf/POSES.csv"
echo "3b432ce1820cb456717349d7940fee97c7cf09e1bfeaf26210f05cc47f3f264c  $W/rf/H_full.npy" | sha256sum -c
mkdir -p "$V/stage0/src/repo_A/research" "$V/stage0/src/repo/research" "$P/research/pol_heading_causal_20261221/P4/server_trace" "$V/stage1/scripts" "$V/stage4/gen/cache"
cp -r "$W/research/awpl_heading_rmse_vs_axes_20261221" "$V/stage0/src/repo_A/research/"; cp -r "$W/research/awpl_rotation_info_20261221" "$V/stage0/src/repo/research/"
git show origin/analysis/pol-heading-causal-20261221:P4/server_trace/DYNAMIC_8RUNS_POSES.csv > "$P/research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv"
git archive origin/claude/palo-validation-evidence-20261227 research/palo_validation_evidence_20261227/palo_policy_validation_20261224 | tar x -C "$EV"; Q=$EV/research/palo_validation_evidence_20261227/palo_policy_validation_20261224
echo "export RERUN_WORK=$W PALO_V=$V PALO_EV=$Q PALO_KIT=$Q/inputs/policy_kit/PALO-policy-kit"
