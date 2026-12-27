"""태그 180도 관측(변형 7개)과 회전 확인. -> cache/<해시>_tag180/obs_{loop,bz}.npz, out/rotation_check.csv"""
import bank
from rtpost import *
R1 = REPO/'research/pol_heading_causal_20261221/P4/server_trace'
def poses(k):
    lp = k == 'loop'; t = V/'stage2/loop_rt/trace' if lp else R1/'rt1/trace'; p = pd.read_csv(t/'LOOP_POSES.csv' if lp else R1/'DYNAMIC_8RUNS_POSES.csv')
    if 'trace_file' not in p: p['trace_file'] = [f'position_{i:05d}.npz' for i in range(len(p))]
    return t, pd.concat([p[p.run == r] for r in (['Loop'] if lp else ['B', 'C2'])], ignore_index=True)
if __name__ == '__main__':
    K = 'new180'; bank.use(K); bank.verify(K); L = []; assert bank.NAME == 'new'      # 일꾼은 PALO_BANK=new 로 같은 뱅크 파일을 읽는다
    for k in ('bz', 'loop'):
        t, d = poses(k); z = synth(t, d, tags=[180], workers=12); np.savez_compressed(bank.CACHE[K]/f'obs_{k}.npz', trace_file=d.trace_file.values.astype(str), run=d.run.values.astype(str), t=d.t_mono_s.values, bank=str(s1.BANK), sha=bank.SHA[K], tag_turn=180, **z)
        f = np.load(bank.CACHE['new']/f'flip_{k}.npz'); b = np.load(bank.CACHE['new']/f'obs_{k}.npz'); assert (f['trace_file'] == d.trace_file.values).all(); s = z['s'][:, 0, 3]
        for r in dict.fromkeys(d.run): i = (d.run == r).values; L.append(dict(run=r, n=int(i.sum()), max_abs_vs_flip_anchor0_tag180=np.abs(s-f['S'][:, 0, 1])[i].max(), rms_vs_B=np.sqrt(np.mean((s-b['s'][:, 0, 3])[i]**2)), max_vs_flip_anchor180_tag0=np.abs(s-f['S'][:, 1, 0])[i].max(), fail=int((z['fail'][i, 0, 3] != '').sum())))
    L = pd.DataFrame(L); L.to_csv(bank.RUN/'out/rotation_check.csv', index=False); print(L.to_string()); sys.exit(int(L.max_abs_vs_flip_anchor0_tag180.max() > 1e-12))
