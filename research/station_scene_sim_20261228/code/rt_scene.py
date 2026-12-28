"""RT first-path s of the station sweep and the eight drives in one scene. Same solver, bank, mounting and first-path rule as psi0_cause_20261228/code/rt_s_confirmed.py.
usage: rt_scene.py <tag> [job ...]"""
import sys; A = sys.argv[1:]; sys.argv = ['x']; sys.path.insert(0, '/mnt/project-files/psi0_cause_20261228/code'); from rt_s_confirmed import *; import rt_s_confirmed as RC, shutil; from scenes import *
def build(z):
    if z > 2.6:      # ceiling and wall tops 2.7 -> 3.2 m
        D = W/'rt/scene_h320'
        if not (D/'SCENE.json').exists():
            D.mkdir(exist_ok=True)
            for f_ in S0.glob('*.ply'):
                o = []
                for l in f_.read_text().splitlines(): v = l.split(); o.append(' '.join(v[:2]+['3.2']) if len(v) == 3 and v[2] == '2.7' and v[0] not in ('property', 'element') else l)
                (D/f_.name).write_text('\n'.join(o)+'\n')
            shutil.copy(S0/'SCENE.json', D)
        RC.S0 = D
    sc = RC.scene(); sc.transmitters['tx'].position = mi.Point3f(5.3564, 0., z); return sc
if __name__ == '__main__':
    tag = A[0]; z, k = SC[tag]; sc = build(z); sol = rt.PathSolver(); B = [bank(n) for n in ('LP_plus45', 'LP_minus45')]; D = OUT/'rt'/tag; D.mkdir(exist_ok=True)
    for job in A[1:] or ['sweep']+DRV:
        t = time.time(); x, y, yaw, idx = poses(job); x = x+(k-1)*(x-5.3564); y = y*k; xy = np.c_[x, y, np.full(len(x), TAGZ)]; assert x.min() > .3 and x.max() < 11.9 and abs(y).max() < .95
        u, inv = np.unique(np.round(xy, 6), axis=0, return_inverse=True); inv = inv.ravel(); a = np.zeros(len(x)); b = a.copy(); npath = np.zeros(len(x), int); d0 = a.copy()
        for c in range(0, len(u), 500):
            tr = trace(sc, sol, u[c:c+500])
            for i in np.flatnonzero((inv >= c) & (inv < c+500)): r = tr[inv[i]-c]; a[i], b[i] = fp(chan(r, yaw[i], B)); npath[i] = len(r[0]); d0[i] = r[0].min()*299792458
        L = np.sqrt((x-5.3564)**2+y**2+(z-TAGZ)**2); assert np.abs(d0-L).max() < 1e-4, np.abs(d0-L).max()
        np.savez_compressed(D/f'{job}.npz', s=(a-b)/(a+b), pa=a, pb=b, x=x, y=y, yaw=yaw, idx=idx, npath=npath); print(tag, job, len(x), 'poses', round(time.time()-t, 1), 's; paths', np.percentile(npath, [0, 50, 100]), flush=True)
