#!/bin/bash
export EQ5_DATA=/home/user/work/stage/eq5 WORK=/home/user/work/bc2_work BC2_ROOT=/home/user/work/stage/inputs
n=$(echo $2 | tr '/' '_')
python3 /home/user/work/r30w/stp/box_loso_p.py $1 $2 > /home/user/work/r30w/stp/box/log_$n.txt 2>&1; echo "exit $?" >> /home/user/work/r30w/stp/box/log_$n.txt
