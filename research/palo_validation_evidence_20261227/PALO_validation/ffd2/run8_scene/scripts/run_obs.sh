#!/usr/bin/env bash
# 서버에서 s 계산. 사용: run_obs.sh <변형> <trace 상위 폴더> <작업자>. 뱅크와 trace 는 읽기 전용으로 마운트한다.
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"; v=$1 tr=$2 w=$3 s=$SECONDS
echo "obs_${v}_start_utc=$(date -u +%FT%TZ) workers=$w load=$(cut -d' ' -f1-3 /proc/loadavg)"
docker run --pull=never --network none --rm --user "$(id -u):$(id -g)" --cpus "$w" --cpu-shares 128 --memory 160g \
    -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUTF8=1 -e BANK_OLD=/bank_old -e BANK_NEW=/bank_new \
    -v "$PWD/V:/V" -v "$tr:/tr:ro" -v /home/KMS/PALO_STAGE5_EST_20261223_dU1EDXKp/V/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git:/bank_old:ro -v /home/KMS/LP_FFD_RT_20261223_f28fc3e3/inputs:/bank_new:ro \
    --entrypoint /usr/bin/nice sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f -n 15 /opt/rt-env/bin/python -u /V/PALO_validation/ffd2/run8_scene/scripts/obs.py "$v" /tr/trace "$w"
r=$?; echo "obs_${v}_exit=$r elapsed_s=$((SECONDS-s)) end_utc=$(date -u +%FT%TZ)"; exit $r
