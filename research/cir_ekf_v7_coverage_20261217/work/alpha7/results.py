from study import *
import itertools
dest=w.parent/'outputs/CIR_v7_alpha'
dest.mkdir(exist_ok=True)
def out(df,file):
 df.to_csv(dest/(file+'.csv'),index=False,encoding='utf-8-sig')
 assert len(csv(dest/(file+'.csv')))==len(df)
reg=['C7_fixed','C6_matched']
seq=sorted(alphas)
order=ms[:4]+[names(u)[i] for i in range(2) for u in seq]
alpha={m:u for u in seq for m in names(u)}
family=dict(zip(order[:4],['C6 PRIMARY','v6 ContTpl','v6 ContTpl + RX','v7 CFAR Only']))
family.update({names(u)[i]:['StrongGuide','StrongGuide + RX'][i] for i in range(2) for u in seq})
def decorate(df,col='method'):
 df=df.copy()
 df.insert(1,'family',df[col].map(family));df.insert(2,'alpha',df[col].map(alpha))
 return df
def grid(df,**kwargs):
 assert set(df[list(kwargs)].itertuples(index=False,name=None))==set(itertools.product(*kwargs.values()))
 assert not df.duplicated(list(kwargs)).any()
def read_dirs(dirs,name):return pd.concat([csv(i/(name+'.csv')) for i in dirs],ignore_index=True)
def measure(df,group):
 agg=df.groupby(group,as_index=False).agg(head_rmse_med_deg=('head_rmse_deg','median'),head_rmse_max_deg=('head_rmse_deg','max'),last60_rmse_med_deg=('last60_rmse_deg','median'),n_seeds_last60_gt6=('last60_rmse_deg',lambda x:(x>6).sum()),xy_rmse_med_cm=('xy_rmse_cm','median'),nees3_med=('nees3','median'),xy_rmse_max_cm=('xy_rmse_cm','max'),head_iqr_deg=('head_rmse_deg',lambda x:x.quantile(.75)-x.quantile(.25)),xy_iqr_cm=('xy_rmse_cm',lambda x:x.quantile(.75)-x.quantile(.25)))
 return agg
