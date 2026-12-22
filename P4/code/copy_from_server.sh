#!/usr/bin/env bash
# Copy used on 2026-12-21 (transcribed from the session). Server side is read only (tar, sha256sum). "Snowball" is an ssh alias.
# Do not re-run onto existing folders: run from the research folder with P4/server_* absent.
set -euo pipefail
[ ! -e P4/server_raw_h ] && [ ! -e P4/server_trace ] || { echo "P4/server_* already exists"; exit 1; }
mkdir -p P4/server_raw_h P4/server_trace
B=/home/KMS/F6_ANCHOR_ROT_RT1_20261213_GDgQlRTt
F="dynamic_{A1_R19B,A2_R19B,A2_R20,C2S_R20,S1_R18,S2_R18}/{H_LoS.npy,H_full.npy,POSES.csv,tau_los_s.npy,ALPHAS.json}"
ssh -o BatchMode=yes Snowball "cd $B/rt_cache && tar cf - $F" | tar xf - -C P4/server_raw_h
ssh -o BatchMode=yes Snowball "cd $B/rt_cache && sha256sum $F" | sed 's/\r//' > P4/server_raw_h/SERVER_SHA256SUMS
(cd P4/server_raw_h && sha256sum -c --quiet SERVER_SHA256SUMS && echo H_OK)
ssh -o BatchMode=yes Snowball "cd $B && tar cf - DYNAMIC_8RUNS_POSES.csv rt1/RUN_MANIFEST.json rt1/trace" | tar xf - -C P4/server_trace
