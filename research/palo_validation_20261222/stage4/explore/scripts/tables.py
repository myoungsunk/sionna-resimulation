"""cells.csv -> 보고서에 붙일 마크다운 표"""
import pandas as pd
from pathlib import Path
O=Path(__file__).resolve().parents[1]/'out'; C=pd.read_csv(O/'cells.csv'); Z=C[C.zeta==0]; R=['Loop','Zigzag','B']; out=[]
def tab(d,cols,fmt):
    out.append('| 잔차 | 감도 | 누락보정 | 모델 | '+' | '.join(f'{r} {c}' for r in R for c in cols)+' |'); out.append('|'+'---|'*(4+3*len(cols)))
    for k,q in d.groupby(['resid','sens','misscal','model']):
        q=q.set_index('route'); out.append(f'| {k[0]} | {int(k[1]):+d} | {"켬" if k[2] else "끔(대조)"} | {k[3]} | '+' | '.join(fmt(q.loc[r]) for r in R)+' |')
for g in (22.5,-22.5,45):
    d=Z[Z.gamma==g]; out.append(f'\n### {g:+g}°: 주 지표\n'); tab(d,['A','Dpol','실패율 차'],lambda x:f'{x.A:+.2f}{"†" if x.buried else ""} | {x.Dpol:+.2f} | {x.d_fail_pp:+.1f}')
for g in (22.5,-22.5,45):
    d=Z[Z.gamma==g]; out.append(f'\n### {g:+g}°: 보조 지표\n'); tab(d,['P95비','2σ차','중단차','H3 최장'],lambda x:f'{x.p95_ratio:.2f} | {x.d_out2_pp:+.1f} | {x.d_outage_s:+.0f} | {x.outage_h3_max:.0f}')
(O/'tables.md').write_text('\n'.join(out),encoding='utf-8')
