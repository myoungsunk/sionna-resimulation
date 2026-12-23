"""사후 분석(결과를 본 뒤 추가). cells.csv 만 읽는다. 표시는 바꾸지 않는다."""
import pandas as pd
from pathlib import Path
O=Path(__file__).resolve().parents[1]/'out'; C=pd.read_csv(O/'cells.csv'); Z=C[(C.zeta==0)&C.misscal]; ok=[c for c in C if c[:3]=='ok_' and c!='ok_cap']
print('0도 H2의 최장 중단(10벌 평균) / 실패율, 감도 0'); q=Z[(Z.sens==0)&(Z.gamma==45)]; print(q.pivot(index=['resid','model'],columns='route',values=['outage_h2','fail_h2','miss_h2']).round(3).to_string())
print('절대 10 s 한계를 뺀 경우: 각도별 A>=0.5이고 나머지 한계 충족 칸 수'); print((Z[ok].all(axis=1)&(Z.A>=.5)).groupby(Z.gamma).sum().to_string())
print('H2 자신의 최장 중단 평균 > 10 s 칸', int((q.outage_h2>10).sum()),'/',len(q))
W=Z.assign(loss=Z.A<=-.5,solid=(Z.A<=-.5)&~Z.buried); g=W.groupby(['gamma','resid','sens','model'])[['loss','solid']].any(); print('어느 경로든 손실인 가정 칸 / 그중 잡음에 묻히지 않은 손실이 있는 칸 (18 중)'); print(g.groupby('gamma').sum().to_string())
print('감도 0만(실질 6칸): 손실 경로'); print(W[(W.sens==0)&W.loss].groupby(['gamma','resid','model']).apply(lambda d:', '.join(f'{r}{"*" if b else ""}' for r,b in zip(d.route,d.buried)),include_groups=False).to_string(),'\n* = 잡음에 묻힘')
s=Z.pivot_table(index=['gamma','resid','model','route'],columns='sens',values='A'); print('감도 사이 A 최대 폭',(s.max(axis=1)-s.min(axis=1)).max())
print('묻힘(각도x잔차)');print(Z.pivot_table(index='gamma',columns='resid',values='buried',aggfunc='sum').to_string())
print('10벌 중 A>0 벌 수, 감도 0');print(Z[Z.sens==0].pivot(index=['gamma','resid','model'],columns='route',values='sets_A_pos').to_string())
