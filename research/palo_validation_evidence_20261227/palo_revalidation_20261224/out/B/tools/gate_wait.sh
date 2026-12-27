#!/bin/bash
cd /d/SLAM_bot/research/palo_revalidation_20261224/out/B; export PATH=$PWD/tools/bin:$PATH OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
until [ $(grep -l '^exit' work/sr_work/log_*_R*.txt | wc -l) = 5 ]; do sleep 5; done
grep -H '^exit' work/sr_work/log_*_R*.txt; W=D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work
cd work/round9; EQ5_DATA=$W/stage/eq5 WORK=$W/bc2_work BC2_ROOT=$W/stage/inputs python3 -B scripts/r9/gate9.py > ../gate9_rerun.txt 2>&1; echo $? > ../gate9_exit.txt; cat ../gate9_exit.txt; diff ../gate9_rerun.txt ../../dl/round9/research/awpl_r30_m4_sweep_20261214/out/logs/gate9.txt && echo identical
