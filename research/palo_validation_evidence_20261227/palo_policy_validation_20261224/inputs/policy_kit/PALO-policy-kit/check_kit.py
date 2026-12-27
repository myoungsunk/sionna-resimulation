"""Offline self-checks. Python >=3.9, NumPy >=1.24. No network, RT or field I/O."""
from pathlib import Path
import csv,tempfile,gzip
import numpy as np
import make_routes as g
from bridge import build,load_schedule
from policy_replay import require,write,check
root=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def fixture(file,archive,out):
    d=load_schedule(file);t=d['X'][:,0];tr=d['Tr']
    xyz=np.column_stack([np.interp(t,tr[:,0],tr[:,j]) for j in (1,2,3)])
    rows=[dict(txn=n,t=v,x=x,y=y,yaw=p,s=0,pA_dbm=-80,pB_dbm=-80,range_m=2.65 if n%2==0 else '',rt_filled=False) for n,v,(x,y,p) in zip(d['txn'],t,xyz)]
    csvpath=out.with_suffix('.csv')
    write(csvpath,rows); gz=out.with_suffix('.csv.gz')
    gz.write_bytes(gzip.compress(csvpath.read_bytes()))
    build(file,gz if archive else csvpath,out,archive)
    for f in out.glob('*.npz'):check(f)
    if archive:
        with np.load(out/'real_all.npz',allow_pickle=False) as real:
            np.testing.assert_allclose(real['X'],d['X'],rtol=0,atol=0,equal_nan=True)
    for name,value in [('txn',-10),('t',-2),('s',.5),('yaw',-30)]:
        wrong=out.with_suffix('.'+name);save=rows[0][name];rows[0][name]=value
        write(wrong,rows);rows[0][name]=save
        try:build(file,wrong,out,archive)
        except ValueError:continue
        raise ValueError('accepted '+name)
def main():
    for name in ['Loop','B','Zigzag']:
        p=root/'evidence'/name
        a=read(p/'by_seed.csv')
        require(len(a)==67*20,'rows')
        for r in a:
            require(int(r['s_attempt'])==sum(int(r[k]) for k in ('nis_reject','removed_after_nis','s_accept')),'s counts')
        require(len(read(p/'controls.csv'))==60 and all(int(z['max_accept_difference'])==0 for z in read(p/'controls.csv')),'controls')
    for split,n in [('dev',6),('test',24)]:
        spec=read(root/'plans'/(split+'.csv'))
        require(len(spec)==n*8,'plan size')
        for i in range(n):
            paths={f:g.build(split,i,f) for f in g.FAMS}
            for f,(tr,ds,wz) in paths.items():
                r=next(a for a in spec if a['run']==f'{split}{i:02d}_{f}')
                require(len(tr[6::6])==int(r['n_slots']) and np.isclose(tr[-1,0],float(r['seconds'])),'route mismatch')
                require(np.max(abs(wz))<=np.deg2rad(6.1)+1e-9 and ds.max()<=g.DT*.032+1e-10,'limits')
            for speed in 'FS':
                u,v=[paths['P'+x+speed] for x in ('0','45')]
                np.testing.assert_allclose(u[0][:,:3],v[0][:,:3])
                np.testing.assert_allclose(np.sort(u[2]),np.sort(v[2]))
    with tempfile.TemporaryDirectory() as td:
        for variant in ('input','toy'):
            fixture(root/'example'/(variant+'.npz'),variant=='toy',Path(td)/variant)
    print('OK | 3 replays, 240 route plans, paired pivot schedules, synthetic bridge checks')
if __name__=='__main__':main()
