"""Descriptive reaggregation of fixed v6 results. No EKF runs or parameter selection."""
from pathlib import Path
import os,sys,hashlib,json,uuid,datetime,subprocess
import numpy as np,pandas as pd
a=Path(__file__).resolve().parent
w=a.parent;ws=w.parent; repo=w/'publish'
base=ws/'outputs/cir_v6_out'
out=ws/'outputs/CIR_v6_analysis'
v=w/'v6';cal=v/'cal-2'
pub=repo/'research/cir_ekf_v5_v6_20261215'
gov=Path.home()/'.codex/research-governance'
def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def js(p):return json.loads(p.read_bytes())
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def csv(p):return pd.read_csv(p,float_precision='round_trip')
def stamp():return datetime.datetime.now().astimezone().isoformat()
def rms(x):return float(np.mean(np.square(x))**.5)
def gain(y,b):return (1-y/b)*100
def compare(x,y,atol=1e-10):
 np.testing.assert_allclose(x,y,atol=atol,rtol=0)
 return float(np.max(abs(np.asarray(x)-np.asarray(y))))
def save(name,d):d.to_csv(out/name,index=False,encoding='utf-8-sig')
runs=['B','C2','r30_b_loop3','r30_b_seam055','r30_c2a','r30_c2orig','r30_c2s','r30_c2t']
labels=['B Loop','C2 Zigzag','B Loop3','B Seam055','C2A','C2orig','C2S','C2T']
reg=['C6_matched','C7_fixed','C6_kratio']
zn=['near','mid','far','all']
def cohort(r):return 'R13' if r in runs[:2] else 'R30'
def measure():
 out.mkdir(exist_ok=True)
 valid=js(v/'validation.json'); policy={n:sha(gov/n) for n in ['COMMON_CONTRACT.md','ROLE_IMPLEMENTER.md']}
 assert policy==js(v/'manifest.json')['governance']
 rec={'question_id':'CIR-v6-R5-LOSO-EKF8-DESCRIPTIVE','role':'IMPLEMENTER, reaggregation and self-check','analysis_id':str(uuid.uuid4()),'time':stamp(),'repo':'myoungsunk/sionna-resimulation','branch':git('branch','--show-current'),'revision':git('rev-parse','HEAD'),'local_changes':git('status','--porcelain','--untracked-files=no'),'governance':policy,'toolchain':[sys.version,np.__version__,pd.__version__],'command':'python -B work/analyze6/analyze.py','contract':'Existing v6 results only. R5 M5 leave-one-station-out, pooled over eligible poses. M4 sensitivity. R2 full M5 per-drive medians of 20 initializations against C6_matched PRIMARY. Equal weights across drive percentage changes. C7_fixed and C6_kratio alternatives. Other start, M4, per-station and paired analyses descriptive. S2 all available, st22 primary grid. No new holdout, hypothesis testing, causal attribution or adoption.','code_sha256':sha(Path(__file__)),'inputs':{}}
 assert not rec['local_changes'] and rec['revision']=='594510c02f5365feb3c820e97be60ca1f4b52831'
 rl={k:v for v,k in [ln.split('  ',1) for ln in (pub/'SHA256SUMS').read_text().splitlines()]}
 files=[]
 for key,h in valid['outputs'].items():
  p=base/key
  assert sha(p)==h==rl['outputs/cir_v6_out/'+key]==sha(pub/'outputs/cir_v6_out'/key)
  files.append(p)
 for k in ['station_sweep_points_v6.csv','station_model_v6.csv','zone_table_v6.csv']:
  p=cal/k
  assert sha(p)==js(cal/'receipt.json')['sha256'][k]==rl['work/v6/cal-2/'+k]==sha(pub/'work/v6/cal-2'/k)
  files.append(p)
 rec['inputs']={p.relative_to(ws).as_posix():sha(p) for p in files}
 report=js(files[0]);ms=report['methods']
 st,s2,d,per,pose,models,z=map(csv,files[1:])
 z=z.rename(columns={'calibration':'method'})
 assert len(ms)==7 and ms[0]=='PRIMARY' and set(report['drives'])==set(runs)
 active=pose[pose.eligible_recal].copy()
 assert len(active)==895 and active.station.nunique()==26 and active.pose_row.is_unique and active.n_transactions_common.sum()==26090
 assert len(st)==len(models)==182 and len(s2)==896 and len(d)==756 and len(per)==6720 and len(z)==42
 for df,k in [(st,['station','method']),(models,['station','calibration']),(s2,['run','grid','model','method','zone']),(d,['run','basis','segment','regime','model','method']),(per,['run','basis','model','method','regime','seed']),(z,['method','model','zone'])]:
  assert not df.duplicated(k).any() and np.isfinite(df.select_dtypes('number')).all().all()
 assert set(d.regime)==set(reg) and set(d.method)==set(ms) and set(d.run)==set(runs)
 # Reconstruct M5 and M4 LOSO at each pose from the 25 other stations.
 stats=[];zs=[];check_loso=[];check_fit=[]
 for md,coeff in [('M5',['e0','ea','eb']),('M4',['c0','a','b'])]:
  for m in ms:
   table=models[models.calibration==m].sort_values('dx')
   residuals=[]
   for sn,g in active.groupby('station'):
    other=table[table.station!=sn];assert len(other)==25
    angle=np.deg2rad(2*g.psi_deg.to_numpy())
    b0,bc,bs=[np.interp(g.dx_m,other.dx,other[c]) for c in coeff]
    y=g['s_'+m].to_numpy()
    err=y-(b0+bc*np.cos(angle)+bs*np.sin(angle))
    dx=table.loc[table.station==sn,'dx'].item();zone=zn[int(abs(dx)>=.8)+int(abs(dx)>=2)]
    residuals.extend([(zone,e) for e in err])
    design=np.stack([np.ones(len(g)),np.cos(angle),np.sin(angle)],axis=1)
    fit=rms(y-design@np.linalg.pinv(design)@y)
    check_fit.append(compare(fit,st[(st.station==sn)&(st.method==m)].rms_2psi.item()))
    stats.append(dict(model=md,method=m,station=sn,dx_m=dx,zone=zone,n_pose=len(y),fit_rms_2psi=fit,loso_rms=rms(err)))
   rz=pd.DataFrame(residuals,columns=['zone','err'])
   zsub=z[(z.model==md)&(z.method==m)]
   sig=active['packet_std_'+m].median()
   compare(zsub.sigma_p.to_numpy(),sig)
   compare(zsub.kappa_s_sweep,(1+zsub.c1_lag1_loso)/(1-zsub.c1_lag1_loso))
   for zone in zn:
    e=rz.err if zone=='all' else rz[rz.zone==zone].err
    if zone!='all':
     row=zsub[zsub.zone==zone].iloc[0]
     assert len(e)==row.n_poses
     check_loso.append(compare(rms(e),row.loso_s_rms))
    zs.append(dict(model=md,method=m,zone=zone,n_pose=len(e),loso_rms=rms(e),bias=e.mean(),sigma_p=sig,c1=zsub.iloc[0].c1_lag1_loso,kappa_s_sweep=zsub.iloc[0].kappa_s_sweep))
 def relative(t,idx,names):
  ref=t[t.method=='PRIMARY'][idx+names].rename(columns={n:'primary_'+n for n in names})
  y=t.merge(ref,on=idx,validate='m:1')
  assert len(y)==len(t)
  for n in names:y[n+'_gain_pct']=gain(y[n],y['primary_'+n])
  return y
 stat=relative(pd.DataFrame(stats),['model','station'],['fit_rms_2psi','loso_rms'])
 zt=relative(pd.DataFrame(zs),['model','zone'],['loso_rms','sigma_p'])
 zt['stations_better']=[int(((stat.model==r.model)&(stat.method==r.method)&(stat.loso_rms_gain_pct>0)&((stat.zone==r.zone)|(r.zone=='all'))).sum()) for r in zt.itertuples()]
 save('R5_LOSO.csv',zt);save('R5_stations.csv',stat)
 # Check all published M5 full-window groups from paired seed rows.
 heads=['head_rmse_med_deg','xy_rmse_med_cm','last60_rmse_med_deg','nees3_med']
 scols=['head_rmse_deg','xy_rmse_cm','last60_rmse_deg','nees3']
 keys=['run','basis','regime','method']
 assert set(per.model)=={'M5'} and set(per.seed)==set(range(10,30))
 ps=per.groupby(keys)
 assert len(ps)==336 and ps.size().eq(20).all()
 f=d[(d.segment=='full')&(d.model=='M5')].set_index(keys)
 err=compare(ps[scols].median().sort_index().to_numpy(),f[heads].sort_index().to_numpy())
 pq=per[per.method=='PRIMARY'].set_index(['run','basis','seed','regime'])[scols]
 p0=pq.xs('C6_matched',level=-1).sort_index()
 for cond in reg:assert compare(pq.xs(cond,level=-1).sort_index(),p0)==0
 pp=per.merge(p0.add_prefix('primary_').reset_index(),on=['run','basis','seed'],validate='m:1')
 pp['head_wins']=pp.head_rmse_deg<pp.primary_head_rmse_deg
 pp['xy_wins']=pp.xy_rmse_cm<pp.primary_xy_rmse_cm
 pp['joint_wins']=pp.head_wins&pp.xy_wins
 pp['delta_head_deg']=pp.head_rmse_deg-pp.primary_head_rmse_deg
 pp['delta_xy_cm']=pp.xy_rmse_cm-pp.primary_xy_rmse_cm
 pp['cohort']=pp.run.map(cohort)
 save('EKF_paired_seeds_M5.csv',pp)
 counts=pp.groupby(keys)[['head_wins','xy_wins','joint_wins']].sum().reset_index().assign(model='M5',segment='full')
 idx=['run','model','basis','segment']
 met=heads+['head_rmse_max_deg','xy_rmse_max_cm']
 dc=d[(d.method=='PRIMARY')&(d.regime=='C6_matched')][idx+met+['n_seeds_last60_gt6','n_eval_txn']].rename(columns=lambda n:n if n in idx else 'primary_'+n)
 dx=d.merge(dc,on=idx,validate='m:1').merge(counts,on=keys+['model','segment'],how='left',validate='1:1')
 assert len(dx)==len(d) and (dx.n_eval_txn==dx.primary_n_eval_txn).all()
 assert compare(dx[dx.method=='PRIMARY'][met].values,dx[dx.method=='PRIMARY'][['primary_'+n for n in met]].values)==0
 for n,c in zip(met,['head','xy','last60','nees3','worst_head','worst_xy']):
  dx[c+'_gain_pct']=gain(dx[n],dx['primary_'+n])
  dx['delta_'+c]=dx[n]-dx['primary_'+n]
 dx['cohort']=dx.run.map(cohort)
 dx['both_improved']=(dx.head_gain_pct>0)&(dx.xy_gain_pct>0)
 dx['window']=np.where(dx.basis=='R2','R2','alternate')
 save('EKF_by_drive.csv',dx)
 s2=relative(s2,['run','grid','model','zone'],['rms','eff_corr_var'])
 s2['cohort']=s2.run.map(cohort)
 save('S2_by_drive.csv',s2)
 def cohorts(df):
  return pd.concat([df,df.assign(cohort='All8')],ignore_index=True)
 ag=[]
 for ko,g in cohorts(dx[dx.segment=='full']).groupby(['window','model','cohort','regime','method']):
  assert len(g)=={'All8':8,'R13':2,'R30':6}[ko[2]]
  row=dict(zip(['window','model','cohort','regime','method'],ko))
  row.update(n_runs=len(g),head_mean_pct=g.head_gain_pct.mean(),xy_mean_pct=g.xy_gain_pct.mean(),head_median_pct=g.head_gain_pct.median(),xy_median_pct=g.xy_gain_pct.median(),head_wins=int((g.head_gain_pct>0).sum()),xy_wins=int((g.xy_gain_pct>0).sum()),both_wins=int(g.both_improved.sum()),worst_head_pct=g.head_gain_pct.min(),worst_xy_pct=g.xy_gain_pct.min(),last60_mean_pct=g.last60_gain_pct.mean(),n_last60_gt6=g.n_seeds_last60_gt6.sum(),sum_primary_last60_gt6=g.primary_n_seeds_last60_gt6.sum(),mean_head_deg=g.head_rmse_med_deg.mean(),mean_xy_cm=g.xy_rmse_med_cm.mean(),primary_mean_head_deg=g.primary_head_rmse_med_deg.mean(),primary_mean_xy_cm=g.primary_xy_rmse_med_cm.mean())
  ag.append(row)
 agg=pd.DataFrame(ag)
 save('EKF_summary.csv',agg)
 ac=agg.query("window=='R2' and model=='M5'")
 for r in ac[ac.cohort!='All8'].itertuples():
  given=report['verdict_'+r.cohort+'_R2_M5'][r.regime][r.method]
  compare([r.head_mean_pct,r.xy_mean_pct],[given['mean_head_gain_pct'],given['mean_xy_gain_pct']],.00501)
  assert r.both_wins==given['runs_both_improved']
 sa=cohorts(s2).groupby(['model','grid','cohort','method','zone']).agg(n_runs=('run','size'),rms_mean_gain_pct=('rms_gain_pct','mean'),n_better=('rms_gain_pct',lambda x:int((x>0).sum())),mean_abs_bias=('mean_res',lambda x:abs(x).mean()),eff_corr_var_mean_gain_pct=('eff_corr_var_gain_pct','mean')).reset_index()
 save('S2_summary.csv',sa)
 rec.update(completed=stamp(),verified={'max_loso_abs':max(check_loso),'max_fit_abs':max(check_fit),'max_seed_median_abs':err,'primary_all_regimes_equal':True,'M5_groups':len(ps),'seed_records':len(pp),'R5_eligible':len(active),'R5_common_txns':int(active.n_transactions_common.sum()),'prior_report_rounding_agrees':True},source_limits=report['replay_scope']['limits_R30'],methods=ms,regimes=reg,outputs={p.name:sha(p) for p in sorted(out.glob('*.csv'))})
 dump(a/'record.json',rec)
 print(rec['verified'])
 print(zt.query("model=='M5' and zone=='all'")[['method','loso_rms','loso_rms_gain_pct','sigma_p_gain_pct','stations_better']].round(4).to_string(index=False))
 print(ac[ac.cohort=='All8'][['regime','method','head_mean_pct','xy_mean_pct','head_wins','xy_wins','both_wins','n_last60_gt6']].round(2).to_string(index=False))
if __name__=='__main__':measure()

