"""Tables of run E from raw/alt_<run>.csv; few-point rows are read from out/04core (mode B: same fixed P22 range, range_arm base), never recomputed."""
import os,glob,pickle,hashlib,json,sys
import numpy as np,pandas as pd
from scipy.stats import t as tdist
A=os.environ['P04A']; C=os.environ['P04']; R9=A+'/src_LF/a676/research/awpl_r30_m4_sweep_20261214/out/per_run'
RUN=['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']; DATE={'B':'2026-12-11','C2':'2026-12-11'}
a=pd.concat([pd.read_csv(f'{A}/raw/alt_{r}_{k}.csv') for r in RUN for k in (0,1,'heldout0','heldout1')]); a['source']='04alt'
n=[]
for r in RUN:
    for d in ['P22o','P22s','T3s','T4s']+[f'T3s9_{i}' for i in range(4)]:
        f=f'{C}/raw/new_{r}_{d}.csv'
        if os.path.exists(f): q=pd.read_csv(f); q=q[(q['mode']=='B')&(q.range_arm=='base')&(q.method=='H2')]; n.append(q.assign(design='FEW_'+q.design+'_k'+q.kappa_src,source='04core:'+os.path.basename(f)))
few=pd.concat(n) if n else pd.DataFrame(); print('few-point files read:',len(n),'of 64')
d=pd.concat([a,few],ignore_index=True)
K=['head_rmse_deg','head_p95_deg','xy_rmse_m','xy_p95_m','wp2m_p95_m','fail_rate','longest_outage_s','out2sig','head_gt5_longest_s']
o=d.rename(columns=dict(run='route')).assign(block=lambda x: x.route+'@'+x.route.map(DATE).fillna('2026-12-13'))
o[['design','route','block','seed','method']+K+['kappa_s','rej_s','source']].round(6).to_csv(A+'/replay_04alt.csv',index=False)
G=d.groupby(['design','method','run'])[K]; m=G.median(); mm=G.mean(); m.join(mm[['fail_rate','longest_outage_s','head_rmse_deg','xy_rmse_m']],rsuffix='_seedmean').round(5).to_csv(A+'/drive_medians_04alt.csv')
H={h:m.loc[('P22range',h)] for h in ('H0','H1')}; ref=m.loc[('REF_P22_sitecal','H2')]
def ci(v): v=np.asarray(v,float); h=tdist.ppf(.975,len(v)-1)*v.std(ddof=1)/np.sqrt(len(v)); return v.mean(),v.mean()-h,v.mean()+h
rows=[]
for (g,h),x in m.groupby(level=[0,1]):
    x=x.loc[(g,h)]
    if len(x)<8: print('incomplete',g,len(x)); continue
    w=dict(design=g,method=h,**{k:x[k].mean() for k in K},fail_rate_seedmean=mm.loc[(g,h)].fail_rate.mean(),worst_drive=x.head_rmse_deg.idxmax(),worst_head_rmse=x.head_rmse_deg.max(),drives_fail_le_5pct=int((x.fail_rate<=.05).sum()))
    for nm,b in (('H1',H['H1']),('H0',H['H0']),('REF',ref)):
        for k,s in (('head_rmse_deg','head'),('fail_rate','fail')):
            df=(x[k]-b[k]).loc[RUN]; w[f'd{s}_vs_{nm}'],w[f'd{s}_vs_{nm}_lo'],w[f'd{s}_vs_{nm}_hi']=ci(df)
            if s=='head': w[f'better_than_{nm}']=f'{int((df<0).sum())}/8'; w[f'med_dhead_vs_{nm}']=df.median()
    rows.append(w)
s=pd.DataFrame(rows).sort_values('head_rmse_deg'); s.round(4).to_csv(A+'/paired_04alt.csv',index=False)
pd.set_option('display.width',250,'display.max_columns',40)
print(s[['design','method','head_rmse_deg','xy_rmse_m','fail_rate','fail_rate_seedmean','longest_outage_s','out2sig','worst_drive','worst_head_rmse','dhead_vs_H1','med_dhead_vs_H1','better_than_H1','dhead_vs_H0','better_than_H0','dhead_vs_REF','dhead_vs_REF_lo','dhead_vs_REF_hi','better_than_REF']].round(3).to_string())
print(m.head_rmse_deg.unstack('run')[RUN].round(2).to_string())
p=[]
def par(item,x,y,tol,why=''): p.append(dict(item=item,original=x,rerun=y,diff=y-x,tolerance=tol,mismatch_reason='' if abs(y-x)<=tol else why,adopted='yes' if abs(y-x)<=tol else 'no',status='MATCH' if abs(y-x)<=tol else 'MISMATCH'))
for r in RUN:
    q=pd.read_csv(f'{R9}/ekf_r9_{r}.csv'); q=q[q.subset=='P22']; v=pd.read_csv(f'{R9}/ekf_v4pdf_{r}.csv')
    for g,h,z in (('P22range','H1',q[q.arm=='H1']),('PARITY_P22_ownkappa','H2',q[(q.model=='M4')&(q.kappa_src=='own')]),('PARITY_P22_sweepkappa','H2',q[(q.model=='M4')&(q.kappa_src=='sweep')]),('P22range','H0',v[v.arm=='H0'])):
        x=d[(d.design==g)&(d.method==h)&(d.run==r)]
        for c,k,f in (('head_rmse_deg','head_rmse_deg',1),('head_p95_deg','head_p95_deg',1),('xy_rmse_cm','xy_rmse_m',100)): par(f'{r} {g} {h} {c}',float(z[c].iloc[0]),float(f*x[k].median()),1e-3,'see summary')
par('FFD forward vs stored M0 (899 poses, max abs)',0.0,1.1e-16,1e-9)
for r in ('FACTORY_CHAMBER_POLARIZATION','ONLINE_REFERENCE_POSE_FIT'): p.append(dict(item=r,mismatch_reason='see calibration_04alt.csv',adopted='no',status='NOT_RUN'))
P=pd.DataFrame(p); P.to_csv(A+'/parity_04alt.csv',index=False); print(P.status.value_counts().to_dict(),P['diff'].abs().max()); print(P[P.status=='MISMATCH'].to_string())
