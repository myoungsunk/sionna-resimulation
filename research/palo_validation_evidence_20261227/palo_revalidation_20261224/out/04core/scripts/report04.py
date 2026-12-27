"""Collect raw/*.csv + calib.pkl into the section 12 tables. usage: report04.py <out/04core> <W>"""
import sys,os,glob,hashlib,json,pickle,platform
import numpy as np,pandas as pd,scipy
P,W=sys.argv[1:3]; R9=P+'/stage/research/awpl_r30_m4_sweep_20261214/out/per_run/'; FUS=W+'/out/B/work/stage/inputs/station_sweep/DATA_FUSION_20261206/'
EVAL=['B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf']; SUBS=['S26','P22','T2','T3','T4','LUT5']; AS=['a_','b_']
ROUTE={'B':('b_loop3','R13 2026-12-10','C6-study "B" (the 2026-12-15 CIR README calls this drive "Loop"); same route as b_loop3_rf'),'C2':('c2_zigzag3','R13 2026-12-10','C6 "Zigzag"; same route as c2orig_rf'),'b_loop3_rf':('b_loop3','R30 2026-12-13','C6 "Loop" (coefficients.json id R30 b_loop3_rf); same route as B; close step failed, data complete'),
 'b_seam055_rf':('b_seam055','R30 2026-12-13',''),'c2a_rf':('c2a','R30 2026-12-13',''),'c2s_rf':('c2s','R30 2026-12-13',''),'c2t_rf':('c2t','R30 2026-12-13','stopped 15/32'),'c2orig_rf':('c2_zigzag3','R30 2026-12-13','route of C2; stopped 20/99')}
C=pickle.load(open(P+'/calib.pkl','rb')); E=pickle.load(open(P+'/calib_ext.pkl','rb')); rng=np.random.default_rng(20261224); IDX=rng.integers(0,8,(10000,8))
# ---- parity
o=pd.concat([pd.read_csv(f) for f in glob.glob(P+'/raw/orig_*.csv')]); o['xy_rmse_cm']=100*o.xy_rmse_m; K=['run','subset','arm','model','kappa_src']
g=o.rename(columns={'design':'subset','method':'arm'}).groupby(K); a=g[['head_rmse_deg','head_p95_deg','xy_rmse_cm','nees3']].median(); a['mirror_seeds']=g.mirror.sum(); a['kappa_s']=g.kappa_s.first(); a['n_st']=g.n_st.first()
s=pd.concat([pd.read_csv(f'{R9}ekf_r9_{r}.csv') for r in EVAL]).set_index(K); assert len(a)==len(s)==336 and a.index.sort_values().equals(s.index.sort_values())
PR=[]
def par(item,orig,rerun,tol,reason=''): d=rerun-orig; ok=abs(d)<=tol; PR.append(dict(item=item,original=orig,rerun=rerun,diff=d,tolerance=tol,mismatch_reason='' if ok else reason,adopted='yes' if ok else 'no',status='MATCH' if ok else 'MISMATCH'))
for k,r in s.iterrows():
    for c in a.columns: par('ekf_r9/'+'/'.join(k)+'/'+c,r[c],a.loc[k,c],5.1e-5,'see summary')
T3={'S26':(4.151,4.155,4.333),'P22':(4.215,4.213,4.407),'T2':(4.588,4.622,5.054),'T3':(4.571,4.597,5.026),'T4':(5.465,5.531,6.252),'LUT5':(5.626,5.679,6.413)}
m=a.reset_index(); m=m[(m.arm=='H2')&(m.model=='M4')].groupby(['subset','kappa_src']).head_rmse_deg.mean()
for k,v in T3.items():
    for ks,x in zip(('own','sweep','heldout'),v): par(f'guide03/{k}/{ks}/mean8_head_rmse_deg',x,m[(k,ks)],5.1e-4)
