#!/usr/bin/env bash
# 서버용. 사용: go.sh <이름> <cpu> <명령...>  네트워크 없는 컨테이너. RT trace 는 읽기 전용으로 붙인다.
D=$(cd "$(dirname "$0")" && pwd); N=$1; C=$2; shift 2
exec docker run --pull=never --network none --rm --name palo_est_$N --user $(id -u):$(id -g) --cpus $C --memory 200g -e HOME=/w/home -e PYTHONPATH=/w/py -e PYTHONDONTWRITEBYTECODE=1 -e OPENBLAS_NUM_THREADS=1 -v $D:/w -v /home/KMS/PALO_STAGE5_MULTI_20261222_ZOjywZUH:/rt:ro -w /w/V/PALO_validation/stage5/est/scripts python:3.11.11 "$@"
