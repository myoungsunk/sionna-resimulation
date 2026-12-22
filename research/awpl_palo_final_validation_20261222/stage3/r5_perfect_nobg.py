"""R5 add-on (diagnosis): Loop/Zigzag H1 with the perfect (reference-model) range, with and without b_g updates."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
sys.argv = ['x', '0']; exec(open('stage3.py').read().split('rows = []')[0])
out = []
for route in ('Loop', 'Zigzag'):
    P = prep(route); X = with_e(P, np.zeros(int(P['v'].sum())))
    for bg in (True, False):
        per, *_ = D.run(route, 'H1', X=X, update_bg=bg); h, p = D.table(per); out.append(dict(route=route, range='perfect', bg_update=bg, head=h, pos_cm=p)); print(out[-1])
pd.DataFrame(out).to_csv('out/R5_perfect_range_bg.csv', index=False)
