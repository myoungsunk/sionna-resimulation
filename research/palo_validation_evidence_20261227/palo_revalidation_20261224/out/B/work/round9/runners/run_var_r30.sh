#!/bin/bash
cd D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work
export BC2_ROOT=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/inputs BC2_WORK=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work R30_ROOT=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root R30_WORK=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work EQ5_DATA=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/eq5 WORK=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work
python3 r30w/run_var_r30.py D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30 $1 > r30_work/var_$1.txt 2>&1
