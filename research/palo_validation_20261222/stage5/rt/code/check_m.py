"""M1·M2와 회수 확인. tar/C*.tar 를 풀지 않고 읽는다. 전 위치에서 누락, 해시, 필드 구조, 직접파 유무, 첫 경로 지연을 본다."""
import csv, hashlib, io, json, sys, tarfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
O = Path(__file__).resolve().parents[1]; L = O.parents[1]/'stage2/loop_rt/trace'; C = 299792458.0

def one(k):
    A = {r['anchor_id']: np.array([float(r[q]) for q in ('x_m', 'y_m', 'z_m')]) for r in csv.DictReader((O/'placement_log.csv').open(encoding='utf-8'))}[k]
    P = pd.read_csv(O/'ALL_POSES.csv', float_precision='round_trip').drop_duplicates('position_idx').set_index('position_idx'); xyz = P[['x_map_m', 'y_map_m', 'z_m']].values; run = P.run.values
    rows, local, sigs = [], {}, {}
    with tarfile.open(O/f'tar/{k}.tar', 'r|') as t:
        for m in t:
            if not m.isfile(): continue
            b = t.extractfile(m).read(); n = m.name.lstrip('./')
            if not n.endswith('.npz'): continue
            assert n not in local; local[n] = hashlib.sha256(b).hexdigest(); i = int(n[-9:-4])
            with np.load(io.BytesIO(b)) as a:
                s = ' '.join(f'{q}:{a[q].dtype.str}:{a[q].ndim}' for q in sorted(a.files)); sigs[s] = sigs.get(s, 0) + 1
                ev, tau = a['interactions'], a['tau']; nd = (ev == 0).all(1); ex = 'bin_path_offsets' in a.files; nb = 257 if ex else 1
                dist = np.linalg.norm(A - xyz[i]); los = nd.sum() == nb and (ex or a['present'][:, nd].all())
                rows.append((i, run[i], bool(los), int(nd.sum()), dist, C*tau.min() - dist, float(abs(C*tau[nd] - dist).max()) if nd.any() else np.nan, ex, len(tau)//nb))
    srv = {l.split()[1]: l.split()[0] for l in (O/f'out/{k}_SERVER_SHA256SUMS').read_text().splitlines()}; man = json.loads((O/f'out/{k}_RUN_MANIFEST.json').read_text())
    d = pd.DataFrame(rows, columns=['position_idx', 'run', 'direct', 'n_direct', 'dist_m', 'first_minus_geom_m', 'direct_err_m', 'exact_format', 'paths']).sort_values('position_idx'); d.insert(0, 'anchor_id', k)
    exp = json.loads((O/'out/geometry_check.json').read_text())[k]['expected_los']
    r = dict(files=len(d), missing=sorted(set(range(len(P))) - set(d.position_idx)), hash_mismatch=[n for n in srv if local.get(n) != srv[n]], server_listed=len(srv), manifest_status=man['status'], failure_log=len(man['failure_log']), signatures=sigs,
             direct={q: [int(g.direct.sum()), len(g)] for q, g in d.groupby('run', sort=False)}, direct_expected=exp, max_abs_direct_err_m=float(d.direct_err_m.max()),
             max_abs_first_minus_geom_m=float(d.first_minus_geom_m.abs().max()), min_first_minus_geom_m=float(d.first_minus_geom_m.min()),
             first_off_over_1mm=int((d.first_minus_geom_m.abs() > 1e-3).sum()), first_off_over_1mm_among_direct=int((d.first_minus_geom_m.abs() > 1e-3)[d.direct].sum()), exact_format=int(d.exact_format.sum()), paths=[int(d.paths.min()), float(d.paths.median()), int(d.paths.max())],
             sum_elapsed_s=man['sum_elapsed_s'], tar_bytes=(O/f'tar/{k}.tar').stat().st_size, anchor_matches=man['anchor_xyz_m'] == A.tolist())
    if k == 'C0':
        ref = {l.split()[1]: l.split()[0] for l in (L/'LOCAL_SHA256SUMS').read_text().splitlines()}; r['loop_vs_stage2'] = [sum(local.get('trace/'+n) == h for n, h in ref.items()), len(ref)]
    r['PASS'] = bool(not r['missing'] and not r['hash_mismatch'] and r['files'] == r['server_listed'] == 8830 and r['manifest_status'] == 'COMPLETE' and all(r['direct'][q] == exp[q] for q in exp)
                     and r['max_abs_direct_err_m'] < 1e-3 and r['min_first_minus_geom_m'] > -1e-3 and r['first_off_over_1mm_among_direct'] == 0 and r['anchor_matches'] and r.get('loop_vs_stage2', [0, 0])[0] == r.get('loop_vs_stage2', [0, 0])[1])
    (O/f'out/{k}_LOCAL_SHA256SUMS').write_text(''.join(f'{h}  {n}\n' for n, h in sorted(local.items())), newline='\n')
    return k, r, d

if __name__ == '__main__':
    with Pool(8) as p: res = p.map(one, sys.argv[1:], chunksize=1)
    for k, r, d in res:
        (O/f'out/check_{k}.json').write_text(json.dumps(r, indent=1)); d.to_csv(O/f'out/positions_{k}.csv.gz', index=False); print(k, json.dumps(r))
    sys.exit(not all(r['PASS'] for _, r, _ in res))
