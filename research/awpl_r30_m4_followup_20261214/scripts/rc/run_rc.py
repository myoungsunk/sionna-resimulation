import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
C=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
Sx=pd.read_csv(f'/home/user/work/r30w/rc/s_{run.replace("_rf","")}.csv').set_index('txn')
rows=[]
def go(arm,mk,cal,Xc,STc,zs,ka):
    per,ex,tr=run_ekf2(U,Xc,Tr,Model4(STc,mk,'elev'),arm,t0,t1,rss=zs,rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=ka)
    rows.append(dict(run=run,cal=cal,arm=arm,model=mk if arm=='H2' else '-',kappa_s=ka,n_s=int(np.isfinite(Xc.s).sum()),
        head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),xy_rmse_cm=100*per.xy_rmse.median(),
        mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),nis_s=ex['nis_s'],nis_r=ex['nis_r'],rej_s=ex['rej_s']))
    q=rows[-1]; print(run,cal,arm,q['model'],'%.3f deg %.2f cm mirror %d nees %.1f'%(q['head_rmse_deg'],q['xy_rmse_cm'],q['mirror_seeds'],q['nees3']),flush=True)
    pd.DataFrame(rows).round(5).to_csv(f'/home/user/work/r30w/rc/ekf_rc_{run}.csv',index=False)
o=C['CURRENT']
for arm in ('H0','H1'): go(arm,'M4','ANY',X,o['ST'],o['ZS']['M4'],o['kappa'])
for cal in ('CURRENT','PRIMARY','SENS'):
    o=C[cal]; Xc=X.copy()
    if cal!='CURRENT': Xc['s']=Sx['s_'+cal].reindex(Xc.txn.values).values
    for mk in ('M4','M5'): go('H2',mk,cal,Xc,o['ST'],o['ZS'][mk],o['kappa'])
# CURRENT on the PRIMARY transaction set, for a like-for-like check
o=C['CURRENT']; Xc=X.copy(); Xc.loc[~Sx['common'].reindex(Xc.txn.values).fillna(False).values.astype(bool),'s']=np.nan
go('H2','M4','CURRENT_common',Xc,o['ST'],o['ZS']['M4'],o['kappa'])
print('done',flush=True)
