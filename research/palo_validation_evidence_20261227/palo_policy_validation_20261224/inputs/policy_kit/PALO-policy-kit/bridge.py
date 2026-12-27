"""Convert one Stage 4A gen.py CSV or holdout CSV.GZ to a validated C6 replay input.
Align by transaction and check time, coordinates and s. Never pair by row position alone.
"""
from pathlib import Path
import csv,gzip,argparse,json
import numpy as np
from policy_replay import require,sha
def load_schedule(file):
    with np.load(file,allow_pickle=False) as z:
        d={k:z[k] for k in ['U','Tr','win','txn','X']}
    x=d['X']; mask=(x[:,0]>=d['win'][0])&(x[:,0]<=d['win'][1]); x=x[mask]
    ids=d['txn'][mask]
    require(len(x)>1 and np.all(ids==np.floor(ids)) and np.all(np.diff(ids)>0) and np.all(np.diff(x[:,0])>0),'txn order')
    ids=ids.astype(np.int64);require(ids[-1]-ids[0]<max(100*len(x),1000),'txn span')
    n=np.arange(ids[0],ids[-1]+1)
    z=np.full((len(n),3),np.nan); z[:,0]=np.interp(n,ids,x[:,0]); z[ids-ids[0],1:]=x[:,1:]
    d.update(txn=n,X=z)
    return d
def build(inp,obs,out,archive=False):
    d=load_schedule(inp)
    opener=gzip.open if obs.suffix=='.gz' else open
    with opener(obs,'rt',encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    z=d['X']; n=d['txn'];ref=d['Tr']
    def col(field):
        v=np.array([float(row[field] or 'nan') for row in rows])
        require(not np.isinf(v).any(),field);return v
    require(np.array_equal(col('txn'),n),'unexpected txn set or order')
    err=abs(col('t')-z[:,0])
    require(err.max()<=1e-4,'time differs by more than 0.1 ms')
    for k,name in enumerate(('x','y','yaw'),1):
        require(np.max(abs(col(name)-np.interp(z[:,0],ref[:,0],ref[:,k])))<1e-5,'pose mismatch '+name)
    pa,pb=col('pA_dbm'),col('pB_dbm')
    a=10**(pa/10);b=10**(pb/10)
    s,r=col('s'),col('range_m')
    valid=np.isfinite(s)
    require(valid.any() and np.array_equal(valid,np.isfinite(pa)&np.isfinite(pb)),'bad port mask')
    require(np.all(abs(s[valid])<=1) and np.all((a[valid]+b[valid])>0),'invalid s or total power')
    gap=np.max(abs((a[valid]-b[valid])/(a[valid]+b[valid])-s[valid]))
    require(gap<5e-6,'s differs from port powers')
    require(np.all(~np.isfinite(r[n%2==1])),'unexpected odd range')
    filled=sum(str(v['rt_filled']).lower() not in ('false','0','0.0') for v in rows)
    if not archive:
        require(not np.isfinite(z[:,1:]).any() and filled==0,'use empty template with no filled RT')
    else:require(np.isfinite(z[:,1]).any() and np.isfinite(z[:,2]).any(),'no recorded observations')
    variants={'syn':(s,r)}
    if archive:variants.update(real_s=(z[:,1],r),real_range=(s,z[:,2]),real_all=(z[:,1],z[:,2]))
    out.mkdir(parents=True,exist_ok=False)
    for name,(sv,rv) in variants.items():
        # Keep serialized timestamps for old C6-G5 parity, full precision for new synchronized runs.
        tt=col('t') if archive else z[:,0]
        np.savez_compressed(out/(name+'.npz'),**{**d,'X':np.c_[tt,sv,rv]})
    stamp=dict(input_sha256=sha(inp),obs_sha256=sha(obs),max_dt_s=float(err.max()),max_s_diff=float(gap),n_filled=filled,n_slots=len(n),files=list(variants))
    (out/'bridge.json').write_text(json.dumps(stamp,indent=2))
    print(out,stamp)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path);p.add_argument('observations',type=Path);p.add_argument('output',type=Path);p.add_argument('--archive',action='store_true')
    a=p.parse_args();build(a.input,a.observations,a.output,a.archive)
