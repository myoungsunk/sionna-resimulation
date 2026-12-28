"""ADDED after A6: the same model with a longer target (15 s, 60 s), correlation of the forecast inside and outside the training drives, what a schedule unrelated to the place would score against the criterion, and the causality of the inputs."""
from u5 import *; import eng, feat
if __name__ == '__main__':
    SH, BR, M = (pickle.load(open(W/f'{q}.pkl', 'rb')) for q in ('shadow', 'branch', 'm')); rows, t0 = [], time.time()
    if sys.argv[1] == 'target':
        T_ = {5: BR, 15: {n: dict(full5=BR[n]['full15'], D5=BR[n]['D15'], X5=BR[n]['X15']) for n in DR}, 60: {}}
        for n in DR: (EH, EP, CH, PO, st), nn = go(SH[n], np.broadcast_to(MS, (*SH[n]['mQ'].shape, 4)), 60); D_, X_ = D_of(EH, EP, 60); T_[60][n] = dict(full5=nn >= 60, D5=D_, X5=X_)
        print('60 s branches', round(time.time()-t0), 's', flush=True)
        for H_, B_ in T_.items():
            for g in GROUPS+['none']:
                f = train(SH, B_, [n for n in DR if GRP(n) != g], 0)
                for n in [q for q in DR if GRP(q) == g] or DR:
                    A = inputs(SH[n], 0); k = B_[n]['full5']; p = pred(f, A[k].reshape(-1, A.shape[-1]))[:, 2]; y = B_[n]['D5'][k][..., 3].ravel(); q = choose(f, A.reshape(-1, A.shape[-1])).reshape(A.shape[:2]); v = value(SH[n], sched(SH[n], q)); F0 = SH[n]['grid']; rows.append(dict(target_s=H_, fitted='all drives' if g == 'none' else 'held out', drive=n, lam=f['lam'], corr=np.corrcoef(p, y)[0, 1], R2=1-((p-y)**2).mean()/y.var(), gain_deg=np.median(F0[0]-v[0]), harm_cm=np.median(v[1]-F0[1])))
        d = pd.DataFrame(rows); d.to_csv(RES/'a6b_target.csv', index=False, float_format='%.6g'); d['route'] = d.drive.map(GRP); g = d.groupby(['fitted', 'target_s', 'route'], sort=False)[['corr', 'R2', 'gain_deg']].mean()
        for c in ('corr', 'R2', 'gain_deg'): u = g[c].unstack()[GROUPS]; u['mean'], u['median'], u['better'] = u.mean(1), u[GROUPS].median(1), (u[GROUPS] > 0).sum(1); print(c); print(u.round(3).to_string())
    else:
        d = pd.read_csv(RES/'a5_shift.csv'); g = np.random.default_rng(3)
        for a, q in d.groupby('arm', sort=False):
            s = {n: q[(q.drive == n) & (q['shift'] > 0)].gain_deg.to_numpy() for n in DR}; G = {}
            for n in DR: G.setdefault(GRP(n), []).append(g.choice(s[n], 20000))
            G = np.stack([np.mean(v, 0) for v in G.values()], 1); md = np.median(G, 1); r = np.array([np.mean([q[(q.drive == n) & (q['shift'] == 0)].gain_deg.iloc[0] for n in DR if GRP(n) == h]) for h in GROUPS]); print(a, 'schedule moved along the drive: sd of a group gain', G.std(0).round(2), '| median over groups: mean %.3f sd %.3f | share that meets median >= .20 and 5 of 6: %.4f' % (md.mean(), md.std(), ((md >= .2) & ((G > 0).sum(1) >= 5)).mean()), '| real group mean %.3f, share of schedules with a lower group mean %.2f' % (r.mean(), (G.mean(1) < r.mean()).mean()))
        for n in ('Zigzag', 'c2s'):      # inputs from a log cut at half against the full log
            U, X, T, x0, ks, kr = drive(n); c = U[len(U)//2, 0]; j = X[:, 0] <= c; Zo = eng.Z; Z2 = {k: Zo[k] for k in Zo.files if k.startswith(n+'_') and 'hist' not in k}; Z2[n+'_U'] = U[U[:, 0] <= c]; Z2[n+'_X'] = X[j]; Z2[n+'_ks_sweep'], Z2[n+'_kr_sweep'] = ks[j], kr[j]; eng.Z = Z2; h = feat.shadow(n); eng.Z = Zo; L = len(h['t']); print(n, 'inputs from the cut log, max difference', np.abs(inputs(h, 1)-inputs(SH[n], 1)[:L])[:, :, :18].max(), 'packets', L)
