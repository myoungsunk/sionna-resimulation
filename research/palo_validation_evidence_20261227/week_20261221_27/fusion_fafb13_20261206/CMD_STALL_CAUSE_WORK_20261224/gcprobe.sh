#!/bin/bash
# usage: gcprobe.sh <lines> <out label> [freeze|disable]
source /opt/ros/humble/setup.bash
W=$(cd "$(dirname "$0")" && pwd); F=$(cd "$W/../.." && pwd); O=$HOME/gcprobe; mkdir -p "$O"; rm -rf "$O/$2"; cd "$O"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
timeout 540 python3 -sB "$W/gcprobe.py" "$F/candidate_fafb13_fusion_c7_07_r49h" "$HOME/prep_r49h/w/host_only" "$O/$2" "$1" $3 2>&1 | grep -v "^\[INFO\]" | tail -12
