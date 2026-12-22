import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
import sys, time, json, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
from c_lib import *
T=P4+'/server_trace'; POSE=pd.read_csv(T+'/DYNAMIC_8RUNS_POSES.csv'); PSI=np.arange(24)*15.0; A=M.V4_ANCHOR
def chunk(ids):
    bk=bank(); P=[]; S=[]; MISS=[]
    for i in ids:
        r=POSE.iloc[i]; t=load(T+f'/rt1/trace/position_{i:05}.npz'); xy=(r.x_map_m,r.y_map_m); rows,i0=describe(t,xy,A)
        y=r.yaw_deg; h=synth(bk,t,np.r_[PSI,[y,y-1,y+1]]); n=24
        rho=np.sqrt((abs(h[:,:n])**2).sum((1,2,3))/(abs(h[i0,:n])**2).sum())
        # reflection point from the stored departure angles (single wall reflections), to test the 'near the diagonal' statement
        for a,rr in zip(rows,rho):
            a.update(pos=i,rho=rr)
            if a['label'] in('left','right'):
                d=dirv(t['ang'][0,a['i']],t['ang'][1,a['i']]); ax,c=plane(a['seq'][1:]); s=(c-A[ax])/d[ax]; q=A+s*d; a['rpa_x'],a['rpa_z']=q[0],q[2]
        P+=[a for a in rows if a['label']!='direct']
        g=groups_s(h[:,n:],rows,i0); S.append(dict(pos=i,a_L4=(g['direct'][2]-g['direct'][1])/np.deg2rad(2))|{k:v[0] for k,v in g.items()})
        have={a['seq'][1:] for a in rows if a['label'] in('floor','ceiling','left','right','rear','curtain')}
        for o,(mg,rp) in expected_single(xy,A).items():
            if o not in have: MISS.append(dict(pos=i,x=xy[0],y=xy[1],obj=o,margin=mg,rpx=rp[0],rpy=rp[1],rpz=rp[2],seqs='|'.join(a['seq'] for a in rows if ('R'+o) in a['seq'].split('>') and a['label']=='transmitted')))
    return P,S,MISS
if __name__=='__main__':
    t0=time.time(); n=int(sys.argv[1]) if len(sys.argv)>1 else len(POSE); ids=np.arange(len(POSE)) if n>=len(POSE) else np.linspace(0,len(POSE)-1,n).astype(int)
    man=json.load(open(T+'/rt1/RUN_MANIFEST.json'))['receipts']; xy=np.array([[a['x_m'],a['y_m']] for a in man[:len(POSE)]]); print('manifest xy vs POSES max',abs(xy-POSE[['x_map_m','y_map_m']].to_numpy()).max(), {a['dataset'] for a in man[:len(POSE)]}, {a['fallback'] for a in man})
    out=[[],[],[]]
    with ProcessPoolExecutor(10) as ex:
        for res in ex.map(chunk,np.array_split(ids,max(10,len(ids)//50))):
            for o,a in zip(out,res): o+=a
    tag='' if n>=len(POSE) else '_sub'
    pd.DataFrame(out[0]).to_csv(f'c_traj_paths{tag}.csv.gz',index=False); pd.DataFrame(out[1]).to_csv(f'c_traj_s{tag}.csv',index=False); pd.DataFrame(out[2]).to_csv(f'c_traj_miss{tag}.csv',index=False)
    print('done',len(out[1]),round(time.time()-t0),'s')
