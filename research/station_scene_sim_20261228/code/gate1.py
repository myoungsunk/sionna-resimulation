"""Gate 1: new RT code against the stored RT (old mounting, 899 poses) and against the confirmed-mounting RT s used on 2026-12-28."""
import sys; sys.argv = ['x']; from rt_scene import *; from rtgen_old import power_old
q = pd.read_csv(R/'rf/POSES.csv'); st = pd.read_csv('/root/w/x/station_poses.csv').set_index('pose_id'); a, b = power_old(build(1.8), q[['x_m', 'y_m', 'z_m']].to_numpy(), q.yaw_deg.to_numpy()); s = (a-b)/(a+b); m = (st.in899 == True).reindex(q.pose_id).fillna(False).to_numpy()
for col in ('s_full', 's_nodup'): w = st[col].reindex(q.pose_id).to_numpy(); sg = np.sign(np.corrcoef(s[m], w[m])[0, 1]); e = (sg*s-w)[m]; print('old mounting vs stored', col, m.sum(), 'poses: rms', np.sqrt(np.mean(e**2)).round(4), 'max', np.abs(e).max().round(3), 'sign', sg)
for j in ['sweep']+DRV: x = np.load(OUT/'rt'/BASE/f'{j}.npz')['s']; y = np.load(W/f'rt/s2/{j}.npz')['s']; print('confirmed mounting', j, len(x), 'rms', f'{np.sqrt(np.mean((x-y)**2)):.2e}', 'max', f'{np.abs(x-y).max():.2e}')
