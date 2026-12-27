"""새 FFD 계산의 외부 대조: 다른 작업이 만든 RT_Feed_20261223/F6 의 dynamic_B, dynamic_C2 H_full (읽기 전용)."""
import bank, p0, numpy as np, pandas as pd, sys
F = bank.DIR['new'].parent/'RT_Feed_20261223/F6'; z = np.load(bank.CACHE['new']/'obs_bz.npz'); m = 0
for r in ('B', 'C2'):
    d = next(F.rglob(f'dynamic_{r}')); H = np.load(d/'H_full.npy', mmap_mode='r'); H = H[0] if H.ndim == 5 else H; k = np.flatnonzero(z['run'] == r); assert len(H) == len(k), (H.shape, len(k)); a, b, i = p0.fp_obs(np.asarray(H[..., 0])); e = np.abs((b-a)/(a+b)-z['s'][k, 0, 1]).max(); t = (i == z['tap'][k, 0, 0, 1]).all(); print(r, H.shape, 's 최대차', e, '탭 같음', t); m = max(m, e) if t else 9
print('PASS' if m < 1e-6 else 'FAIL'); sys.exit(int(m >= 1e-6))
