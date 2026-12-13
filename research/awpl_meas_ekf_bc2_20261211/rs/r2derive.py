"""Route-start (R2/R1) times: from events.jsonl ROUTE_PHASE when present, else from /cmd_vel."""
import json,os,sqlite3,struct,datetime as dt,numpy as np
def clockfit(root,run):
    return json.load(open(f'{root}/{run}/collection/capture/rf_stream/route_001/clock_fit.json'))['wall_minus_mono_ns']
def utc(mono,wmm):
    return dt.datetime.fromtimestamp((mono*1e9+wmm)*1e-9,dt.timezone.utc)
def step_start_events(root,run):
    """dict station_index -> earliest phase_started_mono among DEPARTURE/MOTION of that station"""
    S={}
    for l in open(f'{root}/{run}/events.jsonl'):
        e=json.loads(l)
        if e.get('event')=='ROUTE_PHASE' and e['phase'] in ('DEPARTURE','MOTION'):
            k=e['station_index']; S[k]=min(S.get(k,1e18),e['phase_started_mono'])
    return S
def _tw(b):
    sec,nsec,n=struct.unpack_from('<iII',b,4); o=16+n; o+=(-(o-4))%8
    return struct.unpack_from('<6d',b,o)
def _hs(b):
    sec,nsec=struct.unpack_from('<iI',b,4); return sec+nsec*1e-9
def cmd(root,run):
    c=sqlite3.connect(f'file:{root}/{run}/collection/rosbag/rosbag_0.db3?mode=ro',uri=True)
    tid=c.execute("select id from topics where name='/cmd_vel'").fetchone()[0]
    R=[(_hs(bytes(r[1])),_tw(bytes(r[1]))) for r in c.execute('select timestamp,data from messages where topic_id=? order by timestamp',(tid,))]
    t=np.array([x[0] for x in R]); v=np.array([x[1][0] for x in R]); w=np.array([x[1][5] for x in R])
    return t,v,w
def cmd_segments(t,v,w,gap=0.5):
    """motion blocks: contiguous nonzero commands (gap<0.5 s); kind = 'd' if any |v|>1e-4 else 't'"""
    act=(np.abs(v)>1e-4)|(np.abs(w)>1e-4); ta=t[act]; va=v[act]
    if not len(ta): return []
    br=np.where(np.diff(ta)>gap)[0]; s=np.r_[0,br+1]; e=np.r_[br,len(ta)-1]
    return [(('d' if np.any(np.abs(va[a:b+1])>1e-4) else 't'),ta[a],ta[b]) for a,b in zip(s,e)]
def cmd_steps(t,v,w,gap=2.0):
    """steps from commands: blocks separated by >=gap s of no command; kind d if any linear command"""
    return cmd_segments(t,v,w,gap=gap)
LEAD=0.09  # median (first nonzero command of a step) - (step start, events.jsonl), 72 steps on 7 short-route runs
