import numpy as np
from pathlib import Path
D = Path('research/pol_heading_causal_20261221/P8/runs/main'); RUNS = ['B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']
g = lambda m, r, a: np.load(D/f'{m}/{r}__{a}.npz')
print('== 잔차를 헤딩 오프셋 하나로 설명: e_s ~ a(GT 근처)*delta. a는 UNB 실행의 seed 평균 기울기')
for r in RUNS:
    z = g(2.3, r, 'UNB'); a = np.nanmean(z['u_a'].astype(float), 1); e = z['es']; ok = np.isfinite(a) & np.isfinite(e); a, e = a[ok], e[ok]; d = (a@e)/(a@a); p = g(2.3, r, 'P1')['head'].astype(float)
    h = np.where(np.abs(a) > .5, e/a, np.nan)
    print(f"{r}: delta {np.degrees(d):+.1f} deg, 설명 분산 {1-np.sum((e-a*d)**2)/np.sum(e**2):.2f}, mean e_s {e.mean():+.3f} rms {np.sqrt((e**2).mean()):.3f}, corr(e_s,a) {np.corrcoef(e, a)[0,1]:+.2f}, |a|>0.5 에서 e_s/a 중앙값 {np.degrees(np.nanmedian(h)):+.1f} deg, P1 bias {p.mean():+.1f} 후반 절반 bias {p[len(p)//2:].mean():+.1f}")
print('== P1 초기 구간: m 2.3 대 1.8 차이가 큰 seed와 시각')
for r in ('B', 'S1_R18', 'S2_R18'):
    a, b = g(2.3, r, 'P1'), g(1.8, r, 'P1'); t = a['t']-a['t'][0]; d = np.abs(b['head'].astype(float)-a['head']); k = t < 40
    print(r, 'seed별 max|차| (t<40s):', np.round(d[k].max(0), 1), '| t>=40s:', np.round(d[~k].max(), 2), '| seed11 오차 2.3:', np.round(a['head'][k][::max(1, k.sum()//8), 11], 1), '1.8:', np.round(b['head'][k][::max(1, k.sum()//8), 11], 1))
print('== B1: seed별 run 끝 오차 (m 2.3 / 1.8 / 0)')
for r in ('B', 'S1_R18', 'A1_R19B'):
    for m in (2.3, 1.8, 0.0): h = g(m, r, 'B1')['head'].astype(float); print(r, m, 'end', np.round(h[-1], 0), 'diverged(>30deg 10%)', int(((np.abs(h) > 30).mean(0) > .1).sum()))
# 초기 30초 제외 시 결론
print('== 초기 30초 제외 RMSE: B1, P1, UNB (m 2.3)')
for r in RUNS:
    o = []
    for a in ('B0', 'B1', 'P1', 'SEP', 'UNB'): z = g(2.3, r, a); t = z['t']-z['t'][0]; o.append(f"{a} {np.sqrt((z['head'][t >= 30].astype(float)**2).mean()):.1f}")
    print(r, ' '.join(o))
