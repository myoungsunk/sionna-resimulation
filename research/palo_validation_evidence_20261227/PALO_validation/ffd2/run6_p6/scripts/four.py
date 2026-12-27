"""P6 시점별 자세로 직접파 네 조건. 실측·자세는 P6 표 그대로. -> out/p6_four.csv, out/checks.csv"""
import sys, hashlib
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; FF = R.parent; REPO = R.parents[2]; sys.path.insert(0, str(REPO)); import meas_ffd_forward as M
P6 = Path(r'C:\Users\Myoungsun Kim\Documents\Codex\2026-12-22\ffd\outputs'); DIR = dict(old=REPO/'artifacts/AWPL_STATION_SWEEP_EQ5_20261209_git', new=P6/'RT_257'); HC = dict(old='b29ae471_39729fe9', new='f88f80e0_8070ea2e'); C = []
def q(b, st, fix, anchor):
    """fix: 태그 180°, 앵커 diag(-1,1,-1), 두 포트 교환."""
    M.TX_ROTATION = np.diag([-1., 1., -1.] if fix else [1., -1., -1.]); a = b.angular; b.angular = a[::-1] if fix else a; st = st+[0, 0, np.pi*fix]
    try: return b.q_map(st, anchor)
    finally: b.angular = a
def add(n, v, tol): C.append(dict(check=n, value=float(v), tol=tol, ok=bool(v <= tol))); print(C[-1], flush=True)
d = pd.read_csv(P6/'P6_FFD_Comparison_20261223/paired_transactions.csv', float_precision='round_trip'); assert len(d) == 9525 and not d.duplicated(['run', 'txn']).any(); add('dx = x - 5.3586, 최대차', np.abs(d.dx-d.x+5.3586).max(), 1e-9)
o = d[['run', 'txn', 't', 'slot', 'x', 'y', 'yaw', 'dx', 'clock_gate_pass', 's6']].copy(); st = d[['x', 'y', 'yaw']].values; B = {}
for k in ('old', 'new'):
    f = [DIR[k]/f'{n}_bank.npz' for n in M.PORTS]; assert '_'.join(hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()[:8] for p in f) == HC[k]; B[k] = M._DirectBank(f, 'npz_257'); o[f'{k}_orig'] = q(B[k], st, 0, M.RT_ANCHOR); add(f'{k} 원래 설정과 P6 표 s3_{k}, 최대차 (9525시점)', np.abs(o[f'{k}_orig']-d[f's3_{k}']).max(), 1e-9)
if not all(c['ok'] for c in C): pd.DataFrame(C).to_csv(R/'out/checks.csv', index=False); sys.exit('원래 설정이 표와 다르다. 멈춘다.')
T = pd.read_csv(REPO/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv'); T['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(T))]; T = pd.concat([T[T.run == r] for r in ('B', 'C2')], ignore_index=True); ts = np.c_[T.x_map_m, T.y_map_m, np.deg2rad(T.yaw_deg)]; assert (T.z_m == M.TAG_HEIGHT_M).all()
for k in ('old', 'new'):
    o[f'{k}_fix'] = q(B[k], st, 1, M.RT_ANCHOR)
    for fix, n, p in ((0, 'orig', FF/'run1/cache'/HC[k]), (1, 'fix', FF/'run4/cache'/f'{HC[k]}_tag180_anchor180_ports')):
        o[f'{k}_{n}_v4'] = q(B[k], st, fix, M.V4_ANCHOR); z = np.load(p/'obs_bz.npz'); assert (z['trace_file'] == T.trace_file.values).all(); i = int(np.flatnonzero(z['tags'] == 180*fix)[0]) if len(z['tags']) > 1 else 0; s = z['s'][:, i]
        add(f'{k} {n}: 우리 직접파 관측(run{4 if fix else 1})과 최대차 ({len(T)}자세)', np.abs(q(B[k], ts, fix, M.V4_ANCHOR)-s[:, 0]).max(), 1e-6)
        m = o[['run', 'txn']].merge(T[['run', 'txn', 'x_map_m', 'y_map_m']].assign(mp=s[:, 3]), on=['run', 'txn'], how='left', validate='1:1'); o[f'{k}_{n}_mp'] = m.mp.values
add('P6 자세와 추적 자세의 xy 최대차 m', np.nanmax(np.hypot(m.x_map_m-d.x, m.y_map_m-d.y)), 1e-4)
o.to_csv(R/'out/p6_four.csv', index=False, float_format='%.9g'); C = pd.DataFrame(C); C.to_csv(R/'out/checks.csv', index=False); print(o.groupby('run', sort=False)[['s6', 'old_orig_mp', 'new_fix_mp']].count()); sys.exit(int(not C.ok.all()))
