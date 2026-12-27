import sys, io, contextlib
from lib import *
sys.path.insert(0,str(KIT)); import screen_angles as K
d,G=load(); g=pd.read_csv(B/'sim_grid_los.csv.gz'); deg=np.rad2deg(d.psi.to_numpy()); R=d.R.to_numpy()
# sign convention
at=K.sample_grid(g,d); a=22.5; e=deg+a; P=profile(G['Hs_g'],d.dx,d.dy); print('kit at(+22.5) == q(x,y,psi+22.5):',abs(at(a)-(Wper(PG,e)*P).sum(1)).max(),' vs psi-22.5:',abs(at(a)-(Wper(PG,deg-a)*P).sum(1)).max())
# axis coincidence of the seam check: at(0)-at(360) is identically 0 by the modulo
class D2: pass
w=g.copy(); w.loc[w.psi_deg==0,'Hs_g']+=1.0; b=K.sample_grid(w,d); print('0/360 self check on a corrupted seam row (q+1 at psi=0):',abs(b(0)-b(360)).max(),'-> check is vacuous')
# port swap
s=g.copy(); s['Hs_g']*=-1; q1,q2=at(a),K.sample_grid(s,d)(a); print('port swap: q sign flips',abs(q1+q2).max(),' q^2 equal',abs(q1**2-q2**2).max())
# range independence of R knots, units
print('R in file vs C6 R_ss formula',abs(np.interp(np.hypot(d.dx,d.dy),[.4,1.4,2.65],[0.3462964434383239,0.40866108134873097,0.7988891127734083])/R-1).max())
h=np.deg2rad(.5); S=G['s']; Ps=profile(S,d.dx,d.dy,'not-a-knot'); num=((Wper(PG,deg+.5)-Wper(PG,deg-.5))*Ps).sum(1)/(2*h); print('ds_dpsi is per rad: rms(num-ds_dpsi)',np.sqrt(np.mean((num-(Wper(PG,deg)*profile(G['ds_dpsi'],d.dx,d.dy)).sum(1))**2)))
# time origin
for r,f in dict(Loop=A/'c6_snapshot/inputs/Loop.npz',Zigzag=A/'c6_snapshot/inputs/Zigzag.npz',B=A/'supplementary_inputs/B.npz').items():
    z=np.load(f); t=d.t[d.route==r]; w=z['win']; X=z['X']; k=(X[:,0]>=w[0])&(X[:,0]<=w[1])&np.isfinite(X[:,1]); print(r,'t==X.t-win0 max diff',abs(t.to_numpy()-(X[k,0]-w[0])).max(),'first t',t.iloc[0],'duration',w[1]-w[0],'partial last bin kept?',int((t//60==t.iloc[-1]//60).sum())>=30)
# rolling rows and np.roll recomputed by definition
J={}; rw=pd.read_csv(KIT/'results/rolling_windows.csv').set_index(['route','tag_deg','duration_s']); wk=0
for ang in (0,20,25,337.5,340): 
    q=(Wper(PG,deg+ang)*P).sum(1)**2/R
    for r in ROUTES:
        i=(d.route==r).to_numpy(); t=d.t[i].to_numpy(); x=q[i]
        for L in (30,60,90):
            st=[u for u in range(int(np.ceil(t[0])),int(np.floor(t[-1]-L))+1)]; m=[x[(t>=u)&(t<u+L)].mean() for u in st]; c=rw.loc[(r,ang,L)]; wk=max(wk,abs(min(m)/c.min_rolling_mean_J-1)); assert len(st)==c.windows and st[int(np.argmin(m))]==c.weakest_start_s
print('rolling windows by definition: max rel',wk)
cr=pd.read_csv(KIT/'results/criteria.csv'); mx=0
for c in ('worst_route_mean','worst_route_p05','equal_route_mean','worst_60s_mean_J'):
    v=dict(zip(cr.tag_deg,cr[c]))
    for n in (1,2): mx=max(mx,max(abs(min(v[(x+j*2.5)%360] for j in range(-n,n+1))-y) for x,y in zip(cr.tag_deg,cr[f'{c}_robust_{n*2.5:g}deg'])))
print('robust columns by wrapped neighbour lookup: max abs',mx)
v=cr.set_index('signed_tag_deg'); print('5deg robust optimum differs from table p.5:',{c:(v[c].idxmax(),v[c+'_robust_2.5deg'].idxmax(),v[c+'_robust_5deg'].idxmax()) for c in ('worst_route_mean','worst_route_p05','equal_route_mean','worst_60s_mean_J')})
# kit test: which check catches the 'unpaired roster' case?
import certify_area as C, test_protocol as T
dom=pd.DataFrame([['A','0',1]],columns=['cell','heading','area_m2']); lay=pd.DataFrame([['L1',1,1],['L2',4,2]],columns=['layout','n_installed','k_active']); ro=lay[['layout']].merge(dom[['cell','heading']],how='cross').merge(pd.DataFrame({'block':['0','1']}),how='cross').assign(expected_samples=1); ou=ro.drop(columns='expected_samples').assign(actual_samples=1,all_valid=1,max_position_m=.1,max_heading_deg=1.,max_age_s=.1); cf=dict(alpha=.05,p_required=.95,max_position_m=.3,max_heading_deg=5,max_age_s=.5)
for n,r,o in (('as in test_protocol (outcome row kept)',ro.iloc[1:],ou),('outcome row removed too',ro.iloc[1:],ou.iloc[1:])):
    try: C.evaluate(dom,lay,r,o,cf); print(n,'-> accepted')
    except ValueError as x: print(n,'->',x)
try: C.evaluate(dom,lay.assign(k_active=[9,2]),ro,ou,cf); print('k>N accepted')
except ValueError as x: print('k>N ->',x)
