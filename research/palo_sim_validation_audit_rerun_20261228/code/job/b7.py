from pp import *; import b6; from b6 import load_rt, NS, SD, S, SET
def f(a):
    n, v = a; D = leg(n, .02)[0]['t'][-1]; q, tX, i, bk, m, _ = pingpong(n, v, D); P = at(q, tX); A, B = load_rt('none', f'b6_{n}_{v}_A'), load_rt('none', f'b6_{n}_{v}_B'); C = load_rt('none', f'b7_{n}_{v}_C') if v > .02 else A; sr = lambda a_, b_: (a_[:, 0]-b_[:, 1])/(a_[:, 0]+b_[:, 1]); s0 = sr(A, A)[i]; sk = np.where(bk, sr(A, C)[i], sr(A, B)[i]); k = 90+DRV.index(n); g = rng_(k, int(v*100)); uq, inv = np.unique(i, return_inverse=True); U_ = tuple(x[uq] for x in at(leg(n, v)[0], leg(n, v)[1])); Fs, Fr = Field(U_, ES, GS), Field(U_, ER, GR); d = lambda F: (F.mu[:, None]+F.L@g.standard_normal((len(uq), NS)).astype(np.float32))[inv]; z = np.digitize(np.abs(P[0]), EDGES)
    w1 = g.normal(0, C22['sig'], (len(tX), NS)); n2 = harm(P[0], P[2])[:, None]+d(Fs)+pick(g, DS_, ZS, z, NS); Z = rangeobs(P, NS, g, lambda S_, g_: d(Fr)); g = rng_(k, 7); IM = imu(q, S, g, 'G1'); st = start(q, S, g); R = []
    for T in (.3, 3.):
        h = int(round(T/.3)); ix = np.arange(h-1, len(tX), h); z2 = Z[ix].copy(); z2[1::2] = np.nan
        for lab, s in (('32 ms', sk), ('0', s0)): b6.CAL1 = CAL; b6.out(R, q, IM, st, tX[ix], (s[:, None]+w1)[ix], np.clip(s[:, None]+n2, -1, 1)[ix], z2, dict(drive=n, speed=v, interval=T, skew=lab, skew_rms=np.sqrt(np.mean((sk-s0)**2)), km=np.abs(q['ds']).sum()), T == .3 and lab == '0')
    print(n, v, 'skew rms %.3f' % np.sqrt(np.mean((sk-s0)**2)), flush=True); return pd.concat(R)
if __name__ == '__main__':
    CAL = calw1(SW, range(NS))
    with Pool(3) as p: d = pd.concat(p.map(f, [(n, v) for n in DRV for v in SPEED], chunksize=1))
    d.to_csv('/home/user/w/v2/res/b7.csv.gz', index=False)
