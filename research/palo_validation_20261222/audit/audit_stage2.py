"""Audit re-computation of Stage 2 headline numbers from the saved per-pose arrays, plus a P0 spot re-run."""
import sys, numpy as np, pandas as pd
from pathlib import Path
V = Path(sys.argv[1]); POST = V/'stage2/post'
E = pd.read_csv(V/'stage0/src/repo/research/awpl_rotation_info_20261221/results/meas_drive_epochs.csv.gz')
for name, route in (('loop', ['Loop']), ('bz', ['B', 'Zigzag'])):
    z = np.load(POST/f'out/{name}/obs.npz', allow_pickle=True); o = pd.read_csv(POST/f'out/{name}/observations.csv.gz', nrows=5)
    if name == 'loop': print('obs columns:', list(o.columns))
    tags = z['tags']; n = len(z['s']); print(name, 'poses', n)
    if name != 'loop': continue
    e = E[E.route == 'Loop']; assert len(e) == n; R = e.R.to_numpy()
    print('model s vs stored s_LoS rms (pose alignment check):', np.sqrt(np.mean((z['s_mod'][:, 0]-e.s_LoS)**2)))
    sb = (z['Pdir_tot'][..., 1]-z['Pdir_tot'][..., 0])/z['Pdir_tot'].sum(-1)      # direct path, band-averaged power
    r0 = None
    for j, t in enumerate(tags):
        d = z['s'][:, j, 0]-z['s_mod'][:, j]; rms = np.sqrt(np.mean(d*d)); r0 = r0 or rms
        ef = z['s'][:, j, 3]-z['s_mod'][:, j]; q = z['q_mod'][:, j]
        pull = np.degrees((q*ef/R).sum()/(q*q/R).sum()); pull_dir = np.degrees((q*d/R).sum()/(q*q/R).sum())
        dA, dB = (10*np.log10(z[p][:, j, 3]/z[p][:, 0, 3]) for p in ('PA', 'PB'))
        print(f'{t:+6.1f} direct-first vs model rms {rms:.4f} x{rms/r0:.2f} | band-avg vs model {np.sqrt(np.mean((sb[:, j]-z["s_mod"][:, j])**2)):.4f} | pull first {pull:+.2f} (direct-only {pull_dir:+.2f}) | drop>10dB A {100*(dA<-10).mean():.1f} B {100*(dB<-10).mean():.1f} either {100*((dA<-10)|(dB<-10)).mean():.1f} | abs weak-port vs strong, median dB {np.median(-np.abs(10*np.log10(z["PA"][:, j, 3]/z["PB"][:, j, 3]))):.1f}')
# P0 spot re-run: 20 poses of B through the lane-P tool vs the package H
sys.path.insert(0, str(POST/'scripts')); import rtpost as T
PKG = T.REPO/'artifacts/F6_RF_PACKAGE_MEASTRAJ_20261212'; p = pd.read_csv(PKG/'B/POSES.csv'); tr = POST/'cache/meastraj/results/trace'
seen = {}; idx = {q.pose_id: seen.setdefault((q.x_m, q.y_m), len(seen)) for r in ('B', 'C2') for q in pd.read_csv(PKG/r/'POSES.csv').itertuples()} if False else None
seen = {}; files = [seen.setdefault((q.x_m, q.y_m), len(seen)) for q in p.itertuples()]
T.init(257); Hf = np.load(PKG/'B/H_full.npy', mmap_mode='r'); worst = 0
for k in np.linspace(0, len(p)-1, 20).astype(int):
    q = p.iloc[k]; H = T.channel(T.segments(tr/f'position_{files[k]:03d}.npz', T.G['bins']), T.G['banks'], [T.rz(q.yaw_deg)], 257, (0, 1))[0]
    worst = max(worst, np.linalg.norm(H[1]-Hf[q.pose_id])/np.linalg.norm(Hf[q.pose_id]))
print('P0 spot (20 B poses) worst rel H error', worst)
