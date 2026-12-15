"""R13, CIR v5: frozen C6 EKF with one R5-LOSO kappa_s per (method, model)."""
from pathlib import Path
import sys,os,json,time,hashlib,shutil,tempfile
import numpy as np,pandas as pd
a=Path(__file__).resolve().parent
w=a.parent
v=w/'v5';ext=v/'extract-1'
snapshot=w/'publish/research/cir_ekf_b_c2_20261215'
stage=snapshot/'stage'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def csv(p):return pd.read_csv(p,float_precision='round_trip')
m=read(v/'manifest.json')
assert sha(v/'cir_purification_v5.py')==m['executed']
sys.path.insert(0,str(v))
import cir_purification_v5 as b
measures=['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']
def policies():
    z=csv(ext/'zone_table_v5.csv').set_index(['model','calibration','zone']).sort_index()
    out={}
    for kind in b.MODELS:
        for method in b.METHODS:
            tab=z.loc[(kind,method)].loc[list(b.ZONES)]
            assert tab.n_poses.tolist()==[215,288,392]
            rho=tab.c1_lag1_loso.to_numpy()
            k=tab.kappa_s_sweep.to_numpy()
            assert np.all(k==k[0]) and np.all(rho==rho[0]) and abs(rho[0])<1
            np.testing.assert_allclose((1+rho)/(1-rho),k,rtol=0,atol=1e-12)
            rss=tab.loso_s_rms.to_numpy()**2+tab.sigma_p.to_numpy()**2
            np.testing.assert_allclose(tab.R_ss,rss,rtol=0,atol=1e-14)
            out[kind,method]=(rss,float(k[0]),float(rho[0]))
    return out
def execute(run,basis,folder,check=False):
    with tempfile.TemporaryDirectory(dir=folder) as t:
        scratch=Path(t)
        for fn in ['sweep_txn.pkl','mapicp_B.pkl','mapicp_C2.pkl']:
            src=stage/'work'/fn
            assert sha(src)==m['inputs']['stage/work/'+fn]
            shutil.copyfile(src,scratch/fn)
        (scratch/'out').mkdir()
        os.environ.update(BC2_ROOT=str(stage/'inputs'),BC2_WORK=t,WORK=t,SR_ROOT=str(stage/'short_inputs'),SR_WORK=t,EQ5_DATA=str(stage/'eq5'))
        os.environ.pop('TRUTH_DELTA',None)
        sys.path[:0]=[str(stage/'code'),str(stage/'code/rs')]
        import common_rs as rs
        from ekf_v2 import GATE,SEEDS
        assert GATE==10.83 and list(SEEDS)==list(range(10,30))
        assert 'else: Rv=kappa_s*rs(St[:,0],St[:,1])' in rs.src and b.KAPPA_S_BASE==7.309
        ekf=b.build_cont_ekf(rs)
        coeff=csv(ext/'station_model_v5.csv').set_index(['calibration','station'])
        policy=policies()
        rs.use_run(run)
        u,truth,base=rs.load_run(run)
        f=pd.read_csv(ext/f'rf_txn_{run}_v5.csv')
        orig=pd.read_csv(stage/f'inputs/ekf_export/rf_txn_{run}.csv')
        pd.testing.assert_frame_equal(orig,f[orig.columns],check_exact=True,check_dtype=False)
        f=f[f.ok==True].copy()
        np.testing.assert_array_equal(f.txn,base.txn)
        valid=f.s_common_valid.to_numpy()
        assert valid.sum()=={'B':2695,'C2':1407}[run]
        first=rs.STARTS.loc[run].p01_mono
        t0=dict(rs.bases(run,base,truth))['R2'] if basis=='R2' else float(first)+b.BOX_OFFSET[run]
        t1=min(base.t.max(),truth.t.max())
        assert b.KAPPA_R_SWEEP==6.98
        rrr=rs.RR['elev']*6.98
        results=[];stats=[];times=None
        for model in (['M5'] if check else b.MODELS):
            for method in ([b.METHODS[0],b.METHODS[2]] if check else b.METHODS):
                if os.environ.get('MANAGED_PROCESS_STOP_FILE') and Path(os.environ['MANAGED_PROCESS_STOP_FILE']).exists():raise SystemExit(2)
                s=f['s_'+method].to_numpy(float)
                np.testing.assert_array_equal(np.isfinite(s),valid)
                st=rs.ST.copy(deep=True)
                st[b.COEFFICIENTS]=coeff.loc[method].loc[st.station,b.COEFFICIENTS].to_numpy(float)
                geom=rs.Model4(b.merge_26_to_22_stations(st),model,'elev')
                rss,ks,rho=policy[model,method]
                if check:ks=7.309
                per,ex,_,(tt,h,xy,ne)=ekf(U=u,X=base.assign(s=s),Tr=truth,model=geom,arm='H2',t0=t0,t1=t1,rss=rss,rrr=rrr,dyf=b.DYF,variant='A',kappa_s=ks,zupt=True,s_far_off=False,cont_r=True)
                assert all(np.isfinite(y).all() for y in (tt,h,xy,ne))
                assert np.all(np.diff(tt)>0) and tt[0]>=t0 and tt[-1]<=t1
                if times is None:times=tt
                np.testing.assert_array_equal(tt,times)
                np.testing.assert_array_equal(per.seed,np.arange(10,30))
                mask=(tt-tt[0])>(tt[-1]-tt[0]-60.)
                arr=np.c_[np.sqrt(np.mean(h**2,axis=0)),100*np.sqrt(np.mean(xy**2,axis=0)),np.sqrt(np.mean(h[mask]**2,axis=0)),np.mean(ne,axis=0)]
                np.testing.assert_allclose(per.head_rmse,arr[:,0],atol=1e-12,rtol=0)
                np.testing.assert_allclose(100*per.xy_rmse,arr[:,1],atol=1e-12,rtol=0)
                keys=dict(run=run,basis=basis,model=model,method=method,kappa_s=ks,c1_r5=rho,n_eval_txn=len(tt))
                for seed,vals in zip(per.seed,arr,strict=True):results.append(dict(**keys,seed=seed,**dict(zip(measures,vals))))
                stats.append(dict(**keys,**{k:float(y) for k,y in ex.items() if np.isscalar(y) and isinstance(y,(float,int,np.number)) and np.isfinite(y)}))
                print(run,basis,model,method,ks,np.median(arr,axis=0),flush=True)
        df=pd.DataFrame(results)
        df.to_csv(folder/f'{run}_seeds.csv',index=False)
        pd.DataFrame(stats).to_csv(folder/f'{run}_stats.csv',index=False)
        return dict(run=run,basis=basis,t0=t0,t1=t1,n_txn=len(times),eval_time_sha256=hashlib.sha256(times.tobytes()).hexdigest(),n_rows=len(df))