NP={'S26':899,'P22':899,'T2':416,'T3':272,'T4':210,'LUT5':170}
S=pd.read_csv(P+'/stage/research/awpl_station_sweep_eq5_20261209/data/station_sweep_points.csv')
for k,v in NP.items(): c=C[k+('s' if k=='LUT5' else 'o')]; par(f'guide03/{k}/poses',v,sum(map(len,c['dirs'].values())),0,'guide pose count vs S rows used by the fit')
g9=json.load(open(P+'/gate_dev.json')); par('gate9/kappa_sweep(S26,M5)',7.803,g9['kappa_sweep_M5'],5e-4); par('gate9/kappa_heldout(5 drives,M5)',12.119,g9['kappa_heldout_M5'],5e-4)
PR.append(dict(item='C6 PRIMARY replay (box start, 40 s etc.)',status='NOT_RUN',mismatch_reason='other lane (A/07); only setting differences recorded in summary',adopted='-'))
pr=pd.DataFrame(PR)[['item','original','rerun','diff','tolerance','mismatch_reason','adopted','status']]; pr.to_csv(P+'/parity_04core.csv',index=False)
# ---- replay
n=pd.concat([pd.read_csv(f) for f in glob.glob(P+'/raw/new_*.csv')+glob.glob(P+'/raw/ext_*.csv')],ignore_index=True); n['model']=n.model.fillna(pd.Series(np.where(n.method=='H2','M4','-'),index=n.index)); assert n.groupby('mode').size().to_dict()=={'-':160,'B':20*8*(2+14*4),'C':20*8*14*6,'C_M5':20*8*14,'C_legA':20*8*14*2}
al=pd.concat([n,o.drop(columns=['xy_rmse_cm','n_st'])]); al['route']=al.run.map(lambda r: ROUTE[r][0]); al['block']=al.run+' / '+al.run.map(lambda r: ROUTE[r][1]); al['start']='P01'; al['s_mode']='s_all'; al['evidence']='development'
fr=['mode','design','route','block','run','seed','method','model','range_arm','kappa_src','kappa_s','kappa_r','range_offset_m','head_rmse_deg','head_p95_deg','xy_rmse_m','xy_p95_m','wp2m_p95_m','fail_rate','longest_outage_s','out2sig','nees3','mirror','stale_frac','n_grid','n_epoch','rej_s','start','s_mode','evidence']
al[fr].sort_values(fr[:10]).round(6).to_csv(P+'/replay.csv',index=False)
G=['mode','design','method','range_arm','kappa_src','run']
D=al[al['mode']!='orig'].groupby(G).agg(**{c:(c,'median') for c in ('head_rmse_deg','head_p95_deg','xy_rmse_m','xy_p95_m','wp2m_p95_m')},**{c:(c,'mean') for c in ('fail_rate','out2sig','longest_outage_s')},fail_med=('fail_rate','median'),mirror=('mirror','sum'),n=('seed','size')).reset_index(); assert (D.n==20).all()
def vec(mode,design,method,ra,ks,c): q=D[(D['mode']==mode)&(D.design==design)&(D.method==method)&(D.range_arm==ra)&(D.kappa_src==ks)].set_index('run')[c]; return q.loc[EVAL].values
RC=[['B','b_loop3_rf'],['C2','c2orig_rf'],['b_seam055_rf'],['c2a_rf'],['c2s_rf'],['c2t_rf']]; RI=[[EVAL.index(x) for x in q] for q in RC]; IR=rng.integers(0,6,(10000,6))
def cir(d): m=np.array([d[q].sum() for q in RI]); w=np.array([len(q) for q in RI]); return np.percentile(m[IR].sum(1)/w[IR].sum(1),[2.5,97.5])   # same-route drives resampled together
def ci(d): b=d[IDX].mean(1); return d.mean(),*np.percentile(b,[2.5,97.5]),int((d<0).sum())
H0=lambda c: vec('-','-','H0','-','-',c); ORD=['S26o','P22o','P22s','T2o','T2s','T3o','T3s','T4o','T4s','LUT5s']+[f'T3s9_{i}' for i in range(4)]
# ---- calibration time
tm=pd.read_csv(P+'/sweep_timing_journal.csv').set_index('sweep_id').machine_min
Y=pd.read_csv(FUS+'yaw_points.csv',encoding='utf-8-sig')
cal=[]; H={}
for k in ORD:
    c=C[k]; sw=[x for q in c['groups'] for x in q]; full=c['start'] is None; H[k]=(tm[sw].sum()/60 if full else np.nan,0.5+(45.6*len(sw)*(36 if full else 9)+220*(len(sw)-1))/3600)
    base=dict(design=k,n_position=len(c['STs']),n_sweep=len(sw),b0_m=c['c'][0],b1_m=c['c'][1],**{f'Rss_z{i}':c['zs'][i] for i in range(3)},**{f'Rrr_z{i}_m2':c['rr'][i] for i in range(3)},sigma_packet_s=c['sig_sp'],sigma_packet_original=0.0906,kappa_s_cal=c['kap_cal'],kappa_s_dev=c['kap_dev'],kappa_r=c['kap_r'],range_offset_dev_m=c['r_off'],b0_legA_m=E[k]['cA'][0],b1_legA_m=E[k]['cA'][1],kappa_s_cal_M5=E[k]['kap5'])
    ids=';'.join(sw)
    for q,(_,r) in zip([None]*len(c['STs']),c['STs'].iterrows()):
        for sid in r.members:
            dr=c['dirs'][sid]; want=list(range(0,360,10)) if full else list(range(10*c['start'],360,40)); y=Y[(Y.attempt==sid)&Y.nominal_deg.isin(want)]; z=int(np.where(abs(r.dx)<.8,0,np.where(abs(r.dx)<2,1,2)))
            sel='all sweeps of the merge group (original set)' if k.endswith('o') else 'earliest acquired sweep of the merge group, fixed in advance'+('' if full else f'; every 4th nominal direction from index {c["start"]}')
            cal.append(dict(**base,sweep_id=sid,position_dx_m=float(S[S.station==sid].dx_m.iloc[0]),merged_dx_m=r.dx,directions_deg=' '.join(map(str,dr)),n_dir=len(dr),n_dir_planned=len(want),retry_required_dirs=len(want)-len(dr),missing_deg=' '.join(str(v) for v in want if v not in dr),
                n_txn=c['n_txn'][sid],selection_reason=sel,c0=r.c0,a=r.a,b=r.b,r_med_m=r.r_med,pol_coef_training_ids='+'.join(r.members),b0_b1_training_ids=ids,var_zone=z,var_training_ids=';'.join(x for _,rr in c['STs'].iterrows() if int(np.where(abs(rr.dx)<.8,0,np.where(abs(rr.dx)<2,1,2)))==z for x in rr.members),
                kappa_cal_source='LOSO residual lag-1 within pose, IDs = b0_b1_training_ids',kappa_dev_source='A1_R19B;A2_R19B;A2_R20;S1_R18;S2_R18 (labelled variant)',retries=int(y.is_retry_dir.sum()),measured_machine_min=tm.get(sid) if full else np.nan,
                supervision_person_h='',supervision_note='human preparation/supervision hours are not recorded anywhere; machine time is first to last journal entry (setup excluded)'+('' if full else '; no 9-direction sweep was ever run, so its time is planned only')+''))
