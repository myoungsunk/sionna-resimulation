"""Receiver-side candidates in RT, both mountings: the chip finds the first path separately per port reception, while our RT takes one common first-path bin."""
from scan import *; import scan as S
def pick(Hc, rule):
    n = Hc.shape[-2]; W = np.abs(np.fft.ifft(Hc*np.hanning(n)[:, None], n=4*n, axis=-2))**2; A = np.sqrt(W); C = np.sqrt(W.sum(-1))
    if rule == 'common': i = np.argmax(C >= .3*C.max()); p = W[i]
    elif rule == 'ownpeak': p = W.max(0)
    elif rule.startswith('own'): t = float(rule[3:]); p = np.array([W[np.argmax(A[:, k] >= t*A[:, k].max()), k] for k in (0, 1)])
    elif rule == 'ownpeak': p = W.max(0)
    elif rule.startswith('next'): m = int(rule[4:]); q = []; [q.append(W[(j := np.argmax(A[:, k] >= .3*A[:, k].max())):j+m+1, k].max()) for k in (0, 1)]; p = np.array(q)
    elif rule == 'total': p = W.sum(0)
    elif rule == 'nowin': W2 = np.abs(np.fft.ifft(Hc, n=4*n, axis=-2))**2; C2 = np.sqrt(W2.sum(-1)); p = W2[np.argmax(C2 >= .3*C2.max())]
    return p[1], p[0]
RU = ['common', 'nowin', 'own0.3', 'own0.1', 'own0.5', 'ownpeak', 'next2', 'next4', 'next8', 'total']
def j3(a):
    i, m = a; B, t, Ra = (S.BK, np.eye(3), AR) if m == 'stored' else (S.BK[::-1], rz(180), rz(180)@AR); h = H(T0[S.INV[i]], B, rz(S.YAW[i])@t, Ra); return [pick(h, r) for r in RU]
if __name__ == '__main__':
    S.init(); T0 = pickle.load(open('/home/user/w/cause/base_trace.pkl', 'rb')); R = [dict(cond='MEASURED', **score(MS))]; KEEP = {}
    for m in ('stored', 'confirmed'):
        with get_context('fork').Pool(4) as p: o = np.array(p.map(j3, [(i, m) for i in range(895)], chunksize=30))
        for k, r in enumerate(RU): s = (o[:, k, 0]-o[:, k, 1])/o[:, k].sum(1); KEEP[f'{m} {r}'] = s; R.append(dict(cond=f'{m} {r}', **score(s)))
        np.save(f'/home/user/w/cause/ports_{m}.npy', o)
    d = pd.DataFrame(R); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/first_path_rule.csv', index=False); np.savez('/home/user/w/cause/rule_s.npz', **KEEP); pd.set_option('display.width', 220); print(d.drop(columns='curve').round(3).to_string())
    for n in ('oldphys', 'newphys', 'pub'):
        z = np.load(f'/home/user/w/cause/g_{n}.npz', allow_pickle=True); print(n, {k: z[k].shape for k in z.files})
