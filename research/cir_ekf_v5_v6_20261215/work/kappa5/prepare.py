from replay import *
import subprocess,datetime,scipy
gov={n:sha(Path.home()/'.codex/research-governance'/n) for n in m['governance']}
assert gov==m['governance']
old=read(v/'validation.json')
assert subprocess.check_output(['git','-C',str(w/'publish'),'rev-parse','HEAD'],text=True).strip()==m['source_commit']
inputs={}
def verify(root,data):
 for k,h in data.items():
    path=root/k
    assert sha(path)==h,k
    inputs[path.relative_to(w.parent).as_posix()]=h
verify(snapshot,{k:h for k,h in m['inputs'].items() if k.startswith('stage/')})
verify(ext,read(v/'extract_check.json')['sha256'])
verify(w.parent/'outputs/cir_v5_out',old['sha256'])
for ent in old['receipts'][1:]:
 verify(v/(ent['part']+'-1'),{'seed_check_all_models.csv':ent['sha256']['seed_check_all_models.csv']})
assert len(inputs)>35
kpol=policies()
table=[]
for (model,method),(rss,ks,rho) in kpol.items():
 row=dict(model=model,method=method,c1_lag1_loso=rho,kappa_s_r5=ks,kappa_s_fixed=7.309,variance_ratio=ks/7.309)
 for zn,rr in zip(b.ZONES,rss,strict=True):
  row['R_ss_'+zn]=rr
  row['old_scaled_'+zn]=7.309*rr
  row['new_scaled_'+zn]=ks*rr
 table.append(row)
pd.DataFrame(table).to_csv(a/'kappa.csv',index=False)
record=dict(question='V5-C6-R5-KAPPA-S-BC2',role='IMPLEMENTER, self-check',run='3bf6812a-e9a6-4089-b493-5840cafabcf0',thread=os.environ['CODEX_THREAD_ID'],governance=gov,repo=m['repo'],branch=m['branch'],commit=m['source_commit'],v5_execution=m['run'],v5_script=m['executed'],inputs=inputs,python=sys.version,numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,time=datetime.datetime.now().astimezone().isoformat(),scripts={n:sha(a/n) for n in ['prepare.py','replay.py','launch.py']},contract='Frozen v5 s and models, C6 H2 A, 22 stations, R_s and R_r continuous, kappa_r=6.98. Change only kappa_s 7.309 to (1+c1)/(1-c1) per method and model from R5 pooled adjacent in-pose LOSO residuals. One multiplier across zones, before s update after range. No fitting on drives. M5 R2 main; box and M4 sensitivity. 20 common initialization seeds on one partial recording per route. Compare each metric median vs original PRIMARY, same method fixed, and updated PRIMARY. Recovery = median no higher than original PRIMARY, separately for heading and position. No independent statistical or adoption claim.')
(a/'preflight').mkdir(exist_ok=True)
for run in ('B','C2'):
 info=execute(run,'R2',a/'preflight',True)
 orig=csv(v/f'{run}_R2-1/seed_check_all_models.csv')
 ref=orig[(orig.regime=='C6_matched')&(orig.model=='M5')&(orig.method.isin([b.METHODS[0],b.METHODS[2]]))].sort_values(['method','seed'])
 got=csv(a/f'preflight/{run}_seeds.csv').sort_values(['method','seed'])
 assert len(got)==len(ref)==40
 np.testing.assert_array_equal(ref[['method','seed']].values,got[['method','seed']].values)
 diff=np.abs(ref[measures].values-got[measures].values)
 info['max_abs_diff']=dict(zip(measures,diff.max(axis=0)))
 assert diff.max()<1e-10
 record['parity_'+run]=info
 print('PARITY PASS',run,info['max_abs_diff'])
save(a/'manifest.json',record)

