"""b6.py speed | body"""
from mc import *
NS, SD = 20, 20; S = NS*SD; SET = np.repeat(np.arange(NS), SD); BIN = 299792458./(8*1.95e6*132); INT = (.3, .6, 1.5, 3.)
def load_rt(c, k): return np.load(f'/home/user/w/tr/rt_{c}_{k}.npy')
def radio(P, g, srt, extra=0.):
    m = len(srt); z = np.digitize(np.abs(P[0]), EDGES); Fs, Fr = fieldfun(P, ES, GS), fieldfun(P, ER, GR); s1 = srt[:, None]+g.normal(0, C22['sig'], (m, NS)); s2n = harm(P[0], P[2])[:, None]+Fs(NS, g)+pick(g, DS_, ZS, z, NS); return s1, s2n, rangeobs(P, NS, g, Fr, extra)
def out(R, r, IM, st, tX, S1, S2, Z2, tag, dr):
    U = np.c_[r['t'], r['ds'], r['w']]; tr = tX[np.isfinite(Z2[:, 0])]; ts = tX[np.isfinite(S1[:, 0])]
    for w, s, cal, ci in (('W1', S1, CAL1, SET), ('W2', S2, [(C22, FS)], SET*0)):
        names = (('DR',) if dr and w == 'W1' else ())+(('DR+range',) if w == 'W1' else ())+('DR+range+s',); o = arms(r, IM, tX, s[:, SET], Z2[:, SET], cfgs(cal, U, ts, tr), ci, st, names)
        for a, v in o.items(): R.append(pd.DataFrame({**tag, 'world': w, 'arm': a, 'set': SET, 'head': v['head'], 'xy': v['xy'], 'nees': v['nees']}))
def speed(a):
    n, v = a; r = scaled(n, v); tX = np.arange(.3, r['t'][-1]-.04, .3); P = at(r, tX); A, B = load_rt('none', f'b6_{n}_{v}_A'), load_rt('none', f'b6_{n}_{v}_B'); srt = (A[:, 0]-B[:, 1])/(A[:, 0]+B[:, 1]); i = 60+DRV.index(n); g = rng_(i, int(v*100)); s1, s2n, Z = radio(P, g, srt); s2 = np.clip(srt[:, None]+s2n, -1, 1); g = rng_(i, 7); IM = imu(r, S, g, 'G1'); st = start(r, S, g); R = []
    s0 = (A[:, 0]-A[:, 1])/(A[:, 0]+A[:, 1]); 
    for T in INT:
        m = int(round(T/.3)); ix = np.arange(m-1, len(tX), m); z2 = Z[ix].copy(); z2[1::2] = np.nan; out(R, r, IM, st, tX[ix], s1[ix], s2[ix], z2, dict(drive=n, speed=v, interval=T, n=len(ix), skew=np.sqrt(np.mean((srt-s0)**2))), T == .3)
    print(n, v, flush=True); return pd.concat(R)
def body(a):
    n, dx = a; v = .02; r = scaled(n, v); tX = np.arange(.3, r['t'][-1]-.04, .3); P = at(r, tX); k = f'b6_{n}_{v}_A'; q0, q1 = load_rt('diff', k), load_rt(f'body{dx}', k); far = np.hypot(P[0]-dx, P[1]) >= .4; i = 80+DRV.index(n); g = rng_(i, int(10*dx+50)); sr = lambda q: (q[:, 0]-q[:, 1])/(q[:, 0]+q[:, 1]); s1, s2n, Z = radio(P, g, 0*tX); g = rng_(i, 7); IM = imu(r, S, g, 'G1'); st = start(r, S, g); R = []; Z[1::2] = np.nan; Z[~far] = np.nan
    ex = (q1[:, 2]-q0[:, 2])*BIN; ex = np.where(np.isfinite(ex), ex, 0); lost = 10*np.log10((q1[:, 0]+q1[:, 1])/(q0[:, 0]+q0[:, 1])); info = dict(ds=np.sqrt(np.nanmean((sr(q1)-sr(q0))[far]**2)), blocked=np.mean(lost[far] < -6), rng_p95=np.quantile(np.abs(ex[far]), .95))
    for lab, q, e in (('no person', q0, 0*ex), ('person', q1, ex)): s = sr(q)[:, None]; a1 = s+s1; a2 = np.clip(s+s2n, -1, 1); a1[~far] = a2[~far] = np.nan; out(R, r, IM, st, tX, a1, a2, Z+e[:, None], dict(drive=n, dx=dx, person=lab, excluded=1-far.mean(), **info), False)
    print(n, dx, {k: round(float(x), 3) for k, x in info.items()}, 'excluded', round(1-far.mean(), 3), flush=True); return pd.concat(R)
if __name__ == '__main__':
    CAL1 = calw1(SW, range(NS)); f, J = (speed, [(n, v) for v in SPEED for n in DRV]) if sys.argv[1] == 'speed' else (body, [(n, d) for d in (-2, -1, 1, 2) for n in DRV])
    with Pool(3) as p: pd.concat(p.map(f, J, chunksize=1)).to_csv(f'/home/user/w/v2/res/b6_{sys.argv[1]}.csv.gz', index=False)
