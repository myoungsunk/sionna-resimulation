from lib import *
rows=[]; bad=[]
for f in sorted((KIT/'results').glob('*.csv')):
    a=pd.read_csv(f); b=pd.read_csv(NEW/f.name); assert list(a)==list(b) and a.shape==b.shape, f.name
    for c in a:
        if a[c].dtype==object: assert (a[c]==b[c]).all(); continue
        x,y=a[c].to_numpy(float),b[c].to_numpy(float); ad=abs(x-y); rel=ad/np.maximum(np.maximum(abs(x),abs(y)),1e-300); rel[ad==0]=0
        ok=(rel<=1e-6)|(ad<=1e-9)
        rows.append(dict(file=f.name,col=c,cells=len(x),max_abs=ad.max(),max_rel=rel.max(),exceed=(~ok).sum()))
        bad+= [dict(file=f.name,col=c,row=int(i),kit=x[i],new=y[i]) for i in np.flatnonzero(~ok)]
r=pd.DataFrame(rows); r.to_csv(OUT/'v2_compare.csv',index=False); pd.DataFrame(bad,columns=['file','col','row','kit','new']).to_csv(OUT/'v2_exceed.csv',index=False)
print(r.groupby('file').agg(cells=('cells','sum'),max_abs=('max_abs','max'),max_rel=('max_rel','max'),exceed=('exceed','sum')).to_string()); print('exceed',len(bad))
