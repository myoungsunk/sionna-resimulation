set -x
W=/home/user/w; mkdir -p $W/rt/rf $W/rt/ev $W/rt/pc $W/rt/pv $W/src
f() { timeout 500 git fetch -q --depth 1 --filter=blob:none origin "+$1:refs/remotes/origin/$1"; }
for b in analysis/awpl-c6-range-error-20261217 analysis/pol-heading-causal-20261221 analysis/cir-ekf-b-c2-20261215 claude/palo-validation-evidence-20261227 analysis/palo-validation-20261222 claude/project-thread-x444zd analysis/awpl-meas-ekf-bc2-20261211 claude/project-thread-r715kg claude/project-thread-9nxcuw; do f $b; git log -1 --format='%h %cd' origin/$b; done
git archive origin/analysis/awpl-c6-range-error-20261217 research/awpl_c6_range_error_20261217 | tar x -C $W
git archive origin/analysis/pol-heading-causal-20261221 P4/server_trace/DYNAMIC_8RUNS_POSES.csv P3/code | tar x -C $W/rt/pc
S=research/cir_ekf_v7_coverage_20261217/inputs/F6_RF_PACKAGE_20261210/CENTERLINE_STATION_SWEEP
git show origin/analysis/cir-ekf-b-c2-20261215:$S/POSES.csv > $W/rt/rf/POSES.csv
Q=research/palo_validation_evidence_20261227/PALO_validation
git archive origin/claude/palo-validation-evidence-20261227 $Q/ffd2/run8_scene/cache/scene_f6 | tar x -C $W/rt/ev
for n in LP_minus45_bank LP_plus45_bank; do git show origin/analysis/palo-validation-20261222:$n.npz | git lfs smudge > $W/rt/pv/$n.npz; done
echo DONE
