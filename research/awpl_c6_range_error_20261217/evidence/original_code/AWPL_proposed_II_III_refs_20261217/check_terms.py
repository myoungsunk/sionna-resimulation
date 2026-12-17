import numpy as np,sys,json,hashlib,pandas as pd
from pathlib import Path
D=Path(sys.argv[1]);kr=Path(sys.argv[2]);rec=Path(sys.argv[3]);k0=Path(sys.argv[4]);dk=Path(sys.argv[5])
r=Path('outputs/CIR_v4_interface/R5_range_direct_PRIMARY.csv');g=Path('work/diag/R5_pose_PRIMARY.csv')
f=Path('work/diag/full/R5_sweep_diag.npz');tab=rec/'out/station_model_recal.csv';zone=rec/'out/zone_table_recal.csv'
orig=json.loads((kr/'contract.json').read_bytes());cal=json.loads((k0/'calibration.json').read_bytes())['fixed']
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert h(r)==json.loads(Path('work/v4/manifest.json').read_bytes())['checksums'][r.name]
assert h(g)==json.loads(Path('work/v4b/manifest.json').read_bytes())['checksums'][g.name]
for k,v in orig['governance'].items():assert h(Path.home()/'.codex/research-governance'/k)==v
P=pd.read_csv(g);S=pd.read_csv(tab).query("calibration=='PRIMARY'").copy()
Z=pd.read_csv(zone).query("model=='M4' and calibration=='PRIMARY'")
T=pd.read_csv(r).query("pair_leg=='A' and 0.5<range_direct_m<15").copy()
T=T.merge(P[['station','pose_row','dx_m','y_m']],on=['station','pose_row'],validate='many_to_one').sort_values(['pose_row','txn'])
b0,b1=cal['b2']; dr=np.hypot(T.dx_m,T.y_m-.0156);L=np.hypot(dr,1.568)
er=T.range_direct_m-(L+b0+b1*(dr/L)**2)
def compute(e,pose):
 e=np.asarray(e);pose=np.asarray(pose);i=pose[1:]==pose[:-1];x=e[1:][i];y=e[:-1][i]
 c=float(np.corrcoef(x,y)[0,1]);k=(1+c)/(1-c)
 return dict(n=len(e),poses=len(np.unique(pose)),pairs=int(i.sum()),lag1=c,kappa=k)
cr=compute(er,T.pose_row)
print('R',cr,b0,b1)
with np.load(f,allow_pickle=False) as z:
 m=z['primary_used'].astype(bool)
 tx=pd.DataFrame(dict(pose_row=z['primary_pose_row'][m].astype(int),s=z['s_primary_txn_rebuilt'][m],txn=z['txn'][m]))
valid=P[P.eligible_recal.astype(bool)&P.s_PRIMARY.notna()].copy()
assert len(S)==26 and len(valid)==895 and len(pd.read_csv(dk/'stations.csv'))==22
C=valid.merge(S[['station','dx']],on='station',validate='many_to_one');C['s_pred']=np.nan
for st in S.station:
 keep=S[S.station!=st];ids=C.station==st;x=C.loc[ids,'dx_m'];psi=np.deg2rad(C.loc[ids,'psi_deg'])
 assert np.all(np.diff(keep.dx)>=0)
 c,a,b=[np.interp(x,keep.dx,keep[k]) for k in ['c0','a','b']]
 C.loc[ids,'s_pred']=c+a*np.cos(2*psi)+b*np.sin(2*psi)
csdata=tx.merge(C[['pose_row','s_pred','s_PRIMARY']],on='pose_row',validate='many_to_one').sort_values(['pose_row','txn'])
cs=compute(csdata.s-csdata.s_pred,csdata.pose_row)
print('S',cs)
gp=csdata.groupby('pose_row').s
sig=float(gp.std().median());print('sigma',sig,'pose mean difference',abs(gp.mean()-C.set_index('pose_row').s_PRIMARY).max())
C['zone']=np.digitize(abs(C.dx),[.8,2.])
vals=(C.s_PRIMARY-C.s_pred).pow(2).groupby(C.zone).mean().values+sig**2
print('Vs',vals,Z.R_ss.to_list(),np.load(dk/'model.npz')['rss'])
print('V_r',cal['vr2_26'],cal['zone_counts'])
assert round(cr['kappa'],2)==7.16 and round(cs['kappa'],2)==8.76
assert abs(cr['kappa']-7.162165)<1e-5 and abs(cs['kappa']-8.756639439)<1e-6
np.testing.assert_allclose(vals,Z.R_ss,rtol=0,atol=1e-10)
np.testing.assert_allclose(vals,np.load(dk/'model.npz')['rss'],rtol=0,atol=1e-10)
print('station repeats',S.station.tolist())
info=dict(question='AWPL-Word-kappa-station-unit-check-20261217',role='IMPLEMENTER, self-check of archived calibration, no trajectory tuning or new EKF',source=orig['source'],governance=orig['governance'],
       sources={str(path):h(path) for path in (r,g,f,tab,zone,k0/'calibrate.py',kr/'replay_kr.py',Path('work/v4/cir_v4_extract_and_fit.py'),Path(__file__))},
       fixed_b0=b0,slope=b1,range_A=cr,s_primary=cs,sigma_s=sig,Vs=vals.tolist(),range_loo_count=sum(cal['zone_counts']),sweep_records=len(S),physical_stations=22)
(D/'kappa_check.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')

