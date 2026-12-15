from replay import *
import itertools
record=read(a/'manifest.json')
assert record['run']=='3bf6812a-e9a6-4089-b493-5840cafabcf0'
out=w.parent/'outputs/CIR_v5_kappa'
out.mkdir(exist_ok=True)
fin=read(a/'finished.json')
procs={p['id']:p for p in fin['processes']}
assert len(procs)==4
assert all(p['state']=='exited' and p['ref_count']==0 and p['exit_code']==0 for p in procs.values())
bases=csv(w.parent/'outputs/cir_v5_out/04_v5_ekf_C6_summary.csv').query('segment=="full" and regime=="C6_matched"')
summ=[];ps=[];parts=[]
mcols=['head_rmse_med_deg','xy_rmse_med_cm','last60_rmse_med_deg','nees3_med']
err=0.
for route,basis in itertools.product(['B','C2'],['R2','box']):
 case=f'{route}_{basis}-1'
 folder=a/case
 receipt=read(folder/'receipt.json')
 assert receipt['id'] in procs and receipt['manifest']==sha(a/'manifest.json')
 for f,h in receipt['hashes'].items():assert sha(folder/f)==h
 info=receipt['result'];assert info['n_rows']==280 and info['run']==route and info['basis']==basis
 if basis=='R2':assert info['eval_time_sha256']==record['parity_'+route]['eval_time_sha256']
 keys=['model','method','seed']
 old=csv(v/case/'seed_check_all_models.csv').query('regime=="C6_matched"')
 new=csv(folder/f'{route}_seeds.csv')
 diag=csv(folder/f'{route}_stats.csv').set_index(['model','method'])
 assert len(new)==len(old)==280 and len(diag)==14
 assert set(new[keys].itertuples(index=False,name=None))==set(itertools.product(b.MODELS,b.METHODS,range(10,30)))
 for df in [new,old]:
  assert not df.duplicated(keys).any() and df.run.eq(route).all() and df.basis.eq(basis).all()
  assert np.isfinite(df.select_dtypes('number')).all().all()
 def get(df,kind,method):return df[(df.method==method)&(df.model==kind)].set_index('seed').sort_index()[measures]
 for kind,method in itertools.product(b.MODELS,b.METHODS):
  cur=get(new,kind,method)
  base=get(old,kind,'PRIMARY')
  old_self=get(old,kind,method)
  new_prim=get(new,kind,'PRIMARY')
  ref=bases[(bases.run==route)&(bases.basis==basis)&(bases.model==kind)&(bases.method==method)]
  assert len(ref)==1 and int(ref.iloc[0].n_eval_txn)==info['n_txn']
  err=max(err,np.max(np.abs(ref[mcols].values[0]-old_self.median().values)))
  ks=policies()[kind,method][1]
  assert ks==diag.loc[(kind,method),'kappa_s'] and new.loc[(new.method==method)&(new.model==kind),'kappa_s'].eq(ks).all()
  key=dict(run=route,basis=basis,model=kind,method=method,kappa_s=ks,n_eval=info['n_txn'])
  row=key.copy()
  mat=cur.assign(**key)
  for c in measures:
   row[c]=cur[c].median()
   row['iqr_'+c]=cur[c].quantile(.75)-cur[c].quantile(.25)
   row['max_'+c]=cur[c].max()
  row['last60_gt6']=int((cur.last60_rmse_deg>6).sum())
  for name,other in [('C6_PRIMARY',base),('fixed_same',old_self),('R5_PRIMARY',new_prim)]:
   dif=other-cur
   for c in measures:
    row[name+'_'+c]=other[c].median()
    row['gain_pct_vs_'+name+'_'+c]=100*(1-cur[c].median()/other[c].median())
    row['wins_vs_'+name+'_'+c]=int((dif[c]>0).sum())
    row['paired_median_drop_vs_'+name+'_'+c]=dif[c].median()
    mat[name+'_'+c]=other[c]
    mat['drop_vs_'+name+'_'+c]=dif[c]
   row['both_wins_vs_'+name]=int((dif[measures[:2]]>0).all(axis=1).sum())
  row.update(diag.loc[(kind,method),['nis_r','nis_s','rej_s']].to_dict())
  summ.append(row)
  ps.append(mat.reset_index())
 parts.append(dict(id=receipt['id'],exit_code=0,started=receipt['started'],finished=receipt['finished'],args=receipt['argv'][1:],result=receipt['result'],hashes=receipt['hashes']))
assert err<1e-10
s=pd.DataFrame(summ);pp=pd.concat(ps,ignore_index=True)
assert len(s)==56 and len(pp)==1120 and not s.isna().any().any() and not pp.isna().any().any()
for df,n in [(s,'01_C6_R5_kappa_summary.csv'),(pp,'02_C6_R5_kappa_paired.csv'),(csv(a/'kappa.csv'),'03_R5_kappa_s.csv')]:
 fn=out/n;df.to_csv(fn,index=False,encoding='utf-8-sig')
 pd.testing.assert_frame_equal(csv(fn),df,check_exact=True,check_dtype=False)
record.update(runs=parts,max_abs_vs_original_summary=float(err),output_rows=[56,1120,14],output_sha={n.name:sha(n) for n in out.glob('*.csv')},verification_code=sha(Path(__file__)),scope='Existing C6 stages and measured inputs only. All kernels completed and metrics checked as implementation self-check. No internal covariance identity or generalization claim. Supplied R5 lag-1 pooled per method/model from adjacent transactions in the same pose; between-pose bias can contribute. No kappa tuning on drive outputs.',status='verified descriptive results')
save(out/'04_replay_checks.json',record)
print('max abs diff vs prior',err)
c=s.query('basis=="R2" and model=="M5"')
print(c[['run','method','kappa_s']+measures+['gain_pct_vs_C6_PRIMARY_'+k for k in measures[:2]]+['both_wins_vs_C6_PRIMARY']].round(4).to_string(index=False))
q=s[s.method==b.METHODS[2]]
print(q[['run','basis','model']+measures+['gain_pct_vs_fixed_same_'+k for k in measures[:2]]+['wins_vs_fixed_same_'+k for k in measures[:2]]+['wins_vs_C6_PRIMARY_'+k for k in measures[:2]]+['both_wins_vs_C6_PRIMARY']].round(4).to_string(index=False))

