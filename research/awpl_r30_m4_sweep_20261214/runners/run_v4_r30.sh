#!/bin/bash
export BC2_ROOT=/home/user/work/stage/inputs BC2_WORK=/home/user/work/bc2_work R30_ROOT=/home/user/work/r30_root R30_WORK=/home/user/work/r30_work EQ5_DATA=/home/user/work/stage/eq5 WORK=/home/user/work/bc2_work
python3 /home/user/work/r30w/run_v4_r30.py /home/user/work/code_r30 $1 > /home/user/work/r30_work/v4_$1.txt 2>&1; echo "exit $?" >> /home/user/work/r30_work/v4_$1.txt
