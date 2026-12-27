"""Aggregate real evidence or one simulation condition. No automatic pass/fail."""
from pathlib import Path
import csv,argparse,json
import numpy as np
from policy_replay import require,write
from make_routes import FAMS
root=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig') as fh:return list(csv.DictReader(fh))
def evidence(out):
    rows=[]
    for name in ['Loop','B','Zigzag']:
        p=root/'evidence'/name; arr=read(p/'controls.csv'); pairs=read(p/'paired.csv')
        for prefix in ['shift_turn','shift_both','inside_both']:
            a=[z for z in arr if z['control'].startswith(prefix+'_')]
            q=np.array([float(z['gain_vs_control_deg']) for z in a])
            b=next(z for z in pairs if z['policy']==prefix.split('_')[1] and z['baseline']=='fixed')
            rows.append(dict(run=name,control=prefix,**b,median_gain_vs_control_deg=np.median(q),win_n=(q>0).sum(),repeat_n=len(q),max_accepted_count_gap=max(int(z['max_accept_difference']) for z in a)))
    write(out,rows)
def boot(values,split):
    """Paired resampling of case blocks, stratified by start side x nominal distance."""
    n=24 if split=='test' else 6
    a=np.asarray(values,float)
    require(a.shape==(n,) and np.isfinite(a).all(),'block values')
    if split=='dev':return a.mean(),'',''
    g=np.random.default_rng(314159)
    idx=(np.arange(6)[None,:,None]+6*g.integers(0,4,(10000,6,4))).reshape(10000,24)
    lo,hi=np.quantile(a[idx].mean(axis=1),[.025,.975])
    return a.mean(),lo,hi
def sim(folder,out,split,reps):
    n=24 if split=='test' else 6
    require(1<=reps<=20 and (split=='dev' or reps==20),'test requires 20 replicates')
    cols=['heading_gain_deg','p95_ratio','failure_change_pp','longest_change_s']
    comparisons=[('both','fixed'),('turn','fixed'),('diag','fixed'),('both','turn'),('both','diag')]
    hashes=set();result=[];q={}
    for i in range(n):
        for f in FAMS:
            targets=[]
            for r in range(reps):
                d=folder/f'{split}{i:02d}_{f}'/f'r{r:02d}'
                meta=json.loads((d/'qa.json').read_text());m=meta['meta']
                require(not meta['review'] and not any(m[k] for k in ('grid_gt_excluded','grid_stale','gyro_windows_empty')),str(d)+' review required')
                require(m['npz_sha256'] not in hashes,'duplicate input')
                hashes.add(m['npz_sha256']);a=read(d/'paired.csv');values=[]
                for x,y in comparisons:
                    match=[z for z in a if z['policy']==x and z['baseline']==y]
                    require(len(match)==1,'pair '+str(d));values.append([float(match[0][k]) for k in cols])
                targets.append(values)
            q[i,f]=np.mean(targets,axis=0)
    for group,fs in [(x,[x]) for x in FAMS]+[('fast_and_curve',['P0F','P45F','S']),('mixed',['Z','D']),('all_equal',FAMS)]:
        a=np.array([np.mean([q[i,f] for f in fs],axis=0) for i in range(n)])
        for j,(x,y) in enumerate(comparisons):
            for k,field in enumerate(cols):
                v,lo,hi=boot(a[:,j,k],split)
                result.append(dict(group=group,policy=x,baseline=y,metric=field,mean=v,lo95=lo,hi95=hi,block_n=n,rep_n=reps))
    write(out,result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('--sim',type=Path)
    p.add_argument('--split',choices=['dev','test'],default='dev');p.add_argument('--reps',type=int,default=1)
    args=p.parse_args()
    if args.sim:sim(args.sim,args.out,args.split,args.reps)
    else:evidence(args.out)
