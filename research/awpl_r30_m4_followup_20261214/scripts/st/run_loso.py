"""Leave-one-station-out influence on the EKF (H2 M4, today's baseline S26, DYF off). Sub-model rebuilt from the sweep only:
coefficients, zone LOSO R_ss, R_rr, range b0/b1 and kappa_s (stationary lag-1) within the 25-station set."""
import os,sys
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
exec(open('/home/user/work/r30w/r9/sub.py').read())
z=open('/home/user/work/r30w/r9/run_z.py').read(); exec(z[z.index('def kappa_sub'):z.index('SUB={}')])
import load
P26=positions(False)
SETS=[('S26',None,P26)]+[('drop',m[0],[q for q in P26 if q!=m]) for m in P26]
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); rows=[]
for kind,st,mem in SETS:
    STs=make_ST(mem); z4,rr=loso_sub(STs,'M4'); ka,rho=kappa_sub(STs)
    per,ex,tr=run_ekf2(U,X,Tr,Model4(STs,'M4','elev'),'H2',t0,t1,rss=z4,rrr=rr,dyf=np.ones(3),variant='A',kappa_s=ka)
    rows.append(dict(run=run,set=kind,dropped=st,dx=(ST.set_index('station').loc[st,'dx'] if st else np.nan),kappa_s=ka,
        rss_near=np.sqrt(z4[0]),rss_mid=np.sqrt(z4[1]),rss_far=np.sqrt(z4[2]),head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),
        xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),nis_s=ex['nis_s'],nis_r=ex['nis_r']))
    print(run,kind,st,'%.3f %.2f'%(rows[-1]['head_rmse_deg'],rows[-1]['xy_rmse_cm']),flush=True)
    pd.DataFrame(rows).round(5).to_csv(f'/home/user/work/r30w/st/loso_{run}.csv',index=False)
print('done')
