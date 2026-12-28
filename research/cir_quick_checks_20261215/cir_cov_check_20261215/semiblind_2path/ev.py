import os,sys; exec(open('sb.py').read())
TL=pickle.load(open(f'tmpl_L1_{WA}_{WB}.pkl','rb')); TG=pickle.load(open(f'tmpl_G2_{WA}_{WB}.pkl','rb')); fold=TG['fold']
g0,pk=init_abs(); R={}
def oof(T,model,DG=None):
    out=None
    for f in (0,1):
        te=np.where(fold!=f)[0]; F=fit(T['G'][f],model,idx=te,DGRID=DG)
        if out is None: out={k:np.zeros((len(Y),)+v.shape[1:],v.dtype) for k,v in F.items()}
        for k in F: out[k][te]=F[k]
    return out
F={}
F['abs L1']=fit(g0,'L1'); F['abs G2']=fit(g0,'G2')
F['SB-L1 L1']=oof(TL,'L1'); F['SB-L1 G2']=oof(TL,'G2'); F['SB-G2 G2']=oof(TG,'G2'); F['SB-G2 L1']=oof(TG,'L1')
F['SB-G2 F2']=oof(TG,'F2',DG=range(4,49,2))
kk={'L1':3,'G2':5,'F2':6}
P2=np.abs(Y)**2; E=P2.sum(1)
zone=P.zone.values[meta.pose.values]
print('window',WA,WB,'support',SUP)
for k,v in F.items():
    c=chi2(v,kk[k.split()[-1]]); nm=v['rss']/E
    print('%-10s chi2 med %.1f | by zone '%(k,np.median(c))+' '.join('%s %.1f'%(z,np.median(c[zone==z])) for z in ('near','mid','far'))+' | NMSE med %.4f'%np.median(nm))
pickle.dump(F,open(f'fits_{WA}_{WB}.pkl','wb'))
# repeatability floor: per-pose template (L1) from that pose's own probes
cf=[];nf=[]
for pose,ii in meta.groupby('pose').indices.items():
    g=TG['G'][0] if fold[ii[0]]==1 else TG['G'][1]
    for it in range(2):
        Fp=fit(g,'L1',idx=ii); g=normalize(tmpl_update(Fp,ii,lam=30),pk)
    Fp=fit(g,'L1',idx=ii); cf+=list(chi2(Fp,3,ii)); nf+=list(Fp['rss']/E[ii])
print('per-pose own template L1 (overfit floor): chi2 med %.1f NMSE med %.4f'%(np.median(cf),np.median(nf)))
# snr dependence
snr=10*np.log10(E/N/meta.s2.values); c=chi2(F['SB-G2 G2'],5); nm=F['SB-G2 G2']['rss']/E
for lo,hi in ((0,25),(25,30),(30,35),(35,40),(40,60)):
    m=(snr>=lo)&(snr<hi)
    if m.sum(): print('snr %d-%d n %d chi2 med %.1f NMSE %.4f'%(lo,hi,m.sum(),np.median(c[m]),np.median(nm[m])))
