#!/bin/bash
# local run (Snowball load was 105 of 128 cores, so not used): heldout-noise designs, 8 drives, 2 shards one after the other
cd "$(dirname "$0")"; . ./env.sh; export ONLY=heldout NSH=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; rm -f logs/exit_heldout.txt
for r in B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf; do ( for k in 0 1; do python -B code/palo04alt.py replay $r $k > logs/replay_heldout_${r}_$k.txt 2>&1; echo "replay heldout $r $k exit $? $(date -Is)" >> logs/exit_heldout.txt; done ) & done; wait
