"""Leave-one-station-out influence, PRIMARY calibration (sweep s, per-txn s, sigma_p, M5 e-terms from PRIMARY; drive s = s_PRIMARY).
Same as r30w/st/run_loso.py otherwise: H2 M4 elev, DYF off, kappa_s and zone R_ss rebuilt within each 25-station set."""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
sc=open('/home/user/work/r30w/rc/sweep_cal.py').read(); exec(sc[sc.index('RC='):sc.index('def build')])
CAL=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))['PRIMARY']
# swap the sweep tables to PRIMARY
ST=CAL['ST'].copy(); SIG_SP=float(CAL['sigp'])
S=S.copy(); S['s_meas']=PTS['s_PRIMARY'].values; S=S[np.isfinite(S.s_meas)].reset_index(drop=True)
tq=txn_s('PRIMARY'); T=T.drop(columns=['s']).merge(tq,on=['new_name','rf_dir','txn'],how='left')
exec(open('/home/user/work/r30w/r9/sub.py').read())
z=open('/home/user/work/r30w/r9/run_z.py').read(); exec(z[z.index('def kappa_sub'):z.index('SUB={}')])
import load
P26=positions(False)
SETS=[('S26',None,P26)]+[('drop',m[0],[q for q in P26 if q!=m]) for m in P26]
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy()
X.loc[X.pair_leg!='A','range_direct_m']=np.nan
Sx=pd.read_csv(f'/home/user/work/r30w/rc/s_{run.replace("_rf","")}.csv').set_index('txn'); X['s']=Sx['s_PRIMARY'].reindex(X.txn.values).values
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max()); rows=[]
only=sys.argv[2] if len(sys.argv)>2 else None
T_=Tr[(Tr.t>=t0)&(Tr.t<=t1)]; tb=float(T_.t[(T_.x>1.25)].iloc[0]); assert run.startswith('b_loop3'); print('box start +%.1f s'%(tb-t0),flush=True)
for kind,st,mem in SETS:
    if only=='S26' and kind!='S26': continue
    if only and only!='S26' and st!=only: continue
    STs=make_ST(mem); z4,rr=loso_sub(STs,'M4'); ka,rho=kappa_sub(STs)
    if kind=='S26': print('gate S26: ZS M4',np.abs(z4-CAL['ZS']['M4']).max(),'kappa',ka,CAL['kappa'],flush=True)
    per,ex,tr=run_ekf2(U,X,Tr,Model4(STs,'M4','elev'),'H2',tb,t1,rss=z4,rrr=rr,dyf=np.ones(3),variant='A',kappa_s=ka)
    rows.append(dict(run=run,set=kind,dropped=st,dx=(ST.set_index('station').loc[st,'dx'] if st else np.nan),kappa_s=ka,
        rss_near=np.sqrt(z4[0]),rss_mid=np.sqrt(z4[1]),rss_far=np.sqrt(z4[2]),head_rmse_deg=per.head_rmse.median(),head_p95_deg=per.head_p95.median(),
        xy_rmse_cm=100*per.xy_rmse.median(),mirror_seeds=int(per.mirror.sum()),nees3=per.nees3.median(),nis_s=ex['nis_s'],nis_r=ex['nis_r']))
    print(run,kind,st,'%.3f %.2f'%(rows[-1]['head_rmse_deg'],rows[-1]['xy_rmse_cm']),flush=True)
    pd.DataFrame(rows).round(5).to_csv(f'/home/user/work/r30w/stp/box/loso_box_{run}_{only.replace("/","_")}.csv',index=False)
print('done')
