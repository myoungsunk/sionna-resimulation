#!/bin/bash
# Snowball: one CPU-only container, 16 worker processes (2 shards per drive), code and inputs mounted from the lane folder only
S=/home/KMS/palo_revalidation_20261224/04alt; uptime > $S/A/logs/uptime_start.txt
docker run --rm --name palo04alt --cpus 16 --network none -u $(id -u):$(id -g) -v $S:/w -w /w/A -e HOME=/tmp -e P04=/w/P04 -e LANEB=/w/LB -e P04A=/w/A -e NSH=2 -e PYTHONUTF8=1 -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e MKL_NUM_THREADS=1 rt-dual-engine:s2-deps-r2-20260928 bash -c '
for r in B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf; do for k in 0 1; do
 ( python3 -B code/palo04alt.py replay $r $k > logs/replay_${r}_$k.txt 2>&1; echo "replay $r $k exit $? $(date -Is)" >> logs/exit_codes.txt ) & done; done; wait'
echo "container exit $?" >> $S/A/logs/exit_codes.txt
