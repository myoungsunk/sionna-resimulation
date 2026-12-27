#!/bin/sh
# 작업 폴더를 만든다. 저장소 루트에서: sh research/palo_matched_station_rerun_20261227/code/setup.sh /작업폴더
# numpy scipy pandas numba, git-lfs 필요. FFD bank 2개와 RT sweep 채널은 Git LFS 에서 받는다. 끝에 나오는 환경 변수를 넣고 실행한다.
set -e
W=$1; mkdir -p "$W/c6" "$W/rf" "$W/ev"
f() { git fetch -q --depth 1 origin "+$1:refs/remotes/origin/$1"; }
for b in analysis/palo-validation-20261222 claude/project-thread-25c1mz claude/project-thread-9nxcuw analysis/awpl-c6-range-error-20261217 analysis/pol-heading-causal-20261221 analysis/cir-ekf-b-c2-20261215 claude/palo-validation-evidence-20261227; do f $b; done
GIT_LFS_SKIP_SMUDGE=1 git worktree add --detach "$W/pv" origin/analysis/palo-validation-20261222
(cd "$W/pv" && git lfs pull --include "LP_minus45_bank.npz,LP_plus45_bank.npz")
V="$W/pv/research/palo_validation_20261222"; mkdir -p "$V/stage0/src/repo_A" "$V/stage0/src/repo" "$W/pv/research/research/pol_heading_causal_20261221"
git archive origin/claude/project-thread-25c1mz research/awpl_heading_rmse_vs_axes_20261221 | tar x -C "$V/stage0/src/repo_A"
git archive origin/claude/project-thread-9nxcuw research/awpl_rotation_info_20261221 | tar x -C "$V/stage0/src/repo"
git archive origin/analysis/awpl-c6-range-error-20261217 research/awpl_c6_range_error_20261217 | tar x -C "$W/c6"
git archive origin/analysis/pol-heading-causal-20261221 P4/server_trace/DYNAMIC_8RUNS_POSES.csv P3/code | tar x -C "$W"
ln -sfn "$W/P4" "$W/pv/research/research/pol_heading_causal_20261221/P4"; ln -sfn "$W/P3" "$W/pv/research/research/pol_heading_causal_20261221/P3"
S=research/cir_ekf_v7_coverage_20261217/inputs/F6_RF_PACKAGE_20261210/CENTERLINE_STATION_SWEEP
git show origin/analysis/cir-ekf-b-c2-20261215:$S/H_full.npy | git lfs smudge > "$W/rf/H_full.npy"; git show origin/analysis/cir-ekf-b-c2-20261215:$S/POSES.csv > "$W/rf/POSES.csv"
Q=research/palo_validation_evidence_20261227/PALO_validation
git archive origin/claude/palo-validation-evidence-20261227 $Q/stage4/explore/cache $Q/stage5/est/cache | tar x -C "$W/ev"
mkdir -p "$V/stage3/cache"; cp -r "$W/ev/$Q/stage4/explore/cache" "$V/stage4/explore/"; cp -r "$W/ev/$Q/stage5/est/cache" "$V/stage5/est/"
sed -i "s#BANK = Path(r'[^']*')#BANK = Path('$W/pv')#" "$V/stage1/scripts/s1.py"
echo "export PALO_V=$V C6_DIR=$W/c6/research/awpl_c6_range_error_20261217 RF_SWEEP=$W/rf"
echo "순서: check_kernel.py 경로, station.py, stage3.py f2|f4|f5, stage4.py check|run 경로, stage5.py check, stage5.py sweep|final C6|refit|kfull, report3.py, report4.py, report5.py C6 refit"
