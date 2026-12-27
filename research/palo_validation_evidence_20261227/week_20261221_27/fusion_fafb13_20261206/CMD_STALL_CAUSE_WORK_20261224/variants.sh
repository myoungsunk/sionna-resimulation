#!/bin/bash
W=$(cd "$(dirname "$0")" && pwd)
for m in base freeze gen2off disable; do bash "$W/gcprobe.sh" 12 v_$m ${m#base} | grep -v '^\[(' ; done
