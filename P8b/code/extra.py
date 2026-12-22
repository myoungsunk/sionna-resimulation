"""추가 C·E(정렬각, 주행별 δ, 직선형 후보)와 D(SHUF 분해), A(κ_r = 1 기준선).
python -B extra.py static|delta  (빠름)   python -B extra.py shuf|kr1  (느림, 결과 runs/)"""
import sys
import numpy as np, pandas as pd
import awpl as A, common as cm
O = A.P/'results'; ekf = A.ekf
wrap90 = lambda d: (d+90) % 180-90
def psi0(a, b): return np.degrees(np.arctan2(b, a))/2

def static():
    """정지 26 sweep: 실측(PRIMARY는 M4 계수, CURRENT는 pose s 맞춤)과 L3(M0 예측) 맞춤의 ψ0, 대비."""
    pr = pd.read_csv('deliverables/AWPL_3ZONE_GITHUB_20261210/payload/results/predictions.csv')
    co = pd.read_csv(A.REC/'station_model_recal.csv').query("calibration=='PRIMARY'").set_index('station')
    R = []
    for st, g in pr.groupby('station'):
        p = np.deg2rad(g.psi_deg.to_numpy()); X = np.c_[np.ones(len(p)), np.cos(2*p), np.sin(2*p)]
        l3 = np.linalg.lstsq(X, g.M0.to_numpy(), rcond=None)[0]; cu = np.linalg.lstsq(X, g.s_meas.to_numpy(), rcond=None)[0]; pm = co.loc[st, ['c0', 'a', 'b']].to_numpy(float)
        R.append(dict(station=st, dx=g.dx_m.iloc[0], split=g.split.iloc[0], n_pose=len(g), psi0_L3=psi0(*l3[1:]), A_L3=np.hypot(*l3[1:]),
                      psi0_CUR=psi0(*cu[1:]), A_CUR=np.hypot(*cu[1:]), psi0_PRIM=psi0(*pm[1:]), A_PRIM=np.hypot(*pm[1:])))
    R = pd.DataFrame(R).sort_values('dx'); R['dpsi0_CUR_L3'] = wrap90(R.psi0_CUR-R.psi0_L3); R['dpsi0_PRIM_L3'] = wrap90(R.psi0_PRIM-R.psi0_L3)
    R.to_csv(O/'static_alignment.csv', index=False); print(R.round(2).to_string()); return R

def delta(R):
    """주행 잔차 e = s - h ≈ c + a_ψ·δ 를 |dx| 0.5 m 구간마다 맞춘다(GT 자세, m = 2.3). L3(CURRENT s)와 프로파일(PRIMARY s)."""
    l3 = cm.model_cb(A.fw()); prof = ekf.Model(A.stations('PRIMARY')); D = []
    for run in A.RUNS:
        for sd, mod in (('CURRENT', 'L3'), ('PRIMARY', 'L3'), ('PRIMARY', 'profile')):
            z = A.inputs(run, 2.3, sd, 'p8'); t0, t1 = z['win']; X = z['X']; k = (X[:, 0] >= t0) & (X[:, 0] <= t1) & np.isfinite(X[:, 1]); t = X[k, 0]; Tr = z['Tr']
            x, y, yaw = (np.interp(t, Tr[:, 0], Tr[:, i]) for i in (1, 2, 3)); dx = x-ekf.AXd
            if mod == 'L3': h, _, _, ap = l3(x, y, yaw)
            else: h, _, ap = prof.hs(x, yaw)
            e = X[k, 1]-h; b = np.floor(dx/.5)*.5
            for lo in np.unique(b):
                q = b == lo
                if q.sum() < 30: continue
                M = np.c_[np.ones(q.sum()), ap[q]]; c, dl = np.linalg.lstsq(M, e[q], rcond=None)[0]; res = e[q]-M@[c, dl]
                ref = np.interp(lo+.25, R.dx, R.dpsi0_CUR_L3 if sd == 'CURRENT' else R.dpsi0_PRIM_L3)
                D.append(dict(run=run, s=sd, model=mod, dx_lo=lo, n=int(q.sum()), yaw_span_deg=np.degrees(np.ptp(np.unwrap(yaw[q]))), apsi_sd=ap[q].std(), identifiable=bool(np.degrees(np.ptp(np.unwrap(yaw[q]))) >= 45), delta_deg=np.degrees(dl), c=c, r2_apsi=1-(res**2).mean()/((e[q]-e[q].mean())**2).mean(),
                              e_rms=np.sqrt((e[q]**2).mean()), static_dpsi0=ref if mod == 'L3' else np.nan, expected_delta=-ref if mod == 'L3' else np.nan))
            M = np.c_[np.ones(len(e)), ap]; c, dl = np.linalg.lstsq(M, e, rcond=None)[0]; res = e-M@[c, dl]
            D.append(dict(run=run, s=sd, model=mod, dx_lo=np.nan, n=len(e), delta_deg=np.degrees(dl), c=c, r2_apsi=1-(res**2).mean()/((e-e.mean())**2).mean(), e_rms=np.sqrt((e**2).mean()),
                          static_dpsi0=np.nan, expected_delta=np.nan, path_mean_abs_static_dpsi0=np.mean(np.abs(np.interp(dx, R.dx, R.dpsi0_CUR_L3 if sd == 'CURRENT' else R.dpsi0_PRIM_L3)))))
    D = pd.DataFrame(D); D.to_csv(O/'delta_by_position.csv', index=False)
    print(D[D.dx_lo.isna()].round(3).to_string())

