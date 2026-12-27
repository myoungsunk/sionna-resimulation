"""Section 04 harness (runs A-D). Reuses the fd350ad filter and Round 9 sub.py unchanged; a design ID selects sweeps/directions.
usage: palo04.py check | calib | replay <run> <task> | orig <run> <subset>
Env P04 = out/04core. Inputs are read from P04/stage and P04/work_*; all writes go to P04."""
import os,sys,json,pickle
P04=os.environ['P04'].replace('\\','/'); LB=os.environ['LANEB'].replace('\\','/')
CODE=P04+'/stage/research/awpl_meas_ekf_bc2_20261211'; R9=P04+'/stage/research/awpl_r30_m4_sweep_20261214'
BC2,R30,SRR=LB+'/work/stage/inputs',LB+'/work/r30_root',os.environ.get('SRROOT',LB+'/work/sr_root')
WK={k:f'{P04}/work_{k}' for k in ('bc2','r30','sr')}
os.environ.update(EQ5_DATA=P04+'/stage/research/awpl_station_sweep_eq5_20261209/data',BC2_ROOT=BC2,WORK=WK['bc2'])
import numpy as np,pandas as pd
sys.path.insert(0,CODE); os.chdir(CODE)
_csv=pd.DataFrame.to_csv; pd.DataFrame.to_csv=lambda *a,**k: None      # prelude writes range_geometry_*.csv; keep parallel workers silent
_p=print
def print(*a,**k): pass
src=open('run_v4.py',encoding='utf-8').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(compile(src,'run_v4.py','exec'))
print=_p; pd.DataFrame.to_csv=_csv
exec(open(R9+'/scripts/r9/sub.py',encoding='utf-8').read())
import load
# same kernel, two text substitutions that only record more (cf. rs/common_rs.py)
_k=open('ekf_v2.py',encoding='utf-8').read(); _k=_k[_k.index('def run_ekf2('):]
for a,b in (("rb=St[:,4].copy()))","rb=St[:,4].copy(),sh=np.sqrt(P[:,2,2])))"),("    return per,ex,trace","    ex['raw']=out; return per,ex,trace")):
    assert _k.count(a)==1; _k=_k.replace(a,b)
exec(_k.replace('def run_ekf2(','def run_ekf2x('))
_leg=pd.read_csv(BC2+'/station_sweep/DATA_FUSION_20261206/rf_txn_timing_r5.csv',encoding='utf-8-sig',usecols=['new_name','rf_dir','txn','pair_leg'])
T=T.merge(_leg,on=['new_name','rf_dir','txn'],how='left',validate='1:1'); assert T.pair_leg.notna().mean()>.99
S_ALL,T_ALL,ST_ALL,SIG_ALL=S,T,ST,SIG_SP
EVAL=['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']; DEV=['A1_R19B','A2_R19B','A2_R20','S1_R18','S2_R18']
KSRC={'sweep':7.803,'heldout':12.119}
ORDER=[f'R5/campaign/P{i:03d}' for i in range(1,12)]+['R5/campaign_p012/P001','R5/campaign_p012/P002']+[f'R5/campaign_p013/P{i:03d}' for i in range(1,11)]+[f'R5/campaign_p019/P{i:03d}' for i in range(1,5)]  # acquisition order
def designs():
    D=subsets(); O={}
    for k,m in D.items(): O[k+'o']=(m,None)
    for k in ('P22','T2','T3','T4','LUT5'): O[k+'s']=([[min(g,key=ORDER.index)] for g in D[k]],None)
    for i in range(4): O[f'T3s9_{i}']=(O['T3s'][0],i)
    del O['LUT5o']   # LUT5 has no merged pair: LUT5s is the same data
    return O
