from shared import *
from scipy.interpolate import RegularGridInterpolator as RGI
def rms(x):return np.sqrt(np.mean(x*x))
def design(p):return np.stack([np.ones_like(p),np.cos(2*p),np.sin(2*p)],1)
rt=pd.read_csv(here/'input/rt.csv')
st=pd.read_csv(root/'c6/inputs/poses.csv')
T=st.merge(rt,left_on=['station','psi_deg'],right_on=['attempt','psi_deg'],validate='one_to_one')
assert len(T)==895 and T.used.sum()==894
np.testing.assert_allclose(T.dx,T.dx_m,atol=1e-11)
T['pos']=np.argmin(abs(T.dx_m.to_numpy()[:,None]-KNOT),axis=1)
assert T.pos.nunique()==22 and T.station.nunique()==26
F=T[T.used].copy()
G=pd.read_csv(root/'source/sim_grid_los.csv.gz').sort_values(['dx_m','dy_m','psi_deg'])
gx,gy,gt=[G[k].unique() for k in ['dx_m','dy_m','psi_deg']]
gt=np.sort(gt);gx=np.sort(gx);gy=np.sort(gy)
sg=G.s.to_numpy().reshape(len(gx),len(gy),len(gt))
L=RGI((gx,gy,np.arange(0,361,5)),np.concatenate([sg,sg[:,:,0:1]],axis=2))
P=rad(F.psi_deg.to_numpy());y=F.y_m_x.to_numpy()-.0156
F['ideal']=np.cos(2*P)
F['ffd']=L((F.dx_m,y,deg(P)%360))
F['rt_los']=F['new RT, first path, LoS']
F['rt_full']=F['new RT, first path, full']
F['observed']=F.s_PRIMARY
out=[]
for key in ['ideal','ffd','rt_los','rt_full','observed']:
 for j,df in F.groupby('pos'):
  fit=[];error=[]
  for vis,q in df.groupby('station'):
   B=design(rad(q.psi_deg.to_numpy()));resp=q[key].to_numpy()
   w=np.linalg.lstsq(B,resp,rcond=None)[0];fit.append(w);error.extend(resp-B@w)
  c0,a,b=np.mean(fit,0)
  out.append([j,KNOT[j],key,len(df),c0,a,b,np.hypot(a,b),.5*deg(np.arctan2(b,a)),2*np.hypot(a,b),rms(np.array(error)),rms(df[key]-df.s_PRIMARY)])
D=pd.DataFrame(out,columns='id u_m model n c0 a b eta psi0_deg peak_slope fit_rmse vs_meas'.split())
write(D,'s2_response')
print(D.groupby('model')[['eta','peak_slope','fit_rmse','vs_meas']].median().round(4))
print('rms on common poses',[(k,round(rms(F[k]-F.s_PRIMARY),5)) for k in ['ideal','ffd','rt_los','rt_full']])
write(F[['pose_row','station','pos','dx_m','psi_deg','ideal','ffd','rt_los','rt_full','observed']],'s2_matched')
# Full measured 22-knot table. Conditional working variance is a three-zone curve of cross-validated MSE plus a packet term.
x,psi=np.meshgrid(KNOT,rad(np.arange(180)))
ss=var(x,0*x);hs,hu,hp=model(x,psi)
J=hp**2/ss;J10=hp**2/(ss+.1**2*hu**2)
grid=pd.DataFrame(dict(u_m=x.ravel(),yaw_deg=deg(psi.ravel()),mean_s=hs.ravel(),hu=hu.ravel(),hp=hp.ravel(),V=ss.ravel(),J=J.ravel(),J10=J10.ravel(),sigma_deg=deg(1/np.sqrt(np.maximum(J.ravel(),1e-30)))))
write(grid,'s2_grid')
# Station cross-validation and finite candidate test. No withheld data in response fit.
checks=[]
for j,q in T.groupby('pos'):
 train=np.delete(KNOT,j);co=np.delete(profile(),j,axis=1)
 A=np.array([np.interp(KNOT[j],train,cf) for cf in co]);ang=rad(q.psi_deg.to_numpy());r=q.s_PRIMARY.to_numpy()
 pred=design(ang)@A;hp=2*(A[2]*np.cos(2*ang)-A[1]*np.sin(2*ang))
 e=r-pred
 hit=np.mean([((abs(r-design(ang+delta)@A)-abs(e))>1e-10)*1.+.5*(abs(abs(r-design(ang+delta)@A)-abs(e))<=1e-10) for delta in rad(np.array([-10,10]))],axis=0)
 for i in range(len(q)):checks.append([j,KNOT[j],int(q.iloc[i].pose_row),deg(ang[i]),hp[i],abs(hp[i])/(2*np.hypot(*A[1:])),e[i],hit[i],r[i]-design(ang)[i]@co.mean(1)])
