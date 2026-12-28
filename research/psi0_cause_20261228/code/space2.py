"""Second moments of the residual e = measured - RT for pairs with the same robot-anchor geometry: E[e_i e_j] near / far same side / other side. Shared part of the residual power."""
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('/mnt/project-files/psi0_cause_20261228/code/space1.py').read())
i, j = P.T; pr = e[i]*e[j]; cells = np.round(A[i, 0]/.3).astype(int)*10+np.round(A[j, 0]/.3).astype(int)*1000
def ci(m):
    c = cells[m]; u, v = np.unique(c, return_inverse=True); S0 = np.bincount(v, pr[m]); N = np.bincount(v); g = np.random.default_rng(1); b = [(S0[k := g.integers(0, len(u), len(u))].sum()/N[k].sum()) for _ in range(500)]; return pr[m].mean(), *np.percentile(b, [5, 95])
for h, q in (('front', fr), ('rear', ~fr)):
    for t, m in (('left  near', q & same & L & (d <= .06)), ('left  far', q & same & L & (d >= .25)), ('right near', q & same & ~L & (d <= .06)), ('right far', q & same & ~L & (d >= .25)), ('left x right', q & ~same)):
        a = (e[i][m]**2).mean(), (e[j][m]**2).mean(); c = ci(m); print(h, t, 'n', m.sum(), 'power %.3f %.3f' % a, 'shared %.3f [%.3f, %.3f]' % c, 'corr %.2f' % (c[0]/np.sqrt(a[0]*a[1])))
