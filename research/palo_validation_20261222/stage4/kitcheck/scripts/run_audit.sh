#!/bin/bash
# K2: audit/ 스크립트 재실행. README 순서의 의존성만 지키고 병렬 실행. 사용: run_audit.sh (WSL Ubuntu-24.04)
P=/mnt/d/SLAM_bot/PALO_validation; K=$P/stage4/kitcheck; S=$P/kit46_in/audit
V=$K/src_V/research/palo_validation_20261222
A=$P/stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221
B=$P/stage0/src/repo/research/awpl_rotation_info_20261221/results
T=$P/_upload_pending_traces
export PYTHONPATH=$K/env312 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 LC_ALL=C.UTF-8
mkdir -p $K/rerun/ratio $K/logs/run; cd $K/rerun; LOG=$K/logs/commands_K2.tsv; : > $LOG
r(){ # name outfile script args...
  local n=$1 o=$2; shift 2; local t0=$(date +%s); python3 -B "$S/$1.py" "${@:2}" > "$o" 2> $K/logs/run/$n.err; local rc=$?
  printf '%s\t%s\t%ss\tpython3 -B audit/%s.py %s > %s\n' "$n" $rc $(( $(date +%s)-t0 )) "$1" "${*:2}" "$(basename $o)" >> $LOG; return $rc; }
L=$K/logs/run
( r recompute results.txt recompute "$V" . && r screen screen.txt screen "$V" . ) &
r audit01 checks01.log audit01 "$V" "$B" &
r sign_audit $L/sign_audit.out sign_audit "$B" signed_q.csv &
r verify_s2 s2_check.log verify_s2 "$V" "$B/meas_drive_epochs.csv.gz" "$T/loop_trace_rot.tar" &
( cd ratio; r verify_s2_main $K/rerun/ratio/s2_with_main.log verify_s2 "$V" "$B/meas_drive_epochs.csv.gz" "$T/loop_trace_rot.tar" "$T/loop_trace.tar" ) &
( r f0_replay $L/f0_replay.out f0_replay "$V" "$A" && r check_receipt $L/check_receipt.out check_receipt "$A" ) &
r paired_baseline $L/paired_baseline.out paired_baseline "$V" "$A" &
r timing_rescore $L/timing_rescore.out timing_rescore "$A" 2 &
( r ma_replay $L/ma_replay.out ma_replay "$V" "$A" 4 stress && r diagnostic $L/diagnostic.out diagnostic ) &
( cd ratio; r replay_ratio $K/rerun/ratio/ratio_check.log replay_ratio "$V" "$A" 4 ) &
wait; echo ALL_DONE >> $LOG