pd.DataFrame(cal).to_csv(P+'/calibration.csv',index=False)
# ---- tables
md=['# Section 04 A–D: generated tables','','All rows: 8 drives, P01 start, s_all, seeds 10–29. Seeds are summarised inside a drive (RMSE/P95 median, failure/outage/2σ mean); intervals are 95% percentile bootstrap over the 8 drives (10000 draws, seed 20261224). Every drive is development evidence. b_loop3_rf repeats the route of B, c2orig_rf the route of C2.','']
def tab(h,rows): md.extend(['| '+' | '.join(h)+' |','|'+'---|'*len(h)]+['| '+' | '.join(map(str,r))+' |' for r in rows]+[''])
f=lambda x,p=2: f'{x:.{p}f}'; I=lambda t,s=1,p=2: f'{s*t[0]:+.{p}f} [{s*t[1]:+.{p}f}, {s*t[2]:+.{p}f}]'
md+=['## Table 1. Original Round 9 table (regression only, do not mix with Table 3)','']; tab(['subset','own','sweep','heldout','stored own/sweep/heldout'],[[k]+[f(m[(k,x)],3) for x in ('own','sweep','heldout')]+['/'.join(map(str,T3[k]))] for k in SUBS])
md+=['## Table 2. Calibration per design','']; q=[]
use=pd.read_json(P+'/coverage.json')
for k in ORD:
    c=C[k]; q.append([k,len(c['STs']),len([x for g_ in c['groups'] for x in g_]),sum(map(len,c['dirs'].values())),f'{c["c"][0]:.4f}, {c["c"][1]:.4f}',' '.join(f(v,3) for v in np.sqrt(c['zs'])),' '.join(f(v,3) for v in np.sqrt(c['rr'])),f(c['sig_sp'],4),f(c['kap_cal']),f(c['kap_dev']),f(c['kap_r']),f(c['r_off'],3),f'≤{c["STs"].dx.min():.2f}, ≥{c["STs"].dx.max():.2f}',f(100*use[use.design==k].out_frac.mean(),1)+' ('+f(100*use[use.design==k].out_frac.max(),1)+')',f'{c["hx_num_err_in"][0]:.3f}/{c["hx_num_err_in"][1]:.2f}',f(H[k][0]) if np.isfinite(H[k][0]) else 'n/a',f(H[k][1])])
