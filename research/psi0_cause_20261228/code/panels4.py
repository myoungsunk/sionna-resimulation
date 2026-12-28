"""Room geometry in RT at the confirmed mounting: each panel as metal, all at once, reflections 3x stronger, glass door; the four cells (left/right x front/rear). Then: is the needed antenna correction of a plausible size?"""
from scan import *; import scan as S
wr = lambda a: (a+180) % 360-180; psi = PO.psi_deg.values; rel = wr(np.where(DX < 0, 0., 180.)-psi); F = np.abs(rel) < 90; out = np.abs(DX) >= 1.65; q = 2*np.deg2rad(psi); X = np.c_[np.ones(895), np.cos(q), np.sin(q)]; C4 = [out & (DX < 0) & F, out & (DX < 0) & ~F, out & (DX > 0) & F, out & (DX > 0) & ~F]
ax4 = lambda s: [round(float(np.rad2deg(np.arctan2(*np.linalg.lstsq(X[m], s[m], rcond=None)[0][[2, 1]]))/2), 1) for m in C4]
def jb(a):
    k, w, i = a; tau, an, J = TR[k][S.INV[i]]; g_ = np.full(len(tau), w); g_[np.argmin(tau)] = 1; x_ = fp(H((tau, an, J*g_[:, None, None]), S.BK[::-1], rz(S.YAW[i])@rz(180), rz(180)@AR)); return (x_[0]-x_[1])/(x_[0]+x_[1])
if __name__ == '__main__':
    S.init(); sol = rt.PathSolver(); pn = [m['object'] for m in json.loads((S0/'SCENE.json').read_text())['material_bindings']]; TR = {'base': trace(scene(), sol, S.U)}; W = [p for p in pn if p[:4] in ('left', 'righ', 'rear')]
    for p in pn: TR['metal '+p] = trace(scene_mod(metal=[p]), sol, S.U)
    TR['metal all walls'] = trace(scene_mod(metal=W), sol, S.U); idx = np.flatnonzero(out); K = [(k, w) for k in TR for w in ((1, 3) if k != 'base' else (1, 3, 5))]
    with get_context('fork').Pool(4) as p: o = np.array(p.map(jb, [(k, w, i) for k, w in K for i in idx], chunksize=100)).reshape(len(K), -1)
    R = [('MEASURED', 1, ax4(MS), 0.)]
    for (k, w), s_ in zip(K, o): s = np.zeros(895); s[idx] = s_; R.append((k, w, ax4(s), round(float(np.sqrt(np.mean((s-MS)[idx]**2))), 3)))
    d = pd.DataFrame(R, columns=['room', 'refl', 'LF_LR_RF_RR', 'rms']); d.to_csv('/mnt/project-files/psi0_cause_20261228/results/panels_confirmed.csv', index=False); b = d.iloc[1]; d['maxdev'] = [max(abs(x-y) for x, y in zip(v, b.LF_LR_RF_RR)) for v in d.LF_LR_RF_RR]; print(d.sort_values('maxdev', ascending=False).head(14).to_string()); print(d.iloc[:4].to_string()); print('best rms\n', d.iloc[1:].sort_values('rms').head(4).to_string())
