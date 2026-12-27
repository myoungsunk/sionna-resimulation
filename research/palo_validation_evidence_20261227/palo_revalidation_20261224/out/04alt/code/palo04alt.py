"""Section 04 run E: calibration alternatives on the 0 deg tag. Drives, start, seeds, range model and scoring come from the section 04 core harness
(palo04_snapshot.py, unmodified copy); only the polarization model, its noise and the online coefficient states differ.
usage: palo04alt.py noise | heldout (after noise) | pack | check | replay <run> <shard>    env: P04 LANEB (as core), P04A = out/04alt"""
import os,sys,pickle,json
P04A=os.environ['P04A'].replace('\\','/'); sys.path.insert(0,P04A+'/code')
_n,__name__=__name__,'harness'; exec(compile(open(P04A+'/code/palo04_snapshot.py',encoding='utf-8').read(),'palo04_snapshot.py','exec')); __name__=_n
from ffd_model import FFDModel
RC=P04A+'/src_LF/d9b1/research/awpl_r30_m4_followup_20261214/out/recal/per_run'
RCS=P04A+'/station_sweep_points_recal_copy.csv'
# id: (pattern model, s source, noise rule, prior sigma of the 3 online coefficient states or None)
DES={}
for m,k in (('FFD','xy'),('FFD1D','x')):
    for n in ('prior','self','site'): DES[f'{m}_{n}']=(k,'CURRENT',n,None)
for b in ('PRIMARY','SENS'):
    for n in ('prior','self','site'): DES[f'BENCH_{b}_{n}']=('xy',b,n,None)
for sg in (0.1,0.3):
    for n in ('prior','self','site'): DES[f'ONLINE{sg}_{n}']=('xy','CURRENT',n,sg)
for v in ('oldphys','newphys'):
    for n in ('prior','self','site'): DES[f'FFD{v}_{n}']=(v,'CURRENT',n,None)
    for n in ('prior','self'): DES[f'ONLINE0.3{v}_{n}']=(v,'CURRENT',n,0.3)
for n in ('prior','self','site'): DES[f'BENCH_PRIMARYoldphys_{n}']=('oldphys','PRIMARY',n,None)
for m,k,sd in (('FFD','xy',None),('FFD1D','x',None),('FFDoldphys','oldphys',None),('FFDnewphys','newphys',None),('ONLINE0.1','xy',0.1),('ONLINE0.3','xy',0.3)): DES[m+'_heldout']=(k,'CURRENT','heldout',sd)
ONLY=os.environ.get('ONLY','')   # run only designs whose id contains this
NSH=int(os.environ.get("NSH",3))   # shards per drive
class Online:
    """past-only access to the drive samples: a row is handed out once, only when its time stamp is <= the filter clock"""
    def __init__(s,X): s.v=X[['t','range_direct_m','s']].to_numpy(float); s.i=0; assert (np.diff(s.v[:,0])>0).all()
    def upto(s,now):
        while s.i<len(s.v) and s.v[s.i,0]<=now: s.i+=1; yield s.v[s.i-1]
