#!/bin/bash
# step.sh <이름> <명령...>: 시작·종료 시각과 종료 코드를 log/ 에 남긴다
n=$1; shift; { echo "$(date -Iseconds) START $n: PALO_BANK=$PALO_BANK PALO_COND=$PALO_COND $*"; } >> log/steps.txt; "$@" > log/$n.txt 2>&1 </dev/null; r=$?; echo "$(date -Iseconds) END $n exit $r" >> log/steps.txt; exit $r