ck=pd.DataFrame(checks,columns='id u_m pose_row heading_deg hp relative_slope error hit10 shared_error'.split())
write(ck,'s2_heldout')
interior=ck[ck.id.between(1,20)]
print('interior',len(interior),rms(interior.error),rms(interior.shared_error))
print(interior.groupby(pd.cut(interior.relative_slope,[-1e-12,.25,.5,.75,1.00001]),observed=True).hit10.agg(['mean','size']))
# Independent power-domain diagnostic. Raw archived first-path dBm before C6-specific correction.
raw=pd.read_csv(here/'input/ports.csv.gz')
a=raw[(raw.txn_ok==1)&(raw.probe!='POLL')&np.isfinite(raw.fp_dbm)].copy()
a=a.merge(T[['station','rf_dir','pose_row']],left_on=['new_name','rf_dir'],right_on=['station','rf_dir'],validate='many_to_one')
a['power']=10**(a.fp_dbm/10)
z=a.groupby(['pose_row','txn','probe_sequence','route']).power.agg(['mean','size']).unstack()
z=z[z['size'].sum(axis=1)==3]['mean'].dropna().reset_index()
z['s']=(z.A-z.B)/(z.A+z.B)
z=z.merge(pd.read_csv(root/'c6/inputs/polarization.csv'),on=['pose_row','txn'],suffixes=('_raw','_C6'),validate='one_to_one')
test=[]
for k,b in z.groupby('pose_row'):
 if len(b)<6 or b.probe_sequence.nunique()!=2:continue
 x,y=b.A.mean(),b.B.mean()
 g=np.array([2*y,-2*x])/(x+y)**2
 V=b[['A','B']].cov().to_numpy()
 sd=np.sqrt(g@V@g)
 d=b.groupby('probe_sequence').s_raw.mean()
 test.append([k,len(b),sd,b.s_raw.std(),b.s_C6.std(),d.ABA-d.BAB,rms(b.s_raw-b.s_C6)])
m=pd.DataFrame(test,columns='pose_row n propagated_sigma raw_sigma primary_sigma sequence_diff raw_C6_rms'.split())
write(m,'s2_ports')
print('raw FP',len(z),len(m),m.median().round(6),np.median(abs(m.sequence_diff)),rho(m.propagated_sigma,m.raw_sigma))
# FFD LoS two-dimensional local structure and phase-only mounting
rows=[];extra=[]
for name in c.O:
 U,X,Tr,ids,t,k,u,v,psi=splitlog(name)
 valid=(u>gx.min()+.005)&(u<gx.max()-.005)&(v>gy.min()+.005)&(v<gy.max()-.005)
 V=var(u,v)
 for delta in np.arange(0,180,2.5):
  _,hu,hp=model(u,psi,d=delta)
  ideal=-2*np.sin(2*(psi+rad(delta)))
  lv=u[valid];vv=v[valid];pp=deg(psi[valid])+delta
  fq=lambda x,y,p:L((x,y,p%360))
  fhp=(fq(lv,vv,pp+.1)-fq(lv,vv,pp-.1))/rad(.2)
  fhu=(fq(lv+.001,vv,pp)-fq(lv-.001,vv,pp))/.002
  fhv=(fq(lv,vv+.001,pp)-fq(lv,vv-.001,pp))/.002
  g2=fhp+lv*fhv-vv*fhu
  rows.append([name,delta,len(lv),len(u),np.mean(ideal**2/V),np.mean(hp**2/V),np.mean((hp-v*hu)**2/V),np.mean(fhp**2/V[valid]),np.mean(g2**2/V[valid])])
  if delta==0:extra.append([name,len(lv),len(u),rms(fhp),rms(lv*fhv),rms(vv*fhu),rms(g2),rms(g2-(fhp-vv*fhu))])
write(pd.DataFrame(rows,columns='drive mount_deg n_ffd n_total Jideal Jmeas Gmeas Jffd Gffd'.split()),'s7_phase')
write(pd.DataFrame(extra,columns='drive n_ffd n_total hp_rms vertical_rms lateral_rms joint_rms omitted_rms'.split()),'s2_transverse')
