"""T2-T6 분석. calc.py 의 cache 만 읽는다."""
from s1 import *
pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
d=pd.read_csv(CODE.parent/'results/meas_drive_epochs.csv.gz'); R=d.R.values; t=d.t.values; ix={r:np.flatnonzero(d.route==r) for r in ROUTES}; C=[a%360 for a in CAND]
def get(w,n,o):
    z=[np.load(f) for f in CACHE.glob(f'q_{w}_f{n}_o{o}_*of*.npz')]; a=np.concatenate([k['tag'] for k in z]); s=np.argsort(a)
    assert len(np.unique(a))==len(a)==(144 if w=='all' else 9); return a[s],np.concatenate([k['q'] for k in z],1)[:,s],np.concatenate([k['u'] for k in z],1)[:,s]
def table(a,q,u):
    J=q**2/R[:,None]; out=[]
    for r,i in ix.items():
        b=(t[i]//60).astype(int); n=np.bincount(b); m=np.stack([J[i][b==k].mean(0) for k in np.flatnonzero(n>=30)]); X,Y,Z=J[i].sum(0),(q[i]*u[i]/R[i,None]).sum(0),(u[i]**2/R[i,None]).sum(0)
        out.append(pd.DataFrame(dict(route=r,tag_deg=a,signed_tag_deg=signed(a),mean_J=J[i].mean(0),free_tag_offset_mean_J=(X-Y**2/Z)/len(i),min_60s_mean_J=m.min(0),p05_J=np.quantile(J[i],.05,axis=0),median_J=np.median(J[i],0),pct_J_lt_1=100*(J[i]<1).mean(0))))
    return pd.concat(out,ignore_index=True)
KEY=['route','tag_deg']; MET=['mean_J','p05_J','min_60s_mean_J']
def crit(T):
    g=T.groupby('tag_deg'); return pd.DataFrame(dict(equal_route_mean=g.mean_J.mean(),worst_route_mean=g.mean_J.min(),worst_route_p05=g.p05_J.min(),worst_60s_mean_J=g.min_60s_mean_J.min()))
def rel(X,Y,cols=MET): Z=X.merge(Y[KEY+cols],on=KEY,suffixes=('','_ref')); return Z.assign(**{c+'_rel_pct':100*(Z[c]/Z[c+'_ref']-1) for c in cols})
if __name__=='__main__':
    a,q,u=get('all',33,1); T=table(a,q,u); kit=pd.read_csv(KIT/'results/all_angles.csv'); Z=rel(T,kit,MET+['free_tag_offset_mean_J','median_J']); Z=Z.rename(columns={c:c.replace('_ref','_kit') for c in Z}); assert len(Z)==432
    Z.to_csv(O1/'t2_all_angles.csv',index=False,float_format='%.8g'); c=Z[Z.tag_deg.isin(C)]; c.to_csv(O1/'t2_candidates.csv',index=False,float_format='%.8g')
    K=crit(T); kc=pd.read_csv(KIT/'results/criteria.csv').set_index('tag_deg')
    J=q**2/R[:,None]; m=metrics(J,d); assert np.allclose(m['P05'],K.worst_route_p05) and np.allclose(m['w60'],K.worst_60s_mean_J) and np.allclose(m['equal'],K.equal_route_mean)   # stage0 독립 구현과 일치
    for L in (30,60,90): K[f'worst_rolling_{L}s_mean_J']=m[f'roll{L}']
    print('T2 candidates'); print(c[['route','signed_tag_deg']+[x+y for x in MET for y in ('','_kit','_rel_pct')]].round(4).to_string())
    print('mean_J rel% over 432 rows: ',Z.mean_J_rel_pct.describe(percentiles=[.05,.5,.95]).round(4).to_dict(),'max|cand|',c.mean_J_rel_pct.abs().max(),'max|all|',Z.mean_J_rel_pct.abs().max()); print('p05 abs diff max',np.abs(Z.p05_J-Z.p05_J_kit).max(),'min60 abs diff max',np.abs(Z.min_60s_mean_J-Z.min_60s_mean_J_kit).max())
    print(pd.DataFrame([dict(crit=k,direct_deg=signed(K[k].idxmax()),direct=K[k].max(),kit_deg=signed(kc[k].idxmax()),kit=kc[k].max()) for k in K]).to_string())
    print('\nT5')
    for s in (1,2):
        for k in list(K)[:4]: K[f'{k}_robust_{2.5*s:g}deg']=np.min([np.roll(K[k],j) for j in range(-s,s+1)],0)
    K.insert(0,'signed_tag_deg',signed(K.index)); K.reset_index().to_csv(O1/'t2_criteria.csv',index=False,float_format='%.8g')
    cols=[x for x in K if 'p05' in x or '60s_mean_J' in x and 'rolling' not in x]; W=K.loc[C,['signed_tag_deg']+cols]
    for x in cols: W[x+'_kit']=kc.loc[C,x]
    W.to_csv(O1/'t5_tolerance.csv',index=False); print(W.round(4).T.to_string()); print('robust best',{x:float(signed(K[x].idxmax())) for x in K if 'robust' in x})
    print('\nT3/T4'); ref={}
    for n in (33,65,129,257): ref[n]=table(*get('cand',n,1))
    base=T[T.tag_deg.isin(C)].reset_index(drop=True); print('33 from all vs cand agree',np.abs(base.merge(ref[33],on=KEY).eval('mean_J_x/mean_J_y-1')).max() if 33 in ref else '')
    def cmpset(name,X,Y,lab):
        Z=rel(X,Y); Z['case']=lab; f=[]
        kx,ky=crit(X),crit(Y); series={('crit',k):(kx[k],ky[k]) for k in kx}|{(r,k):(X[X.route==r].set_index('tag_deg')[k],Y[Y.route==r].set_index('tag_deg')[k]) for r in ROUTES for k in MET}
        for key,(p,w) in series.items():
            for i in range(9):
                for j in range(i+1,9):
                    A_,B_=C[i],C[j]
                    if (p[A_]-p[B_])*(w[A_]-w[B_])<=0: f.append(dict(case=lab,where=key[0],metric=key[1],a=float(signed(A_)),b=float(signed(B_)),x_a=p[A_],x_b=p[B_],ref_a=w[A_],ref_b=w[B_]))
        print(lab,'max|rel%|',{k:round(Z[k+'_rel_pct'].abs().max(),4) for k in MET},'max|abs|',{k:round((Z[k]-Z[k+'_ref']).abs().max(),6) for k in MET},'flips',len(f),'/',36*len(series)); return Z,f
    zs,fs=[],[]
    for n in (33,65,129): z,f=cmpset('T3',ref[n],ref[257],f'f{n}_vs_f257'); zs.append(z); fs+=f
    z=zs[0]; print(z[['route','signed_tag_deg']+[x+y for x in MET for y in ('','_ref','_rel_pct')]].round(4).to_string())
    pd.concat(zs).to_csv(O1/'t3_freq.csv',index=False,float_format='%.8g'); pd.DataFrame(fs).to_csv(O1/'t3_flips.csv',index=False); print(pd.DataFrame(fs).round(5).to_string()); zs,fs=[],[]
    for o in (3,5): z,f=cmpset('T4',ref[33],table(*get('cand',33,o)),f'bilinear_vs_order{o}'); zs.append(z); fs+=f
    print(zs[0][['route','signed_tag_deg']+[x+y for x in MET for y in ('_ref','_rel_pct')]].round(4).to_string()); print(pd.DataFrame(fs).to_string()); pd.concat(zs).to_csv(O1/'t4_interp.csv',index=False,float_format='%.8g')
    cmpset('T4',table(*get('cand',33,3)),table(*get('cand',33,5)),'order3_vs_order5')
    print('\nT6'); s0=pd.read_csv(ST0/'v5_jeff_sigma.csv').set_index(['route','tag']); rows=[]
    for r,i in ix.items():
        for k,g in enumerate(a):
            X,Y,Zz=(q[i,k]**2/R[i]).sum(),(q[i,k]*u[i,k]/R[i]).sum(),(u[i,k]**2/R[i]).sum(); N=len(i); f=lambda sg:(X-Y**2/(Zz+(np.inf if sg==0 else 0 if sg==np.inf else 1/np.deg2rad(sg)**2)))/N
            for sg,col in ((0,'known'),(.25,'sig0.25deg'),(.5,'sig0.5deg'),(1,'sig1deg'),(2,'sig2deg'),(np.inf,'free')): rows.append(dict(route=r,tag_deg=g,signed_tag_deg=signed(g),sigma_deg=sg,J_eff=f(sg),stage0=s0[col].get((r,g),np.nan)))
    E=pd.DataFrame(rows); E['rel_pct']=100*(E.J_eff/E.stage0-1); b=E[E.tag_deg==0].set_index(['route','sigma_deg']).J_eff; E['ratio_vs_0deg']=E.J_eff/b.reindex(pd.MultiIndex.from_frame(E[['route','sigma_deg']])).values
    E.to_csv(O1/'t6_jeff_all.csv',index=False,float_format='%.8g'); e=E[E.tag_deg.isin(C)]; print('compared',e.stage0.notna().sum(),'max|rel%|',E.rel_pct.abs().max()); print(E.loc[E.rel_pct.abs().nlargest(6).index].to_string())
    for r in ROUTES: x=e[e.route==r]; print(r); print(x.pivot(index='signed_tag_deg',columns='sigma_deg',values='J_eff').round(4).to_string()); print(x.pivot(index='signed_tag_deg',columns='sigma_deg',values='ratio_vs_0deg').round(2).to_string())
