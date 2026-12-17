"""Reaggregate measured v7 outputs only. No refit or EKF execution."""
from pathlib import Path
import hashlib,json,sys,subprocess,datetime,uuid
import numpy as np,pandas as pd
a=Path(__file__).resolve().parent;w=a.parent;ws=w.parent;v=w/'v7';repo=w/'publish'
src=ws/'outputs/cir_v7_proto_out';out=ws/'outputs/CIR_v7_analysis';cal=v/'cal-2'
def js(f):return json.loads(f.read_bytes())
def savej(f,obj):f.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf8')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def csv(f):return pd.read_csv(f,float_precision='round_trip')
def save(f,d):d.to_csv(out/(f+'.csv'),index=False,encoding='utf-8-sig')
def eq(a,b,tol=1e-11):
 np.testing.assert_allclose(a,b,rtol=0,atol=tol)
 return float(np.max(abs(np.array(a)-np.array(b))))
def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
def stamp():return datetime.datetime.now().astimezone().isoformat()
def gain(x,b):return (1-x/b)*100
def rms(arr):return float(np.mean(np.square(arr))**.5)
runs=['B','C2','r30_b_loop3','r30_b_seam055','r30_c2a','r30_c2orig','r30_c2s','r30_c2t']
labels=['B Loop','C2 Zigzag','B Loop3','B Seam055','C2A','C2orig','C2S','C2T']
reg=['C7_fixed','C6_matched']
ms=js(v/'manifest.json')['ms']
p0,plain,rx,cf,sg,sgr=ms
targets=ms[3:]
def go():
 man=js(v/'manifest.json');release=js(v/'release.json');rec={'qid':'CIR-v7-LOSO-S2-EKF8-vs-C6-and-v6','role':'IMPLEMENTER, descriptive analysis and self-check','analysis_id':str(uuid.uuid4()),'created':stamp(),'repo':man['repo'],'branch':git('branch','--show-current'),'sha':git('rev-parse','HEAD'),'status':git('status','--porcelain','--untracked-files=no'),'governance':man['governance'],'upstream_run':man['run'],'toolchain':[sys.version,np.__version__,pd.__version__],'command':'python -B work/analyze7/metrics.py','contract':'R5 eligible pose LOSO, frozen predictions and |s_PRIMARY|>0.70; S2 full valid transactions. EKF R2 full M5 median over the same 20 seeds per drive, then equal mean of relative RMSE reductions over 8 drives. Same-regime ContTpl+RX reference and C6 PRIMARY. Also fixed ContTpl+RX in both regimes for sensitivity. No extra data, runs, tuning or independent audit. No LoS labels or causal conclusions.','code':sha(Path(__file__))}
 assert rec['sha']==man['upstream'] and not rec['status']
 for n,h in man['governance'].items():assert sha(Path.home()/'.codex/research-governance'/n)==h
 files=[next(src.glob(f'{i:02}*.{ext}')) for i,ext in enumerate(['json']+['csv']*5,1)]
 for f in files:assert sha(f)==release['outputs'][f.name]
 data=[cal/n for n in ('poses.csv','station_model_v7.csv','zone_table_v7.csv')]
 ckr=js(cal/'receipt.json')
 assert sha(cal/'receipt.json')==release['receipts'][cal.name]
 for f in data:assert sha(f)==ckr['sha256'][f.name]
 rec['inputs']={f.relative_to(ws).as_posix():sha(f) for f in files+data}
 rep=js(files[0]);r,s,d,p,ag=map(csv,files[1:]);ps,model,z=map(csv,data)
 ids=['run','method','regime']
 for f,n,idx in [(r,72,['method','zone','pol_regime']),(s,384,['run','method','slice']),(d,96,ids),(p,1920,ids+['seed']),(ag,36,['cohort','method','regime'])]:
  assert len(f)==n and set(f.method)==set(ms) and not f.duplicated(idx).any()
  assert np.isfinite(f.drop(columns='lag1_corr',errors='ignore').select_dtypes('number')).all().all()
 assert set(runs)==set(p.run)==set(s.run) and set(p.basis)=={'R2'} and set(p.model)=={'M5'} and set(p.regime)==set(reg)
 assert p.groupby(ids).size().eq(20).all() and set(p.seed)==set(range(10,30))
 assert ps.pose_row.is_unique and len(ps)==895 and ps.station.nunique()==26 and ps.n_transactions_common.sum()==26090
 assert not model.duplicated(['calibration','station']).any() and len(model)==156
 out.mkdir(exist_ok=True)
 checks={};stat=[];rows=[];errors=[]
 for m in ms:
  table=model[model.calibration==m].sort_values('dx')
  err=np.zeros(len(ps));zone=np.full(len(ps),'near')
  for st,g in ps.groupby('station'):
   tr=table[table.station!=st];assert len(tr)==25
   b,c,k=[np.interp(g.dx_m,tr.dx,tr[q]) for q in ['e0','ea','eb']]
   ang=np.deg2rad(2*g.psi_deg.to_numpy())
   err[g.index]=g['est_'+m].to_numpy()-(b+c*np.cos(ang)+k*np.sin(ang))
   dx=abs(table.loc[table.station==st,'dx'].item());key=['near','mid','far'][int(dx>=.8)+int(dx>=2.)]
   zone[g.index]=key
   stat.append(dict(station=st,method=m,zone=key,n_pose=len(g),loso_rms=rms(err[g.index])))
  null=np.abs(ps.est_PRIMARY.values)>.70
  for row in r[r.method==m].itertuples():
   sel=((zone==row.zone)|(row.zone=='all'))&{'xpol_null':null,'balanced':~null,'all_pol':True}[row.pol_regime]
   errors.append(eq([sel.sum(),rms(err[sel]),err[sel].mean()],[row.n_poses,row.loso_rms,row.mean_err]))
 checks['R5_LOSO_max_error']=max(errors)
 def ratios(t,idx,col):
  for nm,ref in [('PRIMARY',p0),('V6RX',rx),('ContTpl',plain)]:
   b=t[t.method==ref].set_index(idx)[col]
   t[nm+'_rms']=b.reindex(t.set_index(idx).index).values
   t['gain_pct_vs_'+nm]=gain(t[col],t[nm+'_rms'])
  return t
 st=ratios(pd.DataFrame(stat),['station'],'loso_rms')
 r=ratios(r,['zone','pol_regime'],'loso_rms')
 r=r.merge(z.query("model=='M5' and zone=='near'")[['calibration','sigma_p','c1_lag1_loso','kappa_s_sweep']].rename(columns={'calibration':'method'}),on='method',validate='m:1')
 save('R5_LOSO',r);save('R5_stations',st)
 s=ratios(s,['run','slice'],'rms')
 assert s.groupby(['run','slice']).n_txn.nunique().eq(1).all()
 assert s.loc[(s['slice']=='all')&(s.method==cf),'n_txn'].sum()==18079
 both=[]
 for (sl,m),f in s.groupby(['slice','method']):
  def pool(n):return float(np.average(f[n]**2,weights=f.n_txn)**.5)
  row=dict(slice=sl,method=m,n_txn=f.n_txn.sum(),min_per_run=f.n_txn.min(),rms_pooled=pool('rms'))
  for nm in ['PRIMARY','V6RX','ContTpl']:
   row['pooled_gain_vs_'+nm]=gain(row['rms_pooled'],pool(nm+'_rms'))
   row['mean_pct_vs_'+nm]=f['gain_pct_vs_'+nm].mean()
   row['runs_better_vs_'+nm]=int((f['gain_pct_vs_'+nm]>0).sum())
  eq(row['rms_pooled'],rep['s2_pooled_by_transaction'][sl]['rms'][m])
  both.append(row)
 save('S2_by_drive',s);save('S2_summary',pd.DataFrame(both))

 p['last_gt6']=p.last60_rmse_deg>6
 t=p.groupby(ids).agg(head=('head_rmse_deg','median'),xy=('xy_rmse_cm','median'),last60=('last60_rmse_deg','median'),nees=('nees3','median'),last_gt6=('last_gt6','sum'),worst_h=('head_rmse_deg','max'),worst_xy=('xy_rmse_cm','max')).sort_index()
 checks['EKF_max_summary_diff']=eq(t.iloc[:,:6].values,d.set_index(ids).sort_index()[['head_rmse_med_deg','xy_rmse_med_cm','last60_rmse_med_deg','nees3_med','n_seeds_last60_gt6','head_rmse_max_deg']].values)
 anchors=p[p.method==p0].set_index(['run','seed','regime'])[['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']]
 checks['primary_repeat_error']=eq(*[anchors.xs(rg,level=-1).sort_index().values for rg in reg],tol=0)
 t=t.reset_index();t['cohort']=np.where(t.run.isin(runs[:2]),'R13','R30')
 for tag,m,fix in [('P',p0,True),('V6',rx,False),('V6fixed',rx,True)]:
  keys=['run'] if fix else ['run','regime']
  def ref(df):return df[(df.method==m)&((df.regime==reg[0]) if fix else True)]
  cols=['head','xy','nees','last60']
  t=t.merge(ref(t).set_index(keys)[cols].add_prefix(tag+'_'),on=keys,validate='m:1')
  for c in cols[:2]:
   t[c+'_gain_'+tag]=gain(t[c],t[tag+'_'+c]);t['delta_'+c+'_'+tag]=t[c]-t[tag+'_'+c]
  t['wins_'+tag]=(t['head_gain_'+tag]>0)&(t['xy_gain_'+tag]>0)
  k2=keys+['seed']
  p=p.merge(ref(p).set_index(k2)[['head_rmse_deg','xy_rmse_cm']].add_prefix(tag+'_'),on=k2,validate='m:1')
  p['win_'+tag]=(p.head_rmse_deg<p[tag+'_head_rmse_deg'])&(p.xy_rmse_cm<p[tag+'_xy_rmse_cm'])
 t['wins_both']=t.wins_P&t.wins_V6
 p['win_both']=p.win_P&p.win_V6
 t=t.merge(p.groupby(ids)[['win_P','win_V6','win_both']].sum().add_prefix('n_seeds_'),on=ids,validate='1:1')
 save('EKF_by_drive',t.rename(columns={'head':'head_deg','xy':'xy_cm'}));save('EKF_paired',p)
 results=[];ch=[]
 for (co,rg,m),f in pd.concat([t,t.assign(cohort='All8')]).groupby(['cohort','regime','method']):
  row=dict(cohort=co,regime=rg,method=m,n=len(f),head_deg=f['head'].mean(),xy_cm=f.xy.mean(),both_refs=f.wins_both.sum(),both_paired_seeds=f.n_seeds_win_both.sum(),n_last60_gt6=f.last_gt6.sum(),max_head_deg=f.worst_h.max(),max_xy_cm=f.worst_xy.max())
  ref=ag[(ag.cohort==co)&(ag.regime==rg)&(ag.method==m)].iloc[0]
  ch.append(eq([row['head_deg'],row['xy_cm']],[ref.mean_head_deg,ref.mean_xy_cm]))
  for tag in ['P','V6','V6fixed']:
   row['both_wins_vs_'+tag]=f['wins_'+tag].sum()
   for c in ['head','xy']:
    x=f[c+'_gain_'+tag]
    row[c+'_gain_'+tag]=x.mean()
    row[c+'_wins_'+tag]=(x>0).sum()
    row[c+'_omit1_min_'+tag]=((x.sum()-x)/(len(f)-1)).min()
    row[c+'_omit1_max_'+tag]=((x.sum()-x)/(len(f)-1)).max()
   if tag!='V6fixed':
    nm='PRIMARY' if tag=='P' else 'V6_RXBackoff'
    ch.append(eq([row[c+'_gain_'+tag] for c in ['head','xy']]+[row['both_wins_vs_'+tag]],[ref[c+'_gain_pct_vs_'+nm] for c in ['head','xy']]+[ref['joint_wins_vs_'+nm]]))
  results.append(row)
 checks['ekf_relative_summary_error']=max(ch);summary=pd.DataFrame(results);save('EKF_summary',summary)
 clock=[]
 for run,data in [('R5',rep['r5_extraction'])]+[(r,rep['drives'][r]['extraction']) for r in runs]:
  g=data['diag_strong_guide'];cl=g['clock_alignment_audit']
  clock.append(dict(run=run,n=data['n_txns'],n_guided=g['n_txns_guided'],**cl,rms_change_pct=-gain(cl['tauDiff_rms_after_clock_taps'],cl['tauDiff_rms_before_clock_taps'])))
 save('clock_alignment',pd.DataFrame(clock))
 rec.update(finished=stamp(),checks=checks,methods=ms,routes=runs,caveats=rep['replay_scope']['limits_R30'],outputs={f.name:sha(f) for f in out.glob('*.csv')})
 savej(a/'checks.json',rec)
 print(checks)
 print(r.query("zone=='all' and pol_regime=='all_pol'")[['method','loso_rms','gain_pct_vs_PRIMARY','gain_pct_vs_V6RX','gain_pct_vs_ContTpl']].round(4).to_string(index=False))
 print(summary[(summary.method.isin(targets))&(summary.cohort=='All8')][['regime','method','head_gain_P','xy_gain_P','head_gain_V6','xy_gain_V6','head_gain_V6fixed','xy_gain_V6fixed','both_refs','both_paired_seeds','n_last60_gt6']].round(3).to_string(index=False))
if __name__=='__main__':go()

