#!/bin/bash
# lay out work/ like the original /home/user/work and rewrite only the absolute paths
set -e
B=/d/SLAM_bot/research/palo_revalidation_20261224/out/B; W=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work; cd $B
R9=dl/round9/research/awpl_r30_m4_sweep_20261214; CO=dl/code/research/awpl_meas_ekf_bc2_20261211
mkdir -p $W/{bc2_work,r30_work,sr_work}/out $W/stage
cp -r $CO $W/code_r30; cp -r $CO $W/stage/code; cp -r $R9 $W/round9
cp $R9/inputs/route_start_times_r30.csv $W/code_r30/short_routes/route_start_times.csv
cp -r dl/eq5/research/awpl_station_sweep_eq5_20261209/data $W/stage/eq5
cd $W/round9
sed -i "s#/home/user/work/r30w/r9#$W/round9/scripts/r9#g; s#/home/user/work/r30w#$W/round9/scripts#g; s#/home/user/work#$W#g" scripts/r9/*.py scripts/*.py runners/*.sh
sed -i "s#/home/claude/meas#$W/stage/code#" $W/stage/code/short_routes/mkscans.py
cd $B
{ diff -ru $R9 work/round9; diff -ru $CO work/code_r30; diff -ru $CO work/stage/code; } > path_changes.diff || true
grep -rn "/home/user\|/home/claude" work/round9/scripts work/round9/runners work/code_r30 work/stage/code --include=*.py --include=*.sh || true
