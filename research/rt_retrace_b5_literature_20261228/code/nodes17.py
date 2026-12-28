"""T5: 17 traces + interpolation of the path Jones matrices against one trace at 6.5 GHz, both at 257 frequencies."""
import syn; from syn import *
if __name__ == '__main__':
    S = pd.read_csv(V/'sample.csv'); u, out = pickle.load(open(V/'tr_nodes17.pkl', 'rb')); k = look(u, S[['x', 'y']].values); nd = np.array(sorted(out)); syn.B = [bank('LP_plus45'), bank('LP_minus45')]; C = {}; r = []; ch = 0; c0 = [min(out, key=lambda v: abs(v-6.5e9))][0]
    for i in sorted(set(k)):
        U = []   # union of paths: tau, angles, J per node
        for n, fr in enumerate([c0]+[v for v in nd if v != c0]):
            tau, an, J = out[fr][i]; dr = P.path_directions(*an); used = set()
            for m in range(len(tau)):
                hit = [q for q, x in enumerate(U) if q not in used and abs(x[0]-tau[m]) < 2e-13 and np.linalg.norm(x[1]-dr[m]) < 1e-3]
                if hit: q = hit[0]
                else: U.append([tau[m], dr[m], [a[m] for a in an], {}]); q = len(U)-1
                used.add(q); U[q][3][fr] = J[m]
        n = len(U); JN = np.zeros((len(nd), n, 3, 3), complex); pr = np.zeros((len(nd), n), bool)
        for q, x in enumerate(U):
            for a, fr in enumerate(nd):
                if fr in x[3]: JN[a, q] = x[3][fr]; pr[a, q] = True
        ch += not pr.all(); C[i] = ((np.array([x[0] for x in U]), [np.array([x[2][a] for x in U]) for a in range(4)], None), P.interp_jones(JN, nd, f, pr))
    for i, y in zip(k, S.yaw_deg): r.append([*fp(H(C[i][0], y, C[i][1])), *fp(H(out[c0][i], y))])
    r = np.array(r); np.save(V/'s_nodes17.npy', r); print('positions whose path set changes in the band', ch, 'of', len(C)); d = r[:, 0]-r[:, 2]; rm = lambda x: np.sqrt(np.mean(x**2)); print('T5 rms %.4f' % rm(d), [round(rm(d[S.zone == z]), 4) for z in range(3)], 'p99 %.4f max %.4f' % (np.quantile(abs(d), .99), abs(d).max()))
