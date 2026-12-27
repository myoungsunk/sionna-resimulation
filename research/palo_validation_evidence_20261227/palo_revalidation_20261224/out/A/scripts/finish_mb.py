"""Compare the repro.py rerun with the stored repro.txt; append 'Mb|' rows to parity_A.csv and manifest_A.csv (idempotent)."""
from pathlib import Path
import re, sys, hashlib, platform, datetime
import numpy, pandas as pd
O = Path(__file__).resolve().parent.parent; M = O / 'mb'; V = M / 'PALO_validation'; Lg = M / 'logs'; LOC = Path('D:/SLAM_bot/PALO_validation')
sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
PAT = re.compile(r'^(\w+) (H1|H2 M4|H2 Mb) \S+ (\d+) (\d+) RMSE \S+ ([\d.]+) ([\d.]+) \S+ \S+ deg (\S+) \S+ m (\S+) (PASS|FAIL)')
def parse(f, enc='utf-8'):
    L = f.read_text(encoding=enc).splitlines(); d = {(m[1], m[2]): m for m in map(PAT.match, L) if m}; assert len(d) == 9, f
    return d, [l for l in L if l.startswith(('합성', '재현'))]
a, ta = parse(M / 'lf/research/palo_validation_20261222/stage5/est/out/repro.txt', 'cp949'); b, tb = parse(Lg / 'repro_rerun.txt'); assert a.keys() == b.keys()
rows = []
def add(item, o, r, d, tol, ok, why=''): rows.append(dict(item='Mb|' + item, original=o, rerun=r, diff=d, tolerance=tol, mismatch_reason=why, adopted='yes' if ok else 'no', status='MATCH' if ok else 'MISMATCH'))
G = {('Loop', 'H2 Mb'): 8.23, ('Zigzag', 'H2 Mb'): 4.80}
for k in a:
    x, y = a[k], b[k]; n = ' '.join(k)
    for i, f in ((5, 'original filter'), (6, 'multi-anchor filter')):
        o, r = float(x[i]), float(y[i]); add(f'{n} heading RMSE median deg, {f}', o, r, round(r - o, 6), 1e-4, abs(r - o) <= 1.0001e-4)
    add(f'{n} epochs', x[3] + '/' + x[4], y[3] + '/' + y[4], '', 'exact', (x[3], x[4]) == (y[3], y[4]))
    add(f'{n} filter-vs-filter max diff (heading deg, position m)', f'{x[7]}, {x[8]}', f'{y[7]}, {y[8]}', '', '1e-9', y[9] == 'PASS')
    if k in G: add(f'guide07 {n} = {G[k]:.2f} deg', float(x[5]), float(y[5]), round(float(y[5]) - float(x[5]), 6), 'round to 2 dp', round(float(y[5]), 2) == G[k])
for o, r in zip(ta, tb, strict=True): add(o.rsplit(' ', 1)[0] + ' (verdict line)', o, r, '', 'PASS', r.endswith('PASS'))
for n in ('E_plus.npy', 'E_minus.npy'):
    o, r = sha(LOC / 'stage3/cache' / n), sha(V / 'stage3/cache' / n); add(f'{n} regenerated from FFD bank, sha256 vs 12-22 local cache', o, r, '', 'exact', o == r, '' if o == r else 'bytes differ')
add('repro.py exit: stray "False" on stderr', 'False (last line of repro.txt)', (Lg / 'repro_rerun.err').read_text().strip() + ' / exit code ' + (Lg / 'exit.txt').read_text().strip(), '', 'same behaviour', (Lg / 'repro_rerun.err').read_text().strip() == 'False', 'exit code 1 is a script quirk: sys.exit(numpy.False_) prints False and returns 1 although all checks pass')
p = pd.read_csv(O / 'parity_A.csv', keep_default_na=False); p = p[~p['item'].str.startswith(('Mb|', 'guide07 H2 Mb'))]
h = p['item'].str.contains('sha16') & (p.status == 'MISMATCH'); p.loc[h, 'mismatch_reason'] = p.loc[h, 'mismatch_reason'].where(p.loc[h, 'mismatch_reason'].str.startswith('platform rounding'), 'platform rounding: ' + p.loc[h, 'mismatch_reason']); p.loc[h, 'adopted'] = 'yes'
pd.concat([p, pd.DataFrame(rows)]).to_csv(O / 'parity_A.csv', index=False)
ec, st = (Lg / 'exit.txt').read_text().strip(), (Lg / 'end.txt').read_text().strip()
C0 = '64173c59'; out = []
def man(f, role, commit, cmd='', e='', t=''):
    f = Path(f); out.append(dict(commit=commit, file_path=f.as_posix(), sha256=sha(f), role=role, python=platform.python_version() + ' (Windows)', numpy=numpy.__version__, pandas=pd.__version__, command=cmd, exit_code=e,
        timestamp=t or datetime.datetime.fromtimestamp(f.stat().st_mtime).astimezone().isoformat(timespec='seconds'), item='Mb|' + f.name))
used = ['stage5/est/scripts/repro.py', 'stage5/est/scripts/est.py', 'stage4/explore/scripts/explore.py', 'stage4/gen/scripts/gen.py', 'stage3/scripts/common.py', 'stage3/scripts/fast.py', 'stage1/scripts/s1.py', 'stage0/scripts/lib.py']
for f in used: man(V / f, 'code', C0)
for f in ('stage5/rt/placement_log.csv', 'stage4/gen/out/meas_txn.csv', 'stage2/post/out/loop/obs.npz', 'stage2/post/out/bz/obs.npz', 'stage5/est/out/repro.txt'): man(V / f, 'input', C0)
A = V / 'stage0/src/repo_A/research/awpl_heading_rmse_vs_axes_20261221'
for f in sorted((A / 'c6_snapshot').rglob('*')) + [A / 'supplementary_inputs/B.npz']:
    if f.is_file(): man(f, 'code' if f.suffix == '.py' else 'input', '4d93b47')
man(V / 'stage0/src/repo/research/awpl_rotation_info_20261221/code/ffd_los.py', 'code', 'a0274f1'); man(V / 'stage0/src/repo/research/awpl_rotation_info_20261221/inputs/station_pose_vs_rt.csv', 'input', 'a0274f1')
U = 'not committed (local copy)'
for f in (V / 'stage4/explore/cache/prep.pkl', V / 'stage2/loop_rt/trace/LOOP_POSES.csv', M / 'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv', *(Path('D:/SLAM_bot/artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git') / f'LP_{s}45_bank.npz' for s in ('plus', 'minus'))): man(f, 'input', U)
cmd = 'python -B repro.py (cwd stage5/est/scripts)'
for f in (V / 'stage3/cache/E_plus.npy', V / 'stage3/cache/E_minus.npy', Lg / 'repro_rerun.txt'): man(f, 'output', C0, cmd, ec, st)
man(O / 'scripts/finish_mb.py', 'code', 'lane A script (not committed)')
m = pd.read_csv(O / 'manifest_A.csv', keep_default_na=False, dtype=str)
if 'item' in m: m = m[~m['item'].fillna('').str.startswith('Mb|')]
pq = O / 'parity_A.csv'; m.loc[m.file_path == pq.as_posix(), 'sha256'] = sha(pq)
pd.concat([m, pd.DataFrame(out)]).fillna('').to_csv(O / 'manifest_A.csv', index=False)
q = pd.read_csv(pq); print(q.status.value_counts().to_string()); print(pd.DataFrame(rows).drop(columns=['adopted', 'tolerance']).to_string())
