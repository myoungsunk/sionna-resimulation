from worlds import *
Z = np.load('/home/user/w/v4/res/b3_sweep.npz'); S, GX, GY = Z['s'], Z['dx'], Z['dy']; YA = Z['yaw']; BB = basis(YA); CF = np.einsum('kp,yxp->kxy', np.linalg.pinv(BB), S); RES = np.sqrt(np.mean((np.einsum('pk,kxy->yxp', BB, CF)-S)**2, -1))
OFF = 0.  # scene anchor y = 0; drive dy measured from the anchor
def f(a):
    name, w, k = a; U, X, T, P = pose(name); bad = ~np.isfinite(X[:, 1]); kr = Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(FR); X = X.copy()
    if w == 'RT': D = Q.rtdata(k, C22['sig']); c1 = calibrate(range(22), D); c = {**c1, 'b0': C22['b0'], 'b1': C22['b1'], 'vr': C22['vr'], 'kr': kr, 'ks': Path_(U, X[:, 0], 100).kappa(fit_s(D, range(22), 'visit'))}; srt = np.load(RT/f'{name}.npz')['s']; X[:, 1] = srt+np.random.default_rng([20261228, 9, k, len(X)]).normal(0, C22['sig'], len(X)); X[bad, 1] = np.nan; full = CF
    else:
        c = {**C22, 'ks': Path_(U, X[:, 0], 100).kappa(FS), 'kr': kr}; ms = np.stack([np.interp(GX, KNOT, v) for v in c['prof'][:3]]); d0, d2 = CF[0]-CF[0][:, 3:4], (CF[1]+1j*CF[2])/(CF[1]+1j*CF[2])[:, 3:4]; m2 = (ms[1]+1j*ms[2])[:, None]*d2; full = np.stack([ms[0][:, None]+d0, m2.real, m2.imag])
    flat = np.broadcast_to(full[:, :, 3:4], full.shape); s = X[:, 1]; ip = lambda C: sum(b*v for b, v in zip(basis(np.rad2deg(P[2])).T, [bil(q, P[0], P[1]) for q in C])); e = [np.sqrt(np.nanmean((s-ip(C))**2)) for C in (flat, full)]
    kernx._IN[name] = (U, X, T); o = kernx.run(name, [{**kern.cfg(c), 'grid': (GX, GY, C)} for C in (flat, full)]); st = kernx.run(name, [kern.cfg(c)]); return [dict(drive=name, world=w, noise=k, table=t, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), s_rms=e[i]) for i, t in enumerate(('x only', 'x and y'))]+[dict(drive=name, world=w, noise=k, table='22-station filter', head=np.median(st['head'][0]), xy=np.median(st['xy'][0]), s_rms=np.nan)]
def bil(A, x, y): i, w = kern.seg(x, GX); j, v = kern.seg(y, GY); return (A[i, j]*(1-w)+A[i+1, j]*w)*(1-v)+(A[i, j+1]*(1-w)+A[i+1, j+1]*w)*v
if __name__ == '__main__':
    ps = np.rad2deg(.5*np.arctan2(CF[2], CF[1])); et = np.hypot(CF[1], CF[2]); w = lambda a: (a+90) % 180-90; pd.set_option('display.width', 250); print('fit residual rms per position: median %.3f max %.3f' % (np.median(RES), RES.max()))
    d = pd.DataFrame([dict(dx=GX[i], dy=GY[j], s0=CF[0, i, j], eta=et[i, j], psi0=ps[i, j], d_s0=CF[0, i, j]-CF[0, i, 3], d_eta=et[i, j]-et[i, 3], d_psi0=w(ps[i, j]-ps[i, 3])) for i in range(22) for j in range(7)]); d.to_csv('/home/user/w/v4/res/b3_map.csv', index=False)
    for n, q in (('|y|<=0.4 with the centre line', d.dy.abs() < .45), ('|y|=0.2 and 0.4, centre line left out', d.dy.abs().between(.1, .45)), ('|y|=0.2', d.dy.abs().between(.1, .25)), ('|y|=0.4', d.dy.abs().between(.35, .45)), ('|y|=0.6', d.dy.abs() > .5)): t = d[q]; print(n, 'median |d psi0| %.2f p90 %.2f max %.2f deg; |d eta| med %.3f max %.3f; |d s0| med %.3f max %.3f' % (t.d_psi0.abs().median(), t.d_psi0.abs().quantile(.9), t.d_psi0.abs().max(), t.d_eta.abs().median(), t.d_eta.abs().max(), t.d_s0.abs().median(), t.d_s0.abs().max()))
    print(d.pivot(index='dx', columns='dy', values='d_psi0').round(1).to_string())
    J = [(n, 'RT', k) for n in DRV for k in range(5)]+[(n, 'measured', 0) for n in DRV]
    with Pool(4) as p: r = pd.DataFrame([x for q in p.imap_unordered(f, J, chunksize=1) for x in q])
    r.to_csv('/home/user/w/v4/res/b3_filter.csv', index=False)
    for w_ in ('RT', 'measured'): t = r[r.world == w_].groupby(['drive', 'table'])[['head', 'xy', 's_rms']].median().unstack().loc[DRV]; print(w_); print(t.round(3).to_string()); print('mean', t.mean().round(3).to_dict())
