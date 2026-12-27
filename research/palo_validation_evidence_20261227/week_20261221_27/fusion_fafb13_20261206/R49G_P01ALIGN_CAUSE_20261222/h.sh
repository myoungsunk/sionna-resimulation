D="$(dirname "$0")"
F="/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/run3_fafb_20261128/fusion_fafb13_20261206"
python3 -B "$D/h.py" "$D/x/p01align_run_20261222T022338Z/F6_E1_10cm/offset_cal" "$F" "/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/REFERENCE_MAP_STATIC_20261203" > "$D/hist.txt" 2>"$D/hist.err"; wc -l "$D/hist.txt"; tail -3 "$D/hist.err"
