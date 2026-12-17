"""Local Table I replay. Calibrate on the frozen stationary sweep only."""
from pathlib import Path
import os, json, hashlib, subprocess, datetime, platform, sys
import numpy as np, pandas as pd
from numpy.testing import assert_allclose as same
D=Path(__file__).resolve().parent
O=D.parent
ROOT=O.parent
B=O/'C6_distance_20261216'
A=O/'C6_horizontal_review_20261216'
C=O/'C6_sin2_20261216'
G=ROOT/'work/publish'
stage=G/'research/cir_ekf_b_c2_20261215/stage'
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def data(p):return json.loads(Path(p).read_bytes())
def now():return datetime.datetime.now().astimezone().isoformat()
def store(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def git(*args):return subprocess.check_output(['git','--no-optional-locks','-C',str(G),*args],text=True).strip()
def verify(parent,file,key):
    path=parent/file
    assert h(path)==key[file],str(path)
def run():
    meta=data(A/'contract.json'); base=data(B/'inputs.json')
    assert git('rev-parse','HEAD')==meta['source']['commit'] and git('branch','--show-current')==meta['source']['branch']
    assert not git('status','--porcelain','--','research/cir_ekf_b_c2_20261215/stage/code')
    for name,digest in meta['governance'].items():
        assert h(Path.home()/'.codex/research-governance'/name)==digest
    keys=data(A/'manifest.json')['sha256']
    locks=data(B/'verification.json')['hashes']
    from0=data(C/'contract.json')
    paths=[A/'manifest.json',B/'verification.json',B/'inputs.json',C/'contract.json']
    for file in ['replay.py','parameters.json','contract.json','RMSE.csv','paired_seeds.csv']:
        verify(A,file,keys);paths.append(A/file)
    for file in ['Loop.npz','Zigzag.npz','model.npz','stations.csv','replay.py']:
        verify(B,file,locks);paths.append(B/file)
    for file in ['code/model.py','code/run_v3.py','code/run_v4.py','code/sweep.py','eq5/station_sweep_points.csv','eq5/station_fits.csv','work/sweep_txn.pkl']:
        p=stage/file
        assert h(p)==base['sha256'][str(p)]==from0['sha256'][str(p)]
        paths.append(p)
    snap=ROOT/'work/abl/00_upstream_run_ekf5f_snapshot.txt'
    assert h(snap)==base['sha256'][str(snap)];paths.append(snap)
    for route in ['Loop','Zigzag']:
        for arm in ['H0','H1','H2']:
            pr,refs,n=(B,locks,'x_H0_') if arm=='H0' else (A,keys,'matched_horizontal_'+arm+'_')
            for ext in ['.npz','.json','.csv']:
                file=str(Path('runs')/(n+route+'_s1'+ext))
                verify(pr,file,refs);paths.append(pr/file)
    ev=dict(question='C6-fixed-b0-08813-TableI-box-20261216',role='IMPLEMENTER (self-check)',created=now(),
       source=meta['source'],governance=meta['governance'],prior=meta['question'],argv=sys.argv,python=sys.version,platform=platform.platform(),numpy=np.__version__,pandas=pd.__version__,
       model='Primary and M4. Input windows are R30 b_loop3_rf and C2 Zigzag, box, seeds 10..29. Re-run H0/H1/H2, no ZUPT. Table I verified first. b0 = 0.8813 m fixed, slope only via unweighted OLS on 22 calibration medians. h=1.568 m. Range variance control holds Table I V_r. Matched case updates V_r by the same record-omission estimator on 26 records as Table I. No other tuning. kappa_r=6.98, kappa_s=8.76, horizontal d for both variances and signed x for polarization. H0 is common because there is no radio update. Timestamps, gating and input hashes preserved.',
       claims='Median of per-seed heading and planar position RMSE per route. Paired differences across 20 initializations of one record, not independent drives. Fixed b0 derived from the nadir station, including when omitted in conditional validation. No Word changes or adoption.',
       files={str(p.relative_to(ROOT)):h(p) for p in paths},script=h(__file__))
    store(D/'contract.json',ev)
    H=float(np.load(B/'model.npz')['H']); assert H==1.568
    S=pd.read_csv(stage/'eq5/station_sweep_points.csv')
    F=pd.read_csv(stage/'eq5/station_fits.csv').query("source=='meas'")
    T=pd.read_pickle(stage/'work/sweep_txn.pkl')
    src=(stage/'code/model.py').read_text(encoding='utf-8')
    env=dict(S=S,F=F,T=T,np=np,pd=pd,YA=.0156)
    exec(src[src.index('def st_table():'):src.index('# range geometry:')],env)
    records=env['ST'];st=pd.read_csv(B/'stations.csv',float_precision='round_trip')
    group=(records.dx.diff().fillna(0)>=.05).cumsum()
    cols=['dx','dy','r_med']
    same(records.groupby(group)[cols].mean().values,st[cols].values,rtol=0,atol=1e-12)
    assert (len(records),len(st))==(26,22)
    T=T[(T.rng>.5)&(T.rng<15)&T.new_name.isin(records.station)].copy()
    assert len(T)==26283
    b0=.8813
    def design(t):
        rho=np.hypot(t.dx,t.dy).to_numpy()
        L=np.hypot(rho,H)
        return L,np.c_[np.ones(len(t)),(rho/L)**2]
    def fit(t,fixed):
        L,A=design(t);y=t.r_med.values-L
        if fixed:
            slope=np.linalg.lstsq(A[:,1:],y-b0,rcond=None)[0][0]
            same(slope,A[:,1]@(y-b0)/(A[:,1]@A[:,1]),atol=1e-14,rtol=0)
            return np.array([b0,slope])
        return np.linalg.lstsq(A,y,rcond=None)[0]
    old=data(A/'parameters.json')
    L,X=design(st); ni=np.argmin(L)
    assert abs(st.r_med.iloc[ni]-H-b0)<1e-14 and X[ni,1]==0
    assert np.array_equal(np.digitize(abs(records.dx),[.8,2]),np.digitize(np.hypot(records.dx,records.dy),[.8,2]))
    res=[];allrows=[];out={}
    for fixed in [False,True]:
        key='fixed' if fixed else 'TableI'
        beta=fit(st,fixed)
        err=st.r_med.values-L-X@beta
        pred=np.array([L[i]+X[i]@fit(st.drop(i),fixed) for i in range(len(st))])
        cond=st.r_med.values-pred
        A0=X[:,1:] if fixed else X
        same(err/(1-np.diag(A0@np.linalg.pinv(A0))),cond,atol=1e-12,rtol=0)
        same(A0.T@err,0,atol=1e-13,rtol=0)
        for i,u in st.iterrows():
            allrows.append(dict(model=key,station=u.station,dx_m=u.dx,dy_m=u.dy,slant_m=L[i],sin2=X[i,1],median_m=u.r_med,residual_cm=err[i]*100,held_out_cm=cond[i]*100))
        E=[];Z=[]
        for i,k in enumerate(records.station):
            t=T[T.new_name==k]
            lr,xx=design(t)
            E.extend(t.rng.to_numpy()-(lr+xx@fit(records.drop(i),fixed)))
            Z.extend([int(np.digitize(abs(records.dx[i]),[.8,2.]))]*len(t))
        e=np.array(E);z=np.array(Z);assert len(e)==len(T) and np.isfinite(e).all()
        vr=np.array([np.mean(e[z==i]**2) for i in range(3)])
        if not fixed:
            same(beta,old['b2'],rtol=0,atol=1e-14)
            same(vr,old['vr2_26'],rtol=0,atol=1e-14)
        out[key]=dict(b2=beta.tolist(),vr2_26=vr.tolist(),zone_counts=np.bincount(z).tolist())
        rms=lambda v:float(100*np.sqrt(np.mean(v*v)))
        res.append(dict(method=key,b0_m=beta[0],b1_m=beta[1],fit_cm=rms(err),conditional_LOSO_cm=rms(cond),txn_loo_cm=rms(e),near_cm=rms(e[z==0]),mid_cm=rms(e[z==1]),far_cm=rms(e[z==2])))
    pd.DataFrame(res).to_csv(D/'calibration.csv',index=False)
    pd.DataFrame(allrows).to_csv(D/'station_residuals.csv',index=False,encoding='utf-8-sig')
    print(pd.DataFrame(res).to_string(index=False))
    store(D/'calibration.json',out)
    print('Frozen baseline and calibration verified',len(paths),'inputs')
if __name__=='__main__':run()

