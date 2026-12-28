import os,sys; exec(open('sb.py').read())
F=pickle.load(open(f'fits_{WA}_{WB}.pkl','rb'))
fc=6489.6e-3  # GHz -> cycles per ns
G=F['SB-G2 G2']; Fr=F['SB-G2 F2']
meta['r']=G['a'][:,1]/G['a'][:,0]; meta['Dfree']=Fr['D']/U*Ts; meta['rF']=Fr['a'][:,1]/Fr['a'][:,0]
meta['a1p']=np.abs(G['a'][:,0])**2
def cmean(z): return np.mean(z/np.abs(z))
agg=meta.groupby(['pose','port']).agg(rmag=('r',lambda z:np.median(np.abs(z))),rph=('r',lambda z:np.angle(cmean(z))),R=('r',lambda z:abs(cmean(z))),
     Df=('Dfree','median'),a1p=('a1p','mean')).unstack('port')
Q=P.copy(); 
for c in agg.columns: Q[c[0]+'_'+c[1]]=agg[c].values
Q['Dg_ns']=Q.Dg*Ts
print('phase coherence within pose |mean unit ratio| median A %.2f B %.2f'%(Q.R_A.median(),Q.R_B.median()))
print('|rho| median A %.2f B %.2f; by zone:'%(Q.rmag_A.median(),Q.rmag_B.median()), Q.groupby('zone')[['rmag_A','rmag_B']].median().round(2).to_dict())
print('free Delta vs geometry: corr %.2f, med(free-geo) %.2f ns, MAD %.2f'%(np.corrcoef(Q[['Df_A','Df_B']].mean(1),Q.Dg_ns)[0,1],np.median(Q[['Df_A','Df_B']].mean(1)-Q.Dg_ns),np.median(np.abs(Q[['Df_A','Df_B']].mean(1)-Q.Dg_ns))))
# carrier-phase test: arg(rho) vs -2pi fc Dtau_geo(h_t)
def coh(ht,port):
    D=geoD(Q.rho.values,ht=ht)*Ts; pr=-2*np.pi*fc*D; z=np.exp(1j*(Q['rph_'+port].values-pr)); return abs(z.mean()),np.angle(z.mean())
for port in 'AB':
    H=np.arange(0.18,0.30,0.002); cc=[coh(h,port)[0] for h in H]; j=int(np.argmax(cc))
    print('port %s: coherence at h_t=0.232: %.2f ; best h_t %.3f -> %.2f ; random-phase level ~%.2f'%(port,coh(0.232,port)[0],H[j],cc[j],1/np.sqrt(len(Q))))
# null: shuffle rho across poses
rng=np.random.default_rng(1); nul=[]
for k in range(200):
    D=geoD(Q.rho.values,ht=0.232)*Ts; pr=-2*np.pi*fc*D; z=np.exp(1j*(rng.permutation(Q.rph_A.values)-pr)); nul.append(abs(z.mean()))
print('shuffle null coherence 95%%: %.2f'%np.quantile(nul,.95))
# A vs B differences
dph=np.angle(np.exp(1j*(Q.rph_A-Q.rph_B))); Q['dph']=dph; Q['lmr']=np.log(Q.rmag_A/Q.rmag_B)
print('arg(rho_A/rho_B) circ-mean %.0f deg, circ R %.2f; log|rhoA/rhoB| med %.2f sd %.2f'%(np.degrees(np.angle(np.exp(1j*dph).mean())),abs(np.exp(1j*dph).mean()),Q.lmr.median(),Q.lmr.std()))
# per-pose repeatability of rho_A - rho_B via split halves
h=meta.assign(h=meta.txn%2).groupby(['pose','port','h']).r.apply(lambda z:np.median(np.abs(z))).unstack(['port','h'])
l0=np.log(h[('A',0)]/h[('B',0)]); l1=np.log(h[('A',1)]/h[('B',1)]); print('split-half corr log|rhoA/rhoB| %.2f'%np.corrcoef(l0,l1)[0,1])
p=meta.assign(h=meta.txn%2).groupby(['pose','port','h']).r.apply(lambda z:cmean(z)).unstack(['port','h'])
d0=np.angle(p[('A',0)]/p[('B',0)]); d1=np.angle(p[('A',1)]/p[('B',1)]); print('split-half circ corr arg(rhoA/rhoB): mean cos diff %.2f'%np.mean(np.cos(d0-d1)))
# psi dependence within station: regress lmr on cos/sin 2psi and cos/sin psi per station
ex=[]
for st,gq in Q.groupby('station'):
    ps=np.radians(gq.psi_deg.values); X=np.c_[np.ones(len(gq)),np.cos(ps),np.sin(ps),np.cos(2*ps),np.sin(2*ps)]
    for col in ('lmr',):
        y=gq[col].values; c,*_=np.linalg.lstsq(X,y,rcond=None); ex.append(1-np.var(y-X@c)/np.var(y))
print('within-station R2 of log|rhoA/rhoB| on psi harmonics: median %.2f'%np.median(ex))
Q.to_pickle('pose_rho.pkl')
