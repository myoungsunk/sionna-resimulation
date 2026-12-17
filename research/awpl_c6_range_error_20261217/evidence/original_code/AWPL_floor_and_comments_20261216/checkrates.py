from pathlib import Path
import pandas as pd,numpy as np,hashlib,json,datetime
D=Path(__file__).parent
h=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for q in sorted(D.glob("rate_results_*.json")):
 x=json.loads(q.read_bytes())
 assert x["script"]==h(D/'rates.py') and x['exit']==0
 for f,v in x['sha'].items():assert h(D/f)==v
def agg(k):
 return pd.concat([pd.read_csv(f) for f in sorted(D.glob('rates_'+k+'_*.csv'))],ignore_index=True)
s=agg('seeds');ex=agg('offsets')
ids=['route','q','offset']
assert len(s)==960 and len(ex)==48 and not s.duplicated(ids+['seed']).any()
assert s.groupby(ids).seed.apply(lambda q:sorted(q)==list(range(10,30))).all()
assert ex.groupby(['route','q']).offset.apply(lambda x:sorted(x)==list(range(len(x)))).all()
assert (ex.groupby(['route','q']).size().values==[1,2,4,7,10]*2).all()
cols=['heading_deg','position_cm','DR_deg','DR_cm']
assert np.isfinite(s[cols]).all().all()
np.testing.assert_allclose(s.groupby(ids)[cols].median().sort_index(),ex.set_index(ids).sort_index()[cols],atol=1e-10,rtol=0)
assert ((ex.heading_deg<ex.DR_deg)&(ex.position_cm<ex.DR_cm)).all()
g=ex.groupby(['route','q'])
assert g.polar_n.sum().to_list()==[4723]*5+[1215]*5
assert g.range_n.sum().to_list()==[2351]*5+[601]*5
table=g.agg(n_off=('offset','size'),v_avg_mps=('odom_mean_m_s','mean'),same_distance_per_update_mps=('spatial_equiv_m_s','mean'),mean_s_Hz=('polar_Hz','mean'),h_min_deg=('heading_deg','min'),h_max_deg=('heading_deg','max'),p_min_cm=('position_cm','min'),p_max_cm=('position_cm','max'),both_lower=('both_lower','sum'),seeds_both_lower=('seeds_both_lower','sum'))
print(table.round(4).to_string())
table.to_csv(D/'update_rates.csv')
ex.to_csv(D/'all_offsets.csv',index=False)
s.to_csv(D/'all_rate_seeds.csv',index=False)
(D/'rate_check.json').write_text(json.dumps(dict(time=datetime.datetime.now().astimezone().isoformat(),samples=len(s),test_offset_cases=len(ex)-2,status='self-check passed',exceptions='Zigzag excludes three invalid ranges per reference gate. Speed equivalent only matches sample spacing. Fixed odometry, time axis and gyro, no new speeds tested.',outputs={p:h(D/p) for p in ['checkrates.py','update_rates.csv','all_offsets.csv','all_rate_seeds.csv']}),indent=2))
