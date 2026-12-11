#!/bin/bash
O=/mnt/d/SLAM_bot/artifacts/F6_LEFT_SWEEP_SHADOW_20261127/REFERENCE_MAP_STATIC_20261203
/usr/bin/python3 -IB $O/reference_map_measure.py $O 2>&1 | tee $O/reference_map_measure_result.txt