def build():
 r5=p/'R5-1';ins=[p/(r+'-1') for r in routes];ek=[p/(r+'-ekf-1') for r in routes]
 checks={'question':read(p/'contract.json')['question'],'finished':stamp(),'code_sha256':sha(p/'results.py'),'role':'IMPLEMENTER self-check','evidence':{},'max_diff':{}}
 for part in [r5]+ins+ek:
  verify(part);info=read(part/'receipt.json')
  assert info['manifest']==sha(p/'contract.json')
  checks['evidence'][part.name]=sha(part/'receipt.json')
  checks['max_diff'][part.name]=max(info['checks'].values())
 clock=read_dirs([r5]+ins,'clock').sort_values(['run','alpha'])
 grid(clock,run=['R5']+routes,alpha=seq)
 assert (clock.groupby('run').n_after_2tap_mask.nunique()==1).all() and clock.query('alpha==1').n.sum()==44169
 assert np.isfinite(clock.select_dtypes('number')).all().all()
 # Verify prediction RMS squared is quadratic in alpha on the identical diagnostic sample (4-decimal source).
 rms='tauDiff_rms_after_clock_taps'
 for _,d in clock.groupby('run'):
  vs=d[rms].to_numpy()
  assert np.max(abs(np.diff(vs**2,n=3)))<.0006
  assert vs[0]==d.tauDiff_rms_before_clock_taps.iloc[0]
 out(clock,'delay')
 po=csv(r5/'poses.csv')
 assert len(po)==895 and po.station.nunique()==26 and po.pose_row.nunique()==895
 np.testing.assert_array_equal(po.s_PRIMARY.abs()>.7,po.est_PRIMARY.abs()>.7)
 zones=csv(r5/'zones.csv').query("model=='M5'").copy()
 grid(zones,calibration=order,zone=['near','mid','far'])
 diff(zones.R_ss,zones.loso_s_rms**2+zones.sigma_p**2)
 los=csv(r5/'loso.csv')
 grid(los,method=order,zone=['all','near','mid','far'],pol_regime=['all_pol','balanced','xpol_null'])
 assert (los.groupby(['zone','pol_regime']).n_poses.nunique()==1).all()
 sl=los.query("pol_regime=='all_pol'")
 rst=sl.pivot(index='method',columns='zone',values='loso_rms').loc[order,['all','near','mid','far']]
 for m in order:
  b=sl[(sl.method==m)&(sl.zone!='all')].set_index('zone')
  assert b.n_poses.sum()==895
  diff(np.sqrt(np.average(b.loso_rms**2,weights=b.n_poses)),rst.at[m,'all'])
  diff(zones.query('calibration==@m').set_index('zone').loc[b.index,'loso_s_rms'],b.loso_rms)
 rst['sigma_p']=zones.groupby('calibration').sigma_p.first()
 for label,baseline in [('PRIMARY',ms[0]),('V6RX',ms[2]),('CFAR',ms[3])]:rst['gain_pct_vs_'+label]=100*(1-rst['all']/rst.loc[baseline,'all'])
 rst['gain_pct_vs_a1']=[100*(1-rst.at[m,'all']/rst.at[m[:2]+'100','all']) if m in alpha else np.nan for m in order]
 out(decorate(rst.reset_index()),'R5_summary')
 out(decorate(los),'R5_LOSO');out(decorate(zones,'calibration'),'R5_variance')
 out(po,'R5_pose_s');out(csv(r5/'models.csv'),'R5_station_model')
 print(rst.round(5).to_string(),flush=True)
 if 'r5' in sys.argv:return
 sd=read_dirs(ek,'seeds');s2=read_dirs(ek,'s2');sm=read_dirs(ek,'summary')
 grid(sd,run=routes,regime=reg,method=order,seed=range(10,30));grid(sm,run=routes,regime=reg,method=order)
 assert len(sd)==4480 and sd.basis.eq('R2').all() and sd.model.eq('M5').all()
 for df in [sd,sm]:assert np.isfinite(df.select_dtypes('number')).all().all()
 assert not s2.duplicated(['run','method','slice']).any() and len(s2)==8*14*8
 g=s2.query("slice=='all'");assert g.groupby('method').n_txn.sum().eq(18079).all()
 assert np.isfinite(g.rms).all()
 key=['run','regime','method']
 raw=measure(sd,key).set_index(key)
 use=sm.set_index(key)
 vv=use.select_dtypes('number')
 checks['seed_reaggregation_max']=diff(raw.loc[vv.index,vv.columns].values,vv.values,1e-11)
 prior=read_dirs([a/(r+'-ekf-1') for r in routes],'seeds')
 cmap={y:x for x,y in legacy.items()}
 prior['method']=prior.method.map(cmap)
 cols=['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']
 actual=sd[sd.method.isin(legacy)].sort_values(key+['seed']).reset_index(drop=True)
 prior=prior.sort_values(key+['seed']).reset_index(drop=True)
 pd.testing.assert_frame_equal(actual[key+['seed']],prior[key+['seed']])
 checks['n_v7_seed_rows']=len(actual);checks['v7_perseed_max']=diff(actual[cols].values,prior[cols].values,1e-8)
 hd='head_rmse_med_deg';xy='xy_rmse_med_cm'
 def add_gains(t):
  for tag,b in [('PRIMARY',ms[0]),('v6RX',ms[2]),('CFAR',ms[3]),('a1',None),('a0',None)]:
   for metric,k in [(hd,'H'),(xy,'P')]:
    base=[raw.at[(r,z,b or (m[:2]+('100' if tag=='a1' else '000'))),metric] if b or m in alpha else np.nan for r,z,m in t.index]
    t[f'{k}_gain_pct_vs_{tag}']=100*(1-t[metric]/base)
  return t
 dr=add_gains(raw.copy()).loc[list(itertools.product(routes,reg,order))].reset_index()
 stats=[]
 for z in reg:
  for m in order:
   d=dr[(dr.method==m)&(dr.regime==z)]
   for group,rr in [('All8',routes),('R13',routes[:2]),('R30',routes[2:])]:
    f=d[d.run.isin(rr)]
    row=dict(method=m,regime=z,group=group,n_runs=len(f),heading_deg=f[hd].mean(),position_cm=f[xy].mean(),mean_med_nees3=f.nees3_med.mean(),worst_seed_deg=f.head_rmse_max_deg.max(),worst_seed_cm=f.xy_rmse_max_cm.max(),n_last60_gt6=f.n_seeds_last60_gt6.sum())
    for tag in ['PRIMARY','v6RX','CFAR','a1','a0']:
     if tag in ('a0','a1') and m not in alpha:continue
     hh,xx=[f[f'{k}_gain_pct_vs_{tag}'] for k in ['H','P']]
     row.update({f'H_gain_pct_vs_{tag}':hh.mean(),f'P_gain_pct_vs_{tag}':xx.mean(),f'H_wins_vs_{tag}':(hh>0).sum(),f'P_wins_vs_{tag}':(xx>0).sum(),f'both_wins_vs_{tag}':((hh>0)&(xx>0)).sum()})
    stats.append(row)
 mean=pd.DataFrame(stats)
 out(decorate(mean),'EKF_summary');out(decorate(dr),'EKF_by_run');out(decorate(sd),'EKF_per_seed');out(decorate(s2),'S2')
 checks['totals']=dict(r5_txn=26090,poses=895,drive_txn=18079,seeds=len(sd),target_seeds=int(sd.method.isin(alpha).sum()),n_methods=len(order))
 checks['aggregation']='Median per run over seeds 10..29. Equally weighted arithmetic means over runs. Gains = mean of 100*(1-method/ref) within runs. Positive means lower RMSE.'
 checks['files']={f.name:sha(f) for f in dest.glob('*.csv')}
 save(p/'checks.json',checks)
 print(mean.query("group=='All8'")[['method','regime','heading_deg','position_cm','H_gain_pct_vs_PRIMARY','P_gain_pct_vs_PRIMARY','both_wins_vs_PRIMARY','H_gain_pct_vs_a1','P_gain_pct_vs_a1','both_wins_vs_a1']].round(3).to_string(index=False))
if __name__=='__main__':build()

