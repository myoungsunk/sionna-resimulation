"""유력 후보를 넣은 뒤의 구간별 잔차(뺀 주행 예측)와 사후 확인. -> out/residual_after.csv, out/posthoc_ports.csv, out/posthoc_joint.csv"""
from grid import *
from analyze import cv, OK
d = data(); ri = d.run.map({r: i for i, r in enumerate(RUN)}).values; RA, PO, JO = [], [], []; nn = np.bincount(ri, minlength=8)
J = G(N=np.r_[-115, np.arange(-108, -85.9, 2)], a10=np.arange(-12, 12.1, 2), b10=np.arange(-180, 180, 30)); okJ = np.array([p['N'] <= -100 and abs(p['a10']) <= 3 and abs(p['b10']) <= 30 for p in J])
for ffd in ('old', 'new'):
    for fix in (0, 1):
        m = Model(ffd, fix, d); H = m.H({}); off = np.rad2deg(m.off); P0 = ports(m, H, {}); s0 = sval(P0); ca = cals(m, H); z = np.load(R/f'cache/sse_{ffd}_{fix}.npz'); st = '바로잡음' if fix else '원래'; rt = np.load(R/f'cache/rt_{ffd}_{fix}.npz'); q = d[['run', 'txn']].merge(pd.DataFrame(dict(run=rt['run'], txn=rt['txn'], j=np.arange(len(rt['txn'])))), how='left', on=['run', 'txn']).j.values; w = np.isfinite(q); tot = np.full(len(d), np.nan); tot[w] = sval((np.abs(rt['H'][q[w].astype(int), 1])**2).mean(1))
        AB = sorted({(p['a10'], p['b10']) for p in J}); PT = {}; m.off = np.deg2rad(off)
        for a_, b_ in AB: PT[a_, b_] = ports(m, H, dict(a10=a_, b10=b_))
        def jsim(p, c): P = 10**((10*np.log10(PT[p['a10'], p['b10']])+c)/10)+10**(p['N']/10); return sval(P)
        print(ffd, fix, flush=True)
        for mi, me in enumerate(MEAS[:2]):
            S = d[f's_{me}'].values; C = {'보정 없음': (s0, '기준')}
            C['8b 다중경로 전체 전력'] = (tot, '유력(기존 FFD만)' if ffd == 'old' else '참고')
            def held(grid, E, keep, sim): f = cv(E, keep)[1]; o = np.empty(len(d)); [o.__setitem__(ri == i, sim(grid[f[i]])[ri == i]) for i in set(range(8))]; return o
            sim = lambda p: sval(ports(m, H, p | dict(cal=ca[me])))
            E = z['2a'][..., mi].sum(2); C['2a 잡음 바닥, 제한 없음'] = (held(GRID['2a'], E, None, sim), '참고(그럴듯하지 않음)'); C['2a 잡음 바닥, -100 dBm 이하'] = (held(GRID['2a'], E, np.array([p['N'] <= -100 for p in GRID['2a']]), sim), '참고')
            X = np.empty((len(J), 8)); m.off = np.deg2rad(off)
            for i, p in enumerate(J): X[i] = np.bincount(ri, (S-jsim(p, ca[me]))**2, 8)
            for n, k in (('제한 없음', None), ('그럴듯한 범위', okJ)):
                a, f, e = cv(X, k); b = np.bincount(ri, (S-s0)**2, 8); JO.append(dict(ffd=ffd, setting=st, meas=me, range=n, **J[a], rmse_before=np.sqrt(b.sum()/len(d)), rmse_cv=np.sqrt(e.sum()/len(d)), reduction_pct=100*(1-np.sqrt(e.sum()/b.sum())), runs_reduced=int((e < b).sum()))); C[f'2a+10 결합, {n}'] = (held(J, X, k, lambda p: jsim(p, ca[me])), '사후')
            for c, (s, tag) in C.items():
                for zn, k in {'전체': d.dx.notna(), 'dx<-2': d.dx < -2, '-2~2': d.dx.between(-2, 2), 'dx>2': d.dx > 2, '이탈각<50': off < 50, '이탈각 50~60': (off >= 50) & (off < 60), '이탈각>=60': off >= 60}.items():
                    k = np.asarray(k) & np.isfinite(s); e = (S-s)[k]; RA.append(dict(correction=c, status=tag, ffd=ffd, setting=st, meas=me, zone=zn, n=len(e), rmse=np.sqrt(np.mean(e**2)), mean=e.mean(), sse=np.sum(e**2)))
        D = 10*np.log10(P0)+ca['primary']; s_ = d.s_primary.values; PM = d.P_primary.values[:, None]+10*np.log10(1+np.c_[-s_, s_]); weak = D.argmin(1); i = np.arange(len(d)); dw, ds, mw, ms = D[i, weak], D[i, 1-weak], PM[i, weak], PM[i, 1-weak]
        for lo, hi in ((-140, -110), (-110, -105), (-105, -100), (-100, -96), (-96, -92), (-92, -88), (-88, -60)):
            k = (dw >= lo) & (dw < hi)
            if k.sum() > 20: PO.append(dict(ffd=ffd, setting=st, by='예측 약한 포트 dBm', lo=lo, hi=hi, n=int(k.sum()), pred_weak=np.median(dw[k]), meas_same_port=np.median(mw[k]), meas_q10=np.quantile(mw[k], .1), pred_strong=np.median(ds[k]), meas_strong=np.median(ms[k])))
        for lo, hi in ((0, 30), (30, 50), (50, 60), (60, 90)): k = (off >= lo) & (off < hi); PO.append(dict(ffd=ffd, setting=st, by='이탈각', lo=lo, hi=hi, n=int(k.sum()), pred_weak=np.median(dw[k]), meas_same_port=np.median(mw[k]), meas_q10=np.quantile(mw[k], .1), pred_strong=np.median(ds[k]), meas_strong=np.median(ms[k])))
A = pd.DataFrame(RA); A.to_csv(R/'out/residual_after.csv', index=False, float_format='%.6g'); O = pd.DataFrame(PO); O.to_csv(R/'out/posthoc_ports.csv', index=False, float_format='%.5g'); JO = pd.DataFrame(JO); JO.to_csv(R/'out/posthoc_joint.csv', index=False, float_format='%.6g')
pd.set_option('display.width', 250); print(A[(A.meas == 'current')].pivot_table(index=['ffd', 'setting', 'correction'], columns='zone', values='rmse', sort=False).round(3).to_string()); print(A[(A.meas == 'primary')].pivot_table(index=['ffd', 'setting', 'correction'], columns='zone', values='rmse', sort=False).round(3).to_string()); print(JO.round(3).to_string()); print(O.round(1).to_string())
W = np.minimum(d.fp_A, d.fp_B); print('약한 포트 실측(보정 전) 비율: ', {t: round(float((W < t).mean()), 3) for t in (-93, -96, -100, -105)}, '이탈각>=60 에서', {t: round(float((W[off >= 60] < t).mean()), 3) for t in (-93, -96, -100)}); print(pd.crosstab(d.run, pd.cut(off, [0, 50, 60, 90])))
