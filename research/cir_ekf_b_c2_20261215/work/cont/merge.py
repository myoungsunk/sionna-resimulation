from pathlib import Path
import sys,time,hashlib,json,datetime,shutil
import pandas as pd, numpy as np
import ekf_v3_model_continuity_test as e
a=Path(__file__).resolve().parent;w=a.parent
out=a/'combined';out.mkdir(exist_ok=True)
prev=w/'abl/combined'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
J=lambda p:json.loads(p.read_bytes())
read=lambda p:pd.read_csv(p,float_precision='round_trip')
m=J(a/'manifest.json');par=J(a/'parity.json')
fn=['00_st26_vs_st22_jacobian_audit.csv','01_continuity_ablation_summary.csv','02_continuity_per_seed.csv','03_b_continuity_time_traces.csv','04_continuity_ablation_report.json']
receipts=[];parts=[[],[],[]]
for route in ['B','C2']:
    for basis in ['R2','box']:
        for model in e.MODELS:
            d=a/f'{route}_{basis}_{model}'
            rr=J(d/'receipt.json')
            assert rr['script']==m['script_executed']==sha(a/'ekf_v3_model_continuity_test.py') and rr['run']==m['run'] and rr['completed']>rr['started']
            receipts.append(rr)
            assert sha(d/fn[0])==sha(a/fn[0])
            for i,f in enumerate(fn[1:4]):
                if i==2 and d.name!='B_R2_M5':
                    assert not (d/f).exists()
                    continue
                df=read(d/f)
                assert df.run.eq(route).all() and df.basis.eq(basis).all() and df.model.eq(model).all()
                parts[i].append(df)
assert len({r['resource'] for r in receipts})==8
j=read(a/fn[0]);shutil.copyfile(a/fn[0],out/fn[0])
s,y,t=[pd.concat(x,ignore_index=True) for x in parts]
order=['run','basis','config','model','method']
s=s.sort_values(order+['segment'],key=lambda c:c.map({'B':0,'C2':1,'R2':0,'box':1,'M5':0,'M4':1,**{v:k for k,v in enumerate(e.METHODS)}}) if c.name in ['run','basis','model','method'] else c,ignore_index=True)
y=y.sort_values(order+['seed'],key=lambda c:c.map({'B':0,'C2':1,'R2':0,'box':1,'M5':0,'M4':1,**{v:k for k,v in enumerate(e.METHODS)}}) if c.name in ['run','basis','model','method'] else c,ignore_index=True)
assert (len(j),len(s),len(y),len(t))==(36,648,5760,55584)
assert not j.duplicated(['method','model','grid']).any() and j.groupby(['method','model']).grid.nunique().eq(3).all()
assert np.isfinite(j.iloc[:,3:]).all().all()
assert not s.duplicated(order+['segment']).any() and not y.duplicated(order+['seed']).any() and not t.duplicated(order+['seed','t_rel_s']).any()
assert s.arm.eq('H2').all() and y.arm.eq('H2').all()
assert np.isfinite(s.select_dtypes(include='number')).all().all() and np.isfinite(y.select_dtypes(include='number')).all().all()
cfg=[x['name'] for x in e.CONFIGS]
assert set(y.config)==set(e.KEY_PER_SEED_CONFIGS)
full=s.query("segment=='full'")
assert len(full)==432 and full.groupby(['run','basis','model','method']).config.nunique().eq(9).all()
for c in e.CONFIGS:
    q=s[s.config==c['name']]
    assert len(q)==72 and all(q[k].eq(c[k]).all() for k in ['grid','cont_r','kappa_r','rss_mode'])
