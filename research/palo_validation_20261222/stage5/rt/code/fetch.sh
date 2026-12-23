#!/usr/bin/env bash
# 후보 하나가 서버에서 다 끝나는 대로(영수증 8,830개) tar로 받는다. 기존 tar가 있으면 건너뛴다.
set -uo pipefail
cd "$(dirname "$0")/.."; D=$(cat out/server_dir.txt)
for c in "$@"; do
    [[ -f tar/$c.tar ]] && continue
    until n=$(ssh -o ConnectTimeout=20 Snowball "ls $D/$c/trace | grep -c json\$") && [[ $n == 8830 ]]; do sleep 120; done
    ssh -o ServerAliveInterval=30 Snowball "cd $D/$c && tar cf - trace" >"tar/$c.part" && mv "tar/$c.part" "tar/$c.tar" && echo "$c $(stat -c %s "tar/$c.tar") $(date -u +%T)" || echo "$c FAILED"
done
