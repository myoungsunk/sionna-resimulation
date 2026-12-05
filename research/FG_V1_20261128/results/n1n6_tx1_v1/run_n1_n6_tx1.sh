set -eu
w=/home/KMS/BLOCK_C_N1_N6_TX1_20261205_owd8N5Sr
b=/home/KMS/BLOCK_C_M7_N1_N6_20261124_U37mIR8l
banks=/home/KMS/DRIVE_SIM_ROUTES_20261007_01a11669/source
env_root=/home/KMS/FAR_KRIGING_AB_20261119_01a1f269/attempt_02
donors=/home/KMS/OFFICE_CORRIDOR_TRANSFER_20261027_01a17631/p2_source
center=/home/KMS/BLOCK_C_CENTERLINE_M7_20261118_dhdj70s5
far=/home/KMS/BLOCK_C_M7_FAR_P1_20261118_927et1yb
mid=/home/KMS/BLOCK_C_M7_MID_20261118_x5z74dk2
img_v1=sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f
img_h2=sha256:adad98bb4db40f5ad272dd4fbb0a9ffc8bdabb527e476d683b06aee7fcc5fe59
workers=${WORKERS:-48}
cd "$w"
mkdir -p cache scratch
run() {
    local stage="$1" image="$2" cpus="$3" mem="$4"
    shift 4
    docker run --pull=never --network none --rm --name "blockc-n1n6-tx1-$stage" \
        --user 1001:1001 --cpus "$cpus" --cpu-shares "$((128*cpus))" --memory "$mem" \
        -v "$b:/run:ro" -v "$w:/tx1" -v "$banks:/banks:ro" -v "$env_root:/home/claude:ro" \
        -v "$donors:/donors:ro" -v "$center:/center:ro" -v "$far:/far4:ro" -v "$mid:/mid4:ro" \
        -w /tx1 -e HOME=/tx1/cache -e TMPDIR=/tx1/scratch \
        -e PYTHONDONTWRITEBYTECODE=1 -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 \
        -e PYTHONPATH=/tx1:/run/code:/run/v1_calibration:/home/claude/m8:/run/v1_h2_reference \
        --entrypoint /usr/bin/nice "$image" -n 15 /opt/rt-env/bin/python -u /tx1/replay_n1_n6_tx1.py "$stage" "$@"
}
case "${1:-all}" in
    calibrate) run calibrate "$img_v1" 1 12g ;;
    h2) run h2 "$img_h2" 1 12g ;;
    replay) run replay "$img_v1" "$workers" 64g --workers "$workers" ;;
    all)
        run calibrate "$img_v1" 1 12g > CALIBRATE.log 2>&1 &
        c=$!
        run h2 "$img_h2" 1 12g > H2.log 2>&1 &
        h=$!
        c_status=0
        h_status=0
        wait "$c" || c_status=$?
        wait "$h" || h_status=$?
        printf 'calibrate=%s h2=%s\n' "$c_status" "$h_status"
        if [ "$c_status" -ne 0 ] || [ "$h_status" -ne 0 ]; then exit 1; fi
        run replay "$img_v1" "$workers" 64g --workers "$workers" > REPLAY.log 2>&1
        ;;
    *) exit 2 ;;
esac
