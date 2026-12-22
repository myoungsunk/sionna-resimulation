"""R5 (diagnosis only, paper config untouched): Loop/Zigzag sensitivity to (a) range updates not allowed to change b_g
(K_bg set to 0 for every update of that run), (b) range covariance scale."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/home/user/work/palo_final/code'); import ekf_diag as D
rows = []
for route in ('Loop', 'Zigzag'):
    for arm in ('H1', 'H2'):
        per, *_ = D.run(route, arm, update_bg=False); h, p = D.table(per); rows.append(dict(route=route, arm=arm, condition='no b_g update from any measurement', head=h, pos_cm=p))
        print(rows[-1], flush=True)
    for sc in (0.25, 1.0, 4.0, 16.0, 64.0):
        per, *_ = D.run(route, 'H1', R_scale_r=sc); h, p = D.table(per); rows.append(dict(route=route, arm='H1', condition=f'R_rr x{sc}', head=h, pos_cm=p)); print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv('out/R5_sensitivity.csv', index=False)
