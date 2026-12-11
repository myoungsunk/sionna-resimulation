"""Build short_routes/route_start_times.csv (RERUN_PLAN_ROUTE_START_20261211 s2.2).
R2 = start of the step after alignment (events.jsonl ROUTE_PHASE: earliest DEPARTURE/MOTION phase_started_mono of that station).
R13 B/C2 have no events.jsonl: step starts from /cmd_vel (header stamp - wall_minus_mono; steps = command blocks separated by >= 2 s of
no command; step start = first command - LEAD). Checked on the 7 short-route runs: proxy - events within 0.04 s at every R2.
EKF time = mono seconds (bag header stamp - wall_minus_mono), the same clock as events.jsonl mono."""
import os,sys,json,datetime as dt,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from r2derive import *
SR=os.environ['SR_ROOT']; BC=os.environ['BC2_ROOT']
# run: (root, plan name, date, R2 step k ("k-step end"), R1 step or None, diagnostic, plan P01, plan R2)
RUNS={'B':(BC,'R13 b_loop3','2026-12-10',5,4,False,'17:18:26.04','17:20:28.36'),
      'C2':(BC,'R13 c2_zigzag3','2026-12-10',1,None,False,'17:54:13.33',None),
      'S1_R18':(SR,'R18 s1_bs1','2026-12-11',6,None,False,'02:10:32.38','02:13:09.84'),
      'S2_R18':(SR,'R18 s2_dm1','2026-12-11',2,None,True,'02:31:56.92','02:33:15.29'),
      'A1_R19B':(SR,'R19B a1_stream','2026-12-11',3,None,False,'03:27:21.61','03:28:26.99'),
      'A2_R19B':(SR,'R19B a2_stream','2026-12-11',3,None,True,'03:51:27.64','03:52:29.62'),
      'A2_R20':(SR,'R20 a2_stream','2026-12-11',3,2,False,'04:17:09.93','04:18:14.01'),
      'C2S_R20':(SR,'R20 c2s','2026-12-11',1,None,False,'04:50:19.56',None),
      'B_SEAM055_R20':(SR,'R20 b_seam055','2026-12-11',5,None,False,'08:23:28.16','08:25:35.49')}
def mono_of(date,hms,W):
    w=dt.datetime.fromisoformat(f'{date}T{hms}+00:00').timestamp(); return w-W*1e-9
f=lambda m,W: utc(m,W).strftime('%H:%M:%S.%f')[:-4]
rows=[]
for run,(root,pn,date,k,k1,diag,pP,pR) in RUNS.items():
    W=clockfit(root,run)
    if os.path.exists(f'{root}/{run}/events.jsonl'):
        S=step_start_events(root,run); src='events.jsonl ROUTE_PHASE'
    else:
        t,v,w=cmd(root,run); t=t-W*1e-9; p01=mono_of(date,pP,W)
        st=[s for s in cmd_steps(t,v,w) if s[1]>=p01-0.5]; S={j+1:s[1]-LEAD for j,s in enumerate(st)}; src='/cmd_vel step proxy'
    P01,R2=S[1],S[k+1]; R1=S[k1+1] if k1 else np.nan
    b=json.load(open(f'{root}/{run}/RESULT.intent.json'))['body'] if os.path.exists(f'{root}/{run}/RESULT.intent.json') else {}
    rows.append(dict(run=run,plan_name=pn,date=date,p01_utc=f(P01,W),r2_utc=f(R2,W),r1_utc=(f(R1,W) if k1 else ''),r2_step_end=k,
        r2_plan_utc=pR or '',r2_minus_plan_s=(round(mono_of(date,pR,W)-R2,2) if pR else np.nan),source=src,
        p01_mono=round(P01,3),r2_mono=round(R2,3),r1_mono=(round(R1,3) if k1 else np.nan),entry_s=round(R2-P01,1),
        route_complete=b.get('route_complete',''),diagnostic=diag))
D=pd.DataFrame(rows); out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','short_routes','route_start_times.csv')
D.to_csv(out,index=False); print(D.to_string())
