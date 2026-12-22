import io, json, numpy as np, pandas as pd
from c_lib import *
from c_lib import _z
rms=lambda v: float(np.sqrt(np.mean(np.square(v))))
g='02_simulation/results/'; HF=np.load(io.BytesIO(_z.read(g+'H_full.npy')))[...,0]; HL=np.load(io.BytesIO(_z.read(g+'H_LoS.npy')))[...,0]
pw=pd.read_csv(io.BytesIO(_z.read(g+'POWER.csv'))); bk=bank(); PSI=np.arange(0,360,5.0); A=M.RT_ANCHOR
P=[]; S={}; herr=0; miss=[]
for r in json.loads(_z.read(g+'RUN_MANIFEST.json'))['receipts']:
    t=load(io.BytesIO(_z.read(g+r['path']))); q=pw[(pw.x_m==r['x_m'])&(pw.y_m==r['y_m'])]
    rows,i0=describe(t,(r['x_m'],r['y_m']),A); h=synth(bk,t,np.r_[PSI,q.yaw_deg.to_numpy()]); n=72
    herr=max(herr,abs(h[:,n:].sum(0)-HF[q.index]).max()/abs(HF[q.index]).max(),abs(h[i0,n:]-HL[q.index]).max()/abs(HL[q.index]).max())
    rho=np.sqrt((abs(h[:,:n])**2).sum((1,2,3))/(abs(h[i0,:n])**2).sum())
    for a,rr in zip(rows,rho): a.update(task=r['task'],x_m=r['x_m'],y_m=r['y_m'],rho=rr,r_m=float(np.hypot(r['x_m']-A[0],r['y_m'])))
    P+=[a for a in rows if a['label']!='direct']
    for k,v in groups_s(h[:,n:],rows,i0).items(): S.setdefault(k,pd.Series(np.nan,index=pw.index)); S[k][q.index]=v
    have={a['seq'][1:] for a in rows if a['label'] in('floor','ceiling','left','right','rear','curtain')}
    for o,(mg,rp) in expected_single((r['x_m'],r['y_m']),A).items():
        if o not in have: miss.append(dict(task=r['task'],x=r['x_m'],y=r['y_m'],obj=o,margin=mg,rp=np.round(rp,3).tolist()))
    for o in have:
        if o not in expected_single((r['x_m'],r['y_m']),A): miss.append(dict(task=r['task'],x=r['x_m'],y=r['y_m'],obj=o,margin='PRESENT_BUT_OUTSIDE_QUAD'))
print('synth H vs archive, max relative:',herr)
P=pd.DataFrame(P); P.to_csv('c_station_paths.csv',index=False); D=pd.DataFrame(S); D=pd.concat([pw[['pose_id','attempt','rf_dir','x_m','y_m','yaw_deg']],D],axis=1); D.to_csv('c_station_s.csv',index=False)
a=pd.read_csv(P4+'/runs/station_paths.csv'); print('rows mine/author',len(P),len(a))
mg=P.merge(a,on=['task','seq'],suffixes=('','_a')); mg=mg[abs(mg.tau_ns-mg.tau_ns_a)<1e-4]
print('matched',len(mg),'label mismatch',(mg.label!=mg.label_a).sum(),'tau max diff',abs(mg.tau_ns-mg.tau_ns_a).max(),'rho max rel',abs(mg.rho/mg.rho_a-1).max(),'dup flag mismatch-count: mine',int(P.dup.sum()),'author',int(a.dup.sum()))
print('mirror err ps by label:\n',P.groupby('label').mirror_err_ps.agg(['count','max']))
print('dup by label:\n',P[P.dup].groupby('label').size()); print('dup seqs:\n',P[P.dup].groupby('seq').size())
print('stations with dup single wall:',P[P.dup&P.label.isin(['left','right'])].task.nunique(),' any dup:',P[P.dup].task.nunique(),' near_same_seq:',int(P.near_same_seq.sum()),' coincident_other_seq:',int(P.coincident_other_seq.sum()))
w=P[P.label.isin(['left','right'])]; w=w.assign(isdup=w.groupby(['task','seq']).dup.transform('any'))
print('single-wall refl: diag distance (m) dup-involved vs not:\n',w.groupby('isdup').diag_dist_m.describe())
fl=P[P.label=='floor']; print('floor diag dist min',fl.diag_dist_m.min(),'floor n per task',fl.groupby('task').size().unique())
print('expected-vs-present single reflections:'); print(pd.DataFrame(miss).to_string() if miss else 'none')
sp=pd.read_csv(P4+'/runs/station_poses.csv'); 
for k in ('direct','full','nodup','floor','wall','ceiling','end','early2','late4','transmitted','multi'): print('s_'+k,'max diff vs author',abs(D[k]-sp['s_'+k]).max())
for nm,k in (('1106',np.ones(len(sp),bool)),('899',sp.in899.to_numpy())):
    d=D[k]; print(nm,{g:round(rms(d[g]-d.direct),4) for g in D.columns[7:]}); print(nm,'resid',{g:round(rms(d.full-d[g]),4) for g in ('nodup','floor','wall','ceiling','end','early2','late4')})
    x=abs(d.full-d.nodup); print(nm,'dup effect max',x.max(),'n>0.02',(x>0.02).sum())
    rr=np.hypot(d.x_m-A[0],d.y_m); 
    for lo,hi in ((0,1),(1,2),(2,9)):
        kk=(rr>lo)&(rr<=hi); print(nm,f'r({lo},{hi}]',{g:round(rms(d[g][kk]-d.direct[kk]),4) for g in ('nodup','floor','wall','loo_floor','loo_wall','transmitted','multi')})
# tables
for lab,sel in (('floor',P.label=='floor'),('wall',P.label.isin(['left','right'])&~P.dup),('transmitted',(P.label=='transmitted')&~P.dup),('ceiling',P.label=='ceiling'),('multi',P.label.str.startswith('multi')&~P.dup),('end',P.label.isin(['rear','curtain']))):
    q=P[sel]; print(lab,'tau',round(q.tau_ns.min(),3),round(q.tau_ns.max(),3),'rho',round(q.rho.min(),3),round(q.rho.max(),3))
u=P[~P.dup]; f=lambda m: 100*u[m].task.nunique()/32; wl=u.label.isin(['left','right'])
print('pct pos: floor<1.7',f((u.label=='floor')&(u.tau_ns<1.7)),'wall<1.7',f(wl&(u.tau_ns<1.7)),'wall1.7-2',f(wl&(u.tau_ns>=1.7)&(u.tau_ns<2)),'wall2-4',f(wl&(u.tau_ns>=2)&(u.tau_ns<4)),'wall>=4',f(wl&(u.tau_ns>=4)))
print(P[P.task.isin(P[np.isclose(P.x_m-5.3564,-3.0,atol=.02)|np.isclose(P.x_m-5.3564,3.03,atol=.02)].task.unique())&P.label.isin(['floor','left','right'])][['task','x_m','y_m','label','seq','tau_ns','rho','dup']].to_string())
