#!/bin/bash
# K1 합성 회귀 (WSL)
P=/mnt/d/SLAM_bot/PALO_validation; K=$P/stage4/kitcheck; cd $P/kit46_in; export PYTHONPATH=$K/env312 PYTHONUTF8=1
for t in stage4/smoke_test stage5/test_guard stage6/test_tco; do n=$(basename $t); python3 -B tools/$t.py > $K/logs/k1/$n.linux.log 2>&1; echo "linux $n rc=$?"; done
