"""Generate independent checks and paired tables for BRIEFING_KO.md. No changes to the EKF."""
from datetime import datetime,timezone
from pathlib import Path
from zipfile import ZipFile
import sys,hashlib,json
import pandas as pd
import numpy as np

base=Path(__file__).resolve().parents[1]
dest=base/'briefing'
dest.mkdir(exist_ok=True)
inputs=set()
outputs=[]
def read(k):
    p=base/'tables'/(k+'.csv')
    inputs.add(p)
    return pd.read_csv(p)
def save(d,k):
    p=dest/(k+'.csv')
    d.to_csv(p,index=False,float_format='%.12g',lineterminator='\n')
    outputs.append(p)
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

p=base/'input/replay.zip'
inputs.add(p)
with ZipFile(p) as z:
    seed=pd.read_csv(z.open('results/primary_seeds.csv'))
    coef=pd.read_csv(z.open('results/observation_models.csv')).query("arm=='E'").sort_values('id')
    poses=pd.read_csv(z.open('c6/inputs/poses.csv')).set_index('pose_row')
    config=pd.read_csv(z.open('results/settings.csv')).query("arm in ['A','B','C','D','E']")
    assert config.loc[config.arm.isin(['C','D','E'])].iloc[:,1:].nunique().max()==1
    assert len(config)==5
assert seed.groupby(['drive','seed'])[['init_x_m','init_y_m','init_yaw_rad']].nunique().to_numpy().max()==1
assert len(seed)==800 and seed.groupby(['drive','seed']).arm.nunique().min()==5
drive=seed.pivot_table(index='drive',columns='arm',values='heading_deg',aggfunc='median')
strict=read('s6_direction')
drive['chi_only']=strict.groupby('drive').head_deg.median()
drive['D_minus_chi']=drive.D-drive.chi_only
drive['D_minus_E']=drive.D-drive.E
assert len(strict)==160 and (drive.D_minus_chi>0).all()
paired=seed.query("arm=='D'").merge(strict,on=['drive','seed'],validate='one_to_one')
drive['D_to_chi_seed_wins']=(paired.heading_deg>paired.head_deg).groupby(paired.drive).sum()
fac=read('s6_factors').pivot_table(index='drive',columns='model',values='head_deg',aggfunc='median')
for key in ['m00','m01','m10','m11']:
    drive[key+'_effect']=fac[key+'0']-fac[key+'1']
    assert (drive[key+'_effect']>0).all()
save(drive.reset_index(),'paired_by_recording')
head=drive[['A','B','C','D','chi_only','E']]
group=head.rename(index={'B':'Loop','c2orig':'Zigzag'}).groupby(level=0).mean()
robust=pd.DataFrame({'recordings_8':head.mean(),'route_groups_6':group.mean(),'without_loop_5':group.drop('Loop').mean(),
    'leave_one_group_min':pd.concat([group.drop(g).mean() for g in group.index],axis=1).min(axis=1),
    'leave_one_group_max':pd.concat([group.drop(g).mean() for g in group.index],axis=1).max(axis=1)})
save(robust.rename_axis('model').reset_index(),'route_sensitivity')
# Recompute the held-out predictions from the station response tensors. All visits to the held-out location are omitted.
x=coef.longitudinal_m.to_numpy()
w=coef[['c0','a','b']].to_numpy()
chi=np.unwrap(np.arctan2(w[:,2],w[:,1]))/2
save(pd.DataFrame(dict(u_m=x,offset=w[:,0],amplitude=np.hypot(w[:,1],w[:,2]),peak_direction_deg=np.rad2deg(chi))),'peak_direction')
rows=[]
held=read('s2_heldout').query('1<=id<=20')
for idx,subset in held.groupby('id'):
    keep=np.arange(len(x))!=idx
    r=poses.loc[subset.pose_row]
    np.testing.assert_allclose(subset.heading_deg,r.psi_deg,atol=1e-8)
    mu=w[keep].mean(0)
    amp=np.hypot(mu[1],mu[2])
    phi=np.interp(x[idx],x[keep],np.unwrap(np.arctan2(w[keep,2],w[keep,1])))
    v=np.array([np.interp(x[idx],x[keep],w[keep,j]) for j in range(3)])
    ang=np.deg2rad(2*r.psi_deg.to_numpy())
    basis=np.stack([np.ones(len(r)),np.cos(ang),np.sin(ang)],axis=1)
    residual=np.column_stack([r.s_PRIMARY.to_numpy()-basis@a for a in
        (mu,[mu[0],amp*np.cos(phi),amp*np.sin(phi)],v)])
    np.testing.assert_allclose(residual[:,0],subset.shared_error,atol=1e-8)
    np.testing.assert_allclose(residual[:,2],subset.error,atol=1e-8)
    rows.append([idx,x[idx],len(r),*np.sqrt(np.mean(residual**2,axis=0))])
hold=pd.DataFrame(rows,columns=['station_id','u_m','n','D','chi_only','E'])
assert hold.n.sum()==835
save(hold,'heldout_by_location')
aggregate=np.sqrt(np.average(hold[['D','chi_only','E']]**2,weights=hold.n,axis=0))
print('held-out RMSE D, strict angle only, E',aggregate)
print('locations improving on D', (hold.chi_only<hold.D).sum(),(hold.E<hold.D).sum())
print('paired strict vs D',drive.D_to_chi_seed_wins.sum())
print(robust.to_string())
print('D minus strict by drive',drive.D_minus_chi.to_dict())
s=read('s3_windows').query('seconds==30')
m=s.pivot(index=['drive','block'],columns='model',values='Jeff')
assert len(m)==181 and (m.B==0).all()
print('Jeff',m.median().to_dict())
mrg=read('s4_joint').query("weight=='corr' and seconds==30 and deg in [10,20]")
prob=mrg.groupby(['model','drive','deg']).hit.mean().groupby(['model','deg']).mean().unstack()
print('finite-angle preference',prob)
r=read('s6_reset_seeds')
gain=pd.DataFrame({'BE':r.B-r.E,'DE':r.D-r.E}).groupby([r.drive,r.block]).median()
print('paired reset wins', (gain>0).sum().to_dict(),gain.median().to_dict())
manifest={'command':'python -X utf8 scripts/briefing.py','timestamp_utc':datetime.now(timezone.utc).isoformat(),
 'configuration':{'seed_range':[10,29],'scoring_period_s':1,'paired_unit':'recording, seed','station_holdout':'interior physical locations 1 through 20','ekf':config.to_dict('records')},
 'python':sys.version.split()[0],'numpy':np.__version__,'pandas':pd.__version__,
 'inputs':{i.relative_to(base).as_posix():digest(i) for i in sorted(inputs|{Path(__file__).resolve()})},
 'outputs':{i.relative_to(base).as_posix():digest(i) for i in outputs}}
(dest/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n',encoding='utf8')
