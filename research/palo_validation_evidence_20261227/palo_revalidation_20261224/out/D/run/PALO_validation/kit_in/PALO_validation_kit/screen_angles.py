"""Screen tag mounting yaw using the exported, anchor-fixed LoS FFD grid.
Only geometry-conditioned information. No measurement synthesis, RT or EKF.
Use --source with either a results directory or its parent.
"""
from pathlib import Path
import argparse, hashlib
import numpy as np
import pandas as pd
from scipy.ndimage import spline_filter, map_coordinates

FILES = {
 'meas_drive_epochs.csv.gz':'4d30c2920a273d9e6550060b339338deb904177593eb76a77c5c32c3cf3a410d',
 'sim_grid_los.csv.gz':'1162bb62ed6a380171bf89ac9dd8d5917f834fb4a1b8983a43619bbf50f45410'}
ROUTES=['Loop','Zigzag','B']
def sample_grid(grid,d,order=3,field='Hs_g'):
    # Pad only the angular axis periodically. x and y never leave the grid.
    g=grid.sort_values(['dx_m','dy_m','psi_deg'])
    axes=[np.sort(g[c].unique()) for c in ('dx_m','dy_m','psi_deg')]
    for ax,n,a,b in zip(axes,[75,19,72],[-3.6,-.9,0],[.1,.1,5.]):
        assert len(ax)==n and np.allclose(ax,a+b*np.arange(n))
    assert not g.duplicated(['dx_m','dy_m','psi_deg']).any()
    w=g[field].to_numpy().reshape(75,19,72)
    w=np.pad(w,((0,0),(0,0),(14,14)),mode='wrap')
    if order==3: w=spline_filter(w,order=3,mode='mirror')
    x=(d.dx.to_numpy()+3.6)*10; y=(d.dy.to_numpy()+.9)*10
    a=np.rad2deg(d.psi.to_numpy())
    assert x.min()>=0 and x.max()<=74 and y.min()>=0 and y.max()<=18
    def at(angle):
        return map_coordinates(w,[x,y,14+((a+angle)%360)/5],order=order,mode='mirror',prefilter=False)
    return at
