"""repository_inventory.csv는 만드는 스크립트가 묶음에 없다. git 트리의 blob 해시로 따로 대조한다."""
import csv, subprocess, os, hashlib
from pathlib import Path
K = Path(__file__).resolve().parents[1]; P = K.parents[1]
env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0')
t = subprocess.run(['git','-C',str(P/'_upload'),'ls-tree','-r','-z','HEAD'],capture_output=True,env=env,check=True).stdout.decode().split('\0')
tree = {l.split('\t')[1]: l.split()[2] for l in t if l}
rows = list(csv.DictReader((P/'kit46_in/results/repository_inventory.csv').open(encoding='utf-8-sig')))
pre = 'research/palo_validation_20261222/'; hit = miss = bad = size = 0; missing = []
for r in rows:
    p = pre+r['path']  # 목록은 V 기준 상대 경로
    if p not in tree: miss += 1; missing.append(r['path']); continue
    if tree[p] != r["git_blob_sha1"]: bad += 1; print("differs", p, tree[p], r); continue
    hit += 1; f = K/'src_V'/p
    if f.exists():
        b = f.read_bytes(); assert hashlib.sha1(b'blob %d\0' % len(b)+b).hexdigest() == r['git_blob_sha1'], p
        assert len(b) == int(r['bytes']); size += 1
print(dict(rows=len(rows), blob_match=hit, blob_differs=bad, not_in_tree=miss, bytes_checked=size), missing[:5])
