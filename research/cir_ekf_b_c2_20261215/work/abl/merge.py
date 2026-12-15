from pathlib import Path
import hashlib,json,time,sys,shutil,datetime
import numpy as np,pandas as pd
import ekf_v3_ablation as e
a=Path(__file__).resolve().parent;w=a.parent;out=a/'combined';out.mkdir(exist_ok=True)
J=lambda p:json.loads(p.read_bytes())
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,'sha256').hexdigest()
manifest=J(a/'manifest.json');par=J(a/'parity.json')
fn=['00_m4_vs_m5_station_diff.csv','01_ekf_v3_ablation_summary.csv','02_ekf_v3_per_seed.csv','03_step0_and_step1_time_traces.csv','04_ekf_v3_ablation_report.json']
receipts=[];parts=[[],[],[]]
for route in ['B','C2']:
    for basis in ['R2','box']:
        for model in e.MODELS:
            d=a/f'{route}_{basis}_{model}'
            r=J(d/'receipt.json')
            assert r['script']==manifest['script_executed']==sha(a/'ekf_v3_ablation.py') and r['run']==manifest['run'] and r['completed']>r['started']
            receipts.append(r)
            for n in (fn[0],'00_upstream_run_ekf5f_snapshot.txt'):
                assert sha(d/n)==sha(a/n)
            for k in range(3):
                p=d/fn[k+1]
                if k==2 and (basis=='box' or (model=='M4' and route=='C2')):
                    assert not p.exists()
                    continue
                df=pd.read_csv(p,float_precision='round_trip')
                assert df.run.eq(route).all() and df.basis.eq(basis).all() and df.model.eq(model).all()
                parts[k].append(df)
assert len(set(i['resource'] for i in receipts))==8
s,y,t=[pd.concat(x,ignore_index=True) for x in parts]
m=pd.read_csv(a/fn[0]);shutil.copyfile(a/fn[0],out/fn[0])
assert (len(m),len(s),len(y),len(t))==(156,750,6960,75702),(len(m),len(s),len(y),len(t))
key=['run','basis','config','model','arm','method']
assert not s.duplicated(key+['segment']).any() and not y.duplicated(key+['seed']).any() and not t.duplicated(['run','config','model','method','seed','t_rel_s']).any()
assert m.groupby('calibration').station.nunique().eq(26).all()
full=s[s.segment=='full']
assert full.query("arm=='H2'").groupby(['run','basis','model','method']).config.nunique().eq(8).all()
assert set(full.config)=={c['name'] for c in e.CONFIGS}
assert s.mirror_seeds.between(0,20).all() and s.n_seeds_last60_gt6.between(0,20).all()
assert np.isfinite(s[['head_rmse_med_deg','xy_rmse_med_cm','nees3_med','last60_rmse_med_deg']]).all().all()
for q,arms in [('r',['H1','H2']),('s',['H2','H2s'])]:
    enabled=s.arm.isin(arms)
    assert (s['nupd_'+q].gt(0)==enabled).all()
    for f in ['nis_'+q+'_mean','nis_'+q+'_med','nis_'+q+'_p95','rej_'+q+'_pct']:
        assert (np.isfinite(s[f])==enabled).all()
    assert (s['nupd_'+q]%20==0).all()
    assert s.loc[enabled,'rej_'+q+'_pct'].between(0,100).all()
    cut=s.query("run=='B' and basis=='box' and arm in @arms").copy()
    cut['sum_ni']=cut['nupd_'+q]*cut['nis_'+q+'_mean']
    cut['nrej']=cut['nupd_'+q]*cut['rej_'+q+'_pct']/100
    cols=['sum_ni','nrej','nupd_'+q,'n_eval_txn']
    np.testing.assert_allclose(cut[cut.segment!='full'].groupby(key)[cols].sum().sort_index(),cut[cut.segment=='full'].set_index(key)[cols].sort_index(),rtol=1e-11,atol=1e-8)
    tt=t.dropna(subset=['nis_'+q])
    assert tt.loc[tt['rej_'+q]==1,'nis_'+q].ge(10.83-.00051).all() and tt.loc[tt['rej_'+q]==0,'nis_'+q].le(10.83+.00051).all()
    assert t[['nu_'+q,'std_S_'+q,'nis_'+q,'rej_'+q]].notna().sum(axis=1).isin([0,4]).all()
    # Verify identity nu^2/S = NIS with the rounding intervals in 03.
    vv=tt['nu_'+q].abs();sd=tt['std_S_'+q];ni=tt['nis_'+q]
    assert ((((vv-.000051).clip(lower=0)/(sd+.000051))**2<=ni+.00051)&(((vv+.000051)/(sd-.000051))**2>=ni-.00051)).all()
    assert (sd>0).all()
assert t.seed.isin([10,11]).all()
z=y.groupby(key)
assert z.seed.apply(lambda x:sorted(x)==list(range(10,30))).all()
sub=full.set_index(key).loc[z.size().index]
for metric,source in [('head_rmse_med_deg','head_rmse_deg'),('xy_rmse_med_cm','xy_rmse_cm'),('nees3_med','nees3'),('last60_rmse_med_deg','last60_rmse_deg')]:
    np.testing.assert_allclose(z[source].median(),sub[metric],rtol=0,atol=1e-10)
