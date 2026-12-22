"""R5 add-on: ideal-Jacobian filter (diagnosis) with perfect / mean-removed / real range, Loop H1."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
sys.argv = ['x', '0']; exec(open('stage3.py').read().split('rows = []')[0])
P = prep('Loop'); e = P['e'][P['v']]; out = []
for nm, en in (('real', None), ('mean removed', e - e.mean()), ('perfect', np.zeros_like(e))):
    X = with_e(P, en) if en is not None else P['X']
    for jr in (False, True):
        per, *_ = D.run('Loop', 'H1', X=X, jac_ref=jr); h, p = D.table(per); out.append(dict(range=nm, jacobian='reference (ideal)' if jr else 'estimate (paper)', head=h, pos_cm=p)); print(out[-1], flush=True)
pd.DataFrame(out).to_csv('out/R5_linearization_range_variants.csv', index=False)
