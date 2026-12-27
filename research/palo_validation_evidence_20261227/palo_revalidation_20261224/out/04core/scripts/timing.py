"""journal-based acquisition order, machine time, same-angle retries per sweep -> sweep_timing_journal.csv (no addresses copied)"""
import json,sys,glob,re,pandas as pd
J,OUT=sys.argv[1:3]; R=[]
for f in glob.glob(J+'/campaign*/P*/F6_execute_E1/collection/capture/run_journal.jsonl'):
    f=f.replace('\\','/'); sid='R5/'+'/'.join(f.split('/')[-6:-4]); E=[json.loads(l) for l in open(f,encoding='utf-8') if l.strip()]; w=[e['wall_ns'] for e in E if 'wall_ns' in e]
    try: q=json.load(open(f.replace('run_journal.jsonl','mode6_rf/summary.json'),encoding='utf-8')); rt=len(q.get('same_angle_retries') or [])
    except FileNotFoundError: rt=None
    R.append(dict(sweep_id=sid,start_utc=pd.to_datetime(min(w)),end_utc=pd.to_datetime(max(w)),machine_min=(max(w)-min(w))/6e10,same_angle_retries=rt,n_station_complete=sum(e.get('event')=='ROUTE_STATION_COMPLETE' for e in E)))
D=pd.DataFrame(R).sort_values('start_utc'); D.to_csv(OUT,index=False); print(D.to_string())
