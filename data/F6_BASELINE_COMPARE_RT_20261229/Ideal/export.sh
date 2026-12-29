#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
work=$PWD
mode=${1:?run pilot or production}
workers=${2:-24}

image=sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f
original=/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l/code
ref=/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source
runtime=/home/KMS/COOL_DIJKSTRA_20261007_01a11582/runtime_packages
model=/home/KMS/RUN2_20261113T072631Z/inputs/results/DRIVE_SIM_20261007/CAUSE_CHECK_A23_EXECUTION_20261010/retrieved/source

run_rt() {
    docker run --pull=never --network none --rm --user "$(id -u):$(id -g)" \
        --cpus 1 --cpu-shares 128 --memory 10g --memory-swap 12g \
        -e HOME=/work/cache -e TMPDIR=/work/scratch -e PYTHONDONTWRITEBYTECODE=1 \
        -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 \
        -e PYTHONPATH=/original:/runtime_packages:/ref:/ref/src \
        -v "$work:/work" -v "$work/../office_ext:/office:ro" -v "$work/../wide_ext:/wide:ro" -v "$work/../ideal_bc:/ideal:ro" -v "$work/..:/previous:ro" -v /home/KMS/F6_R5_RT_20261207_Y1Pja7PU/merged_results:/original_r5:ro -v "$original:/original:ro" -v "$ref:/ref:ro" \
        -v "$runtime:/runtime_packages:ro" -v "$model:/model:ro" \
        --entrypoint /usr/bin/nice "$image" -n 15 /opt/rt-env/bin/python -u /work/package_rt.py "$@"
}

run_rt "$@"
