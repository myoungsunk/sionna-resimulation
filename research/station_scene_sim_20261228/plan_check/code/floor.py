exec(open('/root/w/place.py').read().split("rng = np")[0])
from scipy.optimize import minimize_scalar, minimize
sg = np.sign(np.corrcoef((b-a)/(a+b), PO.s_PRIMARY)[0, 1]); T_ = a+b; ref = T_[np.abs(px) < .01].mean(); D_ = sg*(b-a); th = np.arctan(np.abs(px)/1.568); y0 = PO.s_PRIMARY.values
W1 = lambda n: D_/(T_+2*10**(n/10)*ref); W2 = lambda m, p: D_/T_*(1-m*np.sin(th)**p)
rms = lambda e: np.sqrt(np.mean(e**2)); o1 = minimize_scalar(lambda n: rms(y0-W1(n)), bounds=(-40, 5), method='bounded'); o2 = minimize(lambda v: rms(y0-W2(*v)), [.4, 4], method='Nelder-Mead')
print('W0', rms(y0-D_/T_), 'W1 floor dB re nadir total', o1.x, o1.fun, 'W2', o2.x, o2.fun, '; total power far/nadir dB', 10*np.log10(T_[abs(px) > 3].mean()/ref))
PO['w1'], PO['w2'] = W1(o1.x), W2(*o2.x)
L1, L2 = (lambda q: q)(None), None
def coef(c):
    R = pd.DataFrame([[PO[PO.station == n].dx_m.median(), *np.linalg.lstsq(X_[m := PO.station.values == n], PO[c].values[m], rcond=None)[0]] for n in SW.station], columns=['dx', 'c0', 'a', 'b']); return R.groupby(g).mean()
q = 2*np.deg2rad(PO.psi_deg.values); X_ = np.c_[np.ones(len(PO)), np.cos(q), np.sin(q)]; A = lambda q: np.hypot(q.a, q.b)
c = {k: coef(k) for k in ('s_PRIMARY', 'rt', 'w1', 'w2')}; print(pd.DataFrame({'dx': dxs, **{k: A(v).values for k, v in c.items()}}).round(2).T.to_string()); print({k: rms(A(c['s_PRIMARY'])-A(v)).round(3) for k, v in c.items()})
for k in ('s_PRIMARY', 'rt', 'w1', 'w2'):
    y = PO[k].values; C = c[k][['c0', 'a', 'b']].values; R = []
    for i in range(11):
        for j in range(12, 22):
            s = [i, 11, j]; pr = sum(np.interp(px, dxs[s], C[s, z])*X_[:, z] for z in range(3)); m = ~np.isin(st_, s); sm = sum(np.interp(px, dxs[s], C[s, z])*X_[:, z]-np.interp(px, dxs, C[:, z])*X_[:, z] for z in range(3)); R.append((cls(i, j), rms((y-pr)[m]), rms(sm[m])))
    print(k, pd.DataFrame(R, columns=['c', 'total', 'interp_only']).groupby('c').median().round(3).T.to_string())
