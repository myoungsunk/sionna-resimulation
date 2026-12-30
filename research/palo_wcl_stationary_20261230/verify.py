"""Reproduce the stationary checks, R5 comparison and Table I. Angles in CSV are degrees.
python verify.py
python verify.py --replay-zip ../palo_a1a2_validation_20261230/reference/input/replay.zip
The optional ZIP is read as data only. There is no EKF rerun.
"""
import hashlib, io, json, argparse, zipfile
from pathlib import Path
import pandas as pd
import numpy as np
from scipy.optimize import minimize_scalar

HERE = Path(__file__).resolve().parent
I, O = HERE/'input', HERE/'results'
O.mkdir(exist_ok=True)
def read(name): return pd.read_csv(I/name,float_precision='round_trip')
def save(table,name): table.to_csv(O/(name+'.csv'),index=False,float_format='%.12g',lineterminator='\n')
def rms(x): return float(np.sqrt(np.mean(np.asarray(x)**2)))
def wrap(x): return (x+90)%180-90
def corr(x,y): return float(np.corrcoef(x,y)[0,1])
def design(deg):
    x=np.deg2rad(deg)*2
    return np.column_stack((np.ones(len(x)),np.cos(x),np.sin(x)))
def axis(q): return np.rad2deg(np.arctan2(q[...,2],q[...,1]))/2
def solve(X,y):
    assert np.linalg.matrix_rank(X)==3
    return np.linalg.lstsq(X,y,rcond=None)[0]

def r5_check():
    # Independent physical-location test, all visits to a location omitted together.
    raw=read('poses.csv')
    visits=[]
    for label,d in raw.groupby('station'):
        y=d.s_PRIMARY.to_numpy()
        visits.append([label,*solve(design(d.psi_deg),y),y.mean()])
    by_visit=pd.DataFrame(visits,columns=['label','c','a','b','smean']).set_index('label')
    params=[]; records=[]
    for row in ref.itertuples():
        params.append(by_visit.loc[row.station.split('+')].mean().to_numpy())
    params=np.asarray(params)
    assert len(raw)==895 and len(by_visit)==26
    np.testing.assert_allclose(params[:,:3],Q,rtol=0,atol=1e-10)
    for j in range(1,len(U)-1):
        train=np.arange(len(U))!=j
        k=ref.station.iloc[j].split('+')
        d=raw[raw.station.isin(k)]
        v=np.array([np.interp(U[j],U[train],a[train]) for a in params.T])
        z=design(d.psi_deg)@v[:3]
        records.extend(zip([j]*len(d),d.pose_row,d.s_PRIMARY,np.repeat(v[3],len(d)),z))
    t=pd.DataFrame(records,columns=['station_index','pose_row','s','mean_pred','H2_pred'])
    assert len(t)==835 and t.pose_row.nunique()==835
    save(t,'R5_interior_LOSO')
    return [rms(t.s-t[a]) for a in ['mean_pred','H2_pred']]

