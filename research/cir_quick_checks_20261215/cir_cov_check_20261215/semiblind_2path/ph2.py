import os,sys,warnings; warnings.filterwarnings('ignore'); exec(open('sb.py').read())
F=pickle.load(open(f'fits_{WA}_{WB}.pkl','rb')); fc=6.4896
def cm(z): return np.mean(z/np.abs(z))
rng=np.random.default_rng(2)
for key in ('abs G2','SB-L1 G2','SB-G2 G2'):
    G=F[key]; r=G['a'][:,1]/G['a'][:,0]
    pz=pd.DataFrame({'pose':meta.pose,'port':meta.port,'u':r/np.abs(r)}).groupby(['pose','port']).u.mean().unstack('port')
    Q=P.copy(); Q['uA']=pz.A.values; Q['uB']=pz.B.values
    for port in ('A','B'):
        line=[]
        for sg in (-1,1):
            best=(0,0)
            for ht in np.arange(0.15,0.32,0.002):
                pr=sg*2*np.pi*fc*geoD(Q.rho.values,ht=ht)*Ts; z=Q['u'+port].values*np.exp(-1j*pr)
                # station-level: mean over yaw within station first
                zs=pd.Series(z).groupby(Q.station.values).mean(); c=abs((zs/np.abs(zs)).mean())
                if c>best[0]: best=(c,ht)
            pr=sg*2*np.pi*fc*geoD(Q.rho.values)*Ts; zs=pd.Series(Q['u'+port].values*np.exp(-1j*pr)).groupby(Q.station.values).mean(); c0=abs((zs/np.abs(zs)).mean())
            line.append('sign %+d: station coh@0.232 %.2f best %.2f@h=%.3f'%(sg,c0,best[0],best[1]))
        # within-station yaw coherence
        ws=pd.Series(Q['u'+port].values).groupby(Q.station.values).apply(lambda z:abs(z.mean()/np.abs(z).mean()) if False else abs((z/np.abs(z)).mean()))
        print(key,port,' | '.join(line),'| within-station yaw coherence med %.2f'%ws.median())
# null for 26 stations with best-of-scan
nul=[]
for k in range(300):
    ph=rng.uniform(-np.pi,np.pi,26); nul.append(abs(np.exp(1j*ph).mean()))
print('null 26 stations single test 95%%: %.2f'%np.quantile(nul,.95))
