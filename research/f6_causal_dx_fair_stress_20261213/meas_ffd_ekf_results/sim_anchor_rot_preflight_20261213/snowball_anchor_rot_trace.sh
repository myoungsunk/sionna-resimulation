#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
root=$PWD
workers=${1:-80}
[[ $workers =~ ^[1-9][0-9]*$ ]] && (( workers <= 96 ))
exec 9>"$root/rt1.launch.lock"
flock -n 9

image=sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f
station=/home/KMS/F6_R5_RT_20261207_Y1Pja7PU
legacy=/home/KMS/F6_MEASTRAJ_RT_20261212_NCSQxeKK/E1_PRIORITY1
original=/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l/code
ref=/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source
runtime=/home/KMS/COOL_DIJKSTRA_20261007_01a11582/runtime_packages
model=/home/KMS/RUN2_20261113T072631Z/inputs/results/DRIVE_SIM_20261007/CAUSE_CHECK_A23_EXECUTION_20261010/retrieved/source
start=$SECONDS
trap 'rc=$?; printf "rt1_exit=%s elapsed_s=%s end_utc=%s\n" "$rc" "$((SECONDS-start))" "$(date -u +%FT%TZ)"' EXIT

mkdir -p cache scratch rt1/logs
if [[ -s rt1/RUN_MANIFEST.json ]]; then
    echo 'Using completed RT-1 receipt'
    exit 0
fi
attempt=$(mktemp -d "$root/rt1/logs/attempt_XXXXXXXX")

rt() {
    docker run --pull=never --network none --rm --user "$(id -u):$(id -g)" \
        --cpus 1 --cpu-shares 128 --memory 12g --memory-swap 12g \
        -e HOME=/work/cache -e TMPDIR=/work/scratch -e PYTHONDONTWRITEBYTECODE=1 \
        -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 \
        -e PYTHONPATH=/original:/runtime_packages:/ref:/ref/src \
        -v "$root:/work" -v "$station:/station:ro" -v "$legacy:/legacy:ro" \
        -v "$original:/original:ro" -v "$ref:/ref:ro" \
        -v "$runtime:/runtime_packages:ro" -v "$model:/model:ro" \
        --entrypoint /usr/bin/nice "$image" -n 15 /opt/rt-env/bin/python \
        -u /work/trace_anchor_rot_rt1.py --out /work/rt1 "$@"
}

printf 'rt1_start_utc=%s workers=%s log=%s\n' "$(date -u +%FT%TZ)" "$workers" "$attempt"
if [[ ! -s rt1/DEPTH0_REFERENCE_PILOT.json ]]; then
    rt --pilot >"$attempt/pilot.log" 2>&1
fi
test -s rt1/DEPTH0_REFERENCE_PILOT.json
printf 'rt1_full_start_utc=%s workers=%s\n' "$(date -u +%FT%TZ)" "$workers"
pids=()
for ((rank=0; rank<workers; rank++)); do
    rt --worker "$rank" --workers "$workers" >"$attempt/worker_$rank.log" 2>&1 &
    pids+=("$!")
done
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
(( ! failed ))
rt --verify >"$attempt/verify.log" 2>&1
test -s rt1/RUN_MANIFEST.json
printf 'rt1_verified_utc=%s\n' "$(date -u +%FT%TZ)"
