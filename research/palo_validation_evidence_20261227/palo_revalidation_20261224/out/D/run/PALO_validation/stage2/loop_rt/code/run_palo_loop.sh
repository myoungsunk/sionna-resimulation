#!/usr/bin/env bash
# RT1의 snowball_anchor_rot_trace.sh 와 같은 이미지·마운트·환경. 사용: run_palo_loop.sh <l0|l1|l2> <workers>
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
root=$PWD kind=$1 workers=$2 start=$SECONDS
[[ $kind =~ ^l[012]$ && $workers =~ ^[1-9][0-9]*$ ]] && (( workers <= 96 ))
image=sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f
rt1=/home/KMS/F6_ANCHOR_ROT_RT1_20261213_GDgQlRTt
station=/home/KMS/F6_R5_RT_20261207_Y1Pja7PU
legacy=/home/KMS/F6_MEASTRAJ_RT_20261212_NCSQxeKK/E1_PRIORITY1
original=/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l/code
ref=/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source
runtime=/home/KMS/COOL_DIJKSTRA_20261007_01a11582/runtime_packages
model=/home/KMS/RUN2_20261113T072631Z/inputs/results/DRIVE_SIM_20261007/CAUSE_CHECK_A23_EXECUTION_20261010/retrieved/source
trap 'rc=$?; printf "%s_exit=%s elapsed_s=%s end_utc=%s\n" "$kind" "$rc" "$((SECONDS-start))" "$(date -u +%FT%TZ)"' EXIT
mkdir -p cache scratch "logs/$kind"
rt() {
    docker run --pull=never --network none --rm --user "$(id -u):$(id -g)" \
        --cpus 1 --cpu-shares 128 --memory 12g --memory-swap 12g \
        -e HOME=/work/cache -e TMPDIR=/work/scratch -e PYTHONDONTWRITEBYTECODE=1 \
        -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 \
        -e PYTHONPATH=/original:/runtime_packages:/ref:/ref/src \
        -v "$root:/work" -v "$rt1:/rt1:ro" -v "$rt1/DYNAMIC_8RUNS_POSES.csv:/work/DYNAMIC_8RUNS_POSES.csv:ro" \
        -v "$station:/station:ro" -v "$legacy:/legacy:ro" -v "$original:/original:ro" -v "$ref:/ref:ro" \
        -v "$runtime:/runtime_packages:ro" -v "$model:/model:ro" \
        --entrypoint /usr/bin/nice "$image" -n 15 /opt/rt-env/bin/python -u /work/trace_palo_loop.py "$kind" "$@"
}
printf '%s_start_utc=%s workers=%s load=%s\n' "$kind" "$(date -u +%FT%TZ)" "$workers" "$(cut -d' ' -f1-3 /proc/loadavg)"
pids=(); for ((rank=0; rank<workers; rank++)); do rt --worker "$rank" --workers "$workers" >"logs/$kind/worker_$rank.log" 2>&1 & pids+=("$!"); done
failed=0; for pid in "${pids[@]}"; do wait "$pid" || { echo "worker pid $pid rc=$?"; failed=1; }; done
rt --finish >"logs/$kind/finish.log" 2>&1 || failed=1
tail -c 1500 "logs/$kind/finish.log"
(( ! failed ))
