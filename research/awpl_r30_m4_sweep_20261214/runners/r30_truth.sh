#!/bin/bash
r=$1
cd /home/user/work/stage/code
export BC2_ROOT=/home/user/work/r30_root WORK=/home/user/work/r30_work PYTHONPATH=/home/user/work/stage/code
python3 short_routes/mkscans.py $r > /home/user/work/r30_work/log_$r.txt 2>&1 && python3 mapicp.py $r >> /home/user/work/r30_work/log_$r.txt 2>&1
echo "exit $?" >> /home/user/work/r30_work/log_$r.txt
