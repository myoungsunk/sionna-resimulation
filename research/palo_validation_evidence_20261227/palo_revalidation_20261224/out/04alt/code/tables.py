"""calibration_04alt.csv and manifest_04alt.csv. usage: python -B tables.py   env as palo04alt.py"""
import os,pickle,json,hashlib,sys,glob
import numpy as np,pandas as pd
A=os.environ['P04A']; W=os.path.dirname(os.path.dirname(A)); C=pickle.load(open(W+'/out/04core/calib.pkl','rb')); N=pickle.load(open(A+'/noise.pkl','rb'))
sys.path.insert(0,A+'/code')
_s=open(A+'/code/palo04alt.py',encoding='utf-8').read(); DES={}; exec(_s[_s.index("for m,k in (('FFD'"):_s.index('NSH=')].split("ONLY=")[0],{'DES':DES,'os':os})
J=pd.read_csv(W+'/out/04core/sweep_timing_journal.csv').set_index('sweep_id').machine_min
PAT={'xy':'HFSS pattern of 2026-12-10 (AWPL_01/02 ZIP), published orientation/port convention, full x,y,yaw','x':'same HFSS pattern, dy=0 (x,yaw interface as M4)','oldphys':'same HFSS pattern, orientation/ports later confirmed on the hardware (tag 180 deg, anchor diag(-1,1,-1), TX LP-45, A=LP+45)','newphys':'feed-network HFSS pattern (RT_257 bank), hardware-confirmed orientation/ports'}
NO={'prior':('R=1/3 (uniform s in [-1,1]), kappa=1; no data','none'),'self':('running sums of the filter own past innovations (pseudo-count 50)','none'),
 'heldout':('zone mean square and lag-1 of the unfitted-FFD residual on 5 development drives, their reference poses','A1_R19B|A2_R19B|A2_R20|S1_R18|S2_R18'),
 'site':('DIAGNOSTIC ONLY, not a no-site-data design: zone residual + packet variance (0.0906) of the 26 site sweeps, kappa from stationary lag-1','26 station sweeps (noise only)')}
R=[]
for d,(k,src,nz,sd) in DES.items():
    q=N[k,'heldout' if nz=='heldout' else src] if nz in ('site','heldout') else None
    alt='4 online, past only' if sd else ('2 factory (partial: receive level only)' if src!='CURRENT' else '1 uncalibrated FFD')
    R.append(dict(design=d,alternative=alt,status='RUN',admissible='no (site sweeps used for noise)' if nz=='site' else 'yes (development evidence)',
     data_source=PAT[k]+('' if src=='CURRENT' else f'; s corrected with the bench receive-level curve {src} (commit 564419c2)'),positions_directions='none for the polarization model',
     selection_reason='all variants reported; none selected from results',coefficients=('3 filter states (c0,a,b correction), prior sigma %.1f; final seed-median values in raw/alt_*.csv column theta'%sd) if sd else ('bench PRIMARY (-79.678,7.989,-84.693,5.927,2.697,0.05,0.05)' if src=='PRIMARY' else 'bench SENS (-84.875,6.041,-87.194,4.721,2.670,0.30,0.20)' if src=='SENS' else 'none (simulation)'),
     noise_source=NO[nz][0],R_ss_zones=json.dumps(np.round(q['rss'],5).tolist()) if q else ('1/3' if nz=='prior' else 'time varying'),kappa_s=round(float(q['kappa']),3) if q else (1.0 if nz=='prior' else 'time varying'),
     training_ids='bench RF_LP_SELECTED_7_DATASETS_20261002 (absorber sets 3-5)' if src!='CURRENT' else ('own drive, samples before the current one' if sd else 'none'),noise_ids=NO[nz][1],
     training_cost='bench machine/supervision time NOT RECORDED' if src!='CURRENT' else 'no site calibration time for the polarization model; HFSS labour NOT RECORDED' ,
     validity_range='bench: one board pair, 1.04 m, 0.7 dB extrapolation at nadir; ' *(src!='CURRENT')+'FFD grid |dx|<=4.5 m, |dy|<=1.0 m, tag 0 deg; no accepted validation of this FFD against measured s',
     common_site_data='P22 range model and start pose with reference (all arms)'))
