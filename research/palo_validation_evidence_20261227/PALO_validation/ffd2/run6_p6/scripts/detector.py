"""기준 5가 어긋난 원인 확인: P6 모델의 채널에 우리 첫 샘플 규칙(두 포트 합 전력의 30%)을 쓰면 run1·run4 직접파 관측과 같은가. 규칙을 바꿔도 네 조건 비교가 같은가. -> out/detector_*.csv"""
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
T = pd.read_csv(REPO/'research/pol_heading_causal_20261221/P4/server_trace/DYNAMIC_8RUNS_POSES.csv'); T['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(T))]; T = pd.concat([T[T.run == r] for r in ('B', 'C2')], ignore_index=True); ts = np.c_[T.x_map_m, T.y_map_m, np.deg2rad(T.yaw_deg)]; assert (T.z_m == M.TAG_HEIGHT_M).all()
from scipy.fft import ifft
ORIG = M._fp_tx0_swapped
def ours(H, derivative=None):
    P = np.abs(ifft(H*M.WINDOW[None, :, None], n=M.FFT_LEN, axis=1))**2; A = np.sqrt(P.sum(-1)); i = np.argmax(A >= .3*A.max(1, keepdims=True), 1); p = P[np.arange(len(H)), i]; return (p[:, 1]-p[:, 0])/p.sum(1)
M._fp_tx0_swapped = ours; C.clear(); L = []
for k in ('old', 'new'):
    for fix, n, p in ((0, 'orig', FF/'run1/cache'/HC[k]), (1, 'fix', FF/'run4/cache'/f'{HC[k]}_tag180_anchor180_ports')):
        z = np.load(p/'obs_bz.npz'); assert (z['trace_file'] == T.trace_file.values).all(); s = z['s'][:, int(np.flatnonzero(z['tags'] == 180*fix)[0]) if len(z['tags']) > 1 else 0, 0]; add(f'{k} {n}: 같은 첫 샘플 규칙일 때 run{4 if fix else 1} 직접파와 최대차 ({len(T)}자세)', np.abs(q(B[k], ts, fix, M.V4_ANCHOR)-s).max(), 1e-6); o[f'{k}_{n}'] = q(B[k], st, fix, M.RT_ANCHOR)
F = pd.read_csv(R/'out/p6_four.csv')
for s, m in (('전체', d.dx.notna()), ('dx<-2', d.dx < -2), ('-2~2', d.dx.between(-2, 2)), ('dx>2', d.dx > 2)): L.append(dict(zone=s, **{f'{c}{r}': np.sqrt(((d.s6-x[c])[m]**2).mean()) for r, x in (('', F), ('_ours', o)) for c in ('old_orig', 'new_orig', 'old_fix', 'new_fix')}))
C = pd.DataFrame(C); C.to_csv(R/'out/detector_check.csv', index=False); L = pd.DataFrame(L); L.to_csv(R/'out/detector_rmse.csv', index=False, float_format='%.6g'); print(L.round(3).T.to_string()); sys.exit(int(not C.ok.all()))
