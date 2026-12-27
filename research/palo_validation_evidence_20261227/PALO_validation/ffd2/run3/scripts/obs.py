"""앵커·태그 180도 관측과 회전 확인. PALO_BANK = newF | oldF. -> cache/<해시>_tag180_anchor180/obs_{loop,bz}.npz, out/rotation_check_*.csv"""
import bank
from rtpost import *
R1 = REPO/'research/pol_heading_causal_20261221/P4/server_trace'
def poses(k):
    lp = k == 'loop'; t = V/'stage2/loop_rt/trace' if lp else R1/'rt1/trace'; p = pd.read_csv(t/'LOOP_POSES.csv' if lp else R1/'DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in p: p['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(p))]
    return t, pd.concat([p[p.run == r] for r in (['Loop'] if lp else ['B', 'C2'])], ignore_index=True)
if __name__ == '__main__':
    K = bank.NAME; B = K[:3]; assert K in ('newF', 'oldF'); bank.verify(K); L = []; ex = bank.ANCHOR[K]@np.array([1., 0, 0]), bank.ANCHOR[K]@np.array([0, 0, 1.]); print('앵커 커넥터(+x) 방향', ex[0], '패치 면(+z) 방향', ex[1], 'det', np.linalg.det(bank.ANCHOR[K])); assert (ex[0] == [-1, 0, 0]).all() and (ex[1] == [0, 0, -1]).all()
    Z = {}
    for k in ('bz', 'loop'):
        t, d = poses(k); z = Z[k] = synth(t, d, tags=[180], workers=12); np.savez_compressed(bank.CACHE[K]/f'obs_{k}.npz', trace_file=d.trace_file.values.astype(str), run=d.run.values.astype(str), t=d.t_mono_s.values, bank=str(s1.BANK), sha=bank.SHA[K], tag_turn=180, anchor_rot=bank.ANCHOR[K], **z)
    bank.use(B); M = s1.F.LoSModel(s1.sub('LP_plus45', 257), s1.sub('LP_minus45', 257)); assert (M.Ra == np.diag([1., -1., -1.])).all()      # 돌리지 않은 직접파 모델
    for k in ('bz', 'loop'):
        t, d = poses(k); z = Z[k]; f = np.load(bank.CACHE[B]/f'flip_{k}.npz'); b = np.load(bank.CACHE[B]/f'obs_{k}.npz'); assert (f['trace_file'] == d.trace_file.values).all(); s = z['s'][:, 0, 3]
        x, y, p = d.x_map_m.values-REAR0, d.y_map_m.values-LAT0, np.deg2rad(d.yaw_deg.values); mir = s1.S(M, 2*s1.F.AX-x, 2*s1.F.AY-y, p)
        for r in dict.fromkeys(d.run): i = (d.run == r).values; q = lambda v: np.abs(v)[i].max(); L.append(dict(run=r, n=int(i.sum()), vs_flip_a180_t180=q(s-f['S'][:, 1, 1]), vs_flip_a0_t180=q(s-f['S'][:, 0, 1]), vs_flip_a180_t0=q(s-f['S'][:, 1, 0]), rms_vs_unturned=np.sqrt(np.mean((s-b['s'][:, 0, 3])[i]**2)), direct_mirror=q(z['s_mod'][:, 0]-mir), direct_rt_vs_model_rms=np.sqrt(np.mean((z['s'][:, 0, 0]-z['s_mod'][:, 0])[i]**2)), fail=int((z['fail'][i, 0, 3] != '').sum())))
    L = pd.DataFrame(L); L.to_csv(bank.RUN/f'out/rotation_check_{K}.csv', index=False); print(L.T.to_string()); sys.exit(int(L.vs_flip_a180_t180.max() > 1e-12 or L.direct_mirror.max() > 1e-10))
