#!/bin/bash
# new scenes only after the three gates passed
cd "$(dirname "$0")"; v=~/w/v/bin/python
for t in z180_k70 z223_k70 z223_k100 z223_k125 z273_k70 z273_k100 z273_k125; do
  $v rt_scene.py $t > ../results/log_rt_$t.txt 2>&1 || { echo "FAIL rt $t"; exit 1; }
  $v sim.py $t rt,angle,place 0 20 > ../results/log_$t.txt 2>&1 || { echo "FAIL sim $t"; exit 1; }
  echo "$t $(date -u +%T)"
done