NOM=S_ALL.assign(i=(S_ALL.nominal_deg/10).round().astype(int)%36)[['station','rf_dir','i']]
def restrict(groups,start):
    """replace the module-level tables by the allowed rows only: later code cannot reach a disallowed sweep"""
    global S,T,ST,SIG_SP
    ok=NOM[NOM.station.isin(sum(groups,[]))]
    if start is not None: ok=ok[ok.i%4==start]
    key=set(zip(ok.station,ok.rf_dir)); f=lambda d,c: d[[q in key for q in zip(d[c],d.rf_dir)]].copy()
    S,T=f(S_ALL,'station'),f(T_ALL,'new_name'); ST=ST_ALL[ST_ALL.station.isin(sum(groups,[]))].copy()
    ST[['c0','a','b','e0','ea','eb','rbias','r_med']]=np.nan     # full-sweep fits must not be used
    assert set(S.station)==set(T.new_name)==set(sum(groups,[])) and set(zip(S.station,S.rf_dir))<=key and set(zip(T.new_name,T.rf_dir))<=key
    SIG_SP=T.groupby(['new_name','rf_dir']).s.std().median()     # same rule as sweep.py, allowed poses only
def unrestrict():
    global S,T,ST,SIG_SP
    S,T,ST,SIG_SP=S_ALL,T_ALL,ST_ALL,SIG_ALL
def lag(P): r=np.corrcoef(P[:,0],P[:,1])[0,1]; return (1+r)/(1-r)
def pairs_sweep(STs,kind='M4'):
    """gate9.py kappa rule (LOSO residual, lag-1 within pose); s: all txns; range: leg A only, because the filter uses leg A only"""
    ps,pr=[],[]
    for i,r in STs.iterrows():
        Si=STs.drop(i).reset_index(drop=True); Mi=Model(Si,kind); Mr=Model4(Si,'M4','elev')
        for (_,_),g in T[T.new_name.isin(r.members)].sort_values(['new_name','rf_dir','txn']).groupby(['new_name','rf_dir']):
            q=g[np.isfinite(g.s)]; e=q.s.values-Mi.hs(q.dx.values+AXd,np.deg2rad(q.psi_deg.values))[0]; ps+=list(zip(e[:-1],e[1:]))
            q=g[(g.rng>0.5)&(g.rng<15)&(g.pair_leg=='A')]; e=q.rng.values-Mr.hr(q.dx.values+AXd,q.dy.values+AYd)[0]; pr+=list(zip(e[:-1],e[1:]))
    return np.array(ps),np.array(pr)
def use(run):
    k='bc2' if run in ('B','C2') else ('sr' if run in DEV else 'r30')
    load.ROOT={'bc2':BC2,'r30':R30,'sr':SRR}[k]; os.environ['WORK']=WK[k]
def dev_stats(M):
    """held-out development drives (x<=6 m as gate9): pooled s lag-1 kappa and leg-A range offset with this design's model"""
    P=[]; off={}
    for run in DEV:
        use(run); Tr,_=truth(run); X=txn(run); X=X[(X.ok==True)&(X.t>=Tr.t.min())&(X.t<=Tr.t.max())].sort_values('t')
        xx,yy,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.y,Tr.yaw)); n=np.isfinite(X.s.values)
        e=X.s.values[n]-M.hs(xx[n],pp[n])[0]; k=xx[n]<=6; kk=k[:-1]&k[1:]; P.append(np.c_[e[:-1][kk],e[1:][kk]])
        z=X.range_direct_m.values; a=(X.pair_leg.values=='A')&(z>0.5)&(z<15)&(xx<=6); off[run]=float(np.median(z[a]-M.hr(xx[a],yy[a])[0]))
    return lag(np.vstack(P)),float(np.mean(list(off.values()))),off
