"""K5 보조: 독립 블록 수가 적을 때 gain 하한의 실제 오류율. 참 이득 = min_gain(귀무 경계), 정규 블록, 명목 α/12."""
import numpy as np
from common import *
A=.05; TAIL=A/12; DR=4800; g=np.random.default_rng(20261222); rows=[]
for n in (2,3,4,5,6,8,10,15,20,30,50):
    hit=[]
    for b in range(40):                         # 배치마다 복원추출 가중치를 새로 뽑고 표 500개를 채점
        W=g.multinomial(n,np.full(n,1/n),DR)/n; X=g.standard_normal((n,500)); hit.append((np.quantile(W@X,TAIL,axis=0)>0).mean())
    p=np.mean(hit); se=np.std(hit,ddof=1)/40**.5; rows.append([n,TAIL,p,se,p/TAIL]); print(n,f'{p:.4f} ± {se:.4f}  명목의 {p/TAIL:.1f}배',flush=True)
assert abs(rows[0][2]-.25)<.02                  # n=2: 두 값이 모두 양수일 확률 1/4
wcsv(K/'SYNTHETIC_k5_smalln.csv',['n_blocks','nominal','false_gain_rate','mc_se','ratio'],rows)
