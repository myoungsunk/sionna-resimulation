#!/bin/bash
# all eight drives in parallel; one log and one exit code per drive
cd "$(dirname "$0")"; . ./env.sh
for r in B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf; do
  ( date -Is > logs/start_$r.txt; python -B code/palo04alt.py replay $r > logs/replay_$r.txt 2>&1; echo "replay $r exit $? $(date -Is)" >> logs/exit_codes.txt ) &
done; wait
