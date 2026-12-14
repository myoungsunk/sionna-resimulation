import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('/home/user/work/r30w/r9/sub.py').read())
import load
P22=positions(True); dxs=np.array([ST.set_index('station').loc[m,'dx'].mean() for m in P22])
def pick(vals): return [P22[int(np.argmin(np.abs(dxs-v)))] for v in vals]
DES={'S26':positions(False),
 'Z13':pick([-3.0,-2.41,-1.82,-1.2,-0.6,-0.29,0,0.3,0.62,1.23,1.81,2.43,3.05]),
 'Z11':pick([-3.0,-1.82,-1.2,-0.6,-0.29,0,0.3,0.62,1.23,1.81,3.05]),
 'Z9':pick([-3.0,-1.82,-1.2,-0.6,0,0.62,1.23,1.81,3.05])}
def kappa_sub(STs):
    rows=[]
    for i,r in STs.iterrows():
        Mi=Model(STs.drop(i).reset_index(drop=True),'M5')
        tt=T[(T.new_name.isin(r.members))&np.isfinite(T.s)].sort_values(['new_name','rf_dir','txn'])
        tt=tt.assign(e=tt.s.values-Mi.hs(tt.dx.values+AXd,np.deg2rad(tt.psi_deg.values))[0])
        for _,g in tt.groupby(['new_name','rf_dir']):
            e=g.e.values; rows+=list(zip(e[:-1],e[1:]))
    A=np.array(rows); rho=np.corrcoef(A[:,0],A[:,1])[0,1]; return (1+rho)/(1-rho),rho
SUB={}
for k,m in DES.items():
    STs=make_ST(m); z4,rr=loso_sub(STs,'M4'); z5,_=loso_sub(STs,'M5'); ka,rho=kappa_sub(STs)
    SUB[k]=(STs,{'M4':z4,'M5':z5},rr,ka)
    print(k,len(STs),'Rss M4',np.sqrt(z4).round(3),'M5',np.sqrt(z5).round(3),'Rrr',np.sqrt(rr).round(3),'b',Model4(STs,'M4','elev').c.round(4),'kappa %.3f rho %.4f'%(ka,rho),flush=True)
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
z26=SUB['S26'][1]; rows=[]
for sk,(STs,zs,rr,ka) in SUB.items():
    jobs=[('H1','M4','-'),('H2','M4','sub')]
    for arm,mk,rc in jobs:
        if sk=='S26' and rc=='S26': continue
        rss=zs[mk] if rc in('sub','-') else z26[mk]
        per,ex,tr=run_ekf2(U,X,Tr,Model4(STs,mk,'elev'),arm,t0,t1,rss=rss,rrr=rr,dyf=np.ones(3),variant='A',kappa_s=ka)
        rows.append(dict(run=run,set=sk,n_st=len(STs),arm=arm,model=mk if arm=='H2' else '-',rss_src=rc,kappa_s=ka,
            head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),
            mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),nis_s=ex['nis_s'],nis_r=ex['nis_r'],rej_s=ex['rej_s'],xy_p95_cm=np.nan))
        q=rows[-1]; print(run,sk,arm,q['model'],rc,'%.3f deg %.2f cm mirror %d'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds']),flush=True)
    pd.DataFrame(rows).round(4).to_csv(f'/home/user/work/r30_work/out/ekf_z2_{run}.csv',index=False)
