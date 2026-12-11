import json, numpy as np, pandas as pd, sqlite3, struct, os, sys
ROOT=os.environ.get('BC2_ROOT','../../data/b_c2_r13_20261211')
sys.path.insert(0, ROOT+'/ekf_export')
def jl(p): return [json.loads(l) for l in open(p) if l.strip()]
def wmm(run):
    c=json.load(open(f'{ROOT}/{run}/collection/capture/rf_stream/route_001/clock_fit.json'))
    return c['wall_minus_mono_ns']
def lidar(run):
    L=[r for r in jl(f'{ROOT}/{run}/collection/capture/lidar_estimate.jsonl') if r.get('kind')=='scan']
    rows=[]
    for r in L:
        f=r.get('fit'); inf=r.get('information') or [np.nan]*3
        rows.append(dict(t=r['scan_t'],seq=r['seq'],win=r.get('window'),ok=r.get('error') is None and f is not None,
            fx=f[0] if f else np.nan,fy=f[1] if f else np.nan,fyaw=f[2] if f else np.nan,
            ox=r['raw_odom'][0],oy=r['raw_odom'][1],oyaw=r['raw_odom'][2],
            hxx=inf[0],hxy=inf[1],hyy=inf[2],chain_rej=r.get('chain_rejected',False),slow=r.get('slow')))
    return pd.DataFrame(rows)
def rfodom(run, recovery=False):
    p=f'{ROOT}/RECOVERY_B_R13_20261211/capture/rf_odom.jsonl' if recovery else f'{ROOT}/{run}/collection/capture/rf_odom.jsonl'
    R=jl(p)
    return pd.DataFrame(dict(t=[r['source_mono'] for r in R],
        rx=[r['raw_odom'][0] for r in R],ry=[r['raw_odom'][1] for r in R],ryaw=[r['raw_odom'][2] for r in R],
        cx=[r['corrected_odom'][0] for r in R],cy=[r['corrected_odom'][1] for r in R],cyaw=[r['corrected_odom'][2] for r in R],
        ctype=[r.get('correction') for r in R]))
def txn(run):
    d=pd.read_csv(f'{ROOT}/ekf_export/rf_txn_{run}.csv'); d['t']=d.t_begin_mono_ns*1e-9; return d
def bag(run, topic):
    import bagread
    db=f'{ROOT}/{run}/collection/rosbag/rosbag_0.db3'
    c=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
    tid,=c.execute('select id from topics where name=?',(topic,)).fetchone()
    fn={'/imu':bagread.imu,'/odom':bagread.odom}[topic]
    return [fn(bytes(d)) for ts,d in c.execute('select timestamp,data from messages where topic_id=? order by timestamp',(tid,))]
def scans(run):
    db=f'{ROOT}/{run}/collection/rosbag/rosbag_0.db3'
    c=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
    tid,=c.execute("select id from topics where name='/scan'").fetchone()
    out=[]
    for (d,) in c.execute('select data from messages where topic_id=? order by timestamp',(tid,)):
        b=bytes(d); sec,nsec,n=struct.unpack_from('<iII',b,4); o=16+n; o=4+(-(o-4)%4)+(o-4)
        amin,amax,ainc,tinc,st,rmin,rmax=struct.unpack_from('<7f',b,o); o+=28
        m,=struct.unpack_from('<I',b,o); o+=4
        r=np.frombuffer(b[o:o+4*m],dtype='<f4').astype(float)
        out.append((sec*10**9+nsec, amin, ainc, r))
    return out
LASER_X=-0.064
