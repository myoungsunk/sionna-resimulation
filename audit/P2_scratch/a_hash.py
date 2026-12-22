import json, hashlib
from pathlib import Path
REPO = Path('D:/SLAM_bot'); ROOT = REPO / 'research/pol_heading_causal_20261221'
sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
c = json.load(open(ROOT / 'P2/runs/compute.json', encoding='utf-8')); a = json.load(open(ROOT / 'P2/runs/analyze.json', encoding='utf-8'))
bad = 0
for grp, base in ((c['inputs'], REPO), (c['scripts'], REPO), ({'research/pol_heading_causal_20261221/P2/runs/' + k: v for k, v in c['output'].items()}, REPO), ({k: v for k, v in a['inputs'].items()}, ROOT), (a['scripts'], ROOT)):
    for k, v in grp.items():
        ok = sha(base / k.replace('\\', '/')) == v; bad += not ok; print('OK ' if ok else 'MISMATCH', k)
print('mismatches', bad)
# P0 SHA256SUMS entries that mention P2
for line in open(ROOT / 'P0/runs/SHA256SUMS.txt', encoding='utf-8', errors='replace'):
    if 'P2' in line: print('P0 sums:', line.strip())
