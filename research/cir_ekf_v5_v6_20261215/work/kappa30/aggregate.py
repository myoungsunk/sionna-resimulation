from execute import *
from itertools import product
m=read(here/'manifest.json')
receipts=[]
def checked(p):
 d=read(p/'receipt.json');assert d['manifest']==sha(here/'manifest.json')
 for fn,h in d['sha256'].items():assert sha(p/fn)==h
 return d
folders=[here/(s+'-1') for s in jobs]
receipts=[checked(p) for p in folders]
assert set(x['part'] for x in receipts)==set(jobs)
assert len(set(x['resource'] for x in receipts))==len(jobs)
final=read(here/'finished.json')
assert all(x['state']=='exited' and x['exit_code']==0 and x['ref_count']==0 and all(x[k]['state']=='absent' for k in ['actual_process','actual_supervisor','job']) for x in final['processes'])
assert set(x['resource'] for x in receipts)==set(x['id'] for x in final['processes'])
for n,h in m['code'].items():assert sha(here/n)==h
def cat(f):return pd.concat([csv(p/f) for p in folders],ignore_index=True)
s,p=cat('summary.csv'),cat('seeds.csv')
idx=keys+['arm']
exp=set(product(routes,['R2','P01'],e.MODELS,e.METHODS,[oldarm,newarm]))
assert set(map(tuple,s[idx].to_numpy()))==exp and len(s)==len(exp)==336 and len(p)==6720
for d in [s,p]:
 assert d.notna().all().all() and np.isfinite(d.select_dtypes('number')).all().all()
 assert not d.duplicated(idx+(['seed'] if d is p else [])).any()
assert s.groupby(['run','basis'])[['n_eval_txn','n_valid_s','duration_s']].nunique().eq(1).all().all()
assert all(len(set(x['eval_t_sha256'] for x in receipts if x['part'].startswith(routes[0]+'__'+b)))==1 for b in ['R2','P01'])
assert all(g.seed.tolist()==list(range(10,30)) for _,g in p.groupby(idx))
assert sum(k['control_rows'] for k in receipts)==3360
g=p.groupby(idx)
t=s.set_index(idx).sort_index()
for col,med,q in [('head_rmse_deg','head_rmse_med_deg','head_rmse_max_deg'),('xy_rmse_cm','xy_rmse_med_cm','xy_rmse_max_cm'),('nees3','nees3_med',None),('last60_rmse_deg','last60_rmse_med_deg',None),('max_abs_head_deg','head_max_abs_med_deg',None)]:
 np.testing.assert_array_equal(g[col].median(),t[med])
 if q:np.testing.assert_array_equal(g[col].max(),t[q])
np.testing.assert_array_equal(p.assign(gt=p.last60_rmse_deg.gt(6)).groupby(idx).gt.sum(),t.n_seeds_last60_gt6)
prior_s=csv(base/names[2]).query("regime=='C6_matched'").set_index(keys).sort_index()
prior_p=csv(base/names[3]).query("regime=='C6_matched'").set_index(keys+['seed']).sort_index()
def compare(original,replay):
 cols=[c for c in original.columns if c in replay.columns and pd.api.types.is_numeric_dtype(original[c])]
 assert original.index.equals(replay.index) and len(cols)>=4
 return {c:float((original[c]-replay[c]).abs().max()) for c in cols}
err_sum=compare(prior_s,t.xs(oldarm,level='arm'))
err_seed=compare(prior_p,p[(p.arm==oldarm)&(p.model=='M5')].set_index(keys+['seed']).sort_index())
assert max([*err_sum.values(),*err_seed.values(),*[x['max_control_abs'] for x in receipts]])<1e-10
assert (t.xs(oldarm,level='arm').kappa_s==7.309).all()
for k,w in t.xs(newarm,level='arm').groupby(['model','method']):
 assert w.kappa_s.nunique()==1 and w.kappa_s.iloc[0]==csv(here/'kappa.csv').set_index(['model','method']).loc[k,'kappa_s_r5']
