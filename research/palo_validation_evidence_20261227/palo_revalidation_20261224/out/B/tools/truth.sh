#!/bin/bash
# usage: truth.sh <root under work> <workdir under work> <run>   (scans + map ICP; same two steps as runners/r30_truth.sh)
B=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work
export PATH=/d/SLAM_bot/research/palo_revalidation_20261224/out/B/tools/bin:$PATH OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export BC2_ROOT=$B/$1 WORK=$B/$2 EQ5_DATA=$B/stage/eq5 PYTHONPATH=$B/stage/code
cd $B/stage/code; s=$(date +%s)
{ python3 -B short_routes/mkscans.py $3 && python3 -B mapicp.py $3; echo "exit $? sec $(($(date +%s)-s))"; } > $B/$2/log_$3.txt 2>&1
