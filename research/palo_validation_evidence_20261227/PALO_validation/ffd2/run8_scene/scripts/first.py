"""첫 샘플에 들어올 수 있는 반사인지 지연으로 확인: 변형 장면이 바꾸는 옆벽·문 1회 반사가 직접파보다 얼마나 늦은가(ns). 샘플 간격은 1/(1028*1.95 MHz). -> out/delay.csv"""
from pathlib import Path
import numpy as np, pandas as pd
R = Path(__file__).resolve().parents[1]; T = pd.read_csv(R/'out/slots.csv.gz'); A = np.array([5.3586, .0156]); dz = 1.568; c = .299792458; O = []; x = T.dx.values; y = T.y.values+0; d0 = np.sqrt(x**2+(y-0.00988567283302538)**2+dz**2); y = y+.00571432716697462
for n, w, lo, hi in (('기둥 왼쪽 면(V0) y 0.89', .89, 4.85, 5.8), ('기둥 오른쪽 면(V0) y -0.91', -.91, 4.85, 5.8), ('이은 왼쪽 벽(V4) y 0.99', .99, 4.85, 11), ('이은 오른쪽 벽(V4) y -0.99', -.99, 4.65, 10.7), ('왼쪽 문 y 1.145', 1.145, 3.55, 4.85)):
    d = np.sqrt(x**2+(2*w-A[1]-y)**2+dz**2); s = abs(w-A[1])/(abs(w-A[1])+abs(w-y)); px = A[0]+s*x; k = (px > lo) & (px < hi); e = ((d-d0)/c)[k]; O.append(dict(면=n, 반사가_생기는_시점_비율=k.mean(), 늦음_최소_ns=e.min(), 늦음_하위5_ns=np.quantile(e, .05), 늦음_중앙_ns=np.median(e), 샘플간격_ns=1e3/(1028*1.95)))
O = pd.DataFrame(O); O.to_csv(R/'out/delay.csv', index=False, float_format='%.4g'); print(O.round(3).to_string())
