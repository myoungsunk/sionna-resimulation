"""Audit session's own re-run of Stage 0 key claims. args: kit_dir src_results_dir out_dir"""
import sys, subprocess
from pathlib import Path
import numpy as np, pandas as pd
kit, src, out = map(Path, sys.argv[1:4])
# 1. V2: rerun the kit script, compare every numeric cell with the shipped results
r = subprocess.run([sys.executable, '-B', str(kit/'screen_angles.py'), '--source', str(src), '--out', str(out)], capture_output=True, text=True)
assert r.returncode == 0, r.stderr
worst = 0; cells = 0
for f in sorted((kit/'results').glob('*.csv')):
    a, b = pd.read_csv(f), pd.read_csv(out/f.name)
    assert a.shape == b.shape and list(a.columns) == list(b.columns), f.name
    for c in a.columns:
        if a[c].dtype == object: assert (a[c] == b[c]).all(); continue
        x, y = a[c].to_numpy(float), b[c].to_numpy(float); cells += len(x)
        worst = max(worst, np.max(np.abs(x-y)/np.maximum(np.abs(x), 1e-3)))
print(f'V2 cells={cells} worst rel diff={worst:.2e}')
# 2. F4: page-7 table value
c = pd.read_csv(out/'candidates.csv'); L = c[c.route == 'Loop'].set_index('signed_tag_deg')
print('free offset Loop 0/+22.5/-22.5/+45:', [round(L.free_tag_offset_mean_J[a], 6) for a in (0, 22.5, -22.5, 45)])
# 3. F2: J_eff with a zero prior, straight from the formula on page 7
sys.path.insert(0, str(kit)); from screen_angles import sample_grid
d = pd.read_csv(src/'meas_drive_epochs.csv.gz'); g = pd.read_csv(src/'sim_grid_los.csv.gz')
at, ug = sample_grid(g, d), sample_grid(g, d, 3, 'ds_dpsi'); i = (d.route == 'Loop').to_numpy(); R = d.R.to_numpy()[i]
for a in (0, 22.5, -22.5, 45):
    q, u = at(a)[i], ug(a)[i]; A, B, C = (q*q/R).sum(), (q*u/R).sum(), (u*u/R).sum()
    print(f'J_eff Loop {a:+}:', [round((A-B*B/(C+1/np.deg2rad(s)**2))/i.sum(), 3) if s else round(A/i.sum(), 3) for s in (0, .25, .5, 1, 2)])
# 4. Prop 1: brute-force argmax of mean sin^2(2(psi+gamma)) vs 45 - arg(m4)/4
gam = np.arange(0, 90, .001)
for k in ('Loop', 'Zigzag', 'B'):
    p = d.psi.to_numpy()[(d.route == k).to_numpy()]; m4 = np.exp(4j*p).mean()
    # mean sin^2(2(p+g)) = (1 - Re(m4 e^{4jg}))/2, evaluated without the identity:
    S = np.array([np.mean(np.sin(2*(p+np.deg2rad(x)))**2) for x in gam[::50]])
    fine = gam[::50][S.argmax()]; loc = np.arange(fine-.05, fine+.05, .0005)
    best = loc[np.argmax([np.mean(np.sin(2*(p+np.deg2rad(x)))**2) for x in loc])]
    print(f'{k}: brute {best%90:.3f} formula {(45-np.angle(m4, deg=True)/4)%90:.3f} max {(1+abs(m4))/2:.5f}')