def calib(did):
    groups,start=designs()[did]; restrict(groups,start)
    STs=make_ST(groups); zs,rr=loso_sub(STs,'M4'); ps,pr=pairs_sweep(STs); M=Model4(STs,'M4','elev')
    kd,off,offs=dev_stats(M)
    d=np.arange(-3.6,3.6,.01)+.0037; mx=[]
    for p in np.deg2rad([0,30,60,90,120,150]):
        h=1e-5; num=(M.hs(d+AXd+h,p)[0]-M.hs(d+AXd-h,p)[0])/(2*h); mx.append(np.abs(M.hs(d+AXd,p+0*d)[1]-num))
    mx=np.array(mx); inn=(d>STs.dx.min())&(d<STs.dx.max()); an0=np.all([M.hs(d+AXd,p+0*d)[1]==0 for p in (0.1,0.7,1.3)],0)
    x=np.linspace(-3,3,61)+AXd; y=np.linspace(-.6,.6,61)+AYd; h=1e-6; _,hx,hy=M.hr(x,y)
    hr=max(np.abs(hx-(M.hr(x+h,y)[0]-M.hr(x-h,y)[0])/(2*h)).max(),np.abs(hy-(M.hr(x,y+h)[0]-M.hr(x,y-h)[0])/(2*h)).max())
    R=dict(design=did,groups=groups,start=start,STs=STs,zs=zs,rr=rr,sig_sp=SIG_SP,kap_cal=lag(ps),kap_r=lag(pr),n_ps=len(ps),n_pr=len(pr),kap_dev=kd,r_off=off,r_offs=offs,c=M.c,
        dirs={s:sorted(g.nominal_deg.astype(int)) for s,g in S.groupby('station')},n_txn=T.groupby('new_name').size().to_dict(),
        hx_zero=(float(d[an0].min()),float(d[inn].min()),float(d[inn].max()),float(d[an0].max())),hx_zero_all_outside=bool((an0==~inn).all()),
        hx_num_err_in=(float(np.median(mx[:,inn])),float(mx[:,inn].max())),hx_num_err_out=float(mx[:,~inn].max()),hr_num_err=float(hr))
    unrestrict(); return R
def metrics(raw,Tr,t0,t1):
    ti=lambda t: np.stack([np.interp(t,Tr.t,Tr.x),np.interp(t,Tr.t,Tr.y),np.interp(t,Tr.t,Tr.yaw)],-1)
    t=np.array([o['t'] for o in raw]); ex,ey,eh,sh,NE=(np.array([o[k] for o in raw]) for k in ('ex','ey','eh','sh','nees')); G=ti(t)
    wp=lambda ex,ey,eh,psi: np.hypot(ex+2*(np.cos(psi+eh)-np.cos(psi)),ey+2*(np.sin(psi+eh)-np.sin(psi)))
    xy=np.hypot(ex,ey); W=wp(ex,ey,eh,G[:,2:3]); hd=np.abs(np.rad2deg(eh))
    tg=np.arange(t0,t1,1.0); j=np.searchsorted(t,tg,'right')-1; Gg=ti(tg); jj=np.maximum(j,0)   # PRERUN_CHOICES 13: latest slot output vs truth now
    gx,gy=ex[jj]+(G[jj,0]-Gg[:,0])[:,None],ey[jj]+(G[jj,1]-Gg[:,1])[:,None]; gh=np.abs(np.rad2deg(wrap(eh[jj]+(G[jj,2]-Gg[:,2])[:,None])))
    stale=(j<0)|(tg-t[jj]>1.0); bad=stale[:,None]|~np.isfinite(gx+gy+gh)|(np.hypot(gx,gy)>0.30)|(gh>5)
    run=np.zeros(bad.shape[1]); best=run.copy()
    for b in bad: run=np.where(b,run+1,0); best=np.maximum(best,run)
    return pd.DataFrame(dict(seed=SEEDS,head_rmse_deg=np.sqrt((hd**2).mean(0)),head_p95_deg=np.percentile(hd,95,axis=0),xy_rmse_m=np.sqrt((xy**2).mean(0)),xy_p95_m=np.percentile(xy,95,axis=0),
        wp2m_p95_m=np.percentile(W,95,axis=0),fail_rate=bad.mean(0),longest_outage_s=best,out2sig=(np.abs(eh)>2*sh).mean(0),nees3=NE.mean(0),mirror=((hd>30).mean(0)>.1).astype(int),
        stale_frac=stale.mean(),n_grid=len(tg),n_epoch=len(t)))
