"""G7 (0도만): 제자리·공동 회전의 s 기울기 부호. stage4/gen/scripts/g7.py 와 같은 정의. 조건 A, F(=G), X(=A′). -> out/g7_ambiguous.csv, out/g7_signed_0deg.csv.gz"""
import os; os.environ['PALO_COND'] = 'F'
import bank, rtpost, obs as O, s1
from gen import *
from concurrent.futures import ProcessPoolExecutor
GA = [-5, -2.5, 2.5, 5]
def init(k): bank.use(k); rtpost.init(257); rtpost.G['turn'] = bank.TURN[k]
def one(j):
    f, y = j; g = rtpost.G; H = rtpost.channel(rtpost.segments(f, g['bins']), g['banks'], [rtpost.rz(y+g['turn']+a) for a in GA], 257)[:, 3, :, :, 0]; p, m, _ = rtpost.fp_obs(H); return p, m
def direct(M, x, y, psi): _, a, b = M.s(x, y, psi, return_q=True, chunk=2000); return np.stack([a, b])/((x-ekf.AXd)**2+(y-ekf.AYd)**2+HZ**2)
if __name__ == '__main__':
    out = []
    for c, k in (('A', 'old'), ('F', 'newF'), ('X', 'oldF')):
        bank.use(k); M = s1.model(33); psi0 = np.deg2rad(bank.TURN[k])
        for r in ROUTES:
            t, d = O.poses('loop' if r == 'Loop' else 'bz'); d = d[d.run == {'Zigzag': 'C2'}.get(r, r)]; q = slots(r); q = q[q.s.notna()]; j = np.abs(d.t_mono_s.values[None]-q.t.values[:, None]).argmin(1); w = np.abs(d.t_mono_s.values[j]-q.t.values) < 1e-3; q, j = q[w], j[w]
            with ProcessPoolExecutor(12, initializer=init, initargs=(k,)) as ex: P = np.array(list(ex.map(one, [(t/f, y) for f, y in zip(d.trace_file.values[j], d.yaw_deg.values[j])], chunksize=10)))      # (자세, LP+45/LP-45, 각도)
            x, y, psi = q.x.values, q.y.values, q.yaw.values+psi0; dx, dy = x-ekf.AXd, y-ekf.AYd
            for op in ('fixed_position', 'joint_rotation'):
                for mod in ('direct', 'rt'):
                    ds = {}
                    for e in (2.5, 5):
                        s = []
                        for sg in (-1, 1):
                            a = np.deg2rad(sg*e); f = direct(M, x, y, psi+a); J = direct(M, ekf.AXd+np.cos(a)*dx-np.sin(a)*dy, ekf.AYd+np.sin(a)*dx+np.cos(a)*dy, psi+a) if op[0] == 'j' else f; p = J if mod == 'direct' else P[:, :, GA.index(sg*e)].T*J/f; s.append((p[1]-p[0])/(p[1]+p[0]))
                        ds[e] = (s[1]-s[0])/(2*np.deg2rad(e))
                    a, b = ds[2.5], ds[5]; out.append(pd.DataFrame(dict(cond=c, route=r, txn=q.txn.values, operation=op, model=mod, ds_2p5=a, ds_5=b, flip=np.sign(a) != np.sign(b), small=(np.abs(a) < .1) | (np.abs(b) < .1))))
    T = pd.concat(out); assert np.isfinite(T.ds_5).all(); T['ambiguous'] = T.flip | T.small; T.to_csv(bank.RUN/'out/g7_signed_0deg.csv.gz', index=False, float_format='%.6g'); U = pd.concat([T, T.assign(route='전체')]).groupby(['cond', 'operation', 'model', 'route']).agg(n=('ambiguous', 'size'), ambiguous_pct=('ambiguous', 'mean'), sign_flip_pct=('flip', 'mean'), small_pct=('small', 'mean')).reset_index(); U.iloc[:, -3:] *= 100; U.to_csv(bank.RUN/'out/g7_ambiguous.csv', index=False, float_format='%.4g')
    F = pd.concat([T, T.assign(route='전체')]).pivot_table(index=['cond', 'route', 'txn', 'model'], columns='operation', values='ds_2p5', aggfunc='first').reset_index(); F['opposite'] = F.fixed_position*F.joint_rotation < 0
    print(U.pivot_table(index=['operation', 'model', 'cond'], columns='route', values='ambiguous_pct').round(1).to_string()); R0 = pd.read_csv(V/'stage4/gen/out/g7_ambiguous.csv'); R0 = R0[R0.tag_gamma_deg == 0]; R0['model'] = R0.model_id.str[:2].map(dict(di='direct', rt='rt')); m = U[U.cond == 'A'].merge(R0, on=['route', 'operation', 'model'], suffixes=('', '_0')); e = (m.ambiguous_pct-m.ambiguous_pct_0).abs().max(); print('A 와 기존 표 비교', len(m), '칸, 최대차 %p', e, 'n 같음', (m.n == m.n_0).all()); sys.exit(int(not (len(m) == 16 and e < .01 and (m.n == m.n_0).all())))
