from pathlib import Path
import hashlib,json,datetime,itertools
import numpy as np, pandas as pd
v=Path('work/v4b');a=v/'run';b=a;src=Path('outputs/CIR_v4_interface/archive')
J=lambda p:json.loads(p.read_bytes(),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
names=['01_v4_extract_and_loso_report.json','02_b_ekf_v4_per_seed.csv','03_b_ekf_v4_summary.csv','04_b_v4_drive_residuals.csv','05_v4_showdown_verdict.json']
paths=[b/names[0]]+[a/n for n in names[1:]]
ex=J(paths[0]);methods=list(ex['r5_26station_models']['methods'])
def ck(x,y,tol=1e-10):
 np.testing.assert_allclose(x,y,rtol=0,atol=tol)
for key in ['station_model_v4.csv','zone_table_v4.csv','rf_txn_B_v4.csv']:assert sha(a/key)==J(v/'manifest.json')['checksums'][key]
rd=pd.read_csv(paths[3])
k=['method','model','zone']
assert rd.shape==(48,9) and rd.run.eq('B').all() and not rd.duplicated(k).any()
assert set(map(tuple,rd[k].values))==set(itertools.product(methods,['M5','M4'],['near','mid','far','all']))
assert np.isfinite(rd.select_dtypes('number')).all().all()
e=rd.query("method=='PRIMARY'").set_index(['model','zone']).sort_index()
f=pd.read_csv(src/'drive_residuals_recal.csv').query("run=='B' and calibration=='PRIMARY'").set_index(['model','zone']).sort_index()
cols=['n_txn','n_pairs','rms','lag1_corr','kappa_s_diagnostic']
ck(e[cols],f[cols])
assert rd.n_txn.eq(rd.zone.map(dict(near=593,mid=945,far=1157,all=2695))).all()
for _,g in rd.groupby(['method','model']):
 g=g.set_index('zone');sub=g.drop('all');ck((sub.rms.pow(2)*sub.n_txn).sum()/sub.n_txn.sum(),g.at['all','rms']**2)
print('B S2 residuals match, max RMS difference',abs(e.rms-f.rms).max())
keys=['basis','arm','model','method','variance_regime']
expect=set(itertools.product(['R2','box'],['H2','H2s'],['M4','M5'],methods,['matched_rss','fixed_rss','matched_rss_kappa']))
expect.update(itertools.product(['R2','box'],['H0','H1'],['M4','M5'],['PRIMARY'],['baseline']))
Q=pd.read_csv(paths[1]);S=pd.read_csv(paths[2])
for df in [Q,S]:
 assert df.run.eq('B').all() and set(map(tuple,df[keys].values))==expect
 assert np.isfinite(df.select_dtypes('number').drop(columns='kappa_s')).all().all()
 assert df.kappa_s.isna().equals(df.arm.isin(['H0','H1']))
assert len(S)==152 and len(Q)==3040 and not S.duplicated(keys).any() and not Q.duplicated(keys+['seed']).any()
assert S.n_eval_txn.eq(S.basis.map({'R2':2316,'box':2536})).all()
st=S.set_index(keys)
zt=pd.read_csv(a/'zone_table_v4.csv').set_index(['calibration','model','zone']).sort_index()
stats=['head_rmse_deg','head_p95_deg','head_max_abs_deg','last60_rmse_deg','xy_rmse_cm','nees3','mirror']
for idx,frame in Q.groupby(keys):
 assert sorted(frame.seed)==list(range(10,30))
 row=st.loc[idx]
 basis,arm,model,method,reg=idx
 zd=zt.loc[(method,model)]
 ref=zt.loc[('PRIMARY',model)] if reg=='fixed_rss' else zd
 ck([row.rss_near,row.rss_mid,row.rss_far],ref.loc[['near','mid','far'],'R_ss'].values)
 if arm in ('H2','H2s'):
  ck(row.kappa_s,zd.kappa_s_sweep.iloc[0] if reg=='matched_rss_kappa' else 7.309)
  ck(frame.kappa_s.to_numpy(),row.kappa_s)
 for name,unit in [('head_rmse','deg'),('xy_rmse','cm')]:
  x=frame[f'{name}_{unit}']
  q25,med,q75=np.quantile(x,[.25,.5,.75])
  for suffix,y in [('med',med),('min',min(x)),('max',max(x)),('iqr',q75-q25)]:ck(row[f'{name}_{suffix}_{unit}'],y)
  if unit=='deg':ck([row.head_rmse_q25_deg,row.head_rmse_q75_deg],[q25,q75])
 ck([row.head_p95_med_deg,row.head_max_abs_med_deg,row.head_max_abs_max_deg,row.last60_rmse_med_deg,row.nees3_med,row.mirror_seeds],
    [frame.head_p95_deg.median(),frame.head_max_abs_deg.median(),frame.head_max_abs_deg.max(),frame.last60_rmse_deg.median(),frame.nees3.median(),frame.mirror.sum()])
 assert (frame.head_max_abs_deg>=frame.head_rmse_deg).all()
 if method=='PRIMARY' and reg=='matched_rss':
  fix=Q[(Q.method=='PRIMARY') & (Q.basis==basis) & (Q.arm==arm) & (Q.model==model) & (Q.variance_regime=='fixed_rss')]
  np.testing.assert_array_equal(frame.sort_values('seed')[stats],fix.sort_values('seed')[stats])
p=S.query("method=='PRIMARY' and variance_regime in ['baseline','matched_rss']").set_index(['basis','model','arm']).sort_index()
q=pd.read_csv(src/'ekf_recal_summary.csv').query("calibration=='PRIMARY' and run=='B' and segment=='full'").set_index(['basis','model','arm']).sort_index()
assert q.index.equals(p.index) and len(p)==16
deltas={}
for new,old in zip(['head_rmse_med_deg','head_p95_med_deg','last60_rmse_med_deg','xy_rmse_med_cm','nees3_med','mirror_seeds','n_eval_txn'],['head_rmse_deg','head_p95_deg','last60_rmse_deg','xy_rmse_cm','nees3','mirror_seeds','n_eval_txn']):
 deltas[new]=float(abs(p[new]-q[old]).max());ck(p[new],q[old],1e-8)
print('PRIMARY archival max abs difference',deltas)
ev=J(paths[4])
assert set(ev['methods'])==set(methods)-{'PRIMARY'}
pr=st.loc[('R2','H2','M5','PRIMARY','matched_rss')]
gates={}
for m,r in ev['methods'].items():
 s=st.loc[('R2','H2','M5',m,'matched_rss')]
 fx=st.loc[('R2','H2','M5',m,'fixed_rss')]
 dz=zt.loc[(m,'M5')].loso_s_rms-zt.loc[('PRIMARY','M5')].loso_s_rms
 g1=(dz.lt(-1e-6).sum()>=2) and dz.le(1e-6).all()
 g2=min(s.head_rmse_med_deg-0.9*pr.head_rmse_med_deg,s.head_rmse_med_deg-pr.head_rmse_med_deg+0.5)<=0 and s.xy_rmse_med_cm<pr.xy_rmse_med_cm and s.head_rmse_max_deg<=pr.head_rmse_max_deg+0.05
 g3=fx.head_rmse_med_deg<pr.head_rmse_med_deg and fx.xy_rmse_med_cm<pr.xy_rmse_med_cm
 assert [g1,g2,g3]==[r[x] for x in ['gate1_r5_m5_loso_pass','gate2_b_ekf_matched_pass','gate3_b_ekf_fixed_rss_pass']]
 assert r['verdict']==('GO' if g1 and g2 and g3 else 'NO_GO')
 gates[m]=[bool(g1),bool(g2),bool(g3)]
print('gates',gates)
print(S.query("basis=='R2' and model=='M5' and arm=='H2'")[['method','variance_regime','head_rmse_med_deg','xy_rmse_med_cm','head_rmse_max_deg','head_max_abs_max_deg']].to_string(index=False))
print('box',S.query("basis=='box' and model=='M5' and arm=='H2' and variance_regime=='matched_rss'")[['method','head_rmse_med_deg','xy_rmse_med_cm']].to_string(index=False))
print('checks passed')
results=dict(question='CIR-v4-B-20261215',time=datetime.datetime.now().astimezone().isoformat(),methods=methods,summary_rows=len(S),seed_rows=len(Q),s2_rows=len(rd),primary_comparison_deltas=deltas,gate_recalculation=gates,sha256={p.name:sha(p) for p in paths},script_hashes={p.name:sha(p) for p in v.glob('*.py')},status='self-check passed')
(v/'checked_results.json').write_text(json.dumps(results,indent=2))