for d in ['P22o','P22s','T3s','T4s']+[f'T3s9_{i}' for i in range(4)]:
    c=C[d]; m=[x for g in c['groups'] for x in g]; f=9/36 if '9_' in d else 1
    for k,v in (('kcal',c['kap_cal']),('kdev',c['kap_dev'])):
        R.append(dict(design=f'FEW_{d}_{k}',alternative='3 few-point site calibration'+(' (reference design)' if d[0]=='P' else ''),status='RUN by 04core, rows reused',admissible='yes (development evidence)',data_source='site station sweeps, M4 per position',
         positions_directions=f"{len(c['STs'])} positions dx="+' '.join('%.2f'%x for x in c['STs'].dx)+f"; {'9' if f<1 else '36'} directions"+(f" (offset {d[-1]}x10 deg)" if f<1 else ''),selection_reason='fixed subset rule of 04core (map subsets), not chosen from results',
         coefficients=json.dumps(c['STs'][['c0','a','b']].round(5).values.tolist()),noise_source='LOSO zone residual + packet variance of the allowed sweeps',R_ss_zones=json.dumps(np.round(c['zs'],5).tolist()),kappa_s=round(float(v),3),
         training_ids='|'.join(m),noise_ids='same sweeps' if k=='kcal' else 'kappa: 5 development drives',training_cost='recorded machine time of these sweeps %.1f min'%J.reindex(m).sum()+(' (36 directions; 9-direction time not measured)' if f<1 else ''),
         validity_range='dx %.2f..%.2f m, tag 0 deg; clamped to the end position outside'%(c['STs'].dx.min(),c['STs'].dx.max()),common_site_data='P22 range model and start pose with reference (all arms)'))
R+=[dict(design='FACTORY_CHAMBER_POLARIZATION',alternative='2 factory',status='NOT_RUN',admissible='',selection_reason='no per-device off-site polarization data found',validity_range='REQUIRED: off-site rotation measurement of this anchor and tag (both ports, yaw 0-360 deg, elevation/off-axis angle 0-72 deg), device IDs, date, transmit/receive level, repeat count, machine and supervision time'),
    dict(design='BENCH_heldout',alternative='2 factory (partial: receive level only)',status='NOT_RUN',admissible='',selection_reason='bench-corrected s table was not found for the 5 development drives',validity_range='REQUIRED: per-transaction raw receive levels of the 5 drives processed with the same bench curve'),
    dict(design='ONLINE_REFERENCE_POSE_FIT',alternative='4 online',status='NOT_RUN',admissible='no: needs evaluation-drive reference pose residuals',selection_reason='excluded by rule')]
D=pd.DataFrame(R); D.to_csv(A+'/calibration_04alt.csv',index=False); print(D.status.value_counts().to_dict()); print(D[D.design.str.startswith('FEW')&D.design.str.endswith('kcal')][['design','training_cost','kappa_s']].to_string())
h=lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest(); F6='C:/Users/Myoungsun Kim/Documents/Codex/2026-12-22/ffd/outputs/RT_257/'
M=[]; add=lambda kind,item,value='',sha='',note='': M.append(dict(kind=kind,item=item,value=value,sha256=sha,note=note))
for c,p in (('a676f5d6','awpl_r30_m4_sweep_20261214'),('fd350ad','awpl_meas_ekf_bc2_20261211'),('d9b130b5','awpl_r30_m4_followup_20261214'),('564419c2','bench receive-level curve fit (coefficients taken from its record)')): add('commit',c,p)
for p in ['D:/SLAM_bot/deliverables/AWPL_01_FFD_PLUS45_20261210.zip','D:/SLAM_bot/deliverables/AWPL_02_FFD_MINUS45_20261210.zip',F6+'LP_plus45_bank.npz',F6+'LP_minus45_bank.npz',W+'/out/04core/calib.pkl',A+'/station_sweep_points_recal_copy.csv']+sorted(glob.glob(A+'/pack/*.npz'))+sorted(glob.glob(A+'/src_LF/d9b1/research/awpl_r30_m4_followup_20261214/out/recal/per_run/s_*.csv')): add('input',p.replace('\\','/'),sha=h(p))
for r in ('B','C2','b_loop3_rf','b_seam055_rf','c2a_rf','c2s_rf','c2t_rf','c2orig_rf'):
    for d in ['P22o','P22s','T3s','T4s']+[f'T3s9_{i}' for i in range(4)]: p=f'{W}/out/04core/raw/new_{r}_{d}.csv'; add('input (04core rows)',p,sha=h(p))
