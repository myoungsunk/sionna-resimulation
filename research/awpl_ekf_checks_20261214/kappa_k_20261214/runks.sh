#!/bin/bash
export EQ5_DATA=/home/user/work/stage/eq5 WORK=/home/user/work/bc2_work BC2_ROOT=/home/user/work/stage/inputs
python3 /home/user/work/rv/rvks.py $1 $2 $3 $4 $5 > /home/user/work/rv/dec/logks_$5_$1_$2_$3.txt 2>&1; echo "exit $?" >> /home/user/work/rv/dec/logks_$5_$1_$2_$3.txt
