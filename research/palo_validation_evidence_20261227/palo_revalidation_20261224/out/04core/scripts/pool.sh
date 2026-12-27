#!/bin/bash
# pool.sh N < list of "args" ; runs palo04.py in parallel, one log per task, prints exit codes
. "$(dirname "$0")/../env.sh"; cd "$(dirname "$0")/.."
xargs -P "$1" -L 1 bash -c 'n=$(echo "$*"|tr " " "_"); py -3.13 -B scripts/palo04.py "$@" > logs/$n.txt 2>&1; echo "$* exit $?" >> logs/exit_codes.txt' _
