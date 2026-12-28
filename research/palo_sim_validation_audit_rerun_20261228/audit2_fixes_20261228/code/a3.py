"""usage a3.py. Ablation and consistency on the measured drives."""
from worlds import *; import calib
from models import Fit as _F
P_ = pd.read_csv('/home/user/w/rx/research/awpl_rxlevel_recal_mw_20261213/out/station_sweep_points_recal.csv'); TX_ = pd.read_csv('/home/user/w/tp/sweep_txn.csv')
key = P_.assign(k=P_.psi_deg.round(3)).drop_duplicates(['station', 'k']).set_index(['station', 'k']).rf_dir; rf = [key.get((s, round(p, 3))) for s, p in zip(POSES.station, POSES.psi_deg)]
t_ = TX_.drop_duplicates(["new_name","rf_dir","txn"]).set_index(['new_name', 'rf_dir', 'txn']); I_x = pd.MultiIndex.from_arrays([[POSES.station[prow[k]] for k in POL.pose_row], [rf[prow[k]] for k in POL.pose_row], POL.txn])
SF, ST_ = t_.s_fp.reindex(I_x).to_numpy(), t_.s_tot.reindex(I_x).to_numpy(); POLT = POL.assign(s=ST_); pt = pd.Series(ST_).groupby(POL.pose_row.to_numpy()).mean().reindex(POSES.pose_row).to_numpy(); POST = POSES.assign(s_PRIMARY=pt)
def data(power):
    if power == 'first path': return Data()
    a, b = calib.POL, calib.POSES; calib.POL, calib.POSES = POLT, POST
    try: return Data()
    finally: calib.POL, calib.POSES = a, b
def cal(D, er):
    c = calibrate(range(22), D)
    if not er:
        m = np.array([np.mean([v['rmed']-slant(v['dx'], v['dy'])[0] for v in D.v if v['st'] == k]) for k in range(22)]); z = [[], [], []]
        for v in D.v: z[v['zone']].append(v['rng']-v['RL']-np.delete(m, v['st']).mean())
        res = [v['ra']-(v['LA']+m.mean()) for v in D.v]; from calib import pooled_corr; c = {**c, 'b0': m.mean(), 'b1': 0., 'vr': np.array([np.mean(np.concatenate(q)**2) for q in z]), 'kr': pooled_corr(res, [v['am'] for v in D.v])}
    return c
CAL = {}
def setup():
    for pw in ('first path', 'total'):
        D = data(pw); fs = fit_s(D, range(22), 'visit')
        for er in (1, 0): c = cal(D, er); CAL[pw, er] = (c, fs, fit_r(range(22), c['b0'], c['b1']))
def drive(name):
    U, X, T = load(name, 'data'); p = SRC['Loop@data'] if name == 'Loop' else SRC[name]
    with np.load(p) as z: tx = pd.Series(z['txn'], index=z['X'][:, 0]).reindex(X[:, 0]).to_numpy()
    r = pd.read_csv(f'/home/user/w/tp/{name}.csv').drop_duplicates('txn').set_index('txn').reindex(tx); return U, X, T, r.s_fp.to_numpy(), r.s_tot.to_numpy()
