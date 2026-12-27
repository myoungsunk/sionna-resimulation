#!/bin/bash
# eight drives in parallel via the unmodified-but-for-paths runner; records start/exit/seconds
cd /d/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9
export PATH=/d/SLAM_bot/research/palo_revalidation_20261224/out/B/tools/bin:$PATH OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
echo "command,start,exit_code,seconds" > ../run9_status.csv
for r in B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf; do
 ( s=$(date +%s); t=$(date -Iseconds); bash runners/run9.sh $r; e=$?; echo "bash runners/run9.sh $r,$t,$e,$(($(date +%s)-s))" >> ../run9_status.csv ) &
done; wait