u=p.set_index(idx+['seed']).sort_index()
detail=[]
for (r,b,mo,me),new in t.xs(newarm,level='arm').iterrows():
 row=dict(run=r,basis=b,model=mo,method=me,kappa_s=new.kappa_s,n_eval_txn=int(new.n_eval_txn),n_valid_s=int(new.n_valid_s),head_deg=new.head_rmse_med_deg,xy_cm=new.xy_rmse_med_cm,nees3=new.nees3_med,last60_head_deg=new.last60_rmse_med_deg,worst_head_deg=new.head_rmse_max_deg,worst_xy_cm=new.xy_rmse_max_cm)
 v=u.loc[(r,b,mo,me,newarm)]
 for tag,method,arm in [('old_PRIMARY',primary,oldarm),('same_old',me,oldarm),('new_PRIMARY',primary,newarm)]:
  cr=t.loc[(r,b,mo,method,arm)]
  ov=u.loc[(r,b,mo,method,arm)]
  assert v.index.equals(ov.index)
  row[tag+'_head_deg']=cr.head_rmse_med_deg
  row[tag+'_xy_cm']=cr.xy_rmse_med_cm
  row[tag+'_nees3']=cr.nees3_med
  row['head_gain_pct_vs_'+tag]=100*(1-row['head_deg']/cr.head_rmse_med_deg)
  row['xy_gain_pct_vs_'+tag]=100*(1-row['xy_cm']/cr.xy_rmse_med_cm)
  row['head_wins_20_vs_'+tag]=int(sum(v.head_rmse_deg<ov.head_rmse_deg))
  row['xy_wins_20_vs_'+tag]=int(sum(v.xy_rmse_cm<ov.xy_rmse_cm))
  row['both_wins_20_vs_'+tag]=int(sum((v.head_rmse_deg<ov.head_rmse_deg)&(v.xy_rmse_cm<ov.xy_rmse_cm)))
 detail.append(row)
d=pd.DataFrame(detail)
roll=[]
for (b,mo,me),w in d.groupby(['basis','model','method']):
 assert len(w)==6
 for tag in ['old_PRIMARY','same_old','new_PRIMARY']:
  gh=w['head_gain_pct_vs_'+tag];gx=w['xy_gain_pct_vs_'+tag]
  roll.append(dict(basis=b,model=mo,method=me,kappa_s=w.kappa_s.iloc[0],comparator=tag,mean_head_gain_pct=gh.mean(),mean_xy_gain_pct=gx.mean(),drives_head_better=sum(gh>0),drives_xy_better=sum(gx>0),drives_both_better=sum((gh>0)&(gx>0)),worst_head_gain_pct=gh.min(),worst_xy_gain_pct=gx.min(),mean_head_deg=w.head_deg.mean(),mean_xy_cm=w.xy_cm.mean(),mean_nees3=w.nees3.mean()))
z=pd.DataFrame(roll)
assert len(z)==84
print('Control max diffs',err_sum,err_seed)
print('B Loop3 R2 M5')
print(s[(s.run==routes[0])&(s.basis=='R2')&(s.model=='M5')&s.method.isin([primary,ct])].drop(columns=['run','basis','model','duration_s','head_max_abs_med_deg']).round(5).to_string(index=False))
print('ContTpl R2 M5')
df=d[(d.method==ct)&(d.model=='M5')&(d.basis=='R2')].copy()
print(df[['run','old_PRIMARY_head_deg','old_PRIMARY_xy_cm','same_old_head_deg','same_old_xy_cm','head_deg','xy_cm','head_gain_pct_vs_old_PRIMARY','xy_gain_pct_vs_old_PRIMARY','head_gain_pct_vs_same_old','xy_gain_pct_vs_same_old','head_wins_20_vs_old_PRIMARY','xy_wins_20_vs_old_PRIMARY','head_wins_20_vs_same_old','xy_wins_20_vs_same_old']].round(4).to_string(index=False))
print('rollup main')
print(z.query("basis=='R2' and model=='M5' and comparator=='old_PRIMARY'").drop(columns=['basis','model','comparator']).round(4).to_string(index=False))
print('ContTpl B sensitivity checks')
print(d[(d.run==routes[0])&(d.method==ct)][['basis','model','old_PRIMARY_head_deg','old_PRIMARY_xy_cm','same_old_head_deg','same_old_xy_cm','head_deg','xy_cm','new_PRIMARY_head_deg','new_PRIMARY_xy_cm','head_wins_20_vs_new_PRIMARY','xy_wins_20_vs_new_PRIMARY']].round(4).to_string(index=False))
print('ContTpl global alternative comparisons')
print(z.query("method==@ct and model=='M5' and basis=='R2'").round(3).to_string(index=False))
print('total eval, valid R2',df.n_eval_txn.sum(),df.n_valid_s.sum())
dest.mkdir(exist_ok=True)
files={}
for data,n in [(d,'01_drive_comparisons.csv'),(z,'02_six_drive_summary.csv'),(s,'03_C6_summary.csv'),(p,'04_C6_per_seed.csv'),(csv(here/'kappa.csv'),'05_R5_kappa_s.csv')]:
 path=dest/n;data.to_csv(path,index=False)
 pd.testing.assert_frame_equal(data.reset_index(drop=True),csv(path),check_exact=True,check_dtype=False)
 files[n]=dict(rows=len(data),sha256=sha(path))
