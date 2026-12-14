#!/bin/bash
export EQ5_DATA=/home/user/work/stage/eq5 WORK=/home/user/work/bc2_work BC2_ROOT=/home/user/work/stage/inputs
python3 /home/user/work/rv/rvbox.py $1 > /home/user/work/rv/log_rvbox_$1.txt 2>&1; echo "exit $?" >> /home/user/work/rv/log_rvbox_$1.txt
