import io, json, glob, numpy as np, pandas as pd
from scipy.interpolate import RegularGridInterpolator
from c_lib import *
from c_lib import _z
rms=lambda v: float(np.sqrt(np.mean(np.square(v)))); wr=lambda v,w: float(np.sqrt(np.average(np.square(v),weights=w)))
P3R=RES+'/P3/runs'; PSI=np.arange(0,360,5.0); A=M.RT_ANCHOR; bk=bank()
def fit(s,psi=PSI):
    B=np.column_stack((np.ones(len(psi)),np.cos(2*np.deg2rad(psi)),np.sin(2*np.deg2rad(psi)))); c=np.linalg.lstsq(B,s.T,rcond=None)[0].T
    return c[...,0],np.hypot(c[...,1],c[...,2]),np.rad2deg(np.arctan2(c[...,2],c[...,1]))/2
# --- my own psi-72 station values
g='02_simulation/results/'; pw=pd.read_csv(io.BytesIO(_z.read(g+'POWER.csv'))); p0=pd.read_csv(RES+'/P0/runs/pose_levels/pose_levels_899.csv')
m=p0.merge(pw,left_on=['station','rf_dir'],right_on=['attempt','rf_dir'],suffixes=('_p0',''))
rows=[]; paths=[]
for r in json.loads(_z.read(g+'RUN_MANIFEST.json'))['receipts']:
    t=load(io.BytesIO(_z.read(g+r['path']))); d,i0=describe(t,(r['x_m'],r['y_m']),A); h=synth(bk,t,PSI); lab=np.array([x['label'] for x in d]); dup=np.array([x['dup'] for x in d])
    s0=my_s(h[i0]); rho=np.sqrt((abs(h)**2).sum((1,2,3))/(abs(h[i0])**2).sum()); rr=float(np.hypot(r['x_m']-A[0],r['y_m']))
    S=lambda mask: my_s(h[mask].sum(0)); dr=np.arange(len(lab))==i0
    row=dict(task=r['task'],dx=r['x_m']-A[0],r_m=rr,n899=int(((m.x_m==r['x_m'])&(m.y_m==r['y_m'])).sum()),rt_full=rms(S(np.ones(len(lab),bool))-s0),rt_nodup=rms(S(~dup)-s0),rt_floor=rms(S(dr|(lab=='floor'))-s0),rt_wall=rms(S(dr|(np.isin(lab,['left','right'])&~dup))-s0))
    b0,e0,p0_=fit(s0); bf,ef,pf=fit(S(np.ones(len(lab),bool))); row.update(db=bf-b0,deta=ef-e0,dpsi0=(pf-p0_+90)%180-90)
    BETA=np.exp(1j*np.deg2rad(np.arange(16)*22.5))
    for i in np.flatnonzero(np.isin(lab,['floor','left','right'])&~dup):
        sb=np.array([my_s(h[i0]+b*h[i]) for b in BETA]); pb=np.array([fit(x)[2] for x in sb]); dps=(pb-p0_+90)%180-90
        paths.append(dict(task=r['task'],r_m=rr,label=lab[i],seq=d[i]['seq'],tau_ns=d[i]['tau_ns'],rho=rho[i],ph_ds_rms=rms(sb-s0),ph_dpsi_rms=rms(dps),one_ds=rms(sb[0]-s0)))
    rows.append(row)
R=pd.DataFrame(rows).set_index('task'); W=pd.DataFrame(paths); W['type']=W.label.replace({'left':'wall','right':'wall'})
a=pd.read_csv(P4+'/runs/p3_vs_corridor_station.csv').set_index('task'); ap=pd.read_csv(P4+'/runs/p3_vs_corridor_paths.csv')
print('psi72 station RT vs author max diff:',{k:float(abs(R[k]-a[k]).max()) for k in ('rt_full','rt_nodup','rt_floor','rt_wall')},'n899 equal',bool((R.n899==a.n899).all()))
print('path count mine/author',len(W),len(ap),' tau/rho max diff', float(abs(np.sort(W.tau_ns)-np.sort(ap.tau_ns)).max()), float(abs(np.sort(W.rho)-np.sort(ap.rho)).max()),' ph_ds_rms', float(abs(np.sort(W.ph_ds_rms)-np.sort(ap.ph_ds_rms)).max()))
print('weighted899 RT:',{k:round(wr(R[k],R.n899),5) for k in ('rt_full','rt_nodup','rt_floor','rt_wall')})
fl=W[W.type=='floor'].groupby('task').ph_ds_rms.first(); print('floor phase-avg weighted899',wr(fl.reindex(R.index),R.n899))
print('station table (doc §2):'); print(R.loc[[0,1,4,9,12,16,20,26,30,31],['dx','db','deta','dpsi0','rt_full']].round(3).to_string())
print('|dpsi0| for |dx|<=1.3:',abs(R.dpsi0[abs(R.dx)<=1.3]).max(),' beyond 3.3:',np.round(R.dpsi0[abs(R.dx)>=3.3].to_numpy(),2), 'all:',np.round(R.dpsi0.to_numpy(),2))
print(W[W.task.isin([1,26])][['task','label','seq','tau_ns','rho','ph_ds_rms','ph_dpsi_rms']].round(4).to_string())
# --- P3 prediction with choices varied
s=pd.read_csv(P3R+'/condition_summary.csv'); s=s[s.kind=='sweep']
def predict(phi,mats=dict(floor='concrete',wall='plasterboard'),clip=True):
    out={}
    for gname,mat in mats.items():
        q=s[(s.geom==gname)&(s.material==mat)&(s.phi==phi)&(s.group=='main')].assign(tau=lambda v:v.tau_ns.round(3)).pivot_table(index=['r','tau'],columns='rho',values='ds_rms'); q.insert(0,0.0,0.0)
        ax=[q.index.levels[0].to_numpy(),q.index.levels[1].to_numpy(),q.columns.to_numpy(float)]; it=RegularGridInterpolator(ax,q.to_numpy().reshape([len(x) for x in ax]))
        w=W[W.type==gname]; p=it(np.column_stack([np.clip(w.r_m,.3,3),np.clip(w.tau_ns,.4,6),np.clip(w.rho,0,5)]))
        out[gname]=pd.Series(p**2,index=w.task).groupby(level=0).sum().pow(.5).reindex(R.index).fillna(0)
    out['total']=np.hypot(out['floor'],out['wall']); return out
