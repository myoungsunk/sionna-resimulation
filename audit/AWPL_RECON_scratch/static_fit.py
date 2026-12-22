import pandas as pd, numpy as np, sys
d=pd.read_csv(sys.argv[1]); print(d.columns.tolist())
L3=[c for c in d.columns if 'L3' in c][0]; L6='s_meas' if 's_meas' in d else [c for c in d.columns if 'L6' in c][0]; L5=[c for c in d.columns if 'L5' in c or c=='s_sim'][0]
print(L3,L5,L6,'corr L3-L6',np.corrcoef(d[L3],d[L6])[0,1].round(3),'corr(-L3,L6) rms',np.sqrt(((-d[L3]-d[L6])**2).mean()).round(3),'rms L3-L6',np.sqrt(((d[L3]-d[L6])**2).mean()).round(3))
rows=[]
for st,g in d.groupby('station'):
    p=np.deg2rad(g.psi_deg.values); X=np.c_[np.ones(len(p)),np.cos(2*p),np.sin(2*p)]
    o=dict(station=st,dx=g.dx_m.iloc[0],split=g.split.iloc[0] if 'split' in g else '')
    for nm,c in (('L3',L3),('L5',L5),('L6',L6)):
        k=np.linalg.lstsq(X,g[c].values,rcond=None)[0]; o[nm+'_s0']=k[0]; o[nm+'_eta']=np.hypot(k[1],k[2]); o[nm+'_psi0']=np.degrees(np.arctan2(k[2],k[1]))/2
        o[nm+'_fitrms']=np.sqrt(((g[c].values-X@k)**2).mean())
    o['rms_L3_L6']=np.sqrt(((g[L3]-g[L6])**2).mean()); o['rms_M4self']=o['L6_fitrms']
    rows.append(o)
r=pd.DataFrame(rows).sort_values('dx'); w=lambda a:(a+45)%90-45
r['dpsi0_L6_L3']=w(r.L6_psi0-r.L3_psi0); r['deta']=r.L6_eta-r.L3_eta; r['ds0']=r.L6_s0-r.L3_s0
pd.set_option('display.width',250); print(r[['station','dx','split','L3_eta','L6_eta','L3_psi0','L6_psi0','dpsi0_L6_L3','ds0','rms_L3_L6','rms_M4self']].round(3).to_string())
for nm,m in (('all',r.dx==r.dx),('|dx|<0.8',r.dx.abs()<0.8),('0.8-2',(r.dx.abs()>=0.8)&(r.dx.abs()<2)),('>=2',r.dx.abs()>=2)):
    q=r[m]; print(nm,len(q),'median dpsi0',q.dpsi0_L6_L3.median().round(2),'mean',q.dpsi0_L6_L3.mean().round(2),'rms',np.sqrt((q.dpsi0_L6_L3**2).mean()).round(2),'eta L3/L6',q.L3_eta.mean().round(3),q.L6_eta.mean().round(3),'rms L3-L6',np.sqrt((q.rms_L3_L6**2).mean()).round(3),'in-sample M4 rms',np.sqrt((q.rms_M4self**2).mean()).round(3))
r.to_csv(sys.argv[2],index=False)