def drive(run):
    use(run); U=inputs(run); Tr,_=truth(run); X=txn(run); X=X[X.ok==True].copy(); Xs=X.copy()
    X.loc[X.pair_leg!='A','range_direct_m']=np.nan
    return U,Tr,X,Xs,max(X.t.min(),Tr.t.min())-0.5,min(X.t.max(),Tr.t.max())
class Mix:
    def __init__(s,pol,rng): s.hs,s.hr=pol.hs,rng.hr
def job(D,M,arm,rss,rrr,ks=1.0,kr=1.0,off=0.0,**tag):
    U,Tr,X,_,t0,t1=D
    if off: X=X.assign(range_direct_m=X.range_direct_m-off)
    per,ex,_=run_ekf2x(U,X,Tr,M,arm,t0,t1,rss=rss,rrr=rrr,dyf=np.ones(3),variant='A',kappa_s=ks,kappa_r=kr)
    m=metrics(ex['raw'],Tr,t0,t1); assert np.allclose(m.head_rmse_deg,per.head_rmse) and np.allclose(m.xy_rmse_m,per.xy_rmse)
    return m.assign(**tag,method=arm,kappa_s=ks,kappa_r=kr,range_offset_m=off,rej_s=ex['rej_s'],nis_r=ex['nis_r'],nis_s=ex['nis_s'])
_e=open(P04+'/stage/research/awpl_station_sweep_eq5_20261209/code/station_sweep_eq5.py',encoding='utf-8').read(); EQ={'np':np,'RHO_MAX':0.999}
exec('from scipy.optimize import least_squares\n'+_e[_e.index('def model(p, psi)'):_e.index('# self-checks')],EQ)   # original eq. (5) fit functions
def eq5_refit():
    """set e0,ea,eb of the allowed sweeps from a new eq. (5) fit on their allowed rows"""
    for i,st in ST.station.items():
        g=S[S.station==st]; p,v=g.psi_deg.values.astype(float),g.s_meas.values.astype(float); s0,eta,p0=EQ['eq5'](EQ['port_fit'](p,v,EQ['free_fit'](p,v)[2]).x)
        ST.loc[i,['e0','ea','eb']]=[s0,eta*np.cos(2*np.radians(p0)),eta*np.sin(2*np.radians(p0))]
def calibext(did):
    global T
    groups,start=designs()[did]; restrict(groups,start); eq5_refit(); s5=make_ST(groups); z5,_=loso_sub(s5,'M5'); R=dict(ST5=s5,zs5=z5,kap5=lag(pairs_sweep(s5,'M5')[0]))
    T=T[T.pair_leg=='A'].copy(); sA=make_ST(groups); zA,rA=loso_sub(sA,'M4'); R.update(STA=sA,rrA=rA,cA=Model4(sA,'M4','elev').c); unrestrict(); return R
def ext(run,did):
    c=pickle.load(open(P04+'/calib.pkl','rb'))[did]; e=pickle.load(open(P04+'/calib_ext.pkl','rb'))[did]; D=drive(run); t=dict(run=run,design=did,range_arm='base')
    A=Mix(Model4(c['STs'],'M4','elev'),Model4(e['STA'],'M4','elev'))
    pd.concat([job(D,Model4(e['ST5'],'M5','elev'),'H2',e['zs5'],c['rr'],ks=e['kap5'],mode='C_M5',kappa_src='cal',model='M5',**t),
        job(D,A,'H1',c['zs'],e['rrA'],mode='C_legA',kappa_src='-',model='-',**t),job(D,A,'H2',c['zs'],e['rrA'],ks=c['kap_cal'],mode='C_legA',kappa_src='cal',model='M4',**t)]).to_csv(f'{P04}/recheck/ext_{run}_{did}.csv',index=False)