assert set(s.config)==set(cfg)
counts={('B','R2','full'):2316,('B','box','full'):2536,('B','box','lap1'):1597,('B','box','lap2_partial'):939,('C2','R2','full'):1375,('C2','box','full'):1270}
assert all(counts[(r.run,r.basis,r.segment)]==r.n_eval_txn for r in s.itertuples())
g=y.groupby(order)
assert g.seed.apply(lambda x:sorted(x)==list(range(10,30))).all()
sub=full.set_index(order).loc[g.size().index]
for metric,source in [('head_rmse_med_deg','head_rmse_deg'),('xy_rmse_med_cm','xy_rmse_cm'),('nees3_med','nees3'),('last60_rmse_med_deg','last60_rmse_deg')]:
    np.testing.assert_allclose(g[source].median(),sub[metric],rtol=0,atol=1e-10)
np.testing.assert_array_equal(g.last60_rmse_deg.apply(lambda x:sum(x>6)),sub.n_seeds_last60_gt6)
ys=y.set_index(order+['seed'])
tcount=0
for key,b in t.groupby(order+['seed']):
    row=ys.loc[key];tcount+=1
    assert len(b)==2316 and np.all(np.diff(b.t_rel_s)>0) and b.t_rel_s.iloc[0]==0 and key[-1] in [10,11]
    assert key[0]=='B' and key[1]=='R2' and e.should_record_trace(*key[:4],'H2',key[4])
    assert abs(np.sqrt((b.eh_deg**2).mean())-row.head_rmse_deg)<.00051
    assert abs(100*np.sqrt((b.ex_m**2+b.ey_m**2).mean())-row.xy_rmse_cm)<.0072
    assert abs(b.nees3.mean()-row.nees3)<.00051
assert tcount==24
base_s=read(prev/'01_ekf_v3_ablation_summary.csv').query("arm=='H2'")
base_y=read(prev/'02_ekf_v3_per_seed.csv').query("arm=='H2'")
paired={}
for k,ref in [(0,'S0_base_kr1'),(4,'S1_kr6.98_matched')]:
    for tab,prior,field in [(s,base_s,'segment'),(y,base_y,'seed')]:
        ix=['run','basis','model','method',field]
        v=tab[tab.config==cfg[k]].set_index(ix).sort_index()
        p=prior[prior.config==ref].set_index(ix).sort_index()
        compare=v.select_dtypes(include='number').columns
        assert v.index.equals(p.index)
        delta=(v[compare]-p[compare]).abs().max()
        assert delta.max()<1e-12,delta
        paired['C'+str(k)+'_'+field]=dict(prior=ref,rows=len(v),max_abs_diff=delta.max())
    print(cfg[k],ref,paired['C'+str(k)+'_seed'])
ix=['run','basis','model','seed']
cn=y.query("method=='PRIMARY'").set_index(['config']+ix).sort_index()
pd.testing.assert_frame_equal(cn.loc[cfg[6]],cn.loc[cfg[7]],check_exact=True)
for q in ['r','s']:
    assert s['rej_'+q+'_pct'].between(0,100).all()
    z=t.dropna(subset=['nis_'+q])
    assert t[['nu_'+q,'std_S_'+q,'nis_'+q,'rej_'+q]].notna().sum(axis=1).isin([0,4]).all()
    assert z.loc[z['rej_'+q]==1,'nis_'+q].ge(10.83-.00051).all() and z.loc[z['rej_'+q]==0,'nis_'+q].le(10.83+.00051).all()
    vv=z['nu_'+q].abs();sd=z['std_S_'+q];ni=z['nis_'+q]
    assert (sd>0).all() and ((((vv-.000051).clip(lower=0)/(sd+.000051))**2<=ni+.00051)&(((vv+.000051)/(sd-.000051))**2>=ni-.00051)).all()
    n=base_s.query("run=='B' and basis=='box' and method=='PRIMARY' and model=='M5' and config=='S0_base_kr1'").set_index('segment')['nupd_'+q]
    cut=s.query("run=='B' and basis=='box'").copy()
    cut['sum_ni']=cut.segment.map(n)*cut['nis_'+q+'_mean']
    cut['nrej']=cut.segment.map(n)*cut['rej_'+q+'_pct']/100
    cols=['sum_ni','nrej','n_eval_txn']
    np.testing.assert_allclose(cut[cut.segment!='full'].groupby(order)[cols].sum().sort_index(),cut[cut.segment=='full'].set_index(order)[cols].sort_index(),rtol=1e-11,atol=1e-8)
    assert np.all(np.abs(cut.nrej-cut.nrej.round())<1e-8)
