from study import *
import replay6,shutil
r=sys.argv[1]
assert r in routes
settings=read(p/'stage.json')
ck(p/'filter.py',settings['replay'])
out,log=launch()
r5=p/'R5-1';ex=p/(r+'-1')
ck(r5/'receipt.json',settings['R5']);verify(r5);verify(ex)
assert read(ex/'receipt.json')['manifest']==log['manifest']
ref=a/(r+'-ekf-1')
ck(ref/'receipt.json',read(p/'contract.json')['v7_replay'][r]);verify(ref)
for folder in [r5,ex,ref]:log[folder.name]=sha(folder/'receipt.json')
fn=f'rf_txn_{r}_v7.csv'
shutil.copyfile(ex/fn,out/fn)
refseed=csv(ref/'seeds.csv')
t0all=[]
def check(run,m,reg,per,tt,h,xy,ne):
 stopcheck()
 assert run==r and list(per.seed)==list(range(10,30)) and np.all(np.diff(tt)>0)
 assert all(np.isfinite(y).all() for y in (tt,h,xy,ne))
 if not t0all:t0all.append(tt.copy())
 else:np.testing.assert_array_equal(tt,t0all[0])
 vv=np.column_stack([np.mean(h*h,axis=0)**.5,np.mean(h[tt>tt[-1]-60]**2,axis=0)**.5,100*np.mean(xy*xy,axis=0)**.5,np.mean(ne,axis=0)])
 diff(vv[:,0],per.head_rmse);diff(vv[:,2],100*per.xy_rmse)
 if m in legacy:
  refrows=refseed[(refseed.run==run)&(refseed.regime==reg)&(refseed.method==legacy[m])].sort_values('seed')
  np.testing.assert_array_equal(refrows.seed,per.seed)
  log['checks'][m+'_'+reg]=diff(vv,refrows[['head_rmse_deg','last60_rmse_deg','xy_rmse_cm','nees3']].values,1e-8)
 else:assert len([k for k in log['checks'] if not k.startswith('S2_')])==12
 print(run,m,reg,len(tt),np.median(vv,axis=0),flush=True)
def validate(rows):
 s=pd.DataFrame(rows)
 assert len(s)==len(methods)*8 and not s.duplicated(['method','slice']).any() and (s.groupby('slice').n_txn.nunique()==1).all()
 old=csv(ref/'s2.csv')
 for m,n in legacy.items():
  vals=s[s.method==m].sort_values('slice');prev=old[old.method==n].sort_values('slice')
  np.testing.assert_array_equal(vals.n_txn,prev.n_txn)
  log['checks']['S2_'+m]=diff(vals[['rms','mean_res','lag1_corr']].values,prev[['rms','mean_res','lag1_corr']].values,1e-10)
 print('S2 OK',r,flush=True)
ns=dict(vars(v),METHODS=methods,adapt=replay6.adapt,check_timeline=replay6.check_timeline,check=check,validate_s2=validate)
ck(a/'runtime7.py',read(a/'replay_lock.json')['code']['runtime7.py'])
exec(compile((a/'runtime7.py').read_bytes(),'runtime7.py','exec'),ns)
s2,summary,seed=ns['run_s2_and_optional_ekf_v7'](stage,out,{r:nick[r]},csv(r5/'models.csv'),csv(r5/'zones.csv'))
log.update(n_frames=len(t0all[0]),first=float(t0all[0][0]),last=float(t0all[0][-1]),timeline_sha256=hashlib.sha256(t0all[0].tobytes()).hexdigest())
assert len(seed)==len(methods)*40 and len(summary)==len(methods)*2 and len(log['checks'])==18
for name,df in [('seeds',seed),('summary',summary),('s2',s2)]:df.to_csv(out/(name+'.csv'),index=False)
end(out,log)

