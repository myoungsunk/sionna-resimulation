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
run=sys.argv[1]; r13=run in('B','C2')
load.ROOT='/home/user/work/stage/inputs' if r13 else '/home/user/work/r30_root'; os.environ['WORK']='/home/user/work/bc2_work' if r13 else '/home/user/work/r30_work'
U=inputs(run); Tr,delta=truth(run); X=txn(run); X=X[X.ok==True].copy(); X.loc[X.pair_leg!='A','range_direct_m']=np.nan
t0=max(X.t.min(),Tr.t.min())-0.5; t1=min(X.t.max(),Tr.t.max())
T=Tr[(Tr.t>=t0)&(Tr.t<=t1)]
if run.startswith('b_loop3'):
    tb=float(T.t[(T.x>1.25)].iloc[0])          # end of straight entry, loop entry (x 1.3, y 0)
else:
    e=T[T.x<1.2]; tb=float(e.t.iloc[int(np.argmin(e.y.values))])   # first vertex (x 0.8, y -0.4)
STARTS=[('P01 (today)',t0),('box',tb)]
Sx=pd.read_csv(f'/home/user/work/r30w/rc/s_{run.replace("_rf","")}.csv').set_index('txn')
X0=X
def pos(t): return np.interp(t,Tr.t,Tr.x),np.interp(t,Tr.t,Tr.y),np.rad2deg(np.interp(t,Tr.t,Tr.yaw))
rows=[]; WIN={n:s for n,s in STARTS}
for cal in ('CURRENT','PRIMARY','SENS'):
  C=CALS[cal]; X=X0.copy()
  if cal!='CURRENT': X['s']=Sx['s_'+cal].reindex(X.txn.values).values
  for name,ts in STARTS:
    for arm in ('H2',):
        OUTS=[]
        per,ex,_=run_ekf2o(U,X,Tr,Model4(C['ST'],'M4','elev'),arm,ts,t1,rss=C['ZS']['M4'],rrr=RR['elev'],dyf=np.ones(3),variant='A',kappa_s=(C['kappa'] if arm=='H2' else 1.0))
        out=OUTS[0]; tt=np.array([o['t'] for o in out]); eh=np.rad2deg(np.array([o['eh'] for o in out])); exy=np.hypot(np.array([o['ex'] for o in out]),np.array([o['ey'] for o in out])); NE=np.array([o['nees'] for o in out])
        x0,y0,h0=pos(ts)
        for wn,ws in WIN.items():
            if ws<ts-1e-6: continue
            k=tt>=ws
            hr=np.sqrt((eh[k]**2).mean(0)); xr=np.sqrt((exy[k]**2).mean(0)); ne=NE[k].mean(0)
            rows.append(dict(run=run,cal=cal,kappa_s=C['kappa'],start=name,t_start_rel_s=round(ts-t0,1),x0=round(x0,2),y0=round(y0,2),dx0=round(x0-AXd,2),arm=arm,
                window=f'from {wn}',dur_s=round(t1-ws,1),head_rmse_deg=np.median(hr),xy_rmse_cm=100*np.median(xr),nees3=np.median(ne),
                mirror=int(((np.abs(eh[k])>30).mean(0)>0.10).sum()),nis_r=ex['nis_r'],nis_s=ex['nis_s']))
        # convergence: median over seeds of |eh| and exy in the first 30 s / 60 s after start
        for L in (30,60):
            k=tt<=ts+L; rows.append(dict(run=run,cal=cal,kappa_s=C['kappa'],start=name,arm=arm,window=f'first {L}s',head_rmse_deg=np.median(np.sqrt((eh[k]**2).mean(0))),xy_rmse_cm=100*np.median(np.sqrt((exy[k]**2).mean(0))),nees3=np.median(NE[k].mean(0))))
        print(run,cal,name,arm,'%.2f'%per.head_rmse.median(),flush=True)
pd.DataFrame(rows).round(4).to_csv(f'/home/user/work/r30w/box/boxrc_{run}.csv',index=False); print('done')
