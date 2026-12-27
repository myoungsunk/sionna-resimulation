#!/bin/bash
# step.sh <log name> <script> [args]: 실행 사본에서 한 단계를 돌리고 종료 코드와 시각을 남긴다
D=/d/SLAM_bot/research/palo_revalidation_20261224/out/D; cd $D/run/PALO_validation/stage4/gen || exit 9
n=$1; shift; s=$(date -Iseconds); PYTHONUTF8=1 /d/SLAM_bot/PALO_validation/stage0/venv/Scripts/python.exe -B "$@" > $D/logs/$n.log 2>&1; e=$?
echo "$n,$*,$e,$s,$(date -Iseconds)" >> $D/logs/exitcodes.csv; exit $e
