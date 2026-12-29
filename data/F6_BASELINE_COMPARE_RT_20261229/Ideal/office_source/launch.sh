set -eu
cd "$(dirname "$0")"
pids=()
for i in $(seq 1 19); do
  bash office_rt.sh 20 "$i" > "logs/worker_$i.log" 2>&1 &
  pids+=($!)
done
rc=0
for pid in "${pids[@]}";do wait "$pid" || rc=1;done
echo "$rc" > logs/exit.txt
exit "$rc"
