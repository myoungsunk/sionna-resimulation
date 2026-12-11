#!/bin/bash
W=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127; O=$W/REFERENCE_MAP_STATIC_20261203
SP="/mnt/c/Users/Myoungsun Kim/AppData/Local/Temp/claude/6421d33186451cfc/a5887ea3-841b-42cd-b49d-b3929d4b0fdf/scratchpad"
OPENBLAS_NUM_THREADS=1 /usr/bin/python3 -IB $O/reference_map.py $W/ALONG_REFERENCE_CHECK_20261203/along_methods.py $W/MAP_RUN_P001_P028_20261203/scans "$SP" $O 2>&1 | tee $O/reference_map_result.txt
