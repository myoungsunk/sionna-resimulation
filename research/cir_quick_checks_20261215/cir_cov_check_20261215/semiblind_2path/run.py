import os,sys; exec(open('sb.py').read())
mode=sys.argv[1]   # semi-blind inner model: L1 or G2
st=P.station.values[meta.pose.values]; sts=np.array(sorted(P.station.unique())); fold=np.isin(st,sts[::2]).astype(int)
g0,pk=init_abs(); res={}
G={}
for f in (0,1):
    tr=np.where(fold==f)[0][::2]; g=g0.copy(); hist=[]
    for it in range(10):
        F=fit(g,mode,idx=tr); hist.append(np.median(chi2(F,3 if mode=='L1' else 5,tr)))
        g=normalize(tmpl_update(F,tr),pk)
    G[f]=g; print(mode,'fold',f,'train chi2 by iter',' '.join('%.1f'%h for h in hist),flush=True)
pickle.dump(dict(G=G,pk=pk,fold=fold,WA=WA,WB=WB),open(f'tmpl_{mode}_{WA}_{WB}.pkl','wb'))
