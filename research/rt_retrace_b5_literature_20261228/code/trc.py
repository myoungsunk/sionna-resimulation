"""trc.py tag key=value...: traces the sample (or all=1 every drive and sweep pose). keys: seed, samples_per_src, max_num_paths_per_src, nodes=17 (17 frequencies). Saves unique positions and paths."""
import sys, time, pickle; A = sys.argv; sys.argv = ['x']; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); import rt_s_confirmed as RC; from rt_s_confirmed import *
tag = A[1]; kw = dict(a.split('=') for a in A[2:]); al = kw.pop('all', 0); nodes = int(kw.pop('nodes', 1)); RC.CF.update({k: int(float(v)) for k, v in kw.items()}); t = time.time()
if al: xy = np.concatenate([np.stack(poses(j)[:2], 1) for j in ['sweep', *np.load(R/'drives.npz').files]])
else: xy = pd.read_csv('/home/user/w/v/sample.csv')[['x', 'y']].values
u = np.unique(np.round(np.c_[xy, np.full(len(xy), .232)], 6), axis=0); sc = scene(); sol = rt.PathSolver(); out = {}
for fr in ([6.5e9] if nodes == 1 else f[::256//(nodes-1)]):
    sc.frequency = float(fr); out[float(fr)] = [r for c in range(0, len(u), 500) for r in trace(sc, sol, u[c:c+500])]
pickle.dump((u, out), open(f'/home/user/w/v/tr_{tag}.pkl', 'wb'), 4); n = [len(r[0]) for r in next(iter(out.values()))]; print(tag, RC.CF['seed'], RC.CF['samples_per_src'], len(u), 'positions', 'paths', np.percentile(n, [0, 50, 100]), 'latest ns %.0f' % max(1e9*r[0].max() for r in next(iter(out.values())) if len(r[0])), round(time.time()-t), 's', flush=True)