with np.load(here/(jobs[0]+'-1')/'times.npz') as a:
 for method,pre in [(primary,'PRIMARY'),(ct,'ContTpl')]:
  for arm,post in [(oldarm,'_fixed'),(newarm,'_R5')]:
   k=pre+post;v=u.loc[(routes[0],'R2','M5',method,arm)]
   for name,col in [('_heading','head_rmse_deg'),('_xy_cm','xy_rmse_cm')]:
    np.testing.assert_allclose(np.sqrt((a[k+name]**2).mean(0)),v[col].to_numpy(),rtol=1e-12,atol=1e-12)
bcomp=d[(d.run==routes[0])&(d.method==ct)&(d.model=='M5')&(d.basis=='R2')].iloc[0]
summary_checks=dict(control_summary_max_abs=err_sum,control_M5_seed_max_abs=err_seed,control_M4_M5_seed_max_abs=max(x['max_control_abs'] for x in receipts),rerun_seed_controls=3360,methods=7,drives=6,windows=['R2','P01'],models=['M5','M4'],kappa_arms=['C6_7.309','C6_R5'],R2_timestamps=int(df.n_eval_txn.sum()),R2_valid_s=int(df.n_valid_s.sum()),initialization_seeds=list(range(10,30)),R5_matches_previous_R13_table=True,checked='input hashes, exposure, seed IDs, exact times across arms, unique cells, finite values, seed aggregates and archived metrics. No claim of stored internal state or covariance parity.',all_managed_jobs_finished=True)
descr=read(base/names[0])['design_and_limits']
evidence=dict(question=m['question'],role=m['role'],classification='Post-hoc sensitivity on the same six recordings. No independent holdout, p-values or adoption claim.',contract=m['contract'],baseline='Original C6 PRIMARY at fixed 7.309; same_old compares a method against itself at 7.309; new_PRIMARY is R5-scaled PRIMARY.',gain='100*(old-new)/old from within-recording median RMSE, then unweighted mean of 6 percent changes. Positive is lower error. Strict wins count lower values. NEES3 uses median over seeds of per-seed time averages.',main_b_loop3_ContTpl=bcomp.to_dict(),source_limits={k:descr[k] for k in ['r2_rule','map_reference','observed_scope','clock']},instrumentation='Same pre-extracted s and range timeline. Missing s skipped for all methods. No changes to old artifacts. C6_R5 uses its own R5 table for each method, including PRIMARY. C6_7.309 is the fixed matched baseline for every method.',checks=summary_checks,outputs=files,manifest=m,execution=receipts,aggregation_code=sha(Path(__file__)),completed=stamp())
save(dest/'06_replay_checks.json',evidence)
save(here/'checked.json',dict(csv=files,report=sha(dest/'06_replay_checks.json'),aggregate=sha(Path(__file__)),pass_checks=True))

