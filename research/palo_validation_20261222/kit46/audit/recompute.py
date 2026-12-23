"""Offline audit of b681987 stage3, from archived seed tables. Independent of upstream EKF.
python recompute.py <path to research/palo_validation_20261222> <new output directory>
"""
from pathlib import Path
import sys, hashlib, itertools
import numpy as np, pandas as pd
from scipy.stats import spearmanr,binomtest
base=Path(sys.argv[1]); src=base/'stage3'/'out'; dest=Path(sys.argv[2]); dest.mkdir(parents=True,exist_ok=True)
def emit(x,n): x.to_csv(dest/(n+'.csv'),index=False,float_format='%.10g')
files=[]
for line in (src/'sha256.txt').read_text().splitlines():
    h,p=line.split(' *'); b=(src.parent/p).read_bytes(); lf=b.replace(b'\r\n',b'\n')
    how=next((m for m,c in [('exact',b),('LF',lf),('CRLF',lf.replace(b'\n',b'\r\n'))] if hashlib.sha256(c).hexdigest()==h),'different')
    files.append([p,how,h])
emit(pd.DataFrame(files,columns=['path','match','expected_sha256']),'S3_manifest')
assert 'different' not in [m for _,m,_ in files]
print('Stage3 manifest',pd.Series([m for _,m,_ in files]).value_counts().to_dict())
T=[0,17.5,20,22.5,25,27.5,45,-17.5,-20,-22.5,-25,-27.5,-45]
R=['Loop','Zigzag','B']; key=['route','model','noise']; group=key+['tag']; models=['Ma','Mb']; noises=['N1','N2']
def read(n):return pd.read_csv(src/(n+'.csv'))
# Confirm full expected factor grid, unique keys and the exact seed set for every job.
def load(lane):
    d=read('seeds_'+lane); keys=['route','arm','model','noise','tag','rot','zeta','nseed']
    ns=20261222; jobs=set()
    for r in R:
        for rot in ([5,-5,15,-15,30,-30,180] if lane=='f4' else [0]):
            if lane in ['f2','f4']:
                for a in ['H0','H1']:jobs.add((r,a,'-','-',0,rot,0,ns))
            if lane=='f2':
                for n in noises:jobs.add((r,'H2','M0',n,0,rot,0,ns))
            jobs.update(itertools.product([r],['H2'],models if lane!='mbfree' else ['Mb_free'],['N1'] if lane=='nseed' else noises,T,[rot],[-2,-1,-.5,.5,1,2] if lane=='f5' else [0],range(ns+1,ns+11) if lane=='nseed' else [ns]))
    assert not d.duplicated(keys+['seed']).any()
    assert set(d.seed)==set(range(10,30)) and len(d)==20*len(jobs)
    assert set(map(tuple,d[keys].values))==jobs
    assert d.error.isna().all() and not d.nonfinite.any()
    assert np.isfinite(d[['L','pos_p95','work_p95','out2sig','nees','L60','fail_longest_s']]).all().all()
    print(lane,len(d),'rows /',len(jobs),'jobs, complete, finite')
    return d
a=load('f2'); f4=load('f4'); f5=load('f5'); extra=load('nseed'); free=load('mbfree')
def check(a,b,keys,cols):
    aa=a.set_index(keys).sort_index(); bb=b.set_index(keys).sort_index()
    assert not aa.index.duplicated().any() and aa.index.equals(bb.index)
    for c in cols:
        np.testing.assert_allclose(aa[c],bb[c],rtol=7e-6,atol=2e-8,equal_nan=True,err_msg=c)
def summary(d):
    stats={x:'median' for x in ['L','pos_p95','work_p95','L60','fail_longest_s']}
    stats.update({x:'mean' for x in ['nis_r','nis_s','out2sig','nees','rej_r','rej_s']+[x for x in d if x.startswith('bias_')]})
    stats.update({x:'sum' for x in ['n_rot','n_big','mirror','nonfinite']})
    s=d.groupby(group+['arm']).agg(stats).reset_index()
    s['rot_pct_of_big']=s.n_rot/s.n_big.replace(0,np.nan)*100
    return s
s=summary(a); sc=read('summary_f2')
check(s,sc,group+['arm'],sc.columns[5:]);print('Verified all summary_f2 numeric columns')
emit(s,'S3_F2_recalculated')
base0=s.query("arm!='H2' or (model=='M0' and noise=='N2')")
print(base0[['route','arm','L','pos_p95','work_p95','out2sig','nees']].round(4).to_string(index=False))
draw=np.random.default_rng(20261222).integers(0,20,(10000,20))
def compare(d):
    rows=[]
    for keys,g in d.query("arm=='H2' and model!='M0'").groupby(key+['nseed']):
        x=g.set_index(['tag','seed']).sort_index()
        b=x.loc[0]
        for t in T[1:]:
            y=x.loc[t]; diff=(b.L-y.L).to_numpy(); k=(diff>0).sum(); n=(diff!=0).sum()
            D=b.L.median()-y.L.median(); lo,hi=np.percentile(np.median(diff[draw],axis=1),[2.5,97.5])
            pos=y.pos_p95.median()/b.pos_p95.median(); out=100*(y.out2sig-b.out2sig).mean()
            risk=pos>1.1 or out>5
            vv='구별 안 됨'
            if D<=-.5 and hi<0:vv='손실'
            if D>=.5 and lo>0:vv='구별 안 됨(보조 악화)' if risk else '개선'
            rows.append(dict(zip(key+['nseed'],keys),tag=t,L2=b.L.median(),L3=y.L.median(),D=D,pair_med=np.median(diff),lo=lo,hi=hi,n_better=k,sign_p=binomtest(k,n).pvalue if n else 1.,pos_ratio=pos,d_out2=out,verdict=vv,risk_point=risk,task_ratio=y.work_p95.median()/b.work_p95.median(),task_delta_m=y.work_p95.median()-b.work_p95.median(),delta_longest_s=y.fail_longest_s.median()-b.fail_longest_s.median()))
    return pd.DataFrame(rows)
