"""Direct lane pairs, held-out angles, grouped validation of the lateral correction."""
from analysis import *
from rails import build,corr
import itertools

f=pd.read_csv('frozen_predictions.csv')
st=pd.read_csv('stations.csv')
pairs=pd.read_csv('pairs.csv')
P=pairs[pairs['mode']=='main'].copy()
def summary(q,label):
 d=q.d_phi.to_numpy();y=q.d_chi.to_numpy()
 slope=lambda x,y:(x@y)/(x@x)
 b=slope(d,y);assert np.max(abs(y-d*b))<90
 loo=np.array([slope(np.delete(d,i),np.delete(y,i)) for i in range(len(d))])
 gen=np.random.default_rng(20261230);idx=gen.integers(0,len(d),(20000,len(d)))
 vals=(d[idx]*y[idx]).sum(axis=1)/(d[idx]**2).sum(axis=1)
 return dict(group=label,N=len(d),W_rms_deg=rms(y),R_rms_deg=rms(wrap(y-d)),wins=(abs(y)<abs(wrap(y-d))).sum(),beta=b,lo=np.quantile(vals,.025),hi=np.quantile(vals,.975),loo_min=loo.min(),loo_max=loo.max(),max_range_gap_m=abs(q.dr).max())
pr=[summary(P,'all'),summary(P[P.r_avg>=.5],'r_ge_05'),summary(P[(P.r_avg>=.5)&(P.r_avg<=3.053)],'interior'),summary(P[P.no!=10],'omit_10'),summary(P[abs(P.du)<=.02],'du_le_2cm')]
good=st[st.closure_d_m.abs()<=.05]
paired_good=good.groupby('no').size().loc[lambda a:a==2].index
pr.append(summary(P[P.no.isin(paired_good)],'closure_verified'))
pr.append(summary(P[~P.no.isin([8,9])],'remove_8_9'))
df=[]
for label,mask in [('closure_verified',f.station.isin(good.station)),('no_8_9',~f.no.isin([8,9])),('all_36',f.station.isin(st[st.primary==36].station)),('exclude_2',~f.station.isin(['A1-09','A2-08']))]:
 g=f[mask]
 for name in ['D','Dprime','E','W','R','signed_r']:df.append(dict(group=label,model=name,**stats(g.s,g[name],g.station)))
save(pd.DataFrame(df),'geo_checks')
for name,g in pairs.groupby('mode'):
 if name!='main':pr.append(summary(g,name))
for case in ['nominal','raw','orig_x']:
 u=st.u;v=st.v
 if case=='nominal':v=np.where(st.lane=='A1',.3,-.3)-.0156
 if case=='raw':u=st.x-5.3586;v=st.raw_y-.0156
 if case=='orig_x':u=st.x-5.3586
 col=st.assign(phi=np.rad2deg(np.arctan2(v,u)),r=np.hypot(v,u)).set_index('station')
 y=P.copy()
 for i,r in y.iterrows():
  g=col.loc['A1-%02d'%r.no];h=col.loc['A2-%02d'%r.no]
  y.loc[i,'d_phi']=(g.phi-h.phi+180)%360-180
  y.loc[i,'dr']=g.r-h.r
 pr.append(summary(y,case))
d=pd.DataFrame(pr);save(d,'pair_summary');print(d.round(4).to_string(index=False))
def circ(a,theta):
 t=np.asarray(a.psi)%360
 o=np.argsort(t);t=t[o];s=np.asarray(a.s)[o]
 t=np.r_[t[-1]-360,t,t[0]+360];s=np.r_[s[-1],s,s[0]]
 i=np.searchsorted(t,theta%360,side='right')
 return np.interp(theta%360,t,s),np.where(np.isclose(t[i-1],theta%360),True,(t[i]-t[i-1])<=25)
dm=[]
for q in P.itertuples():
 g=f[f.no==q.no]
 for name,sign in [('A1',1.),('A2',-1.)]:
  a=g[g.lane==name];b=g[g.lane!=name]
  t=a.psi.to_numpy()
  w,i=circ(b,t);rot,j=circ(b,t-sign*q.d_phi)
  for t0,ss,y,z in zip(t[i&j],a.s[i&j],w[i&j],rot[i&j]):
   dm.append([q.no,name,t0,ss,ss-y,ss-z])
d=pd.DataFrame(dm,columns=['no','query','psi_deg','s','err_W','err_R'])
save(d,'paired_waveforms')
t=np.sqrt((d[['err_W','err_R']]**2).groupby(d.no).mean())
print('direct alignment',len(d),np.sqrt((t**2).mean()).to_dict(),(t.err_W<t.err_R).sum())
o=[]
for key,g in f.groupby('station'):
 k=g['angle'].round().astype(int)//10
 B=design(g.psi)
 X=np.c_[B,design(2*g.psi)[:,1:]]
 assert np.allclose(g.angle%10,0)
 for parity in [0,1]:
  ok=(k%2==parity).values
  row=g[~ok][['station','angle','s']].copy()
  for name,A in [('intercept',B[:,:1]),('H2',B),('H2_H4',X)]:
   assert np.linalg.matrix_rank(A[ok])==A.shape[1]
   row[name]=A[~ok]@np.linalg.lstsq(A[ok],g.s[ok],rcond=None)[0]
  o.append(row)
d=pd.concat(o)
assert len(d)==len(f)
save(d,'heldout_angles')
print('alternate angles', [rms(d.s-d[key]) for key in ['intercept','H2','H2_H4']])
# Omit one original route index from BOTH lateral passes. The reference R5 profile stays fixed.
rs=[]
for i,g in f.groupby('no'):
 tr=st[st.no!=i];prof=build(tr)
 z=g[((g.lane=='A1')&(g.no.between(2,23)))|((g.lane=='A2')&(g.no.between(2,10)))].copy()
 if z.empty:continue
 z['rails']=z.E+out(z.psi,corr(z.u.values,z.v.values,prof)[0].T)
 rs.append(z[['station','no','angle','s','D','Dprime','E','rails']])
d=pd.concat(rs)
save(d,'heldout_positions')
print('group holdout',len(d),d.station.nunique(), [rms(d.s-d[key]) for key in ['D','Dprime','E','rails']])
t=(d[['E','rails']].sub(d.s,axis=0)**2).groupby(d.station).mean()
print('rail wins',sum(t.rails<t.E))
print('phase',rms(st.phase_err_D),rms(st.phase_err),sum(abs(st.phase_err_D)>abs(st.phase_err)))
for a,b in [('D','Dprime'),('Dprime','E'),('D','E'),('R','W'),('signed_r','E')]:
 print(a,b,'count b lower',sum(st['rmse_'+b]<st['rmse_'+a]))
# Approximate percentile ranges; group the two lanes at a shared number. No iid transaction assumption.
q=(f[['D','Dprime','E','W','R','signed_r']].sub(f.s,axis=0)**2).groupby(f.no).sum()
n=f.groupby('no').size().values
idx=np.random.default_rng(20261230).integers(0,len(n),(20000,len(n)))
rr={k:np.sqrt(q[k].to_numpy()[idx].sum(1)/n[idx].sum(1)) for k in q}
res=[]
for a,b in [('D','Dprime'),('Dprime','E'),('D','E'),('R','W'),('signed_r','E')]:
 res.append([a,b,rms(f.s-f[a])-rms(f.s-f[b]),*np.percentile(rr[a]-rr[b],[2.5,97.5])])
save(pd.DataFrame(res,columns=['a','b','RMSE_a_minus_b','lo','hi']),'resampling')
print(res)
