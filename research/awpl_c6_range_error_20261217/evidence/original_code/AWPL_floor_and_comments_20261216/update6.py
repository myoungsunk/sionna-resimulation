from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,sys,shutil
D=Path(__file__).resolve().parent; H=D.parent/'C6_horizontal_review_20261216'; K=D.parent/'C6_fixed_b0_08813_kr716_box_20261216'
f=Path(sys.argv[1])/'figures/HighRes'
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta={}
for route in ('Loop','Zigzag'):
 ref=pd.read_csv(H/('Fig6_horizontal_'+route+'.csv'))
 p=K/'runs'/('kr716_'+route+'_')
 data=pd.read_csv(str(p)+'H2.csv').sort_values('head_rmse')
 seed=int(data.iloc[9].seed);assert seed==ref.seed.iloc[0]==(19 if route=='Loop' else 18)
 row={'seed':seed};checks={}
 for i,key in enumerate(('DR','DR + range','Proposed')):
  file=Path(str(p)+'H'+str(i)+'.npz')
  config=json.loads(file.with_suffix('.json').read_bytes())
  assert config['hashes']['.npz']==h(file)
  arr=np.load(file);t=arr['t']-arr['t'][0]
  np.testing.assert_allclose(t,ref.time_s,atol=1e-8,rtol=0)
  row['time_s']=t;row[key]=arr['h'][:,config['seeds'].index(seed)]
  v=pd.read_csv(file.with_suffix('.csv')).set_index('seed').loc[seed,'head_rmse']
  assert abs(np.sqrt(np.mean(row[key]**2))-v)<1e-10
  checks[key]=h(file)
 meta[route]=dict(seed=seed,hashes=checks)
 pd.DataFrame(row)[ref.columns].to_csv(D/('Fig6_horizontal_'+route+'.csv'),index=False)
s=(H/'fig6.py').read_text(encoding='utf8')
exec(compile(s.replace('dpi=600','dpi=1268'),'<original Fig6 format>','exec'))
for ext in ['png','pdf']:
 t=f/('Fig06_Heading_error_kr716.'+ext)
 source=D/('Fig6_horizontal.'+ext)
 if not t.exists():shutil.copyfile(source,t)
 assert h(source)==h(t)
meta['script_sha256']=h(H/'fig6.py')
(D/'fig6_check.json').write_text(json.dumps(meta,indent=2))
print('verified')
