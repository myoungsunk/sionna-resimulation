# 감사 독립 재구현: 주행 yaw 정의 + 장착각(진행 방향) + 민감도
import json, numpy as np, pandas as pd
from pathlib import Path
I=Path('meas_ffd_ekf_results/phase1_inputs'); S=Path('meas_ffd_ekf_results/phase2_short_cache')
RT=Path('artifacts/F6_MEASTRAJ_RT_GITHUB_20261213/data/F6_RF_PACKAGE_MEASTRAJ_20261212')
R6=pd.read_csv('research/pol_heading_causal_20261221/P6/results/residuals.csv',low_memory=False)
rep=json.load(open(S/'short_routes_export_report.json'))
d=np.degrees; wr=lambda a:(np.asarray(a)+180)%360-180
runs=['B','C2','A1_R19B','A2_R19B','A2_R20','C2S_R20','S1_R18','S2_R18']; T={}
for r in runs:
    if r in('B','C2'):
        M=pd.read_pickle(I/f'reference_precompute/mapicp_{r}.pkl').dropna(subset=['mx']).sort_values('t')
        L=[json.loads(l) for l in open(I/f'bc2/{r}/collection/capture/lidar_estimate.jsonl') if l.strip()]
        L=[q for q in L if q.get('kind')=='scan' and q.get('error') is None and q.get('fit') is not None]
        lt=np.array([q['scan_t'] for q in L]); fx=np.array([q['fit'][0] for q in L]); fyaw=np.unwrap([q['fit'][2] for q in L])
        my=np.unwrap(M.myaw.values); df=my-np.interp(M.t,lt,fyaw); early=np.interp(M.t,lt,fx)<1.0
        delta=np.median(df[early]); 
        t=M.t.values; x=M.mx.values; y=M.my.values; ty=my-delta
        print(r,'delta(deg) recomputed',d(delta),'n_early',early.sum(),'| my-fy: early IQR',d(np.quantile(df[early],[.25,.75])),'all-run P05/P50/P95',d(np.quantile(df,[.05,.5,.95])))
        z=pd.read_csv(RT/r/'RF_MEASUREMENTS.csv')[['txn','yaw_deg']].merge(R6[R6.run==r],on='txn')
        print('   yaw_deg - P6 yaw absmax',np.abs(wr(z.yaw_deg-d(z.yaw))).max(), 'n',len(z))
    else:
        D=pd.read_csv(S/r/'truth.csv').sort_values('t'); t=D.t.values;x=D.x.values;y=D.y.values;my=np.unwrap(D.map_yaw.values);ty=np.unwrap(D.yaw.values)
        print(r,'report delta deg',d(rep['runs'][r]['reference']['delta_yaw_run_rad']),'early rows',rep['runs'][r]['reference']['early_yaw_alignment_rows'])
    o=d(ty-my); g=R6[R6.run==r]
    print('   truth-map: mean %.4f min %.6f max %.6f | P6 yaw - truth interp absmax %.2e'%(o.mean(),o.min(),o.max(),np.abs(wr(d(g.yaw-np.interp(g.t,t,ty)))).max()))
    T[r]=pd.DataFrame(dict(t=t,x=x,y=y,my=my,ty=ty))
pd.to_pickle(T,'research/pol_heading_causal_20261221/audit/P6b_scratch/T.pkl')
