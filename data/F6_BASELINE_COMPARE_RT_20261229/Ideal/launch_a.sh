set -eu
seq 0 51 | xargs -P 52 -n1 bash -c 'bash run.sh A 52 "$0" >logs/a$0.log 2>&1'
echo A_FINISHED
