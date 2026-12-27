#!/bin/bash
r=$1
cd D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/code
export BC2_ROOT=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root WORK=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work PYTHONPATH=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/stage/code
python3 short_routes/mkscans.py $r > D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/log_$r.txt 2>&1 && python3 mapicp.py $r >> D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/log_$r.txt 2>&1
echo "exit $?" >> D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_work/log_$r.txt
