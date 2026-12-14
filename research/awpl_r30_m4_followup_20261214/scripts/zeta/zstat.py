import pandas as pd,numpy as np
R=pd.read_pickle('/home/user/work/r30w/zeta/zeta_windows.pkl')
print(R.groupby('L').size()/20, R.groupby(['run','L']).wheel_c.first().unstack().round(4).T)
R['ratio']=R.abs_eh/R.sig_h
for L in (1.0,2.0):
    g=R[R.L==L]; print('L',L,'abs_eh pct50/80/90/95',np.percentile(g.abs_eh,[50,80,90,95]).round(2),'ratio pct50/80/90',np.percentile(g.ratio,[50,80,90]).round(2),'sig_h med',g.sig_h.median().round(2))
def auc(sc,lab):
    sc=np.asarray(sc); lab=np.asarray(lab,bool); k=np.isfinite(sc); sc,lab=sc[k],lab[k]
    if lab.sum()==0 or (~lab).sum()==0: return np.nan
    r=pd.Series(sc).rank().values; return (r[lab].sum()-lab.sum()*(lab.sum()+1)/2)/(lab.sum()*(~lab).sum())
out=[]
for L in (1.0,2.0):
    g=R[R.L==L].copy()
    for z in ('z1','z2','z3'):
        v=g[z]; med=v.median(); mad=1.4826*np.median(np.abs(v.dropna()-med)); g['n'+z]=np.abs(v-med)/mad
    g['exist']=g['rej']|g['xs']|g['xr']
    g['anyz']=(g[['nz1','nz2','nz3']]>3).any(axis=1)
    for lname,lab in (('|e|>3σ̂',g.ratio>3),('|e|>6°',g.abs_eh>6)):
        for z in ('nz1','nz2','nz3','anyz','exist'):
            al=(g[z]>3) if z.startswith('nz') else g[z]
            v=g[z].notna() if z.startswith('nz') else pd.Series(True,index=g.index)
            bad,good=lab&v,(~lab)&v
            nb,ng=bad&~g.exist,good&~g.exist
            out.append(dict(L=L,label=lname,det=z,n_win=v.sum(),n_bad=bad.sum(),Pd=(al&bad).sum()/max(bad.sum(),1),Pfa=(al&good).sum()/max(good.sum(),1),
               n_bad_missed_by_exist=nb.sum(),new_Pd=(al&nb).sum()/max(nb.sum(),1),new_Pfa=(al&ng).sum()/max(ng.sum(),1),
               AUC=auc(g[z],lab) if z.startswith('nz') else np.nan,AUC_new=auc(g[z][~g.exist],lab[~g.exist]) if z.startswith('nz') else np.nan))
O=pd.DataFrame(out); pd.set_option('display.width',250); print(O.round(3).to_string())
O.to_csv('/home/user/work/r30w/zeta/zeta_detect.csv',index=False)
# per-run bad counts
g=R[R.L==1.0]; print(g.assign(b=g.ratio>3,b6=g.abs_eh>6).groupby('run')[['b','b6']].mean().round(3))
