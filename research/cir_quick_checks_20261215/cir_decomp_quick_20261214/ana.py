import pickle,sys,numpy as np,pandas as pd
TM=sys.argv[1]; O=pickle.load(open(f'dec_{TM}.pkl','rb'))
Ts=1/(2*499.2e6)*1e9   # ns per tap
Ha,Ht,H=1.8,0.232,1.568
R=pickle.load(open('cir_C2.pkl','rb'))['R']
rows=[]
for o,r0 in zip(O,R):
    assert o['txn']==r0['txn']; ty=[q['type'][0] for q in r0['P']]; ia=[i for i in range(3) if ty[i]=='A']; ib=[i for i in range(3) if ty[i]=='B']
    rho=np.hypot(o['dx'],o['dy']); fl=(np.sqrt(rho**2+(Ha+Ht)**2)-np.sqrt(rho**2+H**2))/0.299792458
    L=o['L']; th=o[f'th{L}']; A=o[f'A{L}']
    ex=th[3:]*Ts
    PA=np.mean([abs(A[i][0])**2 for i in ia]); PB=np.mean([abs(A[i][0])**2 for i in ib])
    pf=o['pf']; pfa=np.mean([pf[i] for i in ia]); pfb=np.mean([pf[i] for i in ib])
    rr=dict(txn=o['txn'],dx=o['dx'],rho=rho,floor_ns=fl,L=L,snr=o['snr_db'],
            dt2_ns=ex[0] if L>=2 else np.nan,dt3_ns=ex[1] if L>=3 else np.nan,
            ratio2=(np.mean([abs(A[p][1])/abs(A[p][0]) for p in range(3)]) if L>=2 else np.nan),
            d12=(np.mean([th[i] for i in ib])-np.mean([th[i] for i in ia]))*Ts, d12_fp=(np.mean([o['fp'][i] for i in ib])-np.mean([o['fp'][i] for i in ia]))*Ts,
            s0=(PA-PB)/(PA+PB), sfp=(pfa-pfb)/(pfa+pfb),
            s0_L1=(lambda a,b:(a-b)/(a+b))(np.mean([abs(o['A1'][i][0])**2 for i in ia]),np.mean([abs(o['A1'][i][0])**2 for i in ib])))
    ok=[d for d in ex if 0.2<d<3.5]
    rr['floor_match']=bool(L>=2 and any(abs(d-fl)<0.4 for d in ex))
    rr['near_extra']=min(ok,key=lambda d:abs(d-fl)) if ok else np.nan
    rows.append(rr)
D=pd.DataFrame(rows); D['zone']=pd.cut(D.dx.abs(),[0,0.8,2.0,9],labels=['near','mid','far'])
D.to_csv(f'dec_{TM}.csv',index=False)
print(TM,'n',len(D)); print('L share',D.L.value_counts(normalize=True).sort_index().round(3).to_dict())
for z,g in D.groupby('zone',observed=True):
    m=g[g.L>=2]
    print(z,'n',len(g),'L>=2 %.2f'%(g.L>=2).mean(),'floor-matched %.2f'%g.floor_match.mean(),
      'pred floor %.2f ns'%g.floor_ns.median(),'est dt2 med %.2f IQR %.2f-%.2f'%(m.dt2_ns.median(),m.dt2_ns.quantile(.25),m.dt2_ns.quantile(.75)),
      'nearest extra med %.2f'%g.near_extra.median(),'ratio2 med %.2f'%m.ratio2.median(),'snr %.0f dB'%g.snr.median())
    print('    s0-sfp RMS %.3f, med %.3f, corr %.3f | s0(L1)-sfp RMS %.3f'%(np.sqrt(((g.s0-g.sfp)**2).mean()),(g.s0-g.sfp).median(),np.corrcoef(g.s0,g.sfp)[0,1],np.sqrt(((g.s0_L1-g.sfp)**2).mean())))
m=D[D.L>=2]; print('corr(est nearest extra, floor pred)=%.3f over %d'%(D[['near_extra','floor_ns']].dropna().corr().iloc[0,1],D.near_extra.notna().sum()))
S=pd.read_csv('/home/user/work/r30w/rc/s_C2.csv'); M=D.merge(S[['txn','s_CURRENT','s_PRIMARY']],on='txn'); print('corr sfp~s_CURRENT %.3f'%M[['sfp','s_CURRENT']].corr().iloc[0,1]); [print(c,'lag1 rho %.3f'%np.corrcoef(M[c].values[:-1],M[c].values[1:])[0,1]) for c in ('sfp','s0','s0_L1','s_PRIMARY')]
print('d12 ns: med %.3f IQR %.3f | fp-based med %.3f IQR %.3f'%(D.d12.median(),D.d12.quantile(.75)-D.d12.quantile(.25),D.d12_fp.median(),D.d12_fp.quantile(.75)-D.d12_fp.quantile(.25)))
for nm in ('s0','sfp','s0_L1'):
    d=np.diff(D[nm].values); print(nm,'lag-1 diff std %.4f'%np.std(d),'overall std %.3f'%D[nm].std())
# floor-delay bins along rho
D['rb']=pd.cut(D.rho,[0,0.5,1,1.5,2,2.5,3,4])
print(D.groupby('rb',observed=True).agg(n=('L','size'),floor=('floor_ns','median'),dt2=('dt2_ns','median'),near=('near_extra','median'),match=('floor_match','mean'),L2=('L',lambda x:(x>=2).mean())).round(2).to_string())