def run_alt(U,X,start,arm,hr,hf,t0,t1,rrr,rss=None,kappa_s=1.0,noise='site',theta_sd=None,n0=50,
            arw_deg=0.08,scale=0.01,wheel=0.01,bg0_deg=0.03,bgrw=np.deg2rad(0.0003)**2,rb0=0.1,rbrw=0.01**2/100):
    """run_ekf2 variant A (same constants) + three online states theta: s = h(x,y,psi)+theta0+theta1 cos2psi+theta2 sin2psi.
    start = start pose only (same start rule as Round 9). No reference trajectory argument: it cannot enter gating or fitting."""
    u=U[(U.t>=t0)&(U.t<=t1)]; O=Online(X[(X.t>=t0)&(X.t<=t1)]); S=len(SEEDS); rng=[np.random.default_rng(q) for q in SEEDS]
    NS=8; St=np.zeros((S,NS)); I=np.tile(np.eye(NS),(S,1,1))
    St[:,0]=start[0]+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=start[1]+np.array([g.normal(0,0.1) for g in rng]); St[:,2]=start[2]+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(3)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
    if theta_sd: P[:,5,5]=P[:,6,6]=P[:,7,7]=theta_sd**2
    ARW=np.deg2rad(arw_deg); ut,uw,ud=u.t.values,u.wz.values,u.ds.values; out=[]; ns=rej=0
    ss,sl,nn,last=np.full(S,n0/3.),np.zeros(S),n0,np.zeros(S); t_cal=-np.inf      # sums over PAST innovations; t_cal = newest sample inside theta/noise
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt; dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=I.copy(); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt; Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s; Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=bgrw*dt; Q[:,4,4]=rbrw*dt
        P=F@P@F.transpose(0,2,1)+Q
        for t,zr,zs in O.upto(ut[k]):
            for q in ('r','s') if arm=='H2' else ('r',) if arm=='H1' else ():
                H=np.zeros((S,NS))
                if q=='r':
                    if not (0.5<zr<15): continue
                    hv,H[:,0],H[:,1]=hr(St[:,0],St[:,1]); hv=hv+St[:,4]; H[:,4]=1.; Rv=rrr[zidx(St[:,0]-AXd)]; z=zr
                else:
                    if not np.isfinite(zs): continue
                    assert t_cal<t                                # coefficients and noise hold strictly earlier samples only
                    hv,H[:,0],H[:,1],H[:,2]=hf(St[:,0],St[:,1],St[:,2]); z=zs
                    if theta_sd:
                        c2,s2=np.cos(2*St[:,2]),np.sin(2*St[:,2]); hv=hv+St[:,5]+St[:,6]*c2+St[:,7]*s2
                        H[:,5]=1; H[:,6]=c2; H[:,7]=s2; H[:,2]+=-2*St[:,6]*s2+2*St[:,7]*c2
                    if noise in ('site','heldout'): Rv=kappa_s*rss[zidx(St[:,0]-AXd)]
                    elif noise=='prior': Rv=np.full(S,1/3.)       # variance of a uniform s in [-1,1]
                    else: r=np.clip(sl/ss,0,.92); Rv=(1+r)/(1-r)*ss/nn
                nu=z-hv; PH=np.einsum('sij,sj->si',P,H); Sn=np.einsum('si,si->s',H,PH)+Rv; ok=nu**2/Sn<=GATE
                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]; J=I-np.einsum('si,sj->sij',K,H)
                P=J@P@J.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
                if q=='s': ss=ss+nu**2; sl=sl+nu*last; last=nu; nn+=1; t_cal=t; ns+=S; rej+=int((~ok).sum())
            out.append((t,St.copy(),P[:,:3,:3].copy()))
    r=np.clip(sl/ss,0,.92)
    return out,dict(rej_s=rej/max(ns,1),theta=np.median(St[:,5:],0).tolist(),R_self=float(np.median(ss/nn)),kappa_self=float(np.median((1+r)/(1-r))))
def score(out,Tr,t0,t1):
    """scoring only: the reference trajectory is read here, after the filter has finished"""
    raw=[]
    for t,St,P in out:
        e=np.stack([St[:,0]-np.interp(t,Tr.t,Tr.x),St[:,1]-np.interp(t,Tr.t,Tr.y),wrap(St[:,2]-np.interp(t,Tr.t,Tr.yaw))],1)
        raw.append(dict(t=t,ex=e[:,0],ey=e[:,1],eh=e[:,2],sh=np.sqrt(P[:,2,2]),nees=np.einsum('si,sij,sj->s',e,np.linalg.inv(P),e)))
    m=metrics(raw,Tr,t0,t1); t=np.array([r['t'] for r in raw]); h=np.abs(np.rad2deg([r['eh'] for r in raw]))>5
    return m.assign(head_gt5_longest_s=[longest(h[:,k],t) for k in range(h.shape[1])])
def longest(bad,t):
    """verbatim rule of PALO_validation/stage3/scripts/common.py"""
    b=np.r_[False,bad,False].astype(int); a=np.flatnonzero(np.diff(b)==1); z=np.flatnonzero(np.diff(b)==-1); return max((t[min(j,len(t)-1)]-t[i] for i,j in zip(a,z)),default=0.)
def fixed_range():
    """core run B range arm: P22 original range model and variance, never re-estimated here"""
    g=subsets()['P22']; STs=make_ST(g); zs,rr=loso_sub(STs,'M4'); return STs,zs,rr,Model4(STs,'M4','elev')
def pat(kind):
    M=FFDModel(f"{P04A}/ffd_grid_{'pub' if kind in ('xy','x') else kind}.npz",use_y=kind!='x'); return lambda x,y,p: M.f(x-AXd,y-AYd,p)