def stops():
    records=[]; folds=[]
    for label,d in data.groupby('station'):
        u=d.u.iloc[0]; n=len(d)
        y=d.s.to_numpy(); psi=d.psi.to_numpy(); X=design(psi)
        assert np.all(d.angle%10==0)
        k=(d.angle.to_numpy()//10)%2
        fit0=np.empty(n);fit2=np.empty(n)
        for t in [0,1]:
            test=k==t
            fit0[test]=y[~test].mean()
            fit2[test]=X[test]@solve(X[~test],y[~test])
        folds.extend(zip([label]*n,d.angle,psi,k,y,fit0,fit2))
        c,a,b=q=solve(X,y)
        J=np.array([0.,-b,a])/(2*(a*a+b*b))
        res=y-X@q
        se=np.rad2deg(np.sqrt((res@res)/(n-3)*(J@np.linalg.inv(X.T@X)@J)))
        # D and Dprime share the mean vector's offset and amplitude.
        chi=np.interp(u,U,np.unwrap(np.arctan2(Q[:,2],Q[:,1])))*90/np.pi
        bp=wrap(chi0-chi)
        def D(p): return mean[0]+eta*np.cos(2*np.deg2rad(p-chi0))
        d0=D(psi);dp=D(psi+bp)
        de=X@np.array([np.interp(u,U,z) for z in Q.T])
        np.testing.assert_allclose(dp,mean[0]+eta*np.cos(2*np.deg2rad(psi-chi)),atol=2e-14,rtol=0)
        for name,z in [('D',d0),('Dprime',dp),('E',de)]:
            np.testing.assert_allclose(z,d[name],atol=2e-7,rtol=0)
        # A diagnostic response shift fitted to a whole sweep, never used by the predictor.
        grid=np.arange(-90.,90.,.25)
        loss=((y[None,:]-D(psi[None,:]+grid[:,None]))**2).mean(axis=1)
        b0=grid[loss.argmin()]
        obs=wrap(minimize_scalar(lambda z:np.mean((y-D(psi+z))**2),bounds=(b0-.30,b0+.30),method='bounded').x)
        diff=dp-d0
        records.append(dict(station=label,lane=d.lane.iloc[0],no=int(d.no.iloc[0]),n=n,u=u,v=d.v.iloc[0],
            clamped=int(u<U[0] or u>U[-1]),c=c,amp=np.hypot(a,b),chi=axis(q),se_iid=se,chi_R5=chi,
            bias_pred_deg=bp,bias_fit_deg=obs,bias_error_deg=wrap(obs-bp),
            mse_D=np.mean((y-d0)**2),mse_Dprime=np.mean((y-dp)**2),mse_E=np.mean((y-de)**2),
            P_uniform=2*eta**2*np.sin(np.deg2rad(bp))**2,P_grid=np.mean(diff**2),
            cross=2*np.mean((y-dp)*diff),gain=np.mean((y-d0)**2-(y-dp)**2)))
    t=pd.DataFrame(folds,columns=['station','slot_deg','psi_deg','test_parity','s','mean_pred','H2_pred'])
    assert len(t)==1175 and not t.duplicated(['station','slot_deg']).any()
    save(t,'A1A2_angle_folds')
    z=pd.DataFrame(records)
    np.testing.assert_allclose(z.P_grid+z.cross,z.gain,atol=1e-13,rtol=0)
    save(z,'stations')
    return z,[rms(t.s-t[a]) for a in ['mean_pred','H2_pred']]

def sample(d,t):
    # Periodic linear interpolation. Interpolate measured and predicted sweeps identically.
    t=np.asarray(t)%360
    o=np.argsort(d.psi.to_numpy()%360)
    p=d.psi.to_numpy()[o]%360
    x=d[['s','D','Dprime','E']].to_numpy()[o]
    p=np.r_[p[-1]-360,p,p[0]+360]; x=np.vstack((x[-1],x,x[0]))
    j=np.searchsorted(p,t,side='right')
    ok=np.isclose(p[j-1],t)|((p[j]-p[j-1])<=25)
    return np.column_stack([np.interp(t,p,y) for y in x.T]),ok

def pairs():
    records=[]; matches=[]
    for r in read('pairs.csv').query("mode=='main'").itertuples():
        q=data[data.no==r.no]
        x=st[st.no==r.no].set_index('lane')
        l=x.loc['A1']; h=x.loc['A2']
        angle=lambda row:np.rad2deg(np.arctan2(row.v,row.u))
        assert l.u<0 and h.u<0
        np.testing.assert_allclose((angle(l)-angle(h)+180)%360-180,r.d_phi,atol=1e-6,rtol=0)
        dc=wrap(l.chi-h.chi)
        assert abs(dc-r.d_chi)<1e-6
        buf=[]
        for lane,sg in [('A1',1),('A2',-1)]:
            d=q[q.lane==lane]; other=q[q.lane!=lane]; t=d.psi.to_numpy()
            X=d[['s','D','Dprime','E']].to_numpy()
            a,i=sample(other,t); b,j=sample(other,t-sg*r.d_phi)
            # For either query direction orient the signed difference A1 minus A2.
            mask=i&j; delta=(sg*(X-b))[mask]
            buf.extend(delta)
            for t0,v in zip(t[mask],delta):
                matches.append([r.no,lane,t0,*v])
        Y=np.array(buf)
        rec=dict(pair=r.no,phi=r.d_phi,chi=dc,ratio=dc/r.d_phi,dr=r.dr,delta_c=l.c-h.c,
            delta_eta=l.amp-h.amp,se_diff=np.hypot(l.se_iid,h.se_iid),err_W=dc,err_R=wrap(dc-r.d_phi),
            n=len(Y),zero=rms(Y[:,0]))
        for j,k in enumerate(['D','Dprime','E'],1): rec[k]=rms(Y[:,0]-Y[:,j])
        records.append(rec)
    z=pd.DataFrame(records)
    assert len(z)==11 and len(matches)==726
    save(z,'pair_errors')
    save(pd.DataFrame(matches,columns=['pair','query_lane','query_deg','delta_s','delta_D','delta_Dprime','delta_E']),'signed_differences')
    return z

def drive_check(archive):
    # Reference-frame contrast residual, consecutive valid observations within each drive.
    out=[]
    with zipfile.ZipFile(archive) as z:
        a=json.loads(z.read('c6/coefficients.json'))['geometry']['drive_anchor_m'][0]
        for k in ['Loop','B','Zigzag','b_seam055','c2orig','c2a','c2s','c2t']:
            name={'Loop':'inputs_r30/b_loop3_rf.npz','Zigzag':'c6/inputs/Zigzag.npz','B':'inputs_r30/B_box.npz'}.get(k,'inputs_r30/'+k+'_rf.npz')
            with np.load(io.BytesIO(z.read(name)),allow_pickle=False) as f:
                od,x,tr=f['U'],f['X'],f['Tr']
            low=max(x[0,0],tr[0,0])-.5; high=min(x[-1,0],tr[-1,0])
            last=od[(od[:,0]<=high)&(od[:,0]>=low),0][-1]
            sel=(x[:,0]>=low)&(x[:,0]<=last)&np.isfinite(x[:,1])
            time,s=x[sel,0],x[sel,1]
            u=np.interp(time,tr[:,0],tr[:,1])-a
            psi=np.interp(time,tr[:,0],tr[:,3])
            c,b,d=[np.interp(u,U,t) for t in Q.T]
            err=s-(c+b*np.cos(2*psi)+d*np.sin(2*psi))
            out.append(dict(drive=k,n=len(err),rmse=rms(err),median_dt_s=np.median(np.diff(time)),lag1=corr(err[:-1],err[1:])))
    t=pd.DataFrame(out)
    save(t,'drive_residuals')
    print(t.round(5).to_string(index=False))

if __name__=='__main__':
    cmd=argparse.ArgumentParser()
    cmd.add_argument('--replay-zip',type=Path)
    args=cmd.parse_args()
    for line in (HERE/'INPUT_SHA256').read_text().splitlines():
        digest,path=line.split('  ',1)
        assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==digest,path
    data=read('frozen_predictions.csv');ref=read('stations_22.csv')
    cfg=json.loads((I/'final_model.json').read_text())
    U=np.array(cfg['knots_m']);Q=np.array(cfg['c_a_b'])
    np.testing.assert_allclose(Q,ref[['c0','a','b']],atol=1e-12,rtol=0)
    np.testing.assert_allclose(U,ref.dx,atol=1e-12,rtol=0)
    mean=Q.mean(axis=0);chi0=axis(mean);eta=np.linalg.norm(mean[1:])
    assert len(data)==1175 and data.station.nunique()==35 and len(ref)==22
    loo=r5_check();st,cv=stops();f=pairs()
    group=[]
    for name,d in [('all',st),('negative',st[st.u<0]),('nonnegative',st[st.u>=0]),('inside',st[st.clamped==0])]:
        group.append(dict(group=name,stops=len(d),poses=int(d.n.sum()),wins=int((d.gain>0).sum()),
            **{k:np.sqrt(np.average(d['mse_'+k],weights=d.n)) for k in ['D','Dprime','E']},
            shift_zero=rms(d.bias_fit_deg),shift_profile=rms(d.bias_error_deg),
            free_axis_constant=rms(wrap(d.chi-chi0)),free_axis_profile=rms(wrap(d.chi-d.chi_R5)),
            shift_r=corr(d.bias_pred_deg,d.bias_fit_deg),gain_r=corr(d.P_uniform,d.gain)))
    save(pd.DataFrame(group),'groups')
    xy=read('track_medians.csv').groupby('arm').head_deg.mean()
    save(pd.DataFrame([dict(arm=k,contrast=group[0].get(k,np.nan),heading_deg=xy[k]) for k in ['B','D','Dprime','E']]),'Table_I')
    rt=read('rt_p3.csv')
    metrics=dict(R5_LOSO=loo,A1A2_alternating=cv,paired=[rms(f.err_W),rms(f.err_R)],
        ratio=[float(f.ratio.min()),float(f.ratio.max())],RT_first_path=[float(rt.sec_fp.min()),float(rt.sec_fp.max())],
        max_abs_dr_m=float(f.dr.abs().max()),finite=[rms(f.zero),rms(f.D)],finite_wins=int((f.D<f.zero).sum()),
        without_11=[rms(f.loc[f.pair!=11,k]) for k in ['err_W','err_R','zero','D']],
        axis_deg=[float(axis(Q).min()),float(axis(Q).max())],common_axis_deg=float(chi0),
        median_sd=float(data.sd.median()),transactions=int(data.n.sum()),results=group)
    (O/'summary.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf8')
    print(json.dumps(metrics,indent=1))
    if args.replay_zip: drive_check(args.replay_zip)
