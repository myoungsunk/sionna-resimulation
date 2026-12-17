from common7 import *
def special(cal):
 with (cal/'frozen.pkl').open('rb') as f:tpl,sc,params,hw,scale=pickle.load(f)
 # Symmetry, sign and repeat measurements. Known half-tap displacement and quadrature amplitude 2.
 k=tpl['k_rel'];G=np.ones((12,len(k)),complex)
 Y=G.copy();E=np.ones((4,3));F=np.full((4,3),-84.)
 weak=[[1],[0],[0,2],[1,2]]
 for i,slots in enumerate(weak):
  for j in slots:
   F[i,j]=-99.
   Y[3*i+j]=2j*np.exp(1j*np.pi*k/64*(1 if j==1 or (j==2 and i==3) else -1))
 def apply(delta):
  return v.apply_strong_port_guided_los_transfer(E,np.zeros_like(E),[np.array([]) for _ in range(12)],Y,G,tpl,F,np.array([0,1,0,1]),np.ones_like(E,bool),delta,hw)
 A,s=apply(np.full(4,hw+1e9*32/63897600000))
 error=diff(A,np.where(F==-99.,4.,1.))
 assert s['n_txns_guided']==4
 B,d=apply(np.array([np.nan,hw+3.1,hw-3.1,np.nan]));diff(B,E,0);assert d['n_txns_guided']==0
 # Two integer paths with amplitudes 0.2 and 1 in the ideal passband. Relative selector misses weak first path.
 bins=tpl['rx_centers']; e=np.zeros((len(bins),64),complex);e[:,17]=1.
 model=dict(tpl,tpl_bins=e,G_bins_pb=np.fft.fftshift(np.fft.fft(e,axis=1),axes=1)[:,tpl['pb_idx']])
 y=np.repeat(.2*e[:1],2,axis=0);y[:,25]=1.
 p,q,t,*junk=v.batched_mp_cfar_and_poles(y,bins[:2],np.array([1e-6,1e2]),model,np.ones(2,bool))
 assert p.min()>.95 and np.isclose(q[0],.04,atol=.003) and t[0]<.05 and t[1]>7.95 and q[1]==p[1],(p,q,t)
 return dict(sign_energy_max_error=error,guide_directions_and_repeats=4,outlier_nan_bypass=4,ideal_two_path_v6_power=p.tolist(),ideal_two_path_v7_power=q.tolist(),ideal_two_path_v7_delay=t.tolist())
def check_loso(cal,t):
 m=csv(cal/'station_model_v7.csv');p=csv(cal/'poses.csv')
 assert p.pose_row.is_unique and len(p)==895
 errors=[]
 for n in ms:
  c=m[m.calibration==n].sort_values('dx')
  pred=np.zeros(len(p));z=np.full(len(p),'near')
  for sn,g in p.groupby('station'):
   sta=c[c.station!=sn];assert len(sta)==25
   e,ea,eb=[np.interp(g.dx_m,sta.dx,sta[j]) for j in ['e0','ea','eb']]
   phi=np.deg2rad(2*g.psi_deg)
   pred[g.index]=e+ea*np.cos(phi)+eb*np.sin(phi)
   dx=abs(c[c.station==sn].dx.item());z[g.index]=['near','mid','far'][int(dx>=.8)+int(dx>=2.)]
  res=p['est_'+n].values-pred
  isnull=abs(p.est_PRIMARY.values)>.70
  for row in t[t.method==n].itertuples():
   keep=(np.ones(len(z),bool) if row.zone=='all' else z==row.zone)&{'all_pol':True,'balanced':~isnull,'xpol_null':isnull}[row.pol_regime]
   assert keep.sum()==row.n_poses
   errors.append(diff([np.mean(res[keep]**2)**.5,res[keep].mean()],[row.loso_rms,row.mean_err],1e-12))
 return max(errors)
if __name__=='__main__':
 cal=a/'cal-2';verify(cal)
 print(special(cal));print(check_loso(cal,csv(next(cal.glob('02*.csv')))))

