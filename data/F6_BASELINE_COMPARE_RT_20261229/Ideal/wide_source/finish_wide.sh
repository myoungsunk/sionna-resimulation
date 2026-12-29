set -euo pipefail
while ! grep -q "Pair statuses" switch.log || ! grep -q "Extra workers done" expand.log;do
    if grep -q 'Traceback' switch.log;then echo 'switch failed';exit 1;fi
    sleep 30
done
for kind in A BC;do
    seq 0 3|xargs -n1 -P4 bash -c 'bash run.sh wide_apply "$0" 4 "$1" > "logs/proj_${0}_$1.log" 2>&1' "$kind" 
done
bash run.sh validate_wide 
