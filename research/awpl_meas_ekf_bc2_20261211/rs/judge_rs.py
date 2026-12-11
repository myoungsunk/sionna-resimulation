"""Combine run_rs / exp_series_rs outputs and apply the fixed judgements of RERUN_PLAN_ROUTE_START_20261211 s4 (tie = within 0.5 deg)."""
import os,glob,pandas as pd,numpy as np
O=os.path.join(os.environ['SR_WORK'],'out'); ORDER=['B','C2','S1_R18','S2_R18','A1_R19B','A2_R19B','A2_R20','C2S_R20','B_SEAM055_R20']
def cat(pat): return pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f'{O}/{pat}'))])
S=cat('ekf_rs_summary_*.csv'); S['o']=S.run.map(ORDER.index); S=S.sort_values(['o','basis','arm']).drop(columns='o'); S.to_csv(f'{O}/ekf_rs_summary.csv',index=False)
P=cat('rs_start_pose_*.csv'); P['o']=P.run.map(ORDER.index); P.sort_values(['o','basis']).drop(columns='o').to_csv(f'{O}/rs_start_pose_check.csv',index=False)
E=cat('exp_series_rs_*.csv'); E=E[E.run.isin(ORDER)]; E['o']=E.run.map(ORDER.index); E=E.sort_values(['o','init_err_deg','t_s'],kind='stable').drop(columns='o')
E.to_csv(f'{O}/exp_series_rs_median_abs_heading_err.csv',index=False)
L=[]; p=lambda *a: L.append(' '.join(str(x) for x in a))
def cmp(d,ref): return np.where(d>ref+0.5,'worse',np.where(d<ref-0.5,'better','tie'))
for met in ['head_rmse_deg','last60_rmse_deg']:
    W=S.pivot_table(index=['run','basis'],columns='arm',values=met); inc=S.groupby(['run','basis']).included.first()
    p(f'== {met} ==')
    for basis in ['R2','P01','R1']:
        if basis not in W.index.get_level_values(1): continue
        w=W.xs(basis,level=1).reindex([r for r in ORDER if (r,basis) in W.index]); i=inc.xs(basis,level=1).reindex(w.index)
        q1=pd.Series(cmp(w.H2,w.H0),w.index); q2=pd.Series(cmp(w['H2-F'],w.H2),w.index)
        p(f'[{basis}] run: H0 H2 H2-F | Q1 H2 vs H0 | Q2 H2-F vs H2 | H2-F vs H0 | included')
        for r in w.index: p(f'  {r}: {w.H0[r]:.2f} {w.H2[r]:.2f} {w["H2-F"][r]:.2f} | {q1[r]} | {q2[r]} | {cmp(w["H2-F"][r],w.H0[r])} | {bool(i[r])}')
        ii=i[i].index
        if basis!='R1':
            p(f'  Q1 [{basis}] included runs with H2 worse than H0: {(q1[ii]=="worse").sum()}/{len(ii)} {list(ii[q1[ii]=="worse"])}; better {(q1[ii]=="better").sum()}, tie {(q1[ii]=="tie").sum()}')
            p(f'  Q2 [{basis}] included runs H2-F vs H2: better {(q2[ii]=="better").sum()}, worse {(q2[ii]=="worse").sum()}, tie {(q2[ii]=="tie").sum()}')
        if basis=='R2':
            A=[r for r in ii if r.startswith('A')]; T=[r for r in ii if r in ('S1_R18','B','B_SEAM055_R20','C2','C2S_R20')]
            ca=all(cmp(w['H2-F'][r],w.H0[r])!='worse' for r in A); ct=all(w['H2-F'][r]-w.H2[r]<=0.5 for r in T)
            p(f'  Q2 rule [R2]: A runs H2-F not worse than H0: {ca} ({", ".join(f"{r} {w["H2-F"][r]-w.H0[r]:+.2f}" for r in A)}); '
              f'turning runs loss vs H2 <= 0.5: {ct} ({", ".join(f"{r} {w["H2-F"][r]-w.H2[r]:+.2f}" for r in T)}) -> far gating adopted: {ca and ct}')
# far-zone share after R2 (truth x), from the series
F=E[E.init_err_deg==0].groupby('run').range_zone.apply(lambda z:(z==2).mean()).reindex(ORDER)
p('== share of txn steps in the far zone (truth |dx| >= 2 m), R2 start =='); [p(f'  {r}: {F[r]:.2f}') for r in ORDER]
for off in [0,30]:
    e=E[E.init_err_deg==off]; g=e.groupby('run')
    p(f'== series init {off} deg: seed-median |heading err| at end (H0 / H2 / H2-F / H2s) ==')
    for r in ORDER:
        x=g.get_group(r).iloc[-1]; p(f'  {r}: {x.H0_deg:.2f} / {x.H2_M5_kappa_s_deg:.2f} / {x.H2F_deg:.2f} / {x.H2s_pose_deg:.2f}')
open(f'{O}/rs_judgement.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