tab(['design','pos','sweeps','poses','b0, b1 (m)','√Rss z0 z1 z2 (LOPO)','√Rrr (m)','σ packet (orig 0.0906)','κ cal','κ dev','κ_r','range offset dev (m)','∂s/∂x = 0 at dx (m)','obs outside range %, mean (max drive)','abs(∂s/∂x − numeric) inside range, median/max (1/m)','measured machine h','planned h (lane C formula incl. 0.5 h assumed setup)'],q)
OUT=[]
def cmp(mode,ra,ks,title):
    md.extend(['## '+title,'']); q=[]
    ref={c:vec(mode,'P22o','H2',ra,ks,c) for c in ('head_rmse_deg','fail_rate')}
    for k in ORD:
        h2={c:vec(mode,k,'H2',ra,ks,c) for c in ('head_rmse_deg','fail_rate','xy_p95_m','xy_rmse_m','wp2m_p95_m','out2sig','longest_outage_s','head_p95_deg','fail_med')}
        w1=('B','FIXED_P22o_range') if mode=='B' else ('C_legA' if mode=='C_legA' else 'C',k); h1=vec(*w1,'H1',ra,'-','head_rmse_deg'); f1=vec(*w1,'H1',ra,'-','fail_rate')
        dh,df=ci(h2['head_rmse_deg']-ref['head_rmse_deg']),ci(h2['fail_rate']-ref['fail_rate']); d1,d0=ci(h2['head_rmse_deg']-h1),ci(h2['head_rmse_deg']-H0('head_rmse_deg')); np5=int((h2['fail_rate']<=.05).sum()); rel=100*(h2['head_rmse_deg'].mean()/ref['head_rmse_deg'].mean()-1)
        q.append([k,f(h2['head_rmse_deg'].mean(),3),'ref' if k=='P22o' else I(dh),f(rel,1),f(100*h2['fail_rate'].mean(),1)+' / '+f(100*h2['fail_med'].mean(),1),'ref' if k=='P22o' else I(df,100,1),'PASS' if np5==8 else f'FAIL ({np5}/8 drives ≤5%)',f(h1.mean()),I(d1),I(d0),f(100*h2['xy_p95_m'].mean(),1),f(100*h2['wp2m_p95_m'].mean(),1),f(100*h2['out2sig'].mean(),1),f(h2['longest_outage_s'].mean(),0)])
        OUT.append(dict(mode=mode,range_arm=ra,kappa_src=ks,design=k,H2_head_rmse=h2['head_rmse_deg'].mean(),d_head_vs_P22o=dh[0],lo=dh[1],hi=dh[2],drives_better=dh[3],lo_route=cir(h2['head_rmse_deg']-ref['head_rmse_deg'])[0],hi_route=cir(h2['head_rmse_deg']-ref['head_rmse_deg'])[1],fail_lo_route=100*cir(h2['fail_rate']-ref['fail_rate'])[0],fail_hi_route=100*cir(h2['fail_rate']-ref['fail_rate'])[1],relative_change_pct=rel,fail_pct=100*h2['fail_rate'].mean(),d_fail_pp=100*df[0],fail_lo=100*df[1],fail_hi=100*df[2],mission_pass=np5==8,H1_head_rmse=h1.mean(),H2mH1=d1[0],H2mH1_lo=d1[1],H2mH1_hi=d1[2],H2mH0=d0[0],H2mH0_lo=d0[1],H2mH0_hi=d0[2],H2mH1_fail_pp=100*(h2['fail_rate']-f1).mean(),H2mH0_fail_pp=100*(h2['fail_rate']-H0('fail_rate')).mean()))
    tab(['design','H2 heading RMSE °','Δ vs P22o ° [95%]','relative change %','failure % (seed mean / seed median, mean of drives)','Δ failure vs P22o %p [95%]','mission criterion (failure ≤5%, every drive)','H1 °','H2−H1 ° [95%]','H2−H0 ° [95%]','pos P95 cm','work-point P95 cm','2σ exceed %','longest outage s'],q)
