from lib import *
d,G=load(); w=G['Hs_g']; deg=np.rad2deg(d.psi.to_numpy()); X,Y,R=d.dx.to_numpy(),d.dy.to_numpy(),d.R.to_numpy(); ANG=np.arange(0,360,2.5); ci=[int((c%360)/2.5) for c in CAND]
Pc=profile(w,X,Y); Pn=profile(w,X,Y,'not-a-knot'); Pl=profile(w,X,Y,'linear'); ev=slice(0,72,2)
V={'clamped+periodic (=kit math)':lambda a:(Wper(PG,deg+a)*Pc).sum(1),
   'not-a-knot xy + periodic':lambda a:(Wper(PG,deg+a)*Pn).sum(1),
   'not-a-knot xy + Fourier psi':lambda a:(Wfft(deg+a)*Pn).sum(1),
   'linear xy + cubic psi':lambda a:(Wper(PG,deg+a)*Pl).sum(1),
   'linear xyz':lambda a:(Wper(PG,deg+a,kind='linear')*Pl).sum(1),
   '10deg grid only, cubic':lambda a:(Wper(PG[ev],deg+a)*Pn[:,ev]).sum(1)}
res={}; base=None; rows=[]
for n,f in V.items():
    J=np.stack([f(a)**2/R for a in ANG],1); m=metrics(J,d,roll=n!='linear xyz' and '10deg' not in n); res[n]=m
    if base is None:
        base=m; cr=pd.read_csv(KIT/'results/criteria.csv')
        for a,b in dict(equal='equal_route_mean',worst_mean='worst_route_mean',P05='worst_route_p05',w60='worst_60s_mean_J',roll30='worst_rolling_30s_mean_J',roll60='worst_rolling_60s_mean_J',roll90='worst_rolling_90s_mean_J').items(): print('independent vs kit',a,'max rel',np.max(abs(m[a]/cr[b]-1)))
    for k in m: rows.append(dict(variant=n,metric=k,max_rel_cand=np.max(abs(m[k][ci]/base[k][ci]-1)),order='>'.join(f'{CAND[j]:g}' for j in np.argsort(-m[k][ci])),argmax144=(ANG[m[k].argmax()]+180)%360-180,top2_rel_gap=1-np.sort(m[k])[-2]/m[k].max()))
r=pd.DataFrame(rows); b0=r[r.variant==list(V)[0]].set_index('metric').order; r['same_order']=[o==b0[k] for o,k in zip(r.order,r.metric)]; r.to_csv(OUT/'v6_variants.csv',index=False); print(r.to_string())
# leave-one-heading-row-out
err=[]; Q=[]
for k in range(72):
    keep=np.arange(72)!=k; p=(Wper(PG[keep],[PG[k]])@w[:,:,keep].reshape(-1,71).T).reshape(75,19); err.append(p-w[:,:,k])
    Q.append([np.stack([((Wper(PG[keep],deg+c)*Pc[:,keep]).sum(1)**2/R)[(d.route==r_).to_numpy()].mean() for r_ in ROUTES]) for c in CAND])
err=np.array(err); Q=np.array(Q); b=np.array([[base[r_][j] for r_ in ROUTES] for j in ci]); rel=Q/b-1
print('LOO row error: rms',np.sqrt((err**2).mean()),'max',abs(err).max(),'grid rms q',np.sqrt((w**2).mean()),'worst row',PG[np.sqrt((err**2).mean((1,2))).argmax()])
print('LOO effect on mean_J, max |rel| per candidate x route'); print(pd.DataFrame(abs(rel).max(0),index=CAND,columns=ROUTES).to_string())
flip=0
for j in range(3):
    for k in range(72): flip+=list(np.argsort(-Q[k,:,j]))!=list(np.argsort(-b[:,j]))
print('LOO mean_J order changes (of 216)',flip)
# 10 deg -> 5 deg midpoint error; cubic error scales h^4 -> 5 to 2.5 deg estimate = /16
od=np.arange(1,72,2); e10=(Wper(PG[ev],PG[od])@w[:,:,ev].reshape(-1,36).T).reshape(36,75,19)-np.moveaxis(w[:,:,od],2,0); print('10->5deg midpoint error rms',np.sqrt((e10**2).mean()),'max',abs(e10).max())
E20=Wper(PG[::4],PG[2::4])@w[:,:,::4].reshape(-1,18).T; e20=E20.reshape(18,75,19)-np.moveaxis(w[:,:,2::4],2,0); print('20->10deg rms',np.sqrt((e20**2).mean()),'observed order',np.log2(np.sqrt((e20**2).mean())/np.sqrt((e10**2).mean())))
f=np.abs(np.fft.rfft(w,axis=2))/36; print('q harmonic rms amplitude 0..12',np.round(np.sqrt((f**2).mean((0,1)))[:13],5),'36:',np.sqrt((f[:,:,20:]**2).mean()))
print('distance to grid edge: dx',X.min(),X.max(),'dy',Y.min(),Y.max())
# wrap padding of 14 with mirror ends
from scipy.ndimage import spline_filter1d
z=np.random.default_rng(0).normal(size=72); c14=spline_filter1d(np.pad(z,14,mode='wrap'),mode='mirror')[14:86]; c0=spline_filter1d(z,mode='grid-wrap'); print('14-cell pad vs exact periodic coefficient, max diff on unit noise',abs(c14-c0).max(),'pole^14',(2-3**.5)**14)
# measured station model (M4) with the same tag shift, reference only
st=pd.read_csv(A/'c6_snapshot/calibration/stations_22.csv').sort_values('dx'); xs=st.dx.to_numpy(); xc=np.clip(X,xs[0],xs[-1])
def M4(a):
    p=2*(d.psi.to_numpy()+np.deg2rad(a)); c=lambda k:np.interp(xc,xs,st[k]); g=lambda k:np.interp(xc,xs,np.gradient(st[k].to_numpy(),xs)); return -2*c('a')*np.sin(p)+2*c('b')*np.cos(p)-Y*(g('c0')+g('a')*np.cos(p)+g('b')*np.sin(p))
print('M4 reproduction at 0: rms diff',np.sqrt(np.mean((M4(0)-d.Hg_M4)**2)))
m=metrics(np.stack([M4(a)**2/R for a in ANG],1),d); t=pd.DataFrame({k:m[k][ci] for k in m},index=CAND); print('M4 station model (measured calibration)'); print(t.round(3).to_string()); print({k:((ANG[v.argmax()]+180)%360-180,round(v.max(),3)) for k,v in m.items()}); t.to_csv(OUT/'v6_m4_reference.csv')
