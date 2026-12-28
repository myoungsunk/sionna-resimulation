"""Measured drives: old kappa 8.76 and the corrected kappa from the measured sweep. Criteria are in kfix.py. usage: test_real.py <inputs_r30 folder>"""
from kfix import *
def go(a):
    n, f = a; z = gen.inputs(n) if f is None else np.load(f, allow_pickle=False); X = z['X']; D = D2(z['U'], z['Tr'], z['win']); t = X[:, 0]; t = t[(t >= z['win'][0]) & (t <= z['win'][1])]; kn = kappa(FM, D.U, t); H0 = D.run(X, 'H0'); H = D.run(X, 'H1'); v, i = D.run(X, 'fixed', M_C6, VS6, KS6, full=True); w, j = D.run(X, 'fixed', M_C6, VS6, kn, full=True)
    return dict(drive=n, unseen=f is not None, sec=np.diff(z['win'])[0], H0=np.median(H0), H1=np.median(H), old=np.median(v), new=np.median(w), gain=np.median(v-w), k_new=kn, nees_old=np.median(i['nees']), nees_new=np.median(j['nees']))
if __name__ == '__main__':
    I = Path(sys.argv[1]); T = pd.DataFrame([go((n, None)) for n in SPL]+[go((n, I/f'{n}_rf.npz')) for n in ('b_seam055', 'c2a', 'c2s', 'c2t', 'c2orig')]); T.to_csv(O/'real.csv', index=False, float_format='%.6g'); print(T.round(2).to_string(index=False)); u = T[T.unseen]
    print('mean old %.2f new %.2f | unseen old %.2f new %.2f' % (T.old.mean(), T.new.mean(), u.old.mean(), u.new.mean())); print('R1', T.gain.mean() > 0, 'R2', (T.gain >= -.5).all(), 'R3', u.gain.mean() > 0 and (u.gain > 0).sum() >= 3, 'R4', (T.new < T.H1)[T.old < T.H1].all())
