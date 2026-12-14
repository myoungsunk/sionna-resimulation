#!/bin/bash
cd /home/user/work
export BC2_ROOT=/home/user/work/stage/inputs BC2_WORK=/home/user/work/bc2_work R30_ROOT=/home/user/work/r30_root R30_WORK=/home/user/work/r30_work EQ5_DATA=/home/user/work/stage/eq5 WORK=/home/user/work/bc2_work
python3 r30w/run_var_r30.py /home/user/work/code_r30 $1 > r30_work/var_$1.txt 2>&1
