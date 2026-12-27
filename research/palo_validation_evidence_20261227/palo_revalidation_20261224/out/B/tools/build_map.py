"""Rebuild PALO-sweep-map.csv from station_fits meas rows, membership taken from the unmodified sub.py; check guide sec.03; re-aggregate stored ekf_r9_all.csv."""
import sys,pandas as pd,numpy as np
B=sys.argv[1]; R9=B+'/dl/round9/research/awpl_r30_m4_sweep_20261214'
F=pd.read_csv(B+'/dl/econ/research/economics_poweronly_breakeven_20261221/inputs/station_fits_eq5_20261209.csv'); F=F[F.source=='meas']
P=pd.read_csv(B+'/dl/eq5/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv')
ST=F.rename(columns={'dx_m':'dx'}).sort_values('dx').reset_index(drop=True)
ns=dict(ST=ST,pd=pd,np=np); exec(open(R9+'/scripts/r9/sub.py',encoding='utf-8').read(),ns); D=ns['subsets']()
P22=D['P22']; M=ST[['station','dx','n_points']].rename(columns={'station':'sweep_id','dx':'dx_m','n_points':'n_poses'})
M['p22_index_0based']=[next(i for i,m in enumerate(P22) if s in m) for s in M.sweep_id]
c=M.groupby('p22_index_0based').dx_m.mean(); M['p22_center_dx_m']=M.p22_index_0based.map(c).round(6)
for k in D: M[k]=[int(any(s in m for m in D[k])) for s in M.sweep_id]
pts=P.groupby('station').size(); assert (M.sweep_id.map(pts)==M.n_poses).all(),'fits n_points vs sweep_points rows'
M.to_csv(B+'/PALO-sweep-map.reconstructed.csv',index=False); print(M.to_string())
rows=[]
def chk(item,exp,got,tol=0,why=''): rows.append(dict(item=item,original=exp,rerun=got,diff=round(got-exp,6),tolerance=tol,mismatch_reason='' if abs(got-exp)<=tol+1e-12 else why or 'does not match guide',adopted='rerun',status='MATCH' if abs(got-exp)<=tol+1e-12 else 'MISMATCH'))
for k,s,n,p in [('S26',26,26,899),('P22',26,22,899),('T2',12,11,416),('T3',8,7,272),('T4',6,5,210),('LUT5',5,5,170)]:
    chk(f'map {k} sweeps',s,int(M[k].sum())); chk(f'map {k} model points',n,len(D[k])); chk(f'map {k} poses',p,int(M.n_poses[M[k]==1].sum()))
g=M.groupby('p22_index_0based').size(); cc=[round(c[i],5) for i in g[g>1].index]; chk('map merged pairs',4,len(cc))
for e,v,t in zip([.29755,2.1060,2.4321,2.7374],cc,[5e-6,5e-5,5e-5,5e-5]): chk(f'map merge centre {e}',e,v,t)
A=pd.read_csv(R9+'/out/ekf_r9_all.csv'); q=A[(A.arm=='H2')&(A.model=='M4')].groupby(['subset','kappa_src']).head_rmse_deg.agg(['mean','size'])
for k,v in dict(S26=(4.151,4.155,4.333),P22=(4.215,4.213,4.407),T2=(4.588,4.622,5.054),T3=(4.571,4.597,5.026),T4=(5.465,5.531,6.252),LUT5=(5.626,5.679,6.413)).items():
    for src,e in zip(('own','sweep','heldout'),v):
        assert q.loc[(k,src),'size']==8; chk(f'stored table03 {k} {src} deg',e,round(q.loc[(k,src),'mean'],5),5e-4)
per=pd.concat([pd.read_csv(f'{R9}/out/per_run/ekf_r9_{r}.csv') for r in A.run.unique()]); K=['run','subset','arm','model','kappa_src']
chk('stored all.csv vs concat per_run: rows',len(A),len(per)); chk('stored all.csv vs per_run max|diff|',0.0,float((A.set_index(K).sort_index().select_dtypes('number')-per.set_index(K).sort_index().select_dtypes('number')).abs().max().max()))
r=pd.DataFrame(rows); r.to_csv(B+'/parity_part_map.csv',index=False); print(r.to_string())
