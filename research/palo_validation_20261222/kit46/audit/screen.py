"""Exploratory checks on frozen Stage 3 outputs. Run after recompute.py. This is not a preregistered test."""
from pathlib import Path
import pandas as pd,numpy as np,sys
o=Path(sys.argv[2])
v=pd.read_csv(o/'S3_route_audit.csv')
a=pd.read_csv(o/'S3_angle_audit.csv')
d=pd.read_csv(Path(sys.argv[1])/'stage3/out/seeds_f2.csv')
draw=np.random.default_rng(20261222).integers(0,20,size=(10000,20))
def stats(g):
    m=g.set_index('seed').sort_index()
    return {k:m[k].values[draw] for k in ['L','pos_p95','out2sig']}
k=['route','model','noise'];q=[]
for row in v.itertuples():
    sub=d[(d.route==row.route)&(d.model==row.model)&(d.noise==row.noise)]
    b=stats(sub[sub.tag==0]); t=stats(sub[sub.tag==row.tag])
    med=lambda x:np.median(x,axis=1)
    x=dict(D=med(b['L'])-med(t['L']),pos=med(t['pos_p95'])/med(b['pos_p95']),pp=100*np.mean(t['out2sig']-b['out2sig'],axis=1))
    q.append({name+'_'+side:y for name,r in x.items() for side,y in zip(['l','u'],np.quantile(r,[.025,.975]))})
v=pd.concat([v,pd.DataFrame(q)],axis=1)
v['adverse_lower_bound']=(v.pos_l>1.10)|(v.pp_l>5)
v['both_within_upper']=(v.pos_u<=1.10)&(v.pp_u<=5)
v=v.merge(a[['model','noise','tag','original']],on=['model','noise','tag'],validate='many_to_one')
v.to_csv(o/'S3_sensitivity.csv',index=False,float_format='%.10g')
v['p_fail']=v.pos_ratio>1.10;v['pp_fail']=v.d_out2>5;v['better']=v.D>0;v['gain']=v.verdict=='개선';v['loss']=v.verdict=='손실'
print(v.groupby('route')[['p_fail','pp_fail','risk_point','better','gain','loss']].sum())
print('D>0 with risk point',sum(v.better&v.risk_point))
sel=v[v.original=='유지 권고']
for d in [v,sel]:
 g=d.groupby(['model','noise','tag'])
 print(len(d),g.ngroups, 'position / 2sigma / union / union CI-low / all pass CI-upper',g.p_fail.any().sum(),g.pp_fail.any().sum(),g.risk_point.any().sum(),g.adverse_lower_bound.any().sum(),g.both_within_upper.all().sum())
print('post hoc run by noise, 240 angle-model-noise groups')
d=pd.read_csv(o/'summary_nseed_screen.csv')
print(d.groupby('model').agg(orig=('original',lambda v:(v=='유지 권고').sum()),screen=('screened','sum')))
print(v.query('tag==22.5 and route=="Zigzag" and model=="Mb" and noise=="N2"')[['pos_l','pos_u','D_l','D_u']])
