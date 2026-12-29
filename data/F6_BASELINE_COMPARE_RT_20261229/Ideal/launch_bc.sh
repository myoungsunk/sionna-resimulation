set -eu
seq 0 71 | xargs -P 72 -n1 bash -c 'bash run.sh BC 72 "$0" >logs/b$0.log 2>&1'
echo BC_FINISHED
