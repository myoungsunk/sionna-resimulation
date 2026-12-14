"""Per-transaction s for CURRENT/PRIMARY/SENS from tag_raw.rfb5 (d74370a recal curves, level_recal.py mw_s logic)."""
import sys,glob,math
from pathlib import Path
import numpy as np,pandas as pd
RC='/home/user/sionna-resimulation/research/awpl_rxlevel_recal_mw_20261213'; sys.path.insert(0,RC)
from recal import fp_current,fp_recal,rfb5_results
def fp(name,f,r): return fp_current(f) if name=='CURRENT' else fp_recal(f,r,name)
def ports_of(ev):
    P={'A':[],'B':[]}
    for rx in ev.get('rx',[]):
        p=rx['type'][:1]
        if p in P and rx.get('received') and rx.get('fp_dbm') is not None: P[p].append(rx)
    return P if all(P.values()) else None
def mw_s(P,name):
    m=[]
    for g in P.values():
        f=np.array([x['fp_dbm_uncorrected'] for x in g],float)
        r=None if name=='CURRENT' else np.array([x['rx_dbm_uncorrected'] for x in g],float)
        d=fp(name,f,r); assert np.isfinite(d).all(); m.append(np.mean(10**(d/10)))
    a,b=m; return round((a-b)/(a+b),5)
BC2={'B':['/home/user/work/stage/inputs/RECOVERY_B_R13_20261211/capture/rf_stream/route_001/route_207603670/point_0001/attempt_01/tag_raw.rfb5',
          '/home/user/work/stage/inputs/RECOVERY_B_R13_20261211/capture/rf_stream/route_001.piece_0002/tag_raw.rfb5'],
     'C2':['/home/user/work/stage/inputs/C2/collection/capture/rf_stream/route_001/route_1489517081/point_0001/attempt_01/tag_raw.rfb5']}
rows=[]
for run in ['B','C2','b_loop3','b_seam055','c2a','c2orig','c2s','c2t']:
    if run in BC2: files=BC2[run]; base=f'/home/user/work/stage/inputs/ekf_export/rf_txn_{run}.csv'
    else: files=sorted(glob.glob(f'/home/user/work/r30/{run}_rf/collection/capture/rf_stream/**/tag_raw.rfb5',recursive=True)); base=f'/home/user/work/r30_root/ekf_export/rf_txn_{run}_rf.csv'
    ev={}
    for f in files:
        for e in rfb5_results(Path(f).read_bytes()): ev[e['txn']]=e
    B=pd.read_csv(base,dtype=str,keep_default_na=False)
    out=[]; d=[]; miss=[]; nel=0; cov=0
    for r in B.itertuples():
        e=ev.get(int(r.txn)); P=ports_of(e) if e else None
        cur=mw_s(P,'CURRENT') if P else None
        if r.s!='' and cur is not None: d.append(abs(cur-float(r.s)))
        elif (r.s!='')!=(cur is not None): cov+=1
        ok=r.ok.lower()=='true'; com=bool(ok and P)
        if com:
            nel+=1
            if any(x.get('rx_dbm_uncorrected') is None or not math.isfinite(x['rx_dbm_uncorrected']) for g in P.values() for x in g):
                miss.append(int(r.txn)); com=False
        rec=dict(txn=int(r.txn),s_CURRENT=cur if com else np.nan,common=com)
        for n in ('PRIMARY','SENS'): rec['s_'+n]=mw_s(P,n) if com else np.nan
        if com:
            rec['lvA']=np.mean([x['fp_dbm'] for x in P['A']]); rec['lvB']=np.mean([x['fp_dbm'] for x in P['B']])
            rec['fpuA']=np.mean([x['fp_dbm_uncorrected'] for x in P['A']]); rec['fpuB']=np.mean([x['fp_dbm_uncorrected'] for x in P['B']])
        out.append(rec)
    O=pd.DataFrame(out); O.to_csv(f'/home/user/work/r30w/rc/s_{run}.csv',index=False)
    g=dict(run=run,files=len(files),base_rows=len(B),two_port_ok=nel,missing_rx=len(miss),common=nel-len(miss),
           cur_vs_base_max=max(d) if d else np.nan,n_ge_1e6=int(sum(x>=1e-6 for x in d)),coverage_err=cov,rx_field_present=all('rx_dbm_uncorrected' in x for e in ev.values() for x in e.get('rx',[]) if x.get('received')))
    rows.append(g); print(g,flush=True)
pd.DataFrame(rows).to_csv('/home/user/work/r30w/rc/drive_gate.csv',index=False)
