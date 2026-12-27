#!/bin/bash
# usage: run.sh <name> <workers> <run_compare args...>; logs start, end, exit code and command
W=/d/SLAM_bot/research/palo_revalidation_20261224; export OMP_NUM_THREADS=1; cd $W; n=$1; w=$2; shift 2; s=$(date -Iseconds)
C="python -B wt_07/research/awpl_dlp_vs_anchors_20261221/code/run_compare.py --workers $w $* --out out/07/run_$n"
$W/out/A/venv/Scripts/${C/python/python.exe} > out/07/logs/$n.log 2>&1; e=$?
printf '%s\t%s\t%s\t%s\n' "$s" "$(date -Iseconds)" $e "$C" >> out/07/logs/commands.tsv; exit $e
