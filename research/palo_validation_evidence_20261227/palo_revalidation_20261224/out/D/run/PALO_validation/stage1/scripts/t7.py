"""T7: 직접 계산 J 로 stage0 v7_boot.py 의 원형 블록 부트스트랩을 반복. 인자: 주파수수(33|257) 블록길이(s).
시드 20261222, 2000 회. 60 s 지표는 stage0 과 같이 200 표본(0.3 s 간격) 비중첩 구간이며 블록 60 s 이상에서만 쓴다."""
from s1 import *
SEED, NB = 20261222, 2000
n_f, L = int(sys.argv[1]), float(sys.argv[2]); w = 'allq' if n_f == 257 else 'all'
d = pd.read_csv(CODE.parent/'results/meas_drive_epochs.csv.gz'); R = d.R.to_numpy(); ANG = CAND+[-65, 137.5]; nA = len(ANG)
z = [np.load(f) for f in CACHE.glob(f'q_{w}_f{n_f}_o1_*of*.npz')]; q = {float(a): k['q'][:, i] for k in z for i, a in enumerate(k['tag'])}; assert len(q) == 144
J = np.stack([q[a % 360]**2/R for a in ANG], 1); ix = {r: np.flatnonzero(d.route == r) for r in ROUTES}
rng = np.random.default_rng(SEED); n = max(2, int(round(L/.3))); o = {k: np.empty((NB, nA)) for k in ROUTES+['P05', 'w60']}
for b in range(NB):
    p5, w6 = [], []
    for r in ROUTES:
        i = ix[r]; N = len(i); s = rng.integers(0, N, int(np.ceil(N/n))); k = ((s[:, None]+np.arange(n)).ravel()[:N]) % N; x = J[i[k]]; o[r][b] = x.mean(0)
        h = .05*(N-1); lo = int(h); pt = np.partition(x, (lo, lo+1), axis=0); p5.append(pt[lo]+(h-lo)*(pt[lo+1]-pt[lo]))
        m = N//200; w6.append(x[:m*200].reshape(m, 200, nA).mean(1).min(0))
    o['P05'][b] = np.min(p5, 0); o['w60'][b] = np.min(w6, 0)
o['equal'] = (o['Loop']+o['Zigzag']+o['B'])/3; o['worst_mean'] = np.minimum(np.minimum(o['Loop'], o['Zigzag']), o['B']); pt = metrics(J, d, roll=False); rows = []
def add(m, kind, a, b, p, v): lo, hi = np.percentile(v, [2.5, 97.5]); rows.append(dict(n_freq=n_f, block_s=L, seed=SEED, n_boot=NB, metric=m, kind=kind, a=a, b=b, point=p, lo=lo, hi=hi))
for m, v in o.items():
    if m == 'w60' and L < 60: continue
    for a in range(nA):
        add(m, 'level', ANG[a], '', pt[m][a], v[:, a])
        for b in range(a+1, nA): add(m, 'diff', ANG[a], ANG[b], pt[m][a]-pt[m][b], v[:, a]-v[:, b])
    for a in range(9): rows.append(dict(n_freq=n_f, block_s=L, seed=SEED, n_boot=NB, metric=m, kind='P(best of 9)', a=ANG[a], b='', point=(v[:, :9].argmax(1) == a).mean()))
for r in ROUTES: add(r, 'ratio', 45, 0, pt[r][4]/pt[r][0], o[r][:, 4]/o[r][:, 0])
pd.DataFrame(rows).to_csv(O1/f't7_boot_f{n_f}_{L:g}s.csv', index=False); print('done', n_f, L)
