"""run.py part nparts : EKF on every route, both s worlds, all arms, 200 runs."""
import sys; sys.path[:0] = ['/home/user/w/job', '/mnt/project-files/sim_validation_20261228/code']; from mc import *; import kernmp; from incroutes import *
S, NJ = 200, 10; J = np.load('/home/user/w/tr/poses.npz'); N = J.files; off = np.cumsum([0]+[len(J[k]) for k in N]); SRT = np.full(off[-1], np.nan)
for i in range(4): z = np.load(f'/home/user/w/tr/rtpart_{i}.npz'); SRT[z['ix']] = z['s']
def one(k, i, ver):
    Q, srt = J[k], SRT[off[i]:off[i+1]]; ix = {'A1': A1, 'A2': A2, 'A3': A3}.get(ver, np.arange(len(Q))); Q, srt = Q[ix], srt[ix]; t = T*np.arange(len(Q)); r = rebuild(t, *Q.T); tX = t[1:]; P = at(r, tX); srt = srt[1:]
    err = np.hypot(P[0]-Q[1:, 0], P[1]-Q[1:, 1]).max(); assert err < .02, (k, err); U = np.c_[r['t'], r['ds'], r['w']]; g = rng_(31, i, {'A1': 1, 'A2': 2, 'A3': 3}.get(ver, 0)); IM = imu(r, S, g, 'G1'); st = start(r, S, g); n = len(tX); z = np.digitize(np.hypot(P[0], P[1]), EDGES)
    u, iv = np.unique(np.round(np.stack(P, 1), 5), axis=0, return_inverse=True); iv = iv.ravel(); Pu = tuple(u.T); Fs, Fr = Field(Pu, ES, GS), Field(Pu, ER, GR); fld = lambda F: (F.mu[:, None]+(F.L@g.standard_normal((len(u), S)).astype(np.float32)))[iv]
    L, F = slant(P[0], P[1]); Z2 = (L+C22['b0']+C22['b1']*F)[:, None]+fld(Fr)+pick(g, FRD, ZFR, z, S)+g.normal(0, SREP, S); Z2[1::2] = np.nan
    s1 = srt[:, None]+g.normal(0, C22['sig'], (n, S)); s2 = np.clip((srt+harm(P[0], P[2]))[:, None]+fld(Fs)+pick(g, DS_, ZS, np.digitize(np.abs(P[0]), EDGES), S), -1, 1); Tr = np.c_[r['t'], r['x'], r['y'], r['p']]; R = []; c1, c2 = cfgs(CAL1, U, tX, tX[::2]), cfgs([(C22, FS)], U, tX, tX[::2])
    for w, s, c, ci, arms_ in (('-', s1, c1, np.arange(S) % NJ, ('DR', 'range')), ('W1', s1, c1, np.arange(S) % NJ, ('all', 'axis', 'flat', 'diag')), ('W2', s2, c2, np.zeros(S, int), ('all', 'axis', 'flat', 'diag'))):
        for a in arms_:
            us = a not in ('DR', 'range'); o = kernmp.run(r['t'], *IM, tX, s, Z2, Tr, c, ci, st, a != 'DR', us, G0, None, a if us else 'all'); R.append(dict(route=k, ver=ver, world=w, arm=a, head=o['head'].mean(), head_se=o['head'].std()/S**.5, xy=o['xy'].mean(), end=np.sqrt(np.mean(o['end']**2)), nees=o['nees'].mean(), out=o['out'].mean() if us else np.nan, ks=c[0]['ss'][0]/(CAL1[0][0] if w == 'W1' else C22)['vs'][0]))
    dp = np.abs(np.diff(r['p'])); i2 = np.abs(np.sin(2*P[2])); meta = dict(time=t[-1], length=np.abs(r['ds']).sum(), dist=np.abs(P[0]).mean(), rdist=np.hypot(P[0], P[1]).mean(), turned=np.rad2deg(dp.sum()), incl=i2.mean(), info=np.mean(i2**2))
    tb = C22['mC']; psi0 = np.interp(P[0], KNOT, np.unwrap(np.arctan2(tb[:, 2], tb[:, 1]))/2); meta['info_meas'] = np.mean(np.sin(2*(P[2]-psi0))**2); return [{**x, **meta} for x in R]
if __name__ == '__main__':
    p, m = map(int, sys.argv[1:3]); vers = sys.argv[3].split(','); CAL1 = calw1(SW, range(NJ)); t0 = __import__('time').time(); R = []; W = [(k, i, v) for i, k in enumerate(N) for v in (('A1', 'A2', 'A3') if k[0] == 'A' else ('X',)) if v in vers][p::m]
    for w in W: R += one(*w)
    pd.DataFrame(R).to_csv(f'/home/user/w/res/part_{sys.argv[3]}_{p}.csv', index=False); print(len(W), 'jobs', round(__import__('time').time()-t0), 's', flush=True)