def main(src,out):
    if not (src/'meas_drive_epochs.csv.gz').exists(): src=src/'results'
    out.mkdir(exist_ok=True,parents=True)
    for f,h in FILES.items():
        if hashlib.sha256((src/f).read_bytes()).hexdigest()!=h:
            raise ValueError(f+' has changed. Recheck model and sign conventions before updating this version.')
    d,g=[pd.read_csv(src/f) for f in FILES]
    assert len(d)==8474 and len(g)==102600 and (d.R>0).all()
    assert d.groupby('route').size().to_dict()==dict(Loop=4724,Zigzag=1215,B=2535)
    at=sample_grid(g,d); linear=sample_grid(g,d,1); beta=sample_grid(g,d,3,'ds_dpsi')
    assert np.max(np.abs(at(0)-at(360)))<1.e-8
    q0=at(0); qref=d.Hg_LoS.to_numpy(); R=d.R.to_numpy(); psi=d.psi.to_numpy()
    ix={k:np.flatnonzero(d.route.to_numpy()==k) for k in ROUTES}
    check=[]; theory=[]
    for k,i in ix.items():
        z=np.mean(np.exp(4j*psi[i]))
        theory.append(dict(route=k,m4_abs=abs(z),arg4_deg=np.angle(z,deg=True),
            ideal_best_mean_deg_mod90=(45-np.angle(z,deg=True)/4)%90,ideal_best_mean=(1+abs(z))/2))
        orig=np.mean(qref[i]**2/R[i]); pred=np.mean(q0[i]**2/R[i])
        check.append(dict(route=k,n=len(i),original_LoS=orig,interpolated_LoS=pred,
            rel_diff_pct=100*(pred/orig-1),q_rmse=np.sqrt(np.mean((qref[i]-q0[i])**2)),
            original_M4=np.mean(d.Hg_M4.to_numpy()[i]**2/R[i])))
    c=pd.DataFrame(check); assert c.rel_diff_pct.abs().max()<0.003
    c.to_csv(out/'baseline_check.csv',index=False,float_format='%.8g')
    pd.DataFrame(theory).to_csv(out/'ideal_design.csv',index=False,float_format='%.8g')
    rows=[]; mean_rows=[]; windows=[]
    for a in np.arange(0.,360.,2.5):
        q=at(a); u=beta(a); J=q*q/R; jl=linear(a)**2/R
        ideal=np.sin(2*(psi+np.deg2rad(a)))**2
        scores=[]
        for k,i in ix.items():
            scores.append(J[i].mean())
            # Schur complement of one unconstrained, constant unknown mounting offset.
            # All other states held known. R is the original C6 diagonal proxy.
            A=np.sum(J[i]); B=(q[i]*u[i]/R[i]).sum(); C=(u[i]**2/R[i]).sum()
            assert C>0 and A-B**2/C>=-1e-7
            t=d.t.to_numpy()[i]; bins=(t//60).astype(int)
            n=np.bincount(bins); wsum=np.bincount(bins,weights=J[i])
            means=wsum[n>=30]/n[n>=30]
            # Extra diagnostic: complete windows in the observed span, shifted every 1 s.
            # Report low-count windows, never infer reception or service from these results.
            assert np.all(np.diff(t)>=0)
            for dur in (30,60,90):
                starts=np.arange(np.ceil(t[0]),np.floor(t[-1]-dur)+1,1.)
                lo,hi=[np.searchsorted(t,z) for z in (starts,starts+dur)]
                count=hi-lo; sel=count>=30
                cs=np.r_[0.,np.cumsum(J[i])]
                mv=(cs[hi[sel]]-cs[lo[sel]])/count[sel]
                windows.append(dict(route=k,tag_deg=a,signed_tag_deg=(a+180)%360-180,duration_s=dur,
                        windows=len(starts),under_30=int((~sel).sum()),weakest_start_s=starts[sel][mv.argmin()],
                        min_rolling_mean_J=mv.min()))
            rows.append(dict(route=k,tag_deg=a,ideal_mean=ideal[i].mean(),ideal_lt_0p1_pct=100*(ideal[i]<.1).mean(),
                             mean_J=J[i].mean(),free_tag_offset_mean_J=(A-B**2/C)/len(i),min_60s_mean_J=means.min(),p05_J=np.quantile(J[i],.05),median_J=np.median(J[i]),
                             pct_J_lt_1=100*(J[i]<1).mean(),linear_mean_J=jl[i].mean()))
        mean_rows.append(dict(tag_deg=a,equal_route_mean=np.mean(scores),worst_route_mean=min(scores),
                         pooled_mean=J.mean(),worst_route_p05=min(np.quantile(J[i],.05) for i in ix.values())))
    win=pd.DataFrame(windows)
    win.to_csv(out/'rolling_windows.csv',index=False,float_format='%.8g')
    r=pd.DataFrame(rows); f=pd.DataFrame(mean_rows)
    f['worst_60s_mean_J']=f.tag_deg.map(r.groupby('tag_deg').min_60s_mean_J.min())
    for dur,z in win.groupby('duration_s'):
        f[f'worst_rolling_{dur}s_mean_J']=f.tag_deg.map(z.groupby('tag_deg').min_rolling_mean_J.min())
    for steps in [1,2]:
        for col in ['worst_route_mean','worst_route_p05','equal_route_mean','worst_60s_mean_J']:
            f[f'{col}_robust_{steps*2.5:g}deg']=np.min([np.roll(f[col],j) for j in range(-steps,steps+1)],axis=0)
    for frame in [r,f]: frame.insert(frame.columns.get_loc('tag_deg')+1, 'signed_tag_deg', (frame.tag_deg+180)%360-180)
    r.to_csv(out/'all_angles.csv' ,index=False,float_format='%.8g')
    f.to_csv(out/'criteria.csv',index=False,float_format='%.8g')
    t=r[r.tag_deg.isin([0,20,22.5,25,45,315,335,337.5,340])].copy()
    t.to_csv(out/'candidates.csv',index=False,float_format='%.8g')
    print(c.to_string(index=False));print(t.round(4).to_string(index=False))
    print(pd.DataFrame(theory))
    print(pd.DataFrame([dict(criterion=col,tag_deg=f.signed_tag_deg[f[col].idxmax()],score=f[col].max()) for col in f.columns[2:]]).to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('screen_output'))
    a=p.parse_args(); main(a.source,a.out)
