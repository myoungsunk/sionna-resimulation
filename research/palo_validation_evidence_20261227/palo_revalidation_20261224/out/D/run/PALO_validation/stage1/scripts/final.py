"""257 주파수 기준 144각 표, T2/T5/T6 의 257 기준 재확인, 최종 후보 표, T7 쌍별 요약."""
from s1 import *
from t2_t6 import *
z=[np.load(f) for f in CACHE.glob('q_allq_f257_o1_*of8.npz')]; a=np.concatenate([k['tag'] for k in z]); s=np.argsort(a); q=np.concatenate([k['q'] for k in z],1)[:,s]; a=a[s]; assert len(np.unique(a))==144
T=table(a,q,np.ones_like(q)).drop(columns='free_tag_offset_mean_J'); a33,q33,u33=get('all',33,1); X=table(a33,q33,u33); kit=pd.read_csv(KIT/'results/all_angles.csv')
Z=T.merge(X[KEY+MET+['median_J']],on=KEY,suffixes=('_f257','_f33')).merge(kit[KEY+MET+['median_J']].rename(columns={c:c+'_kit' for c in MET+['median_J']}),on=KEY); assert len(Z)==432
for m in MET:
    Z[m+'_f33_vs_kit_pct']=100*(Z[m+'_f33']/Z[m+'_kit']-1); Z[m+'_f257_vs_kit_pct']=100*(Z[m+'_f257']/Z[m+'_kit']-1)
Z.to_csv(O1/'all_angles_direct.csv',index=False,float_format='%.8g'); c=Z[Z.tag_deg.isin(C)]; c.to_csv(O1/'candidates_direct.csv',index=False,float_format='%.8g')
print('f257 vs kit max|rel%| mean_J: cand',c.mean_J_f257_vs_kit_pct.abs().max(),'all',Z.mean_J_f257_vs_kit_pct.abs().max()); print(c[['route','signed_tag_deg','mean_J_f257','mean_J_f33','mean_J_kit','mean_J_f33_vs_kit_pct','mean_J_f257_vs_kit_pct','p05_J_f257','p05_J_kit','min_60s_mean_J_f257','min_60s_mean_J_kit']].round(4).to_string())
g=dict(crit=crit(T)); K=g['crit']; m=metrics(q**2/R[:,None],d); assert np.allclose(m['P05'],K.worst_route_p05)
for L in (30,60,90): K[f'worst_rolling_{L}s_mean_J']=m[f'roll{L}']
for st in (1,2):
    for k in ('worst_route_mean','worst_route_p05','equal_route_mean','worst_60s_mean_J'): K[f'{k}_robust_{2.5*st:g}deg']=np.min([np.roll(K[k],j) for j in range(-st,st+1)],0)
print(pd.DataFrame([dict(crit=k,best=float(signed(K[k].idxmax())),val=K[k].max()) for k in K]).to_string()); print(K.loc[C].assign(tag=signed(C)).set_index('tag').round(3).T.to_string()); K.insert(0,'signed_tag_deg',signed(K.index)); K.to_csv(O1/'criteria_direct_f257.csv',float_format='%.8g')
a9,q9,u9=get('cand',257,1); E=pd.read_csv(O1/'t6_jeff_all.csv').set_index(['route','tag_deg','sigma_deg']).J_eff; rows=[]
for r,i in ix.items():
    for k,t_ in enumerate(a9):
        A_,B_,D_=(q9[i,k]**2/R[i]).sum(),(q9[i,k]*u9[i,k]/R[i]).sum(),(u9[i,k]**2/R[i]).sum()
        for sg in (0,.25,.5,1,2,np.inf):
            p=np.inf if sg==0 else 0 if sg==np.inf else 1/np.deg2rad(sg)**2; j=(A_-B_**2/(D_+p))/len(i); rows.append(dict(route=r,signed_tag_deg=float(signed(t_)),sigma_deg=sg,J_eff_f257=j,J_eff_f33=E[r,t_,sg],f33_vs_f257_pct=100*(E[r,t_,sg]/j-1)))
W=pd.DataFrame(rows); W['ratio_vs_0deg_f257']=W.J_eff_f257/W.set_index(['route','sigma_deg']).index.map(W[W.signed_tag_deg==0].set_index(['route','sigma_deg']).J_eff_f257); W.to_csv(O1/'t6_jeff_f257.csv',index=False,float_format='%.8g'); print('T6 f33 vs f257 max%',W.f33_vs_f257_pct.abs().max()); print(W[W.route=='Loop'].pivot(index='signed_tag_deg',columns='sigma_deg',values='ratio_vs_0deg_f257').round(2).to_string())