np.testing.assert_array_equal(z.last60_rmse_deg.apply(lambda x:sum(x>6)),sub.n_seeds_last60_gt6)
assert len(sub)==348
tracekey=['run','config','model','method','seed']
ys=y.query("arm=='H2' and basis=='R2'").set_index(tracekey)
gcount=0
for ix,g in t.groupby(tracekey):
    assert ix in ys.index
    assert len(g)=={'B':2316,'C2':1375}[ix[0]] and np.all(np.diff(g.t_rel_s)>0)
    ref=ys.loc[ix]
    assert abs(np.sqrt((g.eh_deg**2).mean())-ref.head_rmse_deg)<.00051
    assert abs(100*np.sqrt((g.ex_m**2+g.ey_m**2).mean())-ref.xy_rmse_cm)<.0072
    assert abs(g.nees3.mean()-ref.nees3)<.00051
    ss=full.query("basis=='R2' and arm=='H2'").set_index(tracekey[:-1]).loc[ix[:-1]]
    for q in ['r','s']:assert 20*g['nis_'+q].notna().sum()==ss['nupd_'+q]
    gcount+=1
assert gcount==40
base_ref={};checks={}
for route,refdir in [('B',w/'v4b/run'),('C2',w/'v4/ekf_input')]:
    si=pd.read_csv(refdir/f'02_{route.lower()}_ekf_v4_per_seed.csv',float_precision='round_trip')
    prior=si[si.variance_regime.isin(['matched_rss','baseline'])].copy()
    bk=['run','basis','model','arm','method','seed']
    now=y[(y.run==route)&y.config.eq('S0_base_kr1')].set_index(bk).sort_index()
    prior=prior.set_index(bk).loc[now.index]
    assert len(prior)==len(now)==1040
    eq=['head_rmse_deg','xy_rmse_cm','head_max_abs_deg','last60_rmse_deg','nees3']
    delta=(prior[eq]-now[eq]).abs().max()
    assert delta.max()<1e-8,delta
    base_ref[route]=dict(n_seed_rows=len(now),max_absolute_difference=delta.to_dict(),reference_sha256=sha(refdir/f'02_{route.lower()}_ekf_v4_per_seed.csv'))
    for basis in ['R2','box']:
        for model in ['M5','M4']:
            row=y[(y.run==route)&(y.basis==basis)&(y.model==model)&(y.arm=='H2')&(y.method=='PRIMARY')].set_index(['config','seed'])
            np.testing.assert_array_equal(row.loc['S1_kr6.98_matched',:].sort_index()[eq],row.loc['S1_kr6.98_fixed',:].sort_index()[eq])
for k,h in manifest['inputs'].items():
    p=(Path(manifest['stage'])/k[6:]) if k.startswith('stage/') else (w/'v4b/run'/k if k.startswith('rf_txn_B') else w/'v4/ekf_input'/k)
    assert sha(p)==h,k
e.save_results(s,y,t,out,{'B':None,'C2':None},min(r['started'] for r in receipts),**par)
rj=J(out/fn[4]);rj['elapsed_s']=round(max(r['completed'] for r in receipts)-min(r['started'] for r in receipts),2)
rj.update(question_id=manifest['question'],scope=manifest['scope'],method_notes=manifest['adjustments'],range_check=J(a/'range_check.json'),range_scale_source="6.98 held as supplied. The text did not provide the original c1 calculation or residual centering. Within-pose A-lag estimates depend on the residual convention. No drive fit.",
          interpretation="One recorded partial R13 drive per route with 20 initialization seeds. R2 and box differ in both initialization time and evaluation window. NIS before gate, percentages over attempted scalar updates incl. rejected observations, not unique transactions. NEES3 is the seed median of each seed's mean. H0 and H1 are shared controls. Step 2 uses the s-error state and kappa_s=1.",
          trace_scope="R2 H2, every processed transaction for the supplied 11 B / 9 C2 method-model-configuration selections including Step 2, seeds 10 and 11. t_rel_s starts at first evaluated transaction. Empty measurement fields indicate no update attempted. Rounded CSV as in source.",
          self_checks=dict(status="PASS",rows={n:len(df) for n,df in zip(fn,[m,s,y,t])},reference_v4=base_ref,distinct_seed_traces=gcount,full_model_method_config_H2_rows=384,matched_fixed_primary_identical=True,segment_nis_and_reject_counts_additive=True,trace_vs_seed_metrics_rounding_consistent=True,unchanged_input_sha256_count=len(manifest['inputs'])),
          provenance=dict(role=manifest['role'],governance=manifest['governance'],revisions=manifest['upstream'],inputs_sha256=manifest['inputs'],attachment_sha256=manifest['attachment'],attached_script_after_event3_sha256=manifest['script_source'],executed_script_sha256=manifest['script_executed'],run_id=manifest['run'],resources=[r['resource'] for r in receipts],python=manifest['python'],numpy=manifest['numpy'],pandas=manifest['pandas'],csv_sha256={n:sha(out/n) for n in fn[:4]}))
(out/fn[4]).write_text(json.dumps(rj,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
print(json.dumps(rj["self_checks"],indent=2))
for name,df in zip(fn,[m,s,y,t]):
    pd.testing.assert_frame_equal(pd.read_csv(out/name,float_precision='round_trip'),df,check_dtype=False,rtol=0,atol=1e-12)
(a/'validated.json').write_text(json.dumps(dict(run=manifest['run'],time=datetime.datetime.now().astimezone().isoformat(),sha256={f:sha(out/f) for f in fn},checks=sha(Path(__file__)),launcher=sha(a/'start.py'),range_check_code=sha(a/'check_range.py'),workloads=receipts),indent=2))
print('All output read-backs PASS')

