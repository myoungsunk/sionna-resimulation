"""Exploratory: where the 257-33 difference and the ray-count difference come from."""
import syn; from syn import *
S = pd.read_csv(V/'sample.csv'); rm = lambda x: np.sqrt(np.mean(x**2)); syn.B = [bank('LP_plus45'), bank('LP_minus45')]; W = 1e9/(8*1.95e6); L = lambda t: pickle.load(open(V/f'tr_{t}.pkl', 'rb'))
u, o = L('base'); T = o[6.5e9]; k = look(u, S[['x', 'y']].values); z = S.zone.to_numpy(); out = {n: [] for n in ('257', '33', '257_early', '33_early', '257_x16', '33_x16', '257_early_x16', '33_early_x16', 'bin33on257')}; late = []
for i, y in zip(k, S.yaw_deg):
    tau, an, J = T[i]; e = tau*1e9 < W; late.append((~e).sum()); h = H(T[i], y); he = H((tau[e], [a[e] for a in an], J[e]), y)
    for n, q in (('257', h), ('257_early', he)): out[n].append(fp(q)); out[n+'_x16'].append(fp(q, 64)); out[n.replace('257', '33')].append(fp(q[::8])); out[n.replace('257', '33')+'_x16'].append(fp(q[::8], 64))
A = {n: np.array(v) for n, v in out.items() if v}; pr = lambda a, b, t: print(f'{t:52s} rms %.4f zones %s p99 %.4f max %.4f' % (rm(A[a][:, 0]-A[b][:, 0]), [round(rm((A[a][:, 0]-A[b][:, 0])[z == q]), 4) for q in range(3)], np.quantile(abs(A[a][:, 0]-A[b][:, 0]), .99), abs(A[a][:, 0]-A[b][:, 0]).max()))
print('window of 33 frequencies %.1f ns; poses with a later path %d of %d' % (W, (np.array(late) > 0).sum(), len(S)))
pr('257', '33', '257 - 33'); pr('33', '33_early', '33: effect of paths that fold back'); pr('257', '257_early', '257: same paths removed'); pr('257_early', '33_early', '257 - 33 without late paths'); pr('257_x16', '33_x16', '257 - 33, time grid 16 times finer'); pr('257_early_x16', '33_early_x16', 'both'); pr('257', '257_x16', '257: grid alone'); pr('33', '33_x16', '33: grid alone')
u2, o2 = L('rays1e6'); T2 = o2[6.5e9]; b, r = np.load(V/'s_base.npy'), np.load(V/'s_rays1e6.npy'); d = r[:, 2]-b[:, 2]; k2 = look(u2, S[['x', 'y']].values); print('ray count: poses with |ds| > .005:', (abs(d) > .005).sum(), 'of', len(d))
for i in np.argsort(-abs(d))[:6]:
    a, c = T[k[i]], T2[k2[i]]; new = [m for m in range(len(c[0])) if not np.any((abs(a[0]-c[0][m]) < 1e-13) & (np.linalg.norm(P.path_directions(*a[1])-P.path_directions(*[q[m] for q in c[1]]), axis=1) < 1e-3))]; g = lambda t, m: np.linalg.norm(t[2][m]); print(S.set[i], S.i[i], 'dx %.2f y %.2f' % (S.x[i]-5.3564, S.y[i]), 'ds %+.3f' % d[i], 'first path %.2f ns' % (c[0].min()*1e9), 'new paths (excess ns, strength vs direct dB):', [(round((c[0][m]-c[0].min())*1e9, 2), round(20*np.log10(g(c, m)/g(c, int(np.argmin(c[0])))), 1)) for m in new][:6])
