"""Run with: python audit01.py /path/to/research/palo_validation_20261222 /path/to/awpl_rotation_info_20261221/results
Inputs from b681987 and a0274f1e respectively. No .npz bank regeneration. Run only on the reviewed kit."""
import numpy as np, pandas as pd, sys, tempfile, subprocess, hashlib, json
from pathlib import Path
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize_scalar
from scipy.stats import beta
from itertools import combinations
root,src=map(lambda x:Path(x).resolve(),sys.argv[1:3])
kit=root/'kit'
stage=root/'stage1/out'
def sh(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def csv(x):return pd.read_csv(stage/(x+'.csv'))
for nm,v in [('meas_drive_epochs','4d30c2920a273d9e6550060b339338deb904177593eb76a77c5c32c3cf3a410d'),('sim_grid_los','1162bb62ed6a380171bf89ac9dd8d5917f834fb4a1b8983a43619bbf50f45410')]:
    assert sh(src/(nm+'.csv.gz'))==v
manifest=root/'stage0/out/kit_sha256_before.txt'
if manifest.exists():
    items=manifest.read_text().strip().splitlines()
    for row in items:
        k,nm=row.split(' *./')
        assert sh(kit/nm)==k,nm
    print('kit hashes matched',len(items))
with tempfile.TemporaryDirectory() as tmp:
    nfiles=ncells=0
    subprocess.run([sys.executable,'-B',str(kit/'test_protocol.py')],check=True)
    subprocess.run([sys.executable,'-B',str(kit/'screen_angles.py'),'--source',str(src),'--out',tmp],stdout=subprocess.DEVNULL,check=True)
    for f in sorted((kit/'results').glob('*.csv')):
        old=pd.read_csv(f)
        new=pd.read_csv(Path(tmp)/f.name)
        pd.testing.assert_frame_equal(old,new,check_exact=True)
        nfiles+=1
        ncells+=old.select_dtypes('number').size
    print('exact reproduction files/cells',nfiles,ncells)
d=pd.read_csv(src/'meas_drive_epochs.csv.gz')
grid=pd.read_csv(src/'sim_grid_los.csv.gz').sort_values(['dx_m','dy_m','psi_deg'])
assert len(d)==8474 and len(grid)==102600 and np.all(d.R>0)
assert d.groupby('route').t.apply(lambda t:(np.diff(t)>0).all()).all()
def weights(knots,x):
    assert x.min()>knots.min() and x.max()<knots.max()
    return CubicSpline(knots,np.eye(len(knots)),bc_type='clamped')(x)
gx,gy,ga=[np.sort(grid[k].unique()) for k in ['dx_m','dy_m','psi_deg']]
assert np.allclose(np.diff(ga),5)
wx,wy=weights(gx,d.dx),weights(gy,d.dy)
# Independent tensor product, clamped derivatives in x/y, periodic at 360 deg.
kern=grid[['Hs_g','ds_dpsi']].to_numpy().reshape(len(gx)*len(gy),-1)
coef=np.empty((len(d),len(ga),2))
for i in range(0,len(d),512):
    sl=slice(i,i+512)
    xy=(wx[sl,:,None]*wy[sl,None,:]).reshape(len(wx[sl]),-1)
    coef[sl]=(xy@kern).reshape(len(xy),len(ga),2)
sp=CubicSpline(np.r_[ga,360],np.concatenate((coef,coef[:,:1]),axis=1),axis=1,bc_type='periodic')
ideal=pd.read_csv(kit/'results/ideal_design.csv').set_index('route')
a=np.arange(0,360,2.5)
A=pd.read_csv(kit/'results/all_angles.csv')
for route,h in d.groupby('route'):
    p=h.psi.to_numpy()
    best=minimize_scalar(lambda angle:-np.mean(np.sin(2*(p+np.deg2rad(angle)))**2),bounds=(-10,80),method='bounded').x%90
    assert abs(best-ideal.loc[route,'ideal_best_mean_deg_mod90'])<1e-4
    print(route,'ideal optimum deg',round(best,5))
    ang=(np.rad2deg(p[:,None])+a)%360
    j=(ang//5).astype(int)
    rem=(ang-j*5)[...,None]
    qm=0.
    for c in sp.c: qm=qm*rem+c[j,h.index.to_numpy()[:,None]]
    q,u=qm.transpose(2,0,1)/np.sqrt(h.R.to_numpy())[None,:,None]
    J=q*q
    # Orthogonal projection in whitened coordinates, including a free tag offset.
    free=np.mean((q-u*(u*q).sum(0)/(u*u).sum(0))**2,axis=0)
    b=A.query('route==@route').set_index('tag_deg').loc[a]
    for name,target in [('mean_J',J.mean(0)),('p05_J',np.percentile(J,5,axis=0)),('free_tag_offset_mean_J',free)]:
        ref=b[name].to_numpy()
        err=np.max(abs(target-ref))
        print(route,'independent 144-angle',name,'max absolute error',f'{err:.3g}')
        assert err<1e-5
    if route=='Loop':
        print('Loop +22.5 deg free offset',free[9])
        assert round(free[9],3)==.092
# Stage 1 summary validation, independent of kit interpolation. No claim of FFD re-simulation.
df=csv('all_angles_direct')
assert len(df)==432 and len(df.drop_duplicates(['route','tag_deg']))==432
obj=csv('criteria_direct_f257').set_index('tag_deg').loc[a]
def metrics(z):
    return {'equal_route_mean':z.mean_J.mean(),'worst_route_mean':z.mean_J.min(),'worst_route_p05':z.p05_J.min(),'worst_60s_mean_J':z.min_60s_mean_J.min()}
def grp(df,sfx):return pd.DataFrame(metrics(df.rename(columns={k+sfx:k for k in ['mean_J','p05_J','min_60s_mean_J']}).groupby('tag_deg')))
gd=grp(df,'_f257')
assert np.allclose(gd,obj[gd.columns],rtol=2e-7)
for k in gd:
    for m in [1,2]:
        check=np.array([gd[k].loc[(x+2.5*np.arange(-m,m+1))%360].min() for x in a])
        assert np.allclose(check,obj[f'{k}_robust_{2.5*m:g}deg'],rtol=2e-7)
    print(k, 'optimum, value:',(gd[k].idxmax()+180)%360-180,gd[k].max())
for route,d in df.groupby('route'):
    r=d.set_index('signed_tag_deg').mean_J_f257
    print(route,'direct +45/0',r[45]/r[0])
for k,g in csv('t3_freq').groupby('case'):
    def blocks(sfx):
        return np.vstack((grp(g.filter(regex='^tag_deg$|^(mean_J|p05_J|min_60s_mean_J)'+sfx+'$'),sfx).T.to_numpy(),*[g.pivot(index='route',columns='tag_deg',values=v+sfx).to_numpy() for v in ('mean_J','p05_J','min_60s_mean_J')]))
    x,y=blocks(''),blocks('_ref')
    flips=sum(np.count_nonzero((x[:,i]-x[:,j])*(y[:,i]-y[:,j])<=0) for i,j in combinations(range(9),2))
    assert flips==0
    print(k,'pair rank inversions /468',flips,'max P05 rel. %',max(abs(g.p05_J/g.p05_J_ref-1))*100)
for order in [1,3]:
    b,c=csv(f't1b_order{order}'),csv(f't1c_order{order}')
    print('interpolation order',order,'T1b error ratio',b.err_ratio.min(),b.err_ratio.max(),'step ratio',b.step_ratio.min(),b.step_ratio.max(),'T1c max rel. by cm',c.groupby('h_cm').rel_rms_chain.max().to_dict())
j=csv('t6_jeff_f257')
assert len(j)==162 and not j.duplicated(['route','signed_tag_deg','sigma_deg']).any()
for (r,s),h in j.groupby(['route','sigma_deg']):
    x=h.set_index('signed_tag_deg')
    assert np.allclose(x.J_eff_f257/x.J_eff_f257[0],x.ratio_vs_0deg_f257,rtol=2e-7)
    if r=='Loop':print('Loop J ratio +45/0, tag prior',s,x.ratio_vs_0deg_f257[45])
for key,h in j.groupby(['route','signed_tag_deg']):
    assert np.all(np.diff(h.sort_values('sigma_deg').J_eff_f257)<0)
w=csv('t7_pairs')
mask=(w.a==22.5)&(w.b==-22.5)
print('paired within-route envelopes',w[mask][['metric','point','lo','hi']].to_string(index=False))
# Synthetic invalid input probes on the existing kit. No robot observations.
sys.dont_write_bytecode=True
sys.path.insert(0,str(kit))
import certify_area
dom=pd.DataFrame(dict(cell=['C'],heading=['N'],area_m2=[1.0]))
lay=pd.DataFrame(dict(layout=['A'],n_installed=[1],k_active=[1]))
r=pd.DataFrame(dict(cell='C',heading='N',layout='A',block=[str(i) for i in range(59)],expected_samples=1))
v=r.drop(columns='expected_samples').assign(actual_samples=1,all_valid=1,max_position_m=.1,max_heading_deg=1,max_task_m=99.,max_age_s=.2)
cf=dict(alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=5,max_age_s=.5,max_task_m=.3)
def accepted(v,cf,r=r,lay=lay):
    g,c,s=certify_area.evaluate(dom,lay,r,v,cf)
    return len(s)==1 and bool(s.all_cells_pass.iloc[0])
assert not accepted(v,cf)
mistyped=cf.copy()
mistyped['max_task']=mistyped.pop('max_task_m')
print('WARNING invalid task key with 99m task accepted',accepted(v,mistyped))
print('WARNING infinite position limit with 99m error accepted',accepted(v.assign(max_position_m=99.),dict(cf,max_position_m=np.inf,max_task_m=None)))
r2=r.copy()
r2.loc[58,'block']='01'
print('WARNING treating 1 and 01 as separate visits accepted',accepted(v.assign(block=r2.block),dict(cf,max_task_m=None),r2))
print('WARNING worst_lcb column drops layout', not accepted(v,dict(cf,max_task_m=None),lay=lay.assign(worst_lcb=0.)))
print('Bounds n58/59',beta.ppf(.05,58,1),beta.ppf(.05,59,1))

assert accepted(v,dict(cf,max_task_m=None),lay=lay.assign(n_installed=3,anchor_ids='A'))
print('WARNING one anchor ID for n_installed=3 accepted',True)