def aux():
    out=[]; C=pickle.load(open(P04+'/calib.pkl','rb'))
    for run in EVAL:
        _,Tr,X,_,t0,t1=drive(run); X=X[(X.t>=t0)&(X.t<=t1)&np.isfinite(X.s)]; d=np.interp(X.t,Tr.t,Tr.x)-AXd
        out+=[dict(run=run,design=k,n_s=len(d),out_frac=float(((d<=c['STs'].dx.min())|(d>=c['STs'].dx.max())).mean())) for k,c in C.items()]
    json.dump(out,open(P04+'/coverage.json','w'))   # reference pose, offline description only
    json.dump(dict(kappa_sweep_M5=lag(pairs_sweep(make_ST(subsets()['S26']),'M5')[0]),kappa_heldout_M5=dev_stats(Mix(Model(ST,'M5'),Model4(ST,'M4','elev')))[0]),open(P04+'/gate_dev.json','w'))
def replay(run,did):
    C=pickle.load(open(P04+'/calib.pkl','rb')); D=drive(run); rows=[]; F=C['P22o']; MF=Model4(F['STs'],'M4','elev')
    if did=='FIX':
        rows=[job(D,MF,'H0',F['zs'],F['rr'],run=run,mode='-',design='-',range_arm='-',kappa_src='-')]
        for ra,kr,of in (('base',1.0,0.0),('comp',F['kap_r'],F['r_off'])): rows.append(job(D,MF,'H1',F['zs'],F['rr'],kr=kr,off=of,run=run,mode='B',design='FIXED_P22o_range',range_arm=ra,kappa_src='-'))
    else:
        c=C[did]; M=Model4(c['STs'],'M4','elev')
        for mode,MM,rr,q in (('B',Mix(M,MF),F['rr'],F),('C',M,c['rr'],c)):
            for ra,kr,of in (('base',1.0,0.0),('comp',q['kap_r'],q['r_off'])):
                tag=dict(run=run,mode=mode,design=did,range_arm=ra)
                if mode=='C': rows.append(job(D,MM,'H1',c['zs'],rr,kr=kr,off=of,kappa_src='-',**tag))
                for ks in ('cal','dev'): rows.append(job(D,MM,'H2',c['zs'],rr,ks=c['kap_'+ks],kr=kr,off=of,kappa_src=ks,**tag))
    pd.concat(rows).to_csv(f'{P04}/raw/new_{run}_{did}.csv',index=False)
def own_kappa(Tr,X):   # run9.py, original reproduction only (uses evaluation-drive reference pose)
    X=X[(X.ok==True)&np.isfinite(X.s)].sort_values('t'); xx,pp=(np.interp(X.t,Tr.t,v) for v in (Tr.x,Tr.yaw)); e=X.s.values-Model(ST,'M5').hs(xx,pp)[0]
    rho=np.corrcoef(e[:-1],e[1:])[0,1]; return (1+rho)/(1-rho)
def orig(run,sk):
    STs=make_ST(subsets()[sk]); z4,rr=loso_sub(STs,'M4'); z5,_=loso_sub(STs,'M5'); zs={'M4':z4,'M5':z5}; D=drive(run); ko=own_kappa(D[1],D[3])
    rows=[]
    for arm,mk,kk in [('H1','M4',None)]+[('H2',mk,kk) for kk in ('own','sweep','heldout') for mk in ('M4','M5')]:
        ka=1.0 if kk is None else (ko if kk=='own' else KSRC[kk])
        rows.append(job(D,Model4(STs,mk,'elev'),arm,zs[mk],rr,ks=ka,run=run,mode='orig',design=sk,range_arm='base',kappa_src=kk or '-').assign(model=mk if arm=='H2' else '-',n_st=len(STs)))
    pd.concat(rows).to_csv(f'{P04}/raw/orig_{run}_{sk}.csv',index=False)