def aggregate(c):
    cols=['tag','model','noise','nseed']
    g=c.groupby(cols)
    result=g.agg(loss=('verdict',lambda v:(v=='손실').sum()),gain=('verdict',lambda v:(v=='개선').sum()),risks=('risk_point','sum'),worst_pos_ratio=('pos_ratio','max'),worst_out2pp=('d_out2','max')).reset_index()
    result['original']=np.select([result.loss>0,result.gain>0],['경로 의존','유지 권고'],'근거 없음')
    result['screened']=(result.original=='유지 권고')&(result.risks==0)
    return result
for tab,ds,k in [('verdict_by_route',a,group),('summary_nseed',extra,group+['nseed']),('summary_mbfree',free,group)]:
    c=compare(ds); target=read(tab)
    check(c,target,k,['L2','L3','D','pair_med','lo','hi','n_better','sign_p','pos_ratio','d_out2'])
    check(c,target,k+['verdict'],['D'])
    print(tab, len(c),'all decisions matched')
    if tab=='verdict_by_route': C=c
    else: emit(aggregate(c),tab+'_screen')
V=aggregate(C)
vo=pd.read_csv(src/'verdict_overall.csv',header=[0,1],index_col=0)
assert vo.size==len(V) and all(vo.loc[t.tag,(t.model,t.noise)]==t.original for t in V.itertuples())
print('All',len(V),'overall decisions match. Original vs retrospective point veto.')
print(V.groupby(['model','noise']).agg(old=('original',lambda x:(x=='유지 권고').sum()),veto=('screened','sum')))
print(V.query('screened')[['model','noise','tag']].to_string(index=False))
print(C.verdict.value_counts());print(C.loc[C.tag.isin([22.5,-22.5,45]),['route','model','noise','tag','D','pos_ratio','task_ratio','d_out2','verdict']].round(3).to_string(index=False))
emit(C,'S3_route_audit');emit(V,'S3_angle_audit')
M=pd.read_csv(base/'stage2/post/out/all/metrics.csv'); M=M[M.proc=='direct'].set_index(['route','tag_deg']).Jdir_mean
corr=[]
for (r,m,n),d in s[s.model.isin(models)].groupby(key):
    v=d.set_index('tag').L.loc[T]; j=M.loc[r].loc[T]
    rho,p=spearmanr(j,v[0]-v)
    corr.append([r,m,n,rho,p,int(((j>j[0])&(v>=v[0])).sum()),int((j>j[0]).sum())])
U=pd.DataFrame(corr,columns=key+['spearman_J_D','p','up_no_gain','up'])
assert (U.set_index(key).spearman_J_D-read('info_vs_loss').set_index(key).spearman_J_D).abs().max()<.00006
emit(U,'S3_F3');print('J increased, L not better / J increased',U[['up_no_gain','up']].sum().to_list())
q=f4.groupby(group+['arm','rot']).agg(recovered_pct=('recovered',lambda x:100*x.mean()),t_rec_med=('t_rec_s','median'),fail_total_s=('fail_total_s','median'),fail_longest_s=('fail_longest_s','median'),err60=('abs_err_60s','median'),L=('L','median')).reset_index()
check(q,read('summary_f4'),group+['arm','rot'],q.columns[6:]); print('F4 verified',len(q))
print(f4[f4.rot.abs().isin([15,30,180])].groupby(['arm',f4.rot.abs()]).recovered.agg(['sum','size']))
z=f5.groupby(group+['zeta']).L.median().to_frame().join(s[s.model.isin(models)].set_index(group).L.rename('zero'));z['dL']=z.L-z.zero;z=z.reset_index()
check(z,read('summary_f5'),group+['zeta'],['dL','L']);print('F5 verified',len(z))
z['mag']=z.zeta.abs(); worst=z.groupby(group+['mag']).dL.max().reset_index()
print(worst.groupby('mag').dL.agg(['min','median','max']));print('raw +/-1',z[z.mag==1].dL.agg(['min','max']));print('worst 1deg >0.5',(worst[worst.mag==1].dL>.5).sum())
emit(worst,'S3_F5_worse_sign')
print('done')