def noise():
    """'site' noise only: zone residual of the UNFITTED FFD on the 26 sweeps + packet variance, kappa from its stationary lag-1 (bench s: same kappa, per-transaction bench sweep s is not stored)"""
    R=pd.read_csv(RCS); R={m:R.set_index(['station','rf_dir'])[c] for m,c in (('PRIMARY','s_PRIMARY'),('SENS','s_SENS'))}; N={}
    for kind,src in (('xy','CURRENT'),('x','CURRENT'),('xy','PRIMARY'),('xy','SENS'),('oldphys','CURRENT'),('newphys','CURRENT'),('oldphys','PRIMARY')):
        f=pat(kind); s=S.s_meas.values if src=='CURRENT' else R[src].reindex(pd.MultiIndex.from_frame(S[['station','rf_dir']])).values.astype(float)
        e=s-f(S.dx_m.values+AXd,S.y_m.values-YA+AYd,np.deg2rad(S.psi_deg.values))[0]; k=np.isfinite(e); L=pd.DataFrame(dict(z=zidx(S.dx_m.values[k]),e=e[k]))
        ps=[]
        if src=='CURRENT':
            for _,g in T[np.isfinite(T.s)&T.new_name.isin(ST.station)].sort_values(['new_name','rf_dir','txn']).groupby(['new_name','rf_dir']):
                v=g.s.values-f(g.dx.values+AXd,g.dy.values+AYd,np.deg2rad(g.psi_deg.values))[0]; ps+=list(zip(v[:-1],v[1:]))
        sg={'CURRENT':SIG_SP,'PRIMARY':0.07005,'SENS':0.06757}[src]
        N[kind,src]=dict(rss=zone_ms(L)+sg**2,kappa=lag(np.array(ps)) if ps else N[kind,'CURRENT']['kappa'],n=int(k.sum()),bias=float(L.e.mean()),rms=float(np.sqrt((L.e**2).mean())))
        print(kind,src,'zone rms',np.sqrt(zone_ms(L)).round(3),{a:b for a,b in N[kind,src].items() if a!='rss'})
    pickle.dump(N,open(P04A+'/noise.pkl','wb'))
def heldout():
    """'heldout' noise: zone mean square and lag-1 kappa of the UNFITTED FFD residual on the five gate9 development drives (x<=6 m), reference pose of those drives only; no station sweep, no evaluation drive"""
    N=pickle.load(open(P04A+'/noise.pkl','rb')); assert not set(DEV)&set(EVAL); D=[]
    for run in DEV:
        use(run); Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&(X.t>=Tr.t.min())&(X.t<=Tr.t.max())&np.isfinite(X.s)].sort_values('t'); D.append((X.s.values,*(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw))))
    for kind in ('xy','x','oldphys','newphys'):
        f=pat(kind); ps,L=[],[]
        for s,x,y,p in D:
            e=s-f(x,y,p)[0]; k=x<=6; kk=k[:-1]&k[1:]; ps.append(np.c_[e[:-1][kk],e[1:][kk]]); L.append(pd.DataFrame(dict(z=zidx(x[k]-AXd),e=e[k])))
        L=pd.concat(L); N[kind,'heldout']=dict(rss=np.array([(L.e[L.z==z]**2).mean() for z in range(3)]),kappa=lag(np.vstack(ps)),n=len(L)); q=N[kind,'heldout']; print(kind,'heldout zone rms',np.sqrt(q['rss']).round(3),'kappa %.3f n %d'%(q['kappa'],q['n']),'per zone n',L.z.value_counts().sort_index().to_dict())
        assert np.isfinite(q['rss']).all()
    pickle.dump(N,open(P04A+'/noise.pkl','wb'))
def bench_s(run,X):
    """replace s by the bench-curve corrected s of the same transaction (published per-transaction table)"""
    d=pd.read_csv(f"{RC}/s_{run.replace('_rf','')}.csv").set_index('txn'); q=d.reindex(X.txn)
    k=np.isfinite(X.s.values)&np.isfinite(q.s_CURRENT.values.astype(float)); g=float(np.abs(X.s.values[k]-q.s_CURRENT.values[k].astype(float)).max()); assert g<1e-6 and k.sum()>.95*np.isfinite(X.s).sum(),(run,g,k.sum())
    return {b:X.assign(s=q['s_'+b].values.astype(float)) for b in ('PRIMARY','SENS')},g,int(k.sum())
def pack():
    """drive inputs (IMU/odom, samples, reference for scoring) as plain arrays, so another machine replays the same bytes"""
    for r in EVAL:
        U,Tr,X,_,t0,t1=drive(r); X=X[['t','txn','range_direct_m','s']]
        np.savez(f'{P04A}/pack/{r}.npz',t0=t0,t1=t1,**{f'{n}.{c}':d[c].to_numpy(float) for n,d in (('U',U),('Tr',Tr),('X',X)) for c in d})
def load_pack(run):
    z=np.load(f'{P04A}/pack/{run}.npz'); D={n:pd.DataFrame({k.split('.')[1]:z[k] for k in z.files if k.startswith(n+'.')}) for n in ('U','Tr','X')}; return D['U'],D['Tr'],D['X'].assign(ok=True),None,float(z['t0']),float(z['t1'])
