"""P8b 전체 실행. 저장소 루트에서:
PYTHONPATH="research/pol_heading_causal_20261221/P8b/code;research/pol_heading_causal_20261221/P8/code" python -B research/pol_heading_causal_20261221/P8b/code/run_all.py
출력 runs/<m>/<run>__<cfg>.npz (있으면 건너뜀). m 'man' = 원고 참값."""
import sys, time
import numpy as np
import awpl as A, common as cm
# cfg: (arm, obs, svar, rvar, sdata, win)
AW = dict(obs='profP', svar='kVP', rvar='C6', sdata='PRIMARY', win='box')
R1 = dict(obs='L3', svar='stepP1', rvar='P8', sdata='CURRENT', win='p8')
CFG = {'AWPL_H0': ('H0', AW), 'AWPL_H1': ('H1', AW), 'AWPL': ('H2', AW),
       'R1_H0': ('H0', R1), 'R1_H1': ('H1', R1), 'R1': ('H2', R1),
       # 정방향 a→e (e 끝점 = AWPL)
       'Fa': ('H2', dict(R1, obs='profC')), 'Fb': ('H2', dict(R1, obs='profC', svar='kVC')),
       'Fc': ('H2', dict(R1, obs='profC', svar='kVC', rvar='C6')), 'Fd': ('H2', dict(R1, obs='profC', svar='kVC', rvar='C6', win='box')),
       # 역방향 e→a (a 끝점 = AWPL)
       'Re': ('H2', dict(R1, svar='stepP1prim', sdata='PRIMARY')), 'Rd': ('H2', dict(R1, svar='stepP1prim', sdata='PRIMARY', win='box')),
       'Rc': ('H2', dict(R1, svar='stepP1prim', sdata='PRIMARY', win='box', rvar='C6')), 'Rb': ('H2', dict(R1, svar='kVP', sdata='PRIMARY', win='box', rvar='C6'))}
MAIN = ('AWPL_H0', 'AWPL_H1', 'AWPL')
jobs = []
for m in (2.3, None, 1.8, 0.0):
    for r in A.RUNS:
        for c in (CFG if m in (2.3, None) else MAIN):
            if r not in A.BOX and c in ('Fd', 'Rd'): continue   # 짧은 주행은 박스 = P8 구간이라 Fc, Re와 같다
            jobs.append((m, r, c))
for c in CFG:   # Loop: 원고 참값만, 구간 단계 없음
    if c not in ('Fd', 'Rd'): jobs.append((None, 'Loop', c))
if '--man-rev' in sys.argv: jobs = [j for j in jobs if j[0] is None][::-1]   # 두 번째 작업자: 원고 참값만 역순
for m, r, c in jobs:
    o = A.P/'runs'/('man' if m is None else str(m))/f'{r}__{c}.npz'
    if o.exists(): continue
    o.parent.mkdir(parents=True, exist_ok=True); arm, kw = CFG[c]
    if r == 'Loop' and kw['win'] == 'p8': kw = dict(kw, win='box')
    t = time.time(); z = A.run(c, r, m, arm, **kw); np.savez(o.with_suffix('.tmp.npz'), **z); o.with_suffix('.tmp.npz').replace(o)
    print(f'{m} {r} {c} {np.median(z["seed_rmse"]):.3f} {time.time()-t:.0f}s', flush=True)
# P8 P1을 원고 참값으로 P8 커널에서 (P8 run_main과 같은 replay)
fw = A.fw()
for r in A.RUNS:
    o = A.P/'runs/man'/f'{r}__P8_P1.npz'
    if o.exists(): continue
    D_ = cm.load(r, None); tr, rec = cm.replay(fw, D_, 'H2'); g = cm.gt(D_[2], tr['t'])
    h = np.degrees(cm.wrap(tr['state'][:, :, 2]-g[:, 2][:, None])); p = 100*np.hypot(tr['state'][:, :, 0]-g[:, 0][:, None], tr['state'][:, :, 1]-g[:, 1][:, None])
    np.savez(o, t=tr['t'], h=h, p=p, seed_rmse=np.sqrt((h**2).mean(0)), win=np.array(D_[3])); print('man', r, 'P8_P1', f'{np.median(np.sqrt((h**2).mean(0))):.3f}', flush=True)
print('DONE')
