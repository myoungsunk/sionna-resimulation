#!/bin/bash
O=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/REFERENCE_MAP_STATIC_20261203
SP="/mnt/c/Users/Myoungsun Kim/AppData/Local/Temp/claude/6421d33186451cfc/a5887ea3-841b-42cd-b49d-b3929d4b0fdf/scratchpad"
/usr/bin/python3 -IB $O/bearing_check.py "$SP" 2>&1 | tee $O/bearing_check_result.txt
