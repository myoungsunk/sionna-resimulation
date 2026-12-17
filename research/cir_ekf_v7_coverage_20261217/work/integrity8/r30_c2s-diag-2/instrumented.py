def run_ekf5f(U,X,Tr,model,arm,t0,t1,rss,rrr,dyf,variant='A',kappa_s=1.0,kappa_r=1.0,
             arw_deg=0.08,scale=0.01,wheel=0.01,bg0_deg=0.03,bgrw=np.deg2rad(0.0003)**2,rzones=(0,1,2),
             rb0=0.1,psi0_off_deg=0.0,psi0_sig_deg=3.0,zupt=False,s_far_off=False,rbrw=0.01**2/100,slow=0.7,Ld=0.2,Lpsi=np.deg2rad(10), cont_r=False):
    u=U[(U.t>=t0)&(U.t<=t1)].reset_index(drop=True); x=X[(X.t>=t0)&(X.t<=t1)].reset_index(drop=True)
    S=len(SEEDS); rng=[np.random.default_rng(s) for s in SEEDS]
    tx,ty,tp=(lambda t: np.interp(t,Tr.t,Tr.x)),(lambda t: np.interp(t,Tr.t,Tr.y)),(lambda t: np.interp(t,Tr.t,Tr.yaw))
    ARW=np.deg2rad(arw_deg); NS=6; St=np.zeros((S,NS)); a=u.t.iloc[0]
    St[:,0]=tx(a)+np.array([g.normal(0,0.1) for g in rng]); St[:,1]=ty(a)+np.array([g.normal(0,0.1) for g in rng])
    St[:,2]=tp(a)+np.deg2rad(psi0_off_deg)*np.where(np.arange(S)%2==0,1,-1)+np.array([g.normal(0,np.deg2rad(3)) for g in rng])
    use_es=(variant=='B')
    def rs(xx,yy):
        if cont_r:
            return np.interp(np.abs(xx-AXd), [0.4, 1.4, 2.65], rss) * np.interp(np.abs(yy-AYd), [0.075, 0.25, 0.4], dyf)
        return rss[zidx(xx-AXd)]*dyfac(yy-AYd,dyf)
    def _rrr_eval(xx):
        if cont_r: return np.interp(np.abs(xx-AXd), [0.4, 1.4, 2.65], rrr)
        return rrr[zidx(xx-AXd)]
    P=np.zeros((S,NS,NS)); P[:,0,0]=P[:,1,1]=0.01; P[:,2,2]=np.deg2rad(psi0_sig_deg)**2; P[:,3,3]=np.deg2rad(bg0_deg)**2; P[:,4,4]=rb0**2
    P[:,5,5]=slow*rs(St[:,0],St[:,1]) if use_es else 0.0
    ups=(['r'] if arm in ('H1','H2') else [])+(['s'] if arm in ('H2','H2s') else [])
    xi=0; out=[]; nis={'r':[],'s':[]}; rej={'r':0,'s':0}; nupd={'r':0,'s':0}
    ut,uw,ud=u.t.values,u.wz.values,u.ds.values
    ust=u.still.values if (zupt and 'still' in u) else np.zeros(len(u),bool)
    for k in range(1,len(u)):
        dt=ut[k]-ut[k-1]; ds=ud[k]; dpm=0.5*(uw[k]+uw[k-1])*dt
        dpe=dpm-St[:,3]*dt; pm=St[:,2]+dpe/2; c,s=np.cos(pm),np.sin(pm)
        St[:,0]+=ds*c; St[:,1]+=ds*s; St[:,2]=St[:,2]+dpe
        F=np.tile(np.eye(NS),(S,1,1)); F[:,0,2]=-ds*s; F[:,1,2]=ds*c; F[:,2,3]=-dt
        Q=np.zeros((S,NS,NS)); qs=(wheel*ds)**2+1e-8
        Q[:,0,0]=qs*c*c+1e-8; Q[:,1,1]=qs*s*s+1e-8; Q[:,0,1]=Q[:,1,0]=qs*c*s
        Q[:,2,2]=ARW**2*dt+(scale*dpm)**2; Q[:,3,3]=bgrw*dt; Q[:,4,4]=rbrw*dt
        if use_es:
            phi=np.exp(-abs(ds)/Ld-abs(dpm)/Lpsi); St[:,5]*=phi; F[:,5,5]=phi; Q[:,5,5]=slow*rs(St[:,0],St[:,1])*(1-phi**2)
        P=F@P@F.transpose(0,2,1)+Q
        if ust[k]:  # zero-rate update at standstill: measured rate = gyro bias + white noise
            Hz=np.zeros((S,NS)); Hz[:,3]=1.0; Rz=ARW**2/dt; nu=uw[k]-St[:,3]; PH=P[:,:,3]; Sn=P[:,3,3]+Rz; K=PH/Sn[:,None]
            St=St+K*nu[:,None]; IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hz); P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rz
        while xi<len(x) and x.t.iloc[xi]<=ut[k]:
            row=x.iloc[xi]; xi+=1
            for q in ups:
                Hr=np.zeros((S,NS))
                if q=='r':
                    zm=row.range_direct_m
                    if not (0.5<zm<15): continue
                    if zidx(np.median(St[:,0])-AXd) not in rzones: continue
                    hv,hx,hy=model.hr(St[:,0],St[:,1]); hv=hv+St[:,4]; Hr[:,0],Hr[:,1],Hr[:,4]=hx,hy,1.0
                    Rv=kappa_r*_rrr_eval(St[:,0])
                else:
                    zm=row.s
                    if not np.isfinite(zm): continue
                    if s_far_off and zidx(np.median(St[:,0])-AXd)==2: continue
                    hv,hx,hp=model.hs(St[:,0],St[:,2]); Hr[:,0],Hr[:,2]=hx,hp
                    if use_es: hv=hv+St[:,5]; Hr[:,5]=1.0; Rv=(1-slow)*rs(St[:,0],St[:,1])
                    else: Rv=kappa_s*rs(St[:,0],St[:,1])
                nu=zm-hv; PH=np.einsum('sij,sj->si',P,Hr); Sn=np.einsum('si,si->s',Hr,PH)+Rv; ni=nu**2/Sn; ok=ni<=GATE
                record(q,xi-1,row.t,nu,Sn,ni,Rv,ok)
                nis[q]+=ni.tolist(); rej[q]+=int((~ok).sum()); nupd[q]+=S
                K=PH/Sn[:,None]; K[~ok]=0; St=St+K*nu[:,None]
                IKH=np.tile(np.eye(NS),(S,1,1))-np.einsum('si,sj->sij',K,Hr)
                P=IKH@P@IKH.transpose(0,2,1)+np.einsum('si,sj->sij',K,K)*Rv[:,None,None]
            tt=row.t; e=np.stack([St[:,0]-tx(tt),St[:,1]-ty(tt),wrap(St[:,2]-tp(tt))],1)
            nees=np.einsum('si,sij,sj->s',e,np.linalg.inv(P[:,:3,:3]),e)
            out.append(dict(cov3=P[:,:3,:3].copy(),t=tt,ex=e[:,0],ey=e[:,1],eh=e[:,2],nees=nees,rb=St[:,4].copy()))
    eh=np.rad2deg(np.array([o['eh'] for o in out])); exy=np.hypot(np.array([o['ex'] for o in out]),np.array([o['ey'] for o in out]))
    NE=np.array([o['nees'] for o in out])
    capture(out)
    per=pd.DataFrame(dict(seed=SEEDS,head_rmse=np.sqrt((eh**2).mean(0)),head_p95=np.percentile(np.abs(eh),95,axis=0),
        xy_rmse=np.sqrt((exy**2).mean(0)),nees3=NE.mean(0),mirror=((np.abs(eh)>30).mean(0)>0.10).astype(int),
        rb_final=out[-1]['rb']))
    ex=dict(nis_r=np.mean(nis['r']) if nis['r'] else np.nan,nis_s=np.mean(nis['s']) if nis['s'] else np.nan,
            rej_s=rej['s']/max(nupd['s'],1),dur_s=u.t.iloc[-1]-u.t.iloc[0])
    trace=pd.DataFrame(dict(t=[o['t'] for o in out],eh_med=np.median(eh,1),exy_med=np.median(exy,1)))
    return per,ex,trace,(np.array([o["t"] for o in out]),eh,exy,NE)
