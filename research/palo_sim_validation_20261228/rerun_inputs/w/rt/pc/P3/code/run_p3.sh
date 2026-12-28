#!/usr/bin/env bash
# usage: run_p3.sh OUTNAME WORKERS [cond ...]   (cond given = pilot, one worker)
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
out=$1; workers=$2; shift 2
image=sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f
mkdir "$out"; mkdir -p cache scratch
start=$SECONDS; date -u +start_utc=%FT%TZ; uptime
docker run --pull=never --network none --rm --name "p3_${PWD##*_}_$out" --user "$(id -u):$(id -g)" \
  --cpus "$workers" --cpu-shares 128 --memory 128g -e HOME=/work/cache -e TMPDIR=/work/scratch \
  -e PYTHONDONTWRITEBYTECODE=1 -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 \
  -e PYTHONPATH=/legacy:/original:/runtime_packages:/ref:/ref/src \
  -v "$PWD:/work" -v /home/KMS/F6_R5_RT_20261207_Y1Pja7PU:/station:ro \
  -v /home/KMS/F6_MEASTRAJ_RT_20261212_NCSQxeKK/E1_PRIORITY1:/legacy:ro \
  -v /home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l/code:/original:ro \
  -v /home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source:/ref:ro \
  -v /home/KMS/COOL_DIJKSTRA_20261007_01a11582/runtime_packages:/runtime_packages:ro \
  -v /home/KMS/RUN2_20261113T072631Z/inputs/results/DRIVE_SIM_20261007/CAUSE_CHECK_A23_EXECUTION_20261010/retrieved/source:/model:ro \
  --entrypoint /bin/bash "$image" -c '
    out=$1; workers=$2; shift 2; pids=()
    for ((i=0; i<workers; i++)); do
      nice -n 15 /opt/rt-env/bin/python -u /work/rt_p3.py --conditions /work/conditions.csv --out "/work/$out" --shard "$i/$workers" ${1:+--only "$@"} >"/work/$out/log_$i.txt" 2>&1 & pids+=($!)
    done
    bad=0; for p in "${pids[@]}"; do wait "$p" || bad=1; done; exit $bad' _ "$out" "$workers" "$@"
echo "exit=0 elapsed_s=$((SECONDS-start))"; date -u +end_utc=%FT%TZ
