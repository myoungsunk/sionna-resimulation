"""Compare rerun with stored per_run files; write parity_B.csv and manifest_B.csv."""
import pandas as pd,numpy as np,hashlib,re,os,platform,scipy,glob,datetime as dt
R9='dl/round9/research/awpl_r30_m4_sweep_20261214'; K=['run','subset','arm','model','kappa_src']
RUNS='B C2 b_loop3_rf b_seam055_rf c2a_rf c2s_rf c2t_rf c2orig_rf'.split(); rows=[]; new=[]
def add(item,o,n,tol,why='',adopted='rerun'):
    d=abs(n-o); ok=d<=tol+1e-12; rows.append(dict(item=item,original=o,rerun=n,diff=float(f'{n-o:.6g}'),tolerance=tol,mismatch_reason='' if ok else why or 'outside tolerance',adopted=adopted,status='MATCH' if ok else 'MISMATCH'))
def nr(item,o,why): rows.append(dict(item=item,original=o,rerun='',diff='',tolerance='',mismatch_reason=why,adopted='',status='NOT_RUN'))
for r in RUNS:
    a=pd.read_csv(f'{R9}/out/per_run/ekf_r9_{r}.csv'); f=f'work/r30_work/out/ekf_r9_{r}.csv'
    if not os.path.exists(f): nr(f'rerun {r}',len(a),'no output'); continue
    b=pd.read_csv(f); new.append(b); add(f'rerun {r}: rows',len(a),len(b),0)
    if len(b)!=len(a): continue
    x,y=a.set_index(K).sort_index(),b.set_index(K).sort_index(); assert x.index.equals(y.index) and x.index.is_unique
    for c in x.columns:
        assert (x[c].isna()==y[c].isna()).all(); D=(y[c]-x[c]).abs().max()
        # stored files are rounded to 4 decimals: one unit in the last place is the tolerance; counts must be equal
        add(f'rerun {r}: max|diff| {c}',0.0,float(D),0 if c in('n_st','mirror_seeds') else 1.0001e-4)
N=pd.concat(new); add('rerun total rows',336,len(N),0)
q=N[(N.arm=='H2')&(N.model=='M4')].groupby(['subset','kappa_src']).head_rmse_deg.agg(['mean','size'])
if len(new)==8:
    for k,v in dict(S26=(4.151,4.155,4.333),P22=(4.215,4.213,4.407),T2=(4.588,4.622,5.054),T3=(4.571,4.597,5.026),T4=(5.465,5.531,6.252),LUT5=(5.626,5.679,6.413)).items():
        for s,e in zip(('own','sweep','heldout'),v): add(f'rerun table03 {k} {s} deg',e,round(q.loc[(k,s),'mean'],5),5e-4)
G=open('work/gate9_rerun.txt',encoding='utf-8').read().splitlines(); O=open(R9+'/out/logs/gate9.txt',encoding='utf-8').read().splitlines()
num=lambda s:[float(v) for v in re.findall(r'-?\d+\.?\d*(?:e-?\d+)?',s.replace('np.float64',''))]
add('gate9 log: line count',len(O),len(G),0)
for i,(o,g) in enumerate(zip(O,G)):
    a,b=num(o),num(g); lab=f'gate9 line {i+1} ({o[:28].strip()}...) max|diff|'
    if len(a)!=len(b): rows.append(dict(item=lab,original=o,rerun=g,status='MISMATCH',mismatch_reason='different number of values')); continue
    add(lab,0.0,max([abs(x-y) for x,y in zip(a,b)] or [0]),1e-9)
gv=lambda t:float(re.search(t+r'.*kappa (\d+\.\d+)','\n'.join(G)).group(1))
add('run9.py KSRC sweep vs gate9 rerun',7.803,gv('kappa_sweep: '),5e-4); add('run9.py KSRC heldout vs gate9 rerun',12.119,gv('kappa_heldout pooled'),5e-4)
P=pd.concat([pd.read_csv('parity_part_map.csv'),pd.DataFrame(rows)]); P.to_csv('parity_B.csv',index=False)
print(P.status.value_counts().to_dict()); print(P[P.status!='MATCH'].to_string()); print(P[P['item'].str.contains('max.diff')][['item','rerun','status']].to_string()); print(q.round(3).to_string())
# manifest
sha=lambda p:hashlib.sha256(open(p,'rb').read()).hexdigest()
V=f'Windows Python {platform.python_version()}; numpy {np.__version__}; pandas {pd.__version__}; scipy {scipy.__version__}'; M=[]
def m(path,role,commit='',cmd='',ec='',ts=None): M.append(dict(commit=commit,path=os.path.abspath(path).replace('\\','/'),sha256=sha(path) if os.path.isfile(path) else '',role=role,versions=V if cmd else '',command=cmd,exit_code=ec,timestamp=ts or dt.datetime.fromtimestamp(os.path.getmtime(path)).astimezone().isoformat(timespec='seconds')))
SRC=[('dl/code','input: filter code (pristine)','fd350ad'),('dl/round9','input: Round 9 scripts, inputs, stored out (pristine)','a676f5d6'),('dl/eq5','input: EQ5 sweep','a5b3b7e'),('dl/econ','input: station_fits_eq5_20261209','76dbd698'),('work/stage/inputs','input: B/C2 drives, raw sweep, map','b2438d92'),('work/r30_root','input: R30 six drives','2b1037f')]
for d,role,c in SRC:
    for p in sorted(glob.glob(d+'/**/*',recursive=True)):
        if os.path.isfile(p) and '__pycache__' not in p: m(p,role,c)
for p in sorted(glob.glob('work/sr_root/**/*',recursive=True)):
    if os.path.isfile(p): m(p,'derived: rf_txn export from f9ed2d0' if 'rf_txn_' in p and p.endswith('.csv') else 'input: gate9 five drives','f9ed2d0' if '/ekf_export' not in p.replace('\\','/') and '/maps/' not in p.replace('\\','/') else 'b2438d92/fd350ad')
m('work/bc2_work/sweep_txn.pkl','derived cache',cmd='python3 -B sweep.py',ec=0)
for p in sorted(glob.glob('work/*_work/mapicp_*.pkl')):
    r=re.search(r'mapicp_(.*)\.pkl',p).group(1); L=open(os.path.dirname(p)+f'/log_{r}.txt',encoding='utf-8').read(); m(p,'derived cache: LiDAR reference trajectory',cmd=f'tools/truth.sh ... {r} (mkscans.py + mapicp.py)',ec=int(re.search(r'exit (\d+)',L).group(1)))
for _,s in pd.read_csv('work/run9_status.csv').iterrows(): m(f"work/r30_work/out/ekf_r9_{s.command.split()[-1]}.csv",f'output: rerun ({s.seconds} s)','a676f5d6',s.command,s.exit_code,s.start)
m('work/gate9_rerun.txt','output: gate9 rerun','a676f5d6','python3 -B scripts/r9/gate9.py',int(open('work/gate9_exit.txt').read()))
for p in ('PALO-sweep-map.reconstructed.csv','parity_B.csv','path_changes.diff','direction_coverage_36.csv'): m(p,'output')
pd.DataFrame(M).to_csv('manifest_B.csv',index=False); print('manifest rows',len(M))
