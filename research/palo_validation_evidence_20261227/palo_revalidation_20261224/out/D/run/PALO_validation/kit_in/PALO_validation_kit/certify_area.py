"""Coverage certification from a complete, predeclared trial roster.

Each row of roster.csv is one planned independent visit (cluster if multiple seeds).
The evaluator fills outcomes.csv for those keys. Missing outcome = failure, absent
roster for an entire required stratum = unverified. A visit must pass ALL evaluation
instants and all specified seeds. Inputs must use the same protocol in all layouts.
"""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import beta

def evaluate(domain, layouts, roster, outcomes, cfg):
    keys=['layout','cell','heading','block']
    for df,cols in [(domain,['cell','heading']),(layouts,['layout']),(roster,keys),(outcomes,keys)]:
        if (df.empty and df is not outcomes) or df[cols].isna().any().any() or df.duplicated(cols).any(): raise ValueError('Empty, duplicate or missing keys')
    if set(layouts.layout)!=set(roster.layout): raise ValueError('Layout set must match roster')
    if (domain.groupby('cell').area_m2.nunique()!=1).any() or not np.isfinite(domain.area_m2).all() or (domain.area_m2<=0).any(): raise ValueError('Invalid area')
    if not set(map(tuple,roster[['cell','heading']].values))<=set(map(tuple,domain[['cell','heading']].values)): raise ValueError('Unknown stratum')
    if not set(map(tuple,outcomes[keys].values))<=set(map(tuple,roster[keys].values)): raise ValueError('Outcomes not in roster')
    blocks=[set(map(tuple,d[keys[1:]].values)) for _,d in roster.groupby('layout')]
    if not all(x==blocks[0] for x in blocks): raise ValueError('Unpaired roster')
    if (roster.expected_samples<1).any() or roster.expected_samples.isna().any() or (roster.groupby(keys[1:]).expected_samples.nunique()!=1).any(): raise ValueError('Expected sample counts not positive and paired')
    for x in (layouts.n_installed, layouts.k_active, roster.expected_samples):
        if not np.isfinite(x).all() or (x<1).any() or (x%1!=0).any(): raise ValueError('Invalid counts')
    if (layouts.n_installed<layouts.k_active).any():raise ValueError('Invalid anchor counts')
    if not (0<cfg['alpha']<1 and 0<cfg['p_required']<=1): raise ValueError('Invalid rates')
    metrics=['max_position_m','max_heading_deg','max_age_s']
    if cfg.get('max_task_m') is not None:metrics.append('max_task_m')
    v=roster.merge(outcomes,how='left',on=keys,validate='1:1')
    ok=v.actual_samples.eq(v.expected_samples)&v.all_valid.eq(1)
    for k in metrics:
        v[k]=pd.to_numeric(v[k],errors='coerce')
        ok &= (v[k]>=0)&(v[k]<=cfg[k])&np.isfinite(v[k])
    v['success']=ok.astype(int)
    counts=v.groupby(keys[:3]).success.agg(['sum','size']).reset_index()
    grid=layouts.merge(domain,how='cross').merge(counts,on=keys[:3],how='left').fillna({'sum':0,'size':0})
    # Family-wise one-sided confidence lower bounds. Dependence across strata is allowed,
    # but visits inside each stratum must be independent under the declared population.
    alpha=cfg['alpha']/len(grid)
    k,n=grid['sum'],grid['size']
    grid['lower']=np.where(k>0,beta.ppf(alpha,k,n-k+1),0.)
    grid['rate']=k/n.replace(0,np.nan)
    grid['certified']=(grid.lower>=cfg['p_required'])
    cells=grid.groupby(['layout','cell'],as_index=False).agg(area_m2=('area_m2','first'),certified=('certified','all'),least_n=('size','min'),worst_lcb=('lower','min'))
    rows=[]
    for j,d in cells.groupby('layout'):
        C=d.area_m2[d.certified].sum()/d.area_m2.sum()
        rows.append(dict(layout=j,coverage_lower=C,unverified_cells=int((d.least_n==0).sum()),all_cells_pass=bool(d.certified.all()),worst_lcb=d.worst_lcb.min()))
    return grid, cells, layouts.merge(pd.DataFrame(rows))
def execute(src,out):
    cfg=json.loads((src/'thresholds.json').read_text())
    if cfg.get("example_only"): print('WARNING: example thresholds in use. Do not report as mission requirements.')
    def read(x):return pd.read_csv(src/(x+'.csv'),dtype={k:str for k in ['cell','heading','layout','block']})
    t=evaluate(*[read(f) for f in ('domain','layouts','roster','outcomes')],cfg)
    out.mkdir(exist_ok=True,parents=True)
    for table,name in zip(t,['strata','cells','layouts']):table.to_csv(out/(name+'_audit.csv'),index=False)
    print(t[-1].to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('audit')); a=p.parse_args();execute(a.input,a.out)
