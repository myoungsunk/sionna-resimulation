import numpy as np,pandas as pd
P=pd.read_csv('pts.csv'); PO=pd.read_csv('/home/user/w/research/awpl_c6_range_error_20261217/inputs/poses.csv'); z=np.load('/home/user/w/rt/s/sweep.npz')
PO['ra']=10*np.log10(z['pa']); PO['rb']=10*np.log10(z['pb']); d=PO.merge(P[['station','psi_deg','meas_A_dbm','meas_B_dbm']],on=['station','psi_deg']); print(len(d))
near=d.dx_m.abs()<1.5; hi=lambda a:a; cal=np.median(np.maximum(d.meas_A_dbm,d.meas_B_dbm)[near]-np.maximum(d.ra,d.rb)[near]); print('cal',cal); d.ra+=cal; d.rb+=cal
ax=lambda c:np.rad2deg(np.arctan2(c[2],c[1]))/2
def h(psi,p):
    a=np.deg2rad(psi); X=np.c_[np.ones(len(a)),np.cos(2*a),np.sin(2*a),np.cos(a),np.sin(a)]; c=np.linalg.lstsq(X,p,rcond=None)[0]; return ax(c),np.hypot(c[1],c[2])/c[0],np.hypot(c[3],c[4])/c[0]
R=[]
for n,g in d.groupby('station'):
    l=lambda v:10**(v/10); A,B,a,b=[h(g.psi_deg,l(g[c])) for c in('meas_A_dbm','meas_B_dbm','ra','rb')]; w=lambda x:(x+90)%180-90
    q=lambda v,p:np.percentile(v,p); R.append((g.dx_m.median(),A[0],w(B[0]+90),a[0],w(b[0]+90),A[1],B[1],a[1],b[1],A[2],B[2],a[2],b[2],q(g.meas_A_dbm,95),q(g.ra,95),q(g.meas_B_dbm,95),q(g.rb,95),q(g.meas_A_dbm,5),q(g.ra,5),q(g.meas_B_dbm,5),q(g.rb,5)))
r=pd.DataFrame(R,columns='dx axA axB90 rtA rtB90 mA mB rmA rmB h1A h1B rh1A rh1B Apk rApk Bpk rBpk Anl rAnl Bnl rBnl'.split()).sort_values('dx'); print(r.round(2).to_string(index=False))
d.to_pickle('d.pkl')
