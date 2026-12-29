set -eu
seq 0 23 | xargs -P 24 -n1 bash -c 'bash run.sh BC 24 "$0" >logs/b$0.log 2>&1'
echo BC_FINISHED
