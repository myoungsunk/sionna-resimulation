"""입력 해시 확인. rt1: 로컬 trace 를 RUN_MANIFEST 와 대조. meastraj: 읽어 온 trace 를 PKG 의 RT_RUN_MANIFEST 와 대조."""
import hashlib, json, sys
from pathlib import Path
P = Path(r'D:\SLAM_bot'); w = sys.argv[1]
base, man, n = ((P/'research/pol_heading_causal_20261221/P4/server_trace/rt1',)*2+(4105,)) if w == 'rt1' else (P/'PALO_validation/stage2/post/cache/meastraj/results', P/'artifacts/F6_RF_PACKAGE_MEASTRAJ_20261212/SOURCE_MANIFESTS', 4107)
rec = json.loads((man/('RUN_MANIFEST.json' if w == 'rt1' else 'RT_RUN_MANIFEST.json')).read_text())['receipts'][:n]; h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
bad = [r['path'] for r in rec if h(base/r['path']) != r['sha256']]; print(w, len(rec), 'traces, mismatch', len(bad), 'exact format', sum(r['fallback'] is not None for r in rec))
if w == 'rt1':
    for f in ['artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_plus45_bank.npz', 'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git/LP_minus45_bank.npz', 'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv',
              'research/pol_heading_causal_20261221/P3/code/ref/pattern_apply.py', 'PALO_validation/stage0/src/repo/research/awpl_rotation_info_20261221/code/ffd_los.py', 'PALO_validation/stage0/src/repo/research/awpl_rotation_info_20261221/code/rt_drive.py']: print(h(P/f), f)
sys.exit(bool(bad))
