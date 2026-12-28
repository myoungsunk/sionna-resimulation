"""Start the drive at the yellow-box point (b_loop3: loop entry; C2: first vertex) vs today's start (data start at P01) and R2.
Today's baseline: CURRENT, S26, DYF off, kappa_s from the sweep, H0/H1/H2 M4, 20 seeds. Filter unchanged; only t0 moves."""
import os,sys,pickle
CODE='/home/user/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
import load
s2=open('ekf_v2.py').read(); a=s2.index('def run_ekf2'); b=s2.index('    return per,ex,trace')+len('    return per,ex,trace')
s2=s2[a:b]; old="    trace=pd.DataFrame("; assert s2.count(old)==1; s2=s2.replace(old,"    OUTS.append(out)\n"+old,1)
exec(s2.replace('def run_ekf2','def run_ekf2o'))
CALS=pickle.load(open('/home/user/work/r30w/rc/sweep_cal.pkl','rb'))
R2={}
for f in ('/home/user/work/r30w/route_start_times_fd350ad.csv','/home/user/work/code_r30/short_routes/route_start_times.csv'):
    for _,r in pd.read_csv(f).iterrows(): R2.setdefault(r.run,r.r2_mono)
run=sys.argv[1]; K=int(sys.argv[2]); OFF=int(sys.argv[3]); KS=float(sys.argv[4]); TAG=sys.argv[5]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run)
def pair_ids(X):
    # A/B pair id over legged rows in txn order: an A opens a pair, the B right after it (<0.45 s) joins it
    X=X.sort_values('txn'); pid=np.full(len(X),-1); cur=-1; prev=None
    for i,(leg,t) in enumerate(zip(X.pair_leg.values,X.t.values)):
        if leg not in ('A','B'): continue
        if leg=='B' and prev is not None and prev[0]=='A' and t-prev[1]<0.45 and prev[2]==cur: pid[i]=cur
        else: cur+=1; pid[i]=cur
        prev=(leg,t,cur)
    return pd.Series(pid,index=X.index)
X['pid']=pair_ids(X).reindex(X.index).values
X=X[X.pid>=0]; NALL=len(X); X=X[(X.pid%K)==OFF].copy(); KEPT=sorted(X.txn.tolist()); NA=int((X.pair_leg=='A').sum()); NB=int((X.pair_leg=='B').sum())
X=X[X.ok==True].copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
T=Tr[(Tr.t>=t0)&(Tr.t<=t1)]
if run.startswith('b_loop3'):
    tb=float(T.t[(T.x>1.25)].iloc[0])          # end of straight entry, loop entry (x 1.3, y 0)
else:
    e=T[T.x<1.2]; tb=float(e.t.iloc[int(np.argmin(e.y.values))])   # first vertex (x 0.8, y -0.4)

Sx=pd.read_csv(f'/home/user/work/r30w/rc/s_{run.replace("_rf","")}.csv').set_index('txn')
X0=X.copy(); XP=X0.copy(); XP['s']=Sx['s_PRIMARY'].reindex(XP.txn.values).values
Tb=Tr[(Tr.t>=tb)&(Tr.t<=t1)]; L=np.sum(np.hypot(np.diff(Tb.x),np.diff(Tb.y)))
Ub=U[(U.t>=tb)&(U.t<=t1)]; v_odo=(Ub.ds/np.gradient(Ub.t.values)).abs()
Xb=XP[(XP.t>=tb)&(XP.t<=t1)]
vt=np.hypot(np.gradient(Tb.x.values,Tb.t.values),np.gradient(Tb.y.values,Tb.t.values))
info=dict(run=run,K=K,OFF=OFF,n_leg_all=NALL,n_leg_kept=len(KEPT),nA=NA,nB=NB,t_box_rel=tb-t0,dur_s=t1-tb,len_m=L,n_txn=len(Xb),n_s=int(np.isfinite(Xb.s).sum()),n_r=int(((Xb.range_direct_m>0.5)&(Xb.range_direct_m<15)).sum()),
          v_odo_max=float(np.nanmax(v_odo)),v_odo_p99=float(np.nanpercentile(v_odo,99)),v_gt_max=float(np.nanmax(vt)),v_gt_p99=float(np.nanpercentile(vt,99)),
          odo_dt_med=float(np.median(np.diff(Ub.t))),gt_dt_med=float(np.median(np.diff(Tb.t))))
print(info,flush=True)
res={'info':info,'arms':{},'kept':KEPT}
for arm in ('H2',):
    C=CALS['PRIMARY']; X=XP if arm=='H2' else X0
    OUTS=[]
    per,ex,_=run_ekf2o(U,X,Tr,Model4(C['ST'],'M4','elev'),arm,tb,t1,rss=C['ZS']['M4'],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=(KS if arm=='H2' else 1.0))
    out=OUTS[0]; tt=np.array([o['t'] for o in out]); eh=np.array([o['eh'] for o in out]); exx=np.array([o['ex'] for o in out]); eyy=np.array([o['ey'] for o in out])
    hr=np.sqrt((np.rad2deg(eh)**2).mean(0)); xr=100*np.sqrt((exx**2+eyy**2).mean(0))
    res['arms'][arm]=dict(head=hr,xy=xr)
    print(run,K,OFF,arm,'median %.2f %.1f'%(np.median(hr),np.median(xr)),flush=True)
res['AXd']=AXd; res['AYd']=AYd
pickle.dump(res,open(f'/home/user/work/rv/dec/rvks_{TAG}_{run}_{K}_{OFF}.pkl','wb')); print('done')
