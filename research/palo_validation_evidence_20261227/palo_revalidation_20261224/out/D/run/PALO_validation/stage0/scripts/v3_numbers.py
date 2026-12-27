from lib import *
import re
al=pd.read_csv(NEW/'all_angles.csv').set_index(['route','signed_tag_deg']); cr=pd.read_csv(NEW/'criteria.csv').set_index('signed_tag_deg'); idl=pd.read_csv(NEW/'ideal_design.csv').set_index('route')
bc=pd.read_csv(NEW/'baseline_check.csv').set_index('route'); rw=pd.read_csv(NEW/'rolling_windows.csv')
C=[]
def c(p,what,printed,actual,src):
    s=str(printed); dec=len(s.split('.')[1]) if '.' in s else 0
    ok=abs(float(s)-actual)<=.5*10.**-dec*(1+1e-9); C.append(dict(page=p,item=what,printed=s,actual=actual,ok=ok,source=src))
w=pd.read_csv(A/'results/whole_drive_summary.csv').set_index(['route','arm']).heading_rmse_med; n=pd.read_csv(B/'meas_drive_epochs.csv.gz').groupby('route').size()
for r,v in dict(Loop=('4724','12.67','40.35','5.36'),Zigzag=('1215','6.51','5.33','2.03'),B=('2535','5.57','11.68','3.79')).items():
    c(2,f'{r} n',v[0],n[r],'B meas_drive_epochs')
    for h,x in zip(('H0','H1','H2'),v[1:]): c(2,f'{r} {h} RMSE',x,w[r,h],'A whole_drive_summary.csv')
e=pd.read_csv(A/'results/diag/e_beta_split.csv'); e=e[(e.route=='Loop')&(e.arm=='H1')&e.zone.str.startswith('far')].iloc[0]; c(2,'Loop H1 rotation type %','96.92',100*e.frac_rotation_type_of_big,'A e_beta_split.csv')
h=pd.read_csv(A/'results/diag/heading_consistency_and_corrections.csv').set_index(['route','arm']).loc[('Loop','H2')]; c(2,'Loop H2 >2sigma %','40.40',100*h.frac_outside_2sig,'A consistency'); c(2,'Loop H2 NEES','4.07',h.mean_nees_psi,'A consistency')
m=pd.read_csv(B/'meas_drive_summary.csv').set_index(['route','zone']); c(2,'pull mid','7.59',m.loc[('Loop','mid')].rotation_pull_M4_deg,'B meas_drive_summary'); c(2,'pull far','-4.40',m.loc[('Loop','far')].rotation_pull_M4_deg,'B meas_drive_summary')
t=pd.read_csv(B/'rt_drive_summary.csv').set_index(['route','zone']).loc[('B','all')]
for k,x in (('rms_e_mp','0.021'),('rms_e_RTcal','0.100'),('rms_e_meas','0.209')): c(2,k,x,t[k],'B rt_drive_summary')
for r,x in dict(Loop='44.51',Zigzag='1.31',B='43.78').items(): c(3,f'ideal opt {r}',x,idl.ideal_best_mean_deg_mod90[r],'ideal_design')
T={0:'1.095 7.611 1.109 0.002 0.012',22.5:'3.530 5.004 3.478 0.873 1.555',-22.5:'4.515 4.112 4.452 1.109 1.470',45:'7.470 1.604 7.416 0.006 0.025',25:'3.898 4.322 3.840 0.467 1.946',-25:'5.330 3.738 5.237 1.145 1.341'}
for a,v in T.items():
    v=v.split()
    for r,x in zip(ROUTES,v): c(4,f'{r} mean @{a}',x,al.mean_J[r,a],'all_angles')
    c(4,f'P05 @{a}',v[3],cr.worst_route_p05[a],'criteria'); c(4,f'60s @{a}',v[4],cr.worst_60s_mean_J[a],'criteria')
c(4,'Loop +45 ratio','6.82',al.mean_J['Loop',45]/al.mean_J['Loop',0],'all_angles'); c(4,'Zigzag +45 %','21.1',100*al.mean_J['Zigzag',45]/al.mean_J['Zigzag',0],'all_angles')
c(4,'grid points','102600',75*19*72,'sim_grid_los')
for col,a,x in (('equal_route_mean',137.5,'6.900'),('worst_route_mean',-65,'4.308'),('worst_route_p05',-25,'1.145'),('worst_60s_mean_J',25,'1.946'),('worst_rolling_30s_mean_J',-22.5,'1.339'),('worst_rolling_60s_mean_J',-20,'1.558'),('worst_rolling_90s_mean_J',-22.5,'2.350')):
    c(5,col+' value',x,cr[col].max(),'criteria'); c(5,col+' argmax',a,cr[col].idxmax(),'criteria')
c(5,'rolling60 @+22.5','1.534',cr.worst_rolling_60s_mean_J[22.5],'criteria'); c(5,'P05 robust2.5 @-25','1.109',cr['worst_route_p05_robust_2.5deg'][-25],'criteria'); c(5,'P05 robust2.5 @-22.5','0.695',cr['worst_route_p05_robust_2.5deg'][-22.5],'criteria')
c(5,'windows under 30 samples','0',rw.under_30.max(),'rolling_windows')
C.append(dict(page=5,item='0deg rel diff <0.003%',printed='<0.003',actual=bc.rel_diff_pct.abs().max(),ok=bc.rel_diff_pct.abs().max()<.003,source='baseline_check'))
for a,x,y in ((0,'1.095','0.053'),(22.5,'3.530','0.093'),(-22.5,'4.515','0.121'),(45,'7.470','0.080')): c(7,f'known @{a}',x,al.mean_J['Loop',a],'all_angles'); c(7,f'free @{a}',y,al.free_tag_offset_mean_J['Loop',a],'all_angles')
c(8,'anchor x','3.310906',3.3109063368029705,'ffd_los.py'); c(8,'anchor y','0.009886',0.00988567283302538,'ffd_los.py'); c(8,'freq count','33',len(range(0,257,8)),'ffd_los.py')
c(10,'2 m, 5deg lateral cm','17.4',200*np.sin(np.deg2rad(5)),'calc'); c(13,'2L sin(e/2) cm','17.4',400*np.sin(np.deg2rad(2.5)),'calc')
c(16,'all_angles rows','432',len(pd.read_csv(NEW/'all_angles.csv')),'all_angles'); c(16,'candidates','9',pd.read_csv(NEW/'candidates.csv').tag_deg.nunique(),'candidates')
import json; k=json.loads((A/'c6_snapshot/coefficients.json').read_text()); print(json.dumps({x:y for x,y in k.items() if x!='geometry'})[:1500], k['geometry'])
r=pd.DataFrame(C); r.to_csv(OUT/'v3_numbers.csv',index=False); print(r.to_string()); print('claims',len(r),'mismatch',(~r.ok.astype(bool)).sum())
# chart: compare svg paths with csv
