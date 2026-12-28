cd /home/user/w/v2; while pgrep -f run1.sh >/dev/null; do sleep 2; done
HOFF=1.568 python job/b4.py > res/b4_h1.568.log 2>&1; echo b4old $?
python job/b4.py > res/b4_h2.200.log 2>&1; echo b4 $?; python job/b4c.py > res/b4c.log 2>&1; echo b4c $?
python job/height.py > res/height.log 2>&1; echo height $?
python job/b5sweep.py > res/b5sweep.log 2>&1; echo sweep $?; python job/b5s3.py > res/b5s3.log 2>&1; echo b5s3 $?; python job/b5rank.py > res/b5rank.log 2>&1; echo rank $?
