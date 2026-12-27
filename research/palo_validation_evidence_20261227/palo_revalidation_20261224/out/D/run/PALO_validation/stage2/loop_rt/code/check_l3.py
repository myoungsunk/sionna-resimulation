"""L3: 서버-로컬 해시 대조, 필드 구조, 벽 반사 중복(P4/code/paths_core.py 의 규칙) 집계. 인자: trace 또는 trace_rot"""
import hashlib, json, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
import numpy as np
O = Path(__file__).resolve().parents[1]; RT1 = Path(r'D:\SLAM_bot\research\pol_heading_causal_20261221\P4\server_trace\rt1\trace')
SCENE = json.loads(Path(r'D:\SLAM_bot\artifacts\F6_RF_PACKAGE_MEASTRAJ_20261212\SOURCE_MANIFESTS\scene_f6\SCENE.json').read_bytes())
NAMES = {i + 1: b['object'] for i, b in enumerate(SCENE['material_bindings'])}   # P4/code/p4lib.py:20
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def one(p):
    with np.load(p) as a:
        sig = tuple((k, a[k].dtype.str, a[k].ndim) for k in sorted(a.files)); ev, ob, tau = a['interactions'], a['objects'], a['tau']
        if 'bin_path_offsets' in a.files:                      # 주파수별 형식: 첫 주파수만 본다
            n = a['bin_path_offsets'][1]; ev, ob, tau = ev[:n], ob[:n], tau[:n]; pres = np.ones((1, n), bool)
        else: pres = a['present']
    seq = [tuple((int(e), NAMES[int(o)]) for e, o in zip(x, y) if e) for x, y in zip(ev, ob)]
    dup = [seq[i] for i in range(len(tau)) if any(seq[i] == seq[j] and abs(tau[i] - tau[j]) < 1e-12 and (pres[:, i] & pres[:, j]).any() for j in range(i))]
    return p.name, sha(p), sig, len(tau), dup, {s for s in seq if len(s) == 1}

if __name__ == '__main__':
    d = O / sys.argv[1]; files = sorted(d.glob('position_*.npz')); m = json.loads((d/'RUN_MANIFEST.json').read_text())
    srv = {l.split()[1].split('/')[-1]: l.split()[0] for l in (d/'SERVER_SHA256SUMS').read_text().splitlines()}
    assert len(files) == m['locations'] == len(srv)
    with Pool(12) as pool:
        r = pool.map(one, files, chunksize=32); b = pool.map(one, [RT1/f'position_{i:05d}.npz' for i in range(2699)], chunksize=32)
    bad = [n for n, h, *_ in r if srv.get(n) != h]; rec = {x['path'].split('/')[-1]: x['sha256'] for x in m['receipts']}; bad2 = [n for n, h, *_ in r if rec.get(n) != h]
    sigs = {x[2] for x in b}
    def dups(q):
        D = [(n, s) for n, _, _, _, dd, _ in q for s in set(dd)]; one_b = [(n, s) for n, s in D if len(s) == 1]
        pan = Counter(s[0][1] for _, s in one_b); seen = Counter(s[0][1] for x in q for s in x[5] if s[0][0] == 1)
        return dict(positions=len(q), any_duplicate=len({n for n, _ in D}), single_bounce_duplicate=len({n for n, _ in one_b}),
                    by_panel_dup_over_seen={k: [pan[k], seen[k]] for k in sorted(seen)}, n_multi_sequences=sum(len(s) > 1 for _, s in D))
    res = dict(folder=sys.argv[1], files=len(files), bytes=sum(p.stat().st_size for p in files), hash_mismatch_server=bad, hash_mismatch_receipt=bad2,
               field_signature_not_in_rt1=[(x[0], [str(s) for s in x[2]]) for x in r if x[2] not in sigs][:20], paths_min_median_max=[int(f([x[3] for x in r])) for f in (min, np.median, max)],
               duplicates=dups(r), duplicates_RT1_B_same_code=dups(b))
    (d/'LOCAL_SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n, h, *_ in r), newline='\n')
    (O/f'out/l3_{sys.argv[1]}.json').write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1)); sys.exit(bool(bad or bad2 or res['field_signature_not_in_rt1']))