def startpose(Tr,U,t0): a=U.t[U.t>=t0].iloc[0]; return tuple(float(np.interp(a,Tr.t,Tr[c])) for c in ('x','y','yaw'))
def replay(run,shard):
    N=pickle.load(open(P04A+'/noise.pkl','rb')); STs,zs,rr,MF=fixed_range(); U,Tr,X,_,t0,t1=load_pack(run); sp=startpose(Tr,U,t0); B,g,n=bench_s(run,X); B['CURRENT']=X; rows=[]; todo=iter(range(999))
    def go(did,arm,hf=None,src='CURRENT',**kw):
        if ONLY and ONLY not in did: return
        if next(todo)%NSH!=shard: return
        o,ex=run_alt(U,B[src],sp,arm,MF.hr,hf,t0,t1,rr,**kw); m=score(o,Tr,t0,t1)
        rows.append(m.assign(run=run,design=did,method=arm,kappa_s=kw.get('kappa_s',np.nan),rej_s=ex['rej_s'],theta=json.dumps(np.round(ex['theta'],4).tolist()),R_self=ex['R_self'],kappa_self=ex['kappa_self']))
        pd.concat(rows).to_csv(f'{P04A}/raw/alt_{run}_{ONLY}{shard}.csv',index=False); print(run,did,arm,'%.3f deg %.1f cm fail %.3f'%(m.head_rmse_deg.median(),100*m.xy_rmse_m.median(),m.fail_rate.median()),flush=True)
    go('P22range','H0'); go('P22range','H1')
    MP=Model4(STs,'M4','elev'); hm=lambda x,y,p: (lambda a,b,c:(a,b,0*x,c))(*MP.hs(x,p))
    go('REF_P22_sitecal','H2',hm,rss=zs,kappa_s=lag(pairs_sweep(STs)[0]))
    # parity with the original kernel through this filter (own kappa: original reproduction only, not a design)
    go('PARITY_P22_ownkappa','H2',hm,rss=zs,kappa_s=own_kappa(Tr,X)); go('PARITY_P22_sweepkappa','H2',hm,rss=zs,kappa_s=7.803)
    for did,(k,src,nz,sd) in DES.items(): go(did,'H2',pat(k),src,rss=N[k,'heldout' if nz=='heldout' else src]['rss'],kappa_s=N[k,'heldout' if nz=='heldout' else src]['kappa'] if nz in ('site','heldout') else 1.0,noise=nz,theta_sd=sd)
def check():
    """online variant: (1) corrupting every sample at or after T leaves all output before T bit-identical; (2) no reference pose reaches the filter; (3) non-causal order trips the assert"""
    import inspect
    _,_,rr,MF=fixed_range(); U,Tr,X,_,t0,t1=drive('c2t_rf'); sp=startpose(Tr,U,t0); t1=t0+120; hf=pat('xy'); T0=t0+80
    kw=dict(noise='self',theta_sd=0.3); a,_=run_alt(U,X,sp,'H2',MF.hr,hf,t0,t1,rr,**kw)
    Y=X.copy(); Y.loc[Y.t>=T0,['s','range_direct_m']]=[0.9,3.3]; b,_=run_alt(U,Y,sp,'H2',MF.hr,hf,t0,t1,rr,**kw)
    pre=[i for i,q in enumerate(a) if q[0]<T0]; assert len(pre)>50 and all(np.array_equal(a[i][1],b[i][1]) and np.array_equal(a[i][2],b[i][2]) for i in pre); assert not np.array_equal(a[-1][1],b[-1][1])
    Z=X.copy(); Z[['x_m','y_m','fit_gap_s']]=np.nan; c,_=run_alt(U,Z,sp,'H2',MF.hr,hf,t0,t1,rr,**kw); assert all(np.array_equal(p[1],q[1]) for p,q in zip(a,c))
    src=open(P04A+'/code/palo04alt.py',encoding='utf-8').read(); body=src[src.index('def run_alt('):src.index('def score(')]
    assert 'Tr' not in body.replace('True','') and 'truth' not in body and 'Tr' not in inspect.signature(run_alt).parameters
    try: Online(X.iloc[::-1]); raise SystemExit('order not enforced')
    except AssertionError: pass
    print('self-check OK: %d outputs before T identical; reference columns unused'%len(pre))
if __name__=='__main__':
    {'noise':noise,'check':check,'pack':pack,'heldout':heldout}[sys.argv[1]]() if sys.argv[1]!='replay' else replay(sys.argv[2],int(sys.argv[3]))