for k,h in m['inputs'].items():
    p=(Path(m['stage'])/k[6:]) if k.startswith('stage/') else (w/'v4b/run'/k if k.startswith('rf_txn_B') else w/'v4/ekf_input'/k)
    assert sha(p)==h,k
e.save_results(s,y,t,out,{'B':None,'C2':None},min(r['started'] for r in receipts),**par)
r=J(out/fn[4])
r.update(elapsed_s=round(max(p['completed'] for p in receipts)-min(p['started'] for p in receipts),2),
    question_id=m['question'],scope=m['scope'],execution_notes=m['adjustments'],policy_checks=J(a/'policy_checks.json'),
    interpretation=[
       "R2 and box differ in initialization and scoring windows. Each route is one partial recording. Seeds vary only the initialization.",
       "Upstream linear grids use an interpolated numpy.gradient Jacobian. The attachment mock uses exact interval slopes. Compare like-for-like using the actual upstream Jacobians in file 00.",
       "File 00 covers dx=-3.30..3.04 m, step 0.005 m, headings -180..170 deg at 10 deg intervals. Its p95 is the average of the per-heading 95th percentiles. The separate -125 deg check uses the same dx grid.",
       "The supplied st22 construction also refits the elevation range bias to the merged station table. 26 vs 22 comparisons cannot isolate the s-Jacobian effect. C6 and C8 share the 22-station range function. The original zone variances are reused across grids.",
       "Continuous R uses piecewise linear interpolation. PCHIP applies to s coefficients in C8 only, with clipped extrapolation. kappa_r=6.98 is the supplied test value.",
       "Trace rows cover B R2 M5 H2 only, C0/C3/C6/C8, PRIMARY, Deconv_MP_indep and Hybrid_RX_3tap_MP, seeds 10 and 11. Blank measurements had no attempted update. NIS includes rejected updates."],
    self_checks=dict(status='PASS',rows={name:len(df) for name,df in zip(fn,[j,s,y,t])},reference_comparison=paired,full_H2_rows=len(full),C6_C7_PRIMARY_equal=True,segment_diagnostics_additive=True,trace_seed_groups=tcount,trace_to_seed_checks_pass=True,unchanged_input_hashes=len(m['inputs'])),
    provenance=dict(role=m['role'],governance=m['governance'],revisions=m['upstream'],inputs_sha256=m['inputs'],attachment_sha256=m['attachment'],supplied_script_sha256=m['script_source'],executed_script_sha256=m['script_executed'],run_id=m['run'],resources=[p['resource'] for p in receipts],python=m['python'],numpy=m['numpy'],pandas=m['pandas'],scipy=m['scipy'],csv_sha256={n:sha(out/n) for n in fn[:4]}))
(out/fn[4]).write_text(json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
print(json.dumps(r['self_checks'],indent=2))
for name,df in zip(fn,[j,s,y,t]):
    pd.testing.assert_frame_equal(read(out/name),df,check_dtype=False,rtol=0,atol=1e-12)
for row in full.query("model=='M5'").itertuples():
    ref=r['overview_'+row.basis+'_H2_M5'][row.run][row.config][row.method]
    assert ref['head_med']==round(row.head_rmse_med_deg,3) and ref['xy_med']==round(row.xy_rmse_med_cm,2)
(a/'validated.json').write_text(json.dumps(dict(run=m['run'],time=datetime.datetime.now().astimezone().isoformat(),sha256={f:sha(out/f) for f in fn},checks=sha(Path(__file__)),launcher=sha(a/'start.py'),workloads=receipts),indent=2))
print('Output verification PASS')

