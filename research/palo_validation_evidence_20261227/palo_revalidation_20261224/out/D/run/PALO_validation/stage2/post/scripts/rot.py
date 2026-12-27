"""지표 4: 실제로 앵커 둘레로 ±0.5도 함께 돌린 위치의 trace 로 공동 회전 미분 q 를 구해, 지표 3 의 근사(RT 헤딩 미분 + 직접파 접선 항)와 비교한다.
인자: ROT trace 폴더, ROT_POSES.csv, LOOP_POSES.csv, run.py 의 Loop --out 폴더, 출력 폴더 [--reuse]"""
from run import *
if __name__ == '__main__':
    tr, rp, lp, lo, out = map(Path, sys.argv[1:6]); out.mkdir(parents=True, exist_ok=True); p = pd.read_csv(rp); L = pd.read_csv(lp)
    if '--reuse' in sys.argv: z = dict(np.load(out/'obs.npz'))
    else: z = synth(tr, p, workers=8); np.savez_compressed(out/'obs.npz', **z)
    a, b = (np.flatnonzero(np.isclose(p.delta_deg, s*.5)) for s in (1, -1)); src = p.source_pose_idx.values[a]; assert (src == p.source_pose_idx.values[b]).all() and len(a) == 473
    dy = p.yaw_deg.values-L.yaw_deg.values[p.source_pose_idx]; assert np.allclose(dy, p.delta_deg)
    r = np.hypot(p.x_map_m-5.3586, p.y_map_m-.0156).values; r0 = np.hypot(L.x_map_m-5.3586, L.y_map_m-.0156).values[p.source_pose_idx]; assert np.abs(r-r0).max() < 1e-9    # 거리 보존
    y = dict(np.load(lo/'obs.npz')); o = pd.read_csv(lo/'observations.csv.gz', nrows=len(y['s'])); assert (y['trace_file'][src] == L.trace_file.values[src]).all() and np.allclose(o.yaw_deg.values[src], L.yaw_deg.values[src], atol=1e-4) and o.in_analysis.values[src].all()
    R = o.R.values[src][:, None]; h = np.deg2rad(1.); qm = y['q_mod'][src]; tan = qm-y['h_mod'][src]; rows, per = [], []; st = lambda P: (P[..., 1]-P[..., 0])/P.sum(-1)
    for v, (pr, du) in enumerate(VAR):
        q = (z['s'][a][:, :, v]-z['s'][b][:, :, v])/h; hr = (y['s_p'][src][:, :, v]-y['s_m'][src][:, :, v])/h; ap = hr+tan; J, Ja, Jd = q**2/R, ap**2/R, qm**2/R
        jump = (z['tap'][a][:, :, 0, v] != z['tap'][b][:, :, 0, v]) if v < NG else np.zeros(q.shape, bool)
        for g, t in enumerate(z['tags']):
            c = ~jump[:, g]; f = lambda k: 100*rms(ap[k, g]-q[k, g])/rms(q[k, g])
            rows.append(dict(proc=pr, dup=du, tag_deg=t, n=len(a), rel_rms_pct=f(slice(None)), insufficient=bool(f(slice(None)) > 20), corr=np.corrcoef(ap[:, g], q[:, g])[0, 1], rel_rms_no_tap_jump_pct=f(c), tap_jump_n=int((~c).sum()), rel_rms_model_q_pct=100*rms(qm[:, g]-q[:, g])/rms(q[:, g]),
                             J_true_mean=J[:, g].mean(), J_approx_mean=Ja[:, g].mean(), J_direct_mean=Jd[:, g].mean(), J_true_p05=np.percentile(J[:, g], 5), J_approx_p05=np.percentile(Ja[:, g], 5), J_direct_p05=np.percentile(Jd[:, g], 5)))
            per.append(pd.DataFrame(dict(source_pose_idx=src, proc=pr, dup=du, tag_deg=t, q_true=q[:, g], q_approx=ap[:, g], q_direct=qm[:, g], R=R[:, 0], tap_jump=jump[:, g])))
    T = pd.DataFrame(rows); T.to_csv(out/'metric4.csv', index=False, float_format='%.6g'); pd.concat(per).to_csv(out/'q_epochs.csv.gz', index=False, float_format='%.7g')
    k = (st(z['Pdir_tot'])[a]-st(z['Pdir_tot'])[b])/h; print('직접파만·대역 평균의 실제 q 와 직접파 모델 q 의 상대 RMS % (13각):', np.round(100*rms(k-qm)/rms(k), 3)); pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 200); print(T.round(3).to_string())
