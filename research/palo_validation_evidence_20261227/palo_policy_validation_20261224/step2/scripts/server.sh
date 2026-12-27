#!/bin/bash
# usage: server.sh check|all
cd /home/KMS/palo_policy_validation_20261224/step2; { date; uptime; top -bn1 | sed -n 3p; } > out/load_$1.txt
docker run --rm --name palo_step2_$1 --network none --cpus 24 --user 1001:1001 -e PYTHONUTF8=1 -v /home/KMS/palo_policy_validation_20261224/step2:/w -w /w/scripts --entrypoint nice rt-dual-engine:s2-deps-r2-20260928 -n 19 /opt/rt-env/bin/python -B replay.py $1
{ date; uptime; top -bn1 | sed -n 3p; } >> out/load_$1.txt