def shuf():
    """P8 커널, m = 2.3. P8 run_main.series와 같은 잔차·난수. full / abin(a_ψ 부호 × |a_ψ| 4분위) / xbin(|dx| 0.5 m × a_ψ 부호)."""
    fw = A.fw(); l3 = cm.model_cb(fw)
    for run in cm.RUNS:
        d = cm.load(run, 2.3); X, T = d[1], d[2]; s = X.s.to_numpy(float); ok = np.isfinite(s); h = np.full(len(s), np.nan)
        g = cm.gt(T, X.t.to_numpy()[ok]); h[ok] = fw.bank.q_map(cm.to_map(g), cm.V4_ANCHOR); e = s-h
        ap = l3(g[:, 0], g[:, 1], g[:, 2])[3]; dx = g[:, 0]-cm.ANCHOR[0]
        q = np.searchsorted(np.quantile(np.abs(ap), [.25, .5, .75]), np.abs(ap)); bins = {'abin': (ap > 0)*4+q, 'xbin': (np.floor(np.abs(dx)/.5)*2+(ap > 0)).astype(int)}
        for arm in ('SHUF_full', 'SHUF_abin', 'SHUF_xbin'):
            o = A.P/f'runs/2.3/{run}__P8_{arm}.npz'
            if o.exists(): continue
            rng = np.random.default_rng([cm.SEED, cm.RUNS.index(run)]); rng.normal(0, cm.SW, len(s)); eo = e[ok].copy()   # P8 series는 UNB 잡음을 먼저 뽑는다
            if arm == 'SHUF_full': eo = rng.permutation(eo)
            else:
                b = bins[arm[5:]]
                for v in np.unique(b): j = np.flatnonzero(b == v); eo[j] = eo[rng.permutation(j)]
            sh = s.copy(); sh[ok] = h[ok]+eo; tr, _ = cm.replay(fw, d, 'H2', s=sh); gg = cm.gt(T, tr['t'])
            hh = np.degrees(cm.wrap(tr['state'][:, :, 2]-gg[:, 2][:, None])); pp = 100*np.hypot(tr['state'][:, :, 0]-gg[:, 0][:, None], tr['state'][:, :, 1]-gg[:, 1][:, None])
            np.savez(o, t=tr['t'], h=hh, p=pp, seed_rmse=np.sqrt((hh**2).mean(0))); print(run, arm, f'{np.sqrt((hh**2).mean()):.3f}', flush=True)
        ref = np.load(cm.D/f'P8/runs/main/2.3/{run}__SHUF.npz')['head'].astype(float); mine = np.load(A.P/f'runs/2.3/{run}__P8_SHUF_full.npz')['h']
        print(run, 'SHUF_full vs P8 SHUF max|dh|', np.abs(ref-mine).max() if ref.shape == mine.shape else 'shape', flush=True)

def kr1():
    AW = dict(obs='profP', svar='kVP', rvar='C6', sdata='PRIMARY', win='box')
    for m in (2.3, None):
        for r in (*A.RUNS, 'Loop'):
            if r == 'Loop' and m is not None: continue
            o = A.P/'runs'/('man' if m is None else str(m))/f'{r}__AWPL_H1_kr1.npz'
            if o.exists(): continue
            z = A.run('AWPL_H1_kr1', r, m, 'H1', kr=1.0, **AW); np.savez(o, **z); print(m, r, 'H1 kr1', f'{np.median(z["seed_rmse"]):.3f}', flush=True)

if __name__ == '__main__':
    c = sys.argv[1]
    if c in ('static', 'delta'): R = static(); delta(R) if c == 'delta' else None
    elif c == 'shuf': shuf(); print('DONE')
    elif c == 'kr1': kr1(); print('DONE')