def f(name):
    U, X, T, sf, st = drive(name); R = []; bad = ~np.isfinite(X[:, 1]); chk = np.nanmax(np.abs(sf-X[:, 1])); miss = int((~np.isfinite(st) & ~bad).sum())
    for pw in ('first path', 'total'):
        Y = X.copy(); Y[:, 1] = np.where(bad, np.nan, st) if pw == 'total' else X[:, 1]; cf, lab = [], []
        for er in (1, 0):
            c, fs, fr = CAL[pw, er]; new = (Path_(U, X[:, 0], 100).kappa(fs), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(fr))
            for k, (a, b) in (('1', (1., 1.)), ('old', (c['ks'], c['kr'])), ('corrected', new), ('ks=1, kr corr', (1., new[1])), ('ks corr, kr=1', (new[0], 1.))):
                for s in (1, 0): cf.append(kern.cfg({**c, 'ks': a, 'kr': b}, 1, s)); lab.append((pw, er, k, 'DR+range+s' if s else 'DR+range', a, b))
        cf.append(kern.cfg(c, 0, 0)); lab.append((pw, 1, '-', 'DR', 0, 0)); kernx._IN[name] = (U, Y, T); o = kernx.run(name, cf); R += [dict(drive=name, power=l[0], er=l[1], kappa=l[2], arm=l[3], ks=l[4], kr=l[5], head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), nees=np.median(o['nees'][i]), nis_r=o['nis'][0, i], nis_s=o['nis'][1, i], rej_s=o['rej'][1, i]) for i, l in enumerate(lab)]
        if pw == 'first path':     # A5 thinned
            c, fs, fr = CAL['first path', 1]
            for kn, (a, b) in (('old', (c['ks'], c['kr'])), ('corrected', (Path_(U, X[:, 0], 100).kappa(fs), Path_(U, X[np.isfinite(X[:, 2]), 0], 50).kappa(fr)))):
                ka, kb = int(round(a)), int(round(b)); fr_ = np.flatnonzero(np.isfinite(X[:, 2])); fs_ = np.flatnonzero(np.isfinite(X[:, 1]))
                for m in range(10):
                    Y = X.copy(); q = np.zeros(len(X), bool); q[fs_[int(m*ka/10)::ka]] = 1; Y[~q, 1] = np.nan; q = np.zeros(len(X), bool); q[fr_[int(m*kb/10)::kb]] = 1; Y[~q, 2] = np.nan; kernx._IN[name] = (U, Y, T); o = kernx.run(name, [kern.cfg({**c, 'ks': 1., 'kr': 1.}, 1, 0), kern.cfg({**c, 'ks': 1., 'kr': 1.})])
                    R += [dict(drive=name, power='first path', er=1, kappa='thinned '+kn, arm=v, offset=m, ks=ka, kr=kb, head=np.median(o['head'][i]), xy=np.median(o['xy'][i]), nees=np.median(o['nees'][i]), nis_r=o['nis'][0, i], nis_s=o['nis'][1, i], rej_s=o['rej'][1, i], n_s=int(np.isfinite(Y[:, 1]).sum()), n_r=int(np.isfinite(Y[:, 2]).sum()), n_s_used=int((np.isfinite(Y[:, 1]) & (Y[:, 0] <= U[-1, 0])).sum()), n_r_used=int((np.isfinite(Y[:, 2]) & (Y[:, 0] <= U[-1, 0])).sum()), n_s_written_before=len(fs_)//ka, n_r_written_before=len(fr_)//kb) for i, v in enumerate(('DR+range', 'DR+range+s'))]
    print(name, 'first-path s rebuilt vs filter input: max diff %.4f, median %.1e; missing total %d' % (chk, np.nanmedian(np.abs(sf-X[:, 1])), miss), flush=True); return R
if __name__ == '__main__':
    print('sweep s_fp rebuilt vs archive: median %.1e, p99.9 %.4f, missing %d of %d' % (np.nanmedian(np.abs(SF-POL.s)), np.nanquantile(np.abs(SF-POL.s), .999), np.isnan(ST_).sum(), len(POL))); setup()
    for k, (c, fs, fr) in CAL.items(): et = np.hypot(c['mC'][:, 1], c['mC'][:, 2]); print(k, 'b0 %.4f b1 %.4f' % (c['b0'], c['b1']), 'Vr', np.round(c['vr'], 4), 'Vs', np.round(c['vs'], 4), 'k old', c['kr'], c['ks'], 'eta mean %.2f' % et.mean(), 'eta by |dx|<1.1, 1.1-2.4, >2.4', [round(et[q].mean(), 2) for q in (abs(KNOT) < 1.1, (abs(KNOT) >= 1.1) & (abs(KNOT) < 2.4), abs(KNOT) >= 2.4)])
    with Pool(4) as p: d = pd.DataFrame([x for q in p.imap_unordered(f, DRV, chunksize=1) for x in q])
    d.to_csv('/home/user/w/v4/res/a3a5.csv', index=False)
