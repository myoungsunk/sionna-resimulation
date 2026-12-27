#!/bin/bash
export EQ5_DATA=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/eq5 WORK=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/bc2_work BC2_ROOT=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/inputs
python3 D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/run_skf.py $1 > D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/skf_$1.txt 2>&1
