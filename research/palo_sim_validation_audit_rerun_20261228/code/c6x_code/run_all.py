"""All subsets x models x variants on both drives. python -B run_all.py OUT.csv.gz [workers]"""
import sys, time, os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np, pandas as pd
from multiprocessing import Pool
from subsets import all_sets, NOM
from calib import *
import kern
MODELS = ['K3', 'K5a', 'K5b', 'K7', 'K9', 'K3S', 'Q3', 'Lconst', 'Linterp', 'L2D', 'LF', 'LF2D', 'Dipole']
AUG = {'aug': (.1, .3, 1.0), 'aug_L0.3': (.1, .3, .3), 'aug_L5': (.1, .3, 5.), 'aug_half': (.05, .15, 1.), 'aug_x2': (.2, .6, 1.)}
D = None
def job(a):
    global D
    route, model, variant, sets = a
    if D is None: D = Data()
    if variant == 'H0': C = [calibrate(range(22), D)]; cf = [kern.cfg(C[0], 0, 0)]
    else:
        C = [calibrate(s, D, model=model, fold='visit' if variant == 'C6' else 'station') for _, _, s in sets]; c22 = calibrate(range(22), D, model=model) if variant.startswith('S+') else None
        kw = dict(zip(['full', 'C6', 'H1', 'S+R22', 'S+range22', *AUG], [{}, {}, dict(use_s=0), dict(rng=c22, var=c22), dict(rng=c22), *[dict(aug=v) for v in AUG.values()]]))[variant]
        cf = [kern.cfg(c, **kw) for c in C]
    o = kern.run(route, cf); rows = []
    for i, ((kind, n, s), c) in enumerate(zip(sets, C)):
        h, p = o['head'][i], o['xy'][i]
        rows.append(dict(route=route, model=model, variant=variant, kind=kind, n=n, stations='-'.join(map(str, s)), head=np.median(h), head_q25=np.quantile(h, .25), head_q75=np.quantile(h, .75), head_min=h.min(), head_max=h.max(),
            xy=np.median(p), xy_q25=np.quantile(p, .25), xy_q75=np.quantile(p, .75), mirror=int(o['mir'][i].sum()), frac90_max=o['m90'][i].max(), nees3=np.median(o['nees'][i]), nis_s=o['nis'][1, i], rej_s=o['rej'][1, i],
            static_heldout=heldout(c, s, D), b0=c['b0'], b1=c['b1'], kr=c['kr'], ks=c['ks'], sig=c['sig'], **{f'vs{j}': c['vs'][j] for j in range(3)}, **{f'vr{j}': c['vr'][j] for j in range(3)}, empty=''.join(map(str, c['empty'].astype(int))),
            head_seeds=';'.join('%.4f' % q for q in h), xy_seeds=';'.join('%.3f' % q for q in p)))
    return rows
if __name__ == '__main__':
    A = all_sets(); nomi = A[:6]; J = []; B = 75
    for r in ('Loop', 'Zigzag'):
        J.append((r, 'K3', 'H0', A[:1])); J.append((r, 'K3', 'C6', A[:1]))
        for m in MODELS:
            S = [q for q in A if m != 'Dipole' or q[0] == 'nominal' or q[1] == 1]
            J += [(r, m, 'full', S[i:i+B]) for i in range(0, len(S), B)]
        for v in ('H1', 'S+R22', 'S+range22', 'aug'): J += [(r, 'K3', v, A[i:i+B]) for i in range(0, len(A), B)]
        J += [(r, 'K3', v, nomi) for v in list(AUG)[1:]]; J += [(r, m, 'S+R22', nomi) for m in MODELS[1:]]
    t = time.time(); R = []
    with Pool(int(sys.argv[2]) if len(sys.argv) > 2 else 4) as p:
        for k, x in enumerate(p.imap_unordered(job, sorted(J, key=lambda j: -len(j[3])*(3 if j[0] == 'Loop' else 1)))):
            R += x; print(k+1, len(J), len(R), round(time.time()-t), flush=True)
            if k % 10 == 0 or k+1 == len(J): pd.DataFrame(R).to_csv(sys.argv[1], index=False)