def check():
    """self-check: corrupting every disallowed row must not change a reduced design; full design must equal Round 9"""
    global S_ALL,T_ALL
    unrestrict(); s26=make_ST(subsets()['S26']); assert np.allclose(s26[['c0','a','b','r_med']],ST[['c0','a','b','r_med']])
    k5=lag(pairs_sweep(s26,'M5')[0]); assert abs(k5-7.803)<5e-4,k5
    s0,t0=S_ALL.copy(),T_ALL.copy()
    for did in ('T4s','T3s9_2'):
        g,st=designs()[did]; f=lambda: (restrict(g,st),make_ST(g))[1]; a=f(); la=loso_sub(a,'M4'); sa=SIG_SP; key=set(zip(S.station,S.rf_dir))
        for d,c,v in ((S_ALL,'station',['s_meas']),(T_ALL,'new_name',['s','rng'])): d.loc[[q not in key for q in zip(d[c],d.rf_dir)],v]=7.7
        b=f(); lb=loso_sub(b,'M4'); assert np.array_equal(a[['c0','a','b','r_med']],b[['c0','a','b','r_med']]) and np.array_equal(la,lb) and sa==SIG_SP
        S_ALL,T_ALL=s0.copy(),t0.copy(); unrestrict()
        try: restrict(g,st); make_ST(designs()['P22s'][0]); raise SystemExit('LEAK: disallowed sweep was readable')
        except (KeyError,ValueError,np.linalg.LinAlgError): pass
        unrestrict()
    # rule 3: no stored full-sweep constant or 26-sweep fit may enter a reduced design
    def full(did):
        g,st=designs()[did]; restrict(g,st); eq5_refit(); q=make_ST(g); o=[q[['c0','a','b','e0','ea','eb','r_med']].values.ravel(),*loso_sub(q,'M4'),loso_sub(q,'M5')[0],*[[lag(z)] for z in pairs_sweep(q)],Model4(q,'M4','elev').c]; unrestrict(); return np.concatenate(o)
    a=full('T3s9_2'); keep=(ST_ALL.copy(),); ST_ALL[['c0','a','b','e0','ea','eb','rbias','r_med']]=9.9; globals().update(SIG_ALL=9.9,SIG_SP=9.9,HZ=9.9,B0=9.9)
    for q in ('ZS','RR','KAP','DYF','KSRC','ST2','RHO'): globals().pop(q)
    assert np.array_equal(a,full('T3s9_2')),'full-sweep constant used'
    print('self-check OK (allowed rows only; no full-sweep constant); kappa_sweep(S26,M5)=%.4f'%k5)
if __name__=='__main__':
    c=sys.argv[1]
    if c=='check': check()
    if c=='calib':
        C={k:calib(k) for k in designs()}; pickle.dump(C,open(P04+'/calib.pkl','wb'))
        for k,r in C.items(): print(k,len(r['STs']),'c',r['c'].round(3),'Rss',np.sqrt(r['zs']).round(3),'Rrr',np.sqrt(r['rr']).round(3),'sig %.4f kap_cal %.2f kap_dev %.2f kap_r %.2f off %.3f'%(r['sig_sp'],r['kap_cal'],r['kap_dev'],r['kap_r'],r['r_off']),'hx',r['hx_num_err_in'],r['hx_zero_all_outside'],'hr %.1e'%r['hr_num_err'])
    if c=='aux': aux()
    if c=='calibext':
        E={k:calibext(k) for k in designs()}; pickle.dump(E,open(P04+'/calib_ext.pkl','wb'))
        for k,e in E.items(): print(k,'M5 Rss',np.sqrt(e['zs5']).round(3),'kap5 %.2f'%e['kap5'],'legA c',e['cA'].round(4),'Rrr',np.sqrt(e['rrA']).round(3))
        f=E['S26o']['ST5'].merge(ST_ALL,on='station'); print('eq5 refit vs stored, S26 max diff',max(np.abs(f[c+'_x']-f[c+'_y']).max() for c in ('e0','ea','eb')))
    if c=='ext': ext(*sys.argv[2:4])
    if c=='replay': replay(*sys.argv[2:4])
    if c=='orig': orig(*sys.argv[2:4])