for phi in (0,45,-45,90):
    o=predict(phi); print(f'phi={phi}: weighted899 floor {wr(o["floor"],R.n899):.4f} wall {wr(o["wall"],R.n899):.4f} total {wr(o["total"],R.n899):.4f}  corr(total,rt_full) {np.corrcoef(o["total"],R.rt_full)[0,1]:.3f} ratio rt_nodup/p3 min/med/max {np.round(np.quantile(R.rt_nodup/o["total"],[0,.5,1]),2)}')
for mats in (dict(floor='metal',wall='metal'),dict(floor='plasterboard',wall='concrete')):
    o=predict(0,mats); print(mats,f'total {wr(o["total"],R.n899):.4f}')
o=predict(0); print('author p3 cols max diff',float(abs(o['floor']-a.p3_floor).max()),float(abs(o['wall']-a.p3_wall).max()))
k=R.n899>0; print('restricted to 27 stations with 899 poses: corr',np.corrcoef(o['total'][k],R.rt_full[k])[0,1],' ratio range',np.round(np.quantile((R.rt_nodup/o['total'])[k],[0,.5,1]),2),' within P3 r<=3:',np.round(np.quantile((R.rt_nodup/o['total'])[R.r_m<=3.0],[0,.5,1]),2), 'n',int((R.r_m<=3).sum()))
print('weighted899 restricted to r<=3.0 m: p3',wr(o['total'][R.r_m<=3],R.n899[R.r_m<=3]),'rt_full',wr(R.rt_full[R.r_m<=3],R.n899[R.r_m<=3]),' r>3 only: p3',wr(o['total'][R.r_m>3],R.n899[R.r_m>3]),'rt',wr(R.rt_full[R.r_m>3],R.n899[R.r_m>3]))
# --- B5 inverse spot check with my own synthesis/LE on P3 shards
parts=[np.load(f) for f in sorted(glob.glob(P3R+'/full/shard_*.npz'))]; print({k:parts[0][k].shape for k in parts[0].files})
T={k:np.concatenate([p[k] for p in parts]) for k in ('cond','jones','tau','ang')}; node=parts[0]['node_freq_hz']; cd=pd.read_csv(P3R+'/conditions.csv').set_index('cond'); G=pd.read_csv(P4+'/runs/inverse_grid.csv')
RHO=np.r_[np.arange(.05,1,.05),np.arange(1,5.01,.25)]; worst=0
for geom,mat,r_,tau_ in (('floor','concrete',3,0.8),('floor','concrete',2,1.0),('floor','concrete',1,1.4),('wall','plasterboard',3,1.8),('wall','plasterboard',2,2.2),('floor','concrete',3,0.4),('wall','plasterboard',1,0.4)):
    c=cd[(cd.group=='main')&(cd.geom==geom)&(cd.material==mat)&(cd.r==r_)&(cd.phi==0)&np.isclose(cd.tau_ns,tau_)].index[0]; i=int(np.flatnonzero(T['cond']==c)[0])
    t=dict(jones=T['jones'][i],node_freq_hz=node,present=None,tau=T['tau'][i],ang=T['ang'][i]); h=synth(bk,t,PSI); i0=int(np.argmin(t['tau'])); Hd,Hr=h[i0],h[1-i0]
    s0=my_s(Hd); a_=(np.roll(s0,-1)-np.roll(s0,1))/np.deg2rad(10); k=abs(a_)>=1; r0=np.sqrt((abs(Hr)**2).sum()/(abs(Hd)**2).sum()); need={}
    for rho in RHO:
        ds=np.array([my_s(Hd+rho/r0*np.exp(1j*b)*Hr)-s0 for b in np.arange(8)*np.pi/4]); e=abs(np.rad2deg(ds[:,k]/a_[k])); g_=G[(G.geom==geom)&(G.r==r_)&np.isclose(G.tau_ns,tau_)&np.isclose(G.rho,rho)].iloc[0]
        worst=max(worst,abs(rms(ds)-g_.ds_rms)/g_.ds_rms,abs(np.median(e)-g_.he_med)/g_.he_med)
        if rms(ds)>=.35 and 'ds' not in need: need['ds']=round(rho,2)
        if np.median(e)>=5 and 'he' not in need: need['he']=round(rho,2)
    print(geom,r_,tau_,'natural rho',round(r0,3),'need rho',need)
print('inverse grid spot-check worst relative diff',worst)
N=pd.read_csv(P4+'/runs/inverse_required_rho.csv')
for tau_ in (.4,.8,1.2,2.0,4.0):
    q=N[np.isclose(N.tau_ns,tau_)]; print(tau_,{(g_,k):(q[q.geom==g_][k].min(),q[q.geom==g_][k].max(),int(q[q.geom==g_][k].isna().sum())) for g_ in('floor','wall') for k in('rho_ds_rms','rho_he_med')})
print('ds_rms_at_he5 tau<=2:',N[N.tau_ns<=2].ds_rms_at_he5.min(),N[N.tau_ns<=2].ds_rms_at_he5.max())