for p in sorted(glob.glob(A+'/code/*.py'))+sorted(glob.glob(A+'/*.sh')): add('code',p.replace('\\','/'),sha=h(p))
for p in sorted(glob.glob(A+'/ffd_grid_*.npz'))+[A+'/noise.pkl']+sorted(glob.glob(A+'/raw/*.csv'))+[A+'/'+x for x in ('replay_04alt.csv','drive_medians_04alt.csv','paired_04alt.csv','parity_04alt.csv','calibration_04alt.csv','code_diff_04alt.diff','summary_04alt.md')]: add('output',p.replace('\\','/'),sha=h(p))
import scipy
add('version','PC',f'python {sys.version.split()[0]} numpy {np.__version__} scipy {scipy.__version__} pandas {pd.__version__}'); add('version','Snowball','python 3.11.15 numpy 2.4.6 scipy 1.17.1 pandas 3.0.6',note='docker rt-dual-engine:s2-deps-r2-20260928 image id sha256:18a2a931b69ef39a028ee6b81e5e0a9dcb2ae0382d07c0093a22efd266eb3b9f, 16 CPUs, CPU only')
for f,where in ((A+'/logs/snowball/exit_codes.txt','Snowball (all designs except *_heldout)'),(A+'/logs/exit_heldout.txt','PC (server load 105 of 128, not used)')):
    for l in open(f).read().splitlines(): a,_,b=l.partition(' exit '); add('command',('palo04alt.py '+a) if a.startswith('replay') else a,'exit '+b,note=where)
for c,l in (('ffd_grid.py check pub','grid_pub'),('ffd_grid.py build/check oldphys','grid_oldphys'),('ffd_grid.py build/check newphys','grid_newphys'),('palo04alt.py noise','noise'),('palo04alt.py heldout','heldout'),('palo04alt.py check','check'),('summarize.py','summarize')): add('command',c,' ; '.join(x for x in open(f'{A}/logs/{l}.txt',errors='replace').read().splitlines() if ' exit ' in x),note='PC')
add('command','palo04alt.py replay, first batch','stopped by me before completion',note='superseded_batch1/: 8 local processes stopped to add the comparable columns and the hardware-orientation FFD; its finished rows equal the server rows (see summary); not used in tables')
add('command','server_run.sh, first start','failed at import (mapicp_B.pkl not copied)',note='input copied, rerun succeeded')
for a,b in (('evaluation, development evidence only','B, C2 (2026-12-11); b_loop3, b_seam055, c2a, c2s, c2t, c2orig (2026-12-13)'),('noise of *_heldout, kappa of FEW_*_kdev','A1_R19B, A2_R19B, A2_R20, S1_R18, S2_R18'),('site sweeps','26 stations from 2026-12-04; polarization fit only in FEW_/REF_/PARITY_, noise in *_site, range model in every arm'),('confirmation data','none')): add('split',a,b)
pd.DataFrame(M).to_csv(A+'/manifest_04alt.csv',index=False); print(len(M))
