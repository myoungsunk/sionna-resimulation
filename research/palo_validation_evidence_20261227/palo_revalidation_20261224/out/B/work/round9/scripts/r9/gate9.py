import os,sys; CODE='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/code_r30'; sys.path.insert(0,CODE); os.chdir(CODE)
src=open('run_v4.py').read().split('rows=[]\nfor run')[0]; __file__=os.path.join(CODE,'run_v4.py'); exec(src)
exec(open('D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/round9/scripts/r9/sub.py').read())
import load
D=subsets()
for k,v in D.items(): print(k,len(v),[round(ST.set_index('station').loc[m,'dx'].mean(),2) for m in v])
S26=make_ST(D['S26'])
for c in ['dx','c0','a','b','e0','ea','eb','r_med']: assert np.allclose(S26[c].values,ST[c].values),c
zs4,rr=loso_sub(S26,'M4'); zs5,_=loso_sub(S26,'M5')
print('ZS M4',np.sqrt(zs4).round(4),'ref',np.sqrt(ZS['M4']).round(4)); print('ZS M5',np.sqrt(zs5).round(4),'ref',np.sqrt(ZS['M5']).round(4))
print('RR',np.sqrt(rr).round(4),'ref',np.sqrt(RR['elev']).round(4))
print('b0 b1 S26',Model4(S26,'M4','elev').c.round(5),'ref',Model4(ST,'M4','elev').c.round(5))
# kappa sweep: per-txn s residual vs LOSO M5 within stationary poses
rows=[]
for i,r in ST.iterrows():
    Mi=Model(ST.drop(i).reset_index(drop=True),'M5')
    tt=T[(T.new_name==r.station)&np.isfinite(T.s)].sort_values(['rf_dir','txn'])
    tt=tt.assign(e=tt.s.values-Mi.hs(tt.dx.values+AXd,np.deg2rad(tt.psi_deg.values))[0])
    for _,g in tt.groupby('rf_dir'):
        e=g.e.values; rows+=list(zip(e[:-1],e[1:]))
A=np.array(rows); rho_sw=np.corrcoef(A[:,0],A[:,1])[0,1]
# within-pose demeaned (pure packet) for reference
print('kappa_sweep: pairs',len(A),'rho %.4f kappa %.3f'%(rho_sw,(1+rho_sw)/(1-rho_sw)))
# kappa heldout drives
P=[]; 
load.ROOT='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/sr_root'; os.environ['WORK']='D:/SLAM_bot/research/palo_revalidation_20261224/out/B/work/sr_work'
for run in ['A1_R19B','A2_R19B','A2_R20','S1_R18','S2_R18']:
    Tr,_=truth(run); X=txn(run); a,b=m5_resid(Tr,X,xmax=6.0); r=np.corrcoef(a,b)[0,1]; P.append(np.c_[a,b])
    print(run,'pairs',len(a),'rho %.4f kappa %.3f'%(r,(1+r)/(1-r)),'truth x %.2f..%.2f'%(Tr.x.min(),Tr.x.max()))
P=np.vstack(P); rh=np.corrcoef(P[:,0],P[:,1])[0,1]; print('kappa_heldout pooled: pairs',len(P),'rho %.4f kappa %.3f'%(rh,(1+rh)/(1-rh)))