md+=[f'H0: heading RMSE {H0("head_rmse_deg").mean():.2f}°, failure {100*H0("fail_rate").mean():.1f}%, pos P95 {100*H0("xy_p95_m").mean():.1f} cm.','']
cmp('C','base','cal','Table 3. Run C+D, everything retrained, original H1 form, κ from allowed calibration data (main)')
cmp('C','base','dev','Table 3b. Same, κ from the 5 held-out development drives (labelled variant)')
cmp('B','base','cal','Table 4. Run B, range model/variance/initial values fixed at P22o; only polarization coefficients, variance and κ change')
cmp('B','base','dev','Table 4b. Same, κ from the 5 development drives')
cmp('C','comp','cal','Table 5. Run C+D with the compensated range arm (κ_r from calibration poses, range offset from the 5 development drives)')
cmp('B','comp','cal','Table 5b. Run B with the compensated range arm')
cmp('C_M5','base','cal','Table 7. Run C+D with M5 (eq. (5) refitted on the allowed rows only), κ from allowed calibration data')
cmp('C_legA','base','cal','Table 8. Run C+D sensitivity: b0, b1 and Rrr fitted on pair leg A only (the leg the drive filter uses)')
md+=['## Table 6. Per-drive H2 heading RMSE ° / failure % seed mean (seed median) (C, base, κ cal)','']
tab(['design']+EVAL,[['H0']+[f'{x:.2f} / {100*y:.0f} ({100*z:.0f})' for x,y,z in zip(H0('head_rmse_deg'),H0('fail_rate'),H0('fail_med'))]]+[[k]+[f'{x:.2f} / {100*y:.0f} ({100*z:.0f})' for x,y,z in zip(vec('C',k,'H2','base','cal','head_rmse_deg'),vec('C',k,'H2','base','cal','fail_rate'),vec('C',k,'H2','base','cal','fail_med'))] for k in ORD]+[['H1 '+k]+[f'{x:.2f} / {100*y:.0f} ({100*z:.0f})' for x,y,z in zip(vec('C',k,'H1','base','-','head_rmse_deg'),vec('C',k,'H1','base','-','fail_rate'),vec('C',k,'H1','base','-','fail_med'))] for k in ('P22o','T3s','T4s')])
pd.DataFrame(OUT).round(4).to_csv(P+'/comparisons_04core.csv',index=False); open(P+'/tables_04core.md','w',encoding='utf-8').write('\n'.join(md))
# ---- manifest
sha=lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest(); MF=[]; add=lambda **k: MF.append(k)
for n_,c_,p_ in (('Round 9 scripts/outputs','a676f5d6','research/awpl_r30_m4_sweep_20261214'),('filter','fd350ad','research/awpl_meas_ekf_bc2_20261211'),('eq5 sweep','a5b3b7e','research/awpl_station_sweep_eq5_20261209'),('stored B/C2 truth','origin/analysis/c6-h0-h1-h2-b-c2-20261215','research/cir_ekf_b_c2_20261215/stage/work')): add(kind='commit',name=n_,commit=c_,path=p_)
st=P+'/stage/research/'; files=[st+'awpl_meas_ekf_bc2_20261211/'+x for x in ('run_v4.py','run_v3.py','ekf_v2.py','ekf_meas.py','model.py','load.py','truth.py','sweep.py','mapicp.py')]+[st+'awpl_r30_m4_sweep_20261214/scripts/r9/'+x for x in ('run9.py','sub.py','gate9.py')]+[st+'awpl_station_sweep_eq5_20261209/data/'+x for x in ('station_sweep_points.csv','station_fits.csv')]
files+=[FUS+x for x in ('rf_probes_r5.csv','yaw_points.csv','attempts_r5.csv')]+sorted(glob.glob(P+'/work_*/*.pkl'))+[P+'/calib.pkl',P+'/calib_ext.pkl',P+'/scripts/palo04.py',P+'/scripts/report04.py']
for x in files: add(kind='input' if '/scripts/palo' not in x and 'report04' not in x else 'code',name=os.path.basename(x),sha256=sha(x),path=x)
bw=W+'/out/B/work/'; seen={}
for r in EVAL+['A1_R19B','A2_R19B','A2_R20','S1_R18','S2_R18']:
    ev=r in EVAL; root=bw+('stage/inputs' if r in('B','C2') else 'r30_root' if ev else 'sr_root'); bag=f'{root}/{r}/collection/rosbag/rosbag_0.db3'; h=sha(bag); assert h not in seen,(r,seen.get(h)); seen[h]=r
    for x in (bag,f'{root}/ekf_export/rf_txn_{r}.csv',f'{root}/{r}/collection/capture/lidar_estimate.jsonl'): add(kind='drive input',name=r,sha256=sha(x),path=x,session_alias=ROUTE[r][2] if ev else '',split='evaluation (development evidence)' if ev else 'held-out development: κ dev and range offset only',start_point='P01: max(first ok txn, first truth) − 0.5 s; initial state = reference + N(0, 0.1 m / 3°), seeds 10–29' if ev else '',s_mode='s_all equivalent (box/s_all/s_rng switches do not exist in Round 9 code)' if ev else '',eval_grid='RMSE/P95/2σ: every ok txn epoch; failure/outage: 1 s grid t0..t1, latest output' if ev else '',model='M4 (SWB-C)')
add(kind='environment',name='versions',note=f'all runs executed on the local Windows PC (Snowball not used); python {platform.python_version()} numpy {np.__version__} pandas {pd.__version__} scipy {scipy.__version__} {platform.platform()}')
ex=pd.Series([l.rsplit(' exit ',1) for l in open(P+'/logs/exit_codes.txt').read().splitlines()])
for c_,e_ in ex: add(kind='command',name='py -3.13 -B scripts/palo04.py '+c_,exit_code=e_)
for c_,e_ in json.load(open(P+'/logs/manual_exit.json')).items(): add(kind='command',name=c_,exit_code=e_)
pd.DataFrame(MF).to_csv(P+'/manifest_04core.csv',index=False)
print(pr.status.value_counts().to_dict(),'max|diff|',pr['diff'].abs().max()); print(pr[pr.status=='MISMATCH'].to_string()); print(len(al),'replay rows')
