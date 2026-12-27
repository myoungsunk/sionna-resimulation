"""route_start_times rows for the R30 runs, with the fd350ad r2derive functions (events.jsonl ROUTE_PHASE).
k = R2 step end (R2 = start of step k+1). Precedent k from RERUN_PLAN 2.2 where the route matches; new C2 variants: body start."""
import os,sys,json,numpy as np,pandas as pd
sys.path.insert(0,'D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30/rs'); from r2derive import clockfit,utc,step_start_events
root='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/r30_root'
# run: (plan_name, R2 step end k, R1/alt step end or None, route_complete (README), note)
RUNS={'b_seam055_rf':('R30 b_seam055',5,None,True,'precedent B_SEAM055_R20 k=5'),
      'b_loop3_rf':('R30 b_loop3',5,4,False,'precedent R13 b_loop3 k=5, R1 k=4'),
      'c2s_rf':('R30 c2s',1,None,True,'precedent C2S_R20 k=1 (first rotation end)'),
      'c2orig_rf':('R30 c2_zigzag (orig)',1,None,False,'precedent R13 c2_zigzag3 k=1'),
      'c2a_rf':('R30 c2a',3,1,True,'new route: R2 = zigzag body start (k=3); alt = first rotation end (k=1) in r1 slot'),
      'c2t_rf':('R30 c2t',4,2,False,'new route: R2 = zigzag body start (k=4); alt = first rotation end (k=2) in r1 slot')}
f=lambda m,W: utc(m,W).strftime('%H:%M:%S.%f')[:-4]
rows=[]
for run,(pn,k,k1,rc,note) in RUNS.items():
    W=clockfit(root,run); S=step_start_events(root,run); P01,R2=S[1],S[k+1]; R1=S[k1+1] if k1 else np.nan
    rows.append(dict(run=run,plan_name=pn,date='2026-12-13',p01_utc=f(P01,W),r2_utc=f(R2,W),r1_utc=(f(R1,W) if k1 else ''),r2_step_end=k,
        r2_plan_utc='',r2_minus_plan_s=np.nan,source='events.jsonl ROUTE_PHASE',p01_mono=round(P01,3),r2_mono=round(R2,3),
        r1_mono=(round(R1,3) if k1 else np.nan),entry_s=round(R2-P01,1),route_complete=rc,diagnostic=False,note=note))
D=pd.DataFrame(rows); D.to_csv('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30/short_routes/route_start_times.csv',index=False); print(D.drop(columns='note').to_string())
