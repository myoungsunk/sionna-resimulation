from mc import *
NS, SD = 20, 20; S = NS*SD; SET = np.repeat(np.arange(NS), SD); BIN = 299792458./(8*1.95e6*132); rtq = lambda k: np.load(f'/home/user/w/tr/rt_none_b4_{k}.npy'); sof = lambda q: (q[:, 0]-q[:, 1])/(q[:, 0]+q[:, 1]); OSW = sof(rtq('sweep')); HO = float(os.environ.get('HOFF', 2.20))   # Office: anchor 2.65 m, tag .45 m (scene file)
def robs(P, S, g, Fr, extra=0.):
    """rangeobs of mc.py with the Office height"""
    d2 = P[0]**2+P[1]**2; L = np.sqrt(d2+HO*HO); F = d2/(L*L); z = np.digitize(np.hypot(P[0], P[1]), EDGES); return (L+C22['b0']+C22['b1']*F+extra)[:, None]+Fr(S, g)+pick(g, FRD, ZFR, z, S)+g.normal(0, SREP, S)
def f(n):
    r = office(n); q = rtq(n); tX = np.arange(.3, r['t'][-1]-.04, .3); P = at(r, tX); srt = sof(q); extra = (q[:, 2]-q[:, 3])*BIN; U = np.c_[r['t'], r['ds'], r['w']]; i = 40+int(n[-1]); z = np.digitize(np.abs(P[0]), EDGES); d = np.hypot(P[0], P[1]); g = rng_(i, 1); rm = np.arange(len(tX)) % 2 == 1; m = len(tX)
    A = tuple(np.r_[a, b] for a, b in zip((PX, PY, PSI), P)); K = cov(A, A, GS); K[np.diag_indices(len(K))] += 1e-4*GS['v']; F = cholesky(K, lower=True)@g.standard_normal((len(K), NS)); Fr = Field(P, ER*np.nan_to_num(0*ER), GR) if False else None; Kr = cov(P, P, GR); Kr[np.diag_indices(m)] += 1e-4*GR['v']; Lr = cholesky(Kr, lower=True); fr = lambda S_, g_: Lr@g_.standard_normal((m, S_))
    Z2 = robs(P, NS, g, fr, extra); Z2[rm] = np.nan; s1 = srt[:, None]+g.normal(0, C22['sig'], (m, NS)); s2 = np.clip(srt[:, None]+F[len(PX):]+pick(g, DS_, ZS, z, NS), -1, 1)
    own1 = calw1(OSW, range(NS), 41); own2 = []
    for j in range(NS): D = mkdata(OSW+F[:len(PX), j], rng_(42, i, j)); own2.append((calibrate(range(22), D), fit_s(D, range(22), 'visit')))
    g = rng_(i, 2); IM = imu(r, S, g, 'G1'); st = start(r, S, g); R = []; tr = tX[~rm]
    for w, s, own, cor in (('W1', s1, own1, CAL1), ('W2', s2, own2, [(C22, FS)]*NS)):
        for lab, cal, names in (('own', own, ('DR', 'DR+range', 'DR+range+s')), ('corridor', cor, ('DR+range+s',))):
            o = arms(r, IM, tX, s[:, SET], Z2[:, SET], cfgs(cal, U, tX, tr), SET, st, names, d <= 3.3, G=(0., 0., HO))
            for a, v in o.items(): R.append(pd.DataFrame(dict(route=n, world=w, arm=a if a[-1] != 's' else f'{a} ({lab})', set=SET, head=v['head'], xy=v['xy'], nees=v['nees'], head_in=v['head_in'], xy_in=v['xy_in'], head_out=v['head_out'], share_in=v['n_in']/v['n'])))
        e = s[:, 0]*0; 
        for lab, cal in (('own', own), ('corridor', cor)): pr = cal[0][0]['fit'].pred(P[0], P[2]); er = np.sqrt(np.nanmean((s-pr[:, None])**2, 1)); print(n, w, lab, 's model error rms: <=3.3 m %.3f, beyond %.3f; amplitude eta %.2f' % (np.sqrt(np.mean(er[d <= 3.3]**2)), np.sqrt(np.mean(er[d > 3.3]**2)), np.hypot(*cal[0][0]['mC'][:, 1:].T).mean()), flush=True)
    print(n, 'range extra error m: median %.3f p5 %.3f p95 %.3f max %.2f' % (np.median(extra), *np.quantile(extra, (.05, .95)), extra.max()), 'ks', cfgs(own1[:1], U, tX, tr)[0]['ss'][0]/own1[0][0]['vs'][0]); return pd.concat(R)
if __name__ == '__main__':
    CAL1 = calw1(SW, range(NS)); print('office station s0/eta/psi0 vs corridor RT')
    for nm, b in (('office', OSW), ('corridor RT', SW)): c = np.array([np.linalg.lstsq(Bp[PST == k], b[PST == k], rcond=None)[0] for k in range(22)]); print(nm, 'eta', np.hypot(c[:, 1], c[:, 2])[::3].round(2), 'psi0', np.rad2deg(.5*np.arctan2(c[:, 2], c[:, 1]))[::3].round(1), 's0', c[::3, 0].round(2))
    with Pool(3) as p: d = pd.concat(p.map(f, ('O01', 'O02', 'O03'), chunksize=1))
    d.to_csv('/home/user/w/v2/res/b4_h%.3f.csv.gz' % HO, index=False); pd.set_option('display.width', 250); print(d.groupby(['world', 'arm', 'route', 'set'])[['head', 'xy', 'head_in', 'head_out', 'nees', 'share_in']].median().groupby(['world', 'arm', 'route']).median().unstack('route').round(2).to_string())
