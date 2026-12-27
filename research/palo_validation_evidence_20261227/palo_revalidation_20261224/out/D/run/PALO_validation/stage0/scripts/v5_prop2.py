"""Proposition 2: symbolic + grid finite differences + J_eff limits."""
from lib import *
import sympy as sp
x,y,p,D,ax,ay,H,z=sp.symbols('x y psi delta a_x a_y H zeta',real=True); S=sp.Function('S')
X=x*sp.cos(D)-y*sp.sin(D); Y=x*sp.sin(D)+y*sp.cos(D)
assert sp.simplify(X**2+Y**2+H**2-(x**2+y**2+H**2))==0
g=sp.Matrix([X,Y,p+D]).diff(D).subs(D,0); assert g==sp.Matrix([-y,x,1])
r=sp.sqrt(x**2+y**2+H**2); assert sp.simplify(sp.Matrix([r.diff(x),r.diff(y),0]).dot(g))==0
f=sp.Function('f')(sp.sqrt(x**2+y**2)); assert sp.simplify((-y*f.diff(x)+x*f.diff(y)).doit())==0   # any function of horizontal distance incl. b0,b1 range model
# body-frame relative motion invariance
x2,y2,p2=sp.symbols('x2 y2 psi2',real=True); Rz=lambda a:sp.Matrix([[sp.cos(a),-sp.sin(a)],[sp.sin(a),sp.cos(a)]])
v=sp.Matrix([x2-x,y2-y]); assert sp.simplify(sp.expand_trig(sp.expand(Rz(p+D).T*Rz(D)*v-Rz(p).T*v)))==sp.zeros(2,1)
# q for a concrete generic s with dependence on x,y,psi
s=lambda a,b,c:sp.exp(a/3)*sp.sin(b)+sp.cos(2*c+a*b)+a*b**2*sp.sin(c)
q=s(X,Y,p+D).diff(D).subs(D,0); assert sp.simplify(q-(-y*s(x,y,p).diff(x)+x*s(x,y,p).diff(y)+s(x,y,p).diff(p)))==0
# GLS and Schur
A,B,C,v2=sp.symbols('A B C v2',positive=True)
L=sp.Matrix([[A,B],[B,C+1/v2]]); Je=1/L.inv()[0,0]; assert sp.simplify(Je-(A-B**2/(C+1/v2)))==0
assert sp.limit(Je,v2,0)==A and sp.simplify(sp.limit(Je,v2,sp.oo)-(A-B**2/C))==0
rng=np.random.default_rng(1); M=rng.normal(size=(6,6)); M=M@M.T+np.eye(6); assert np.isclose(1/np.linalg.inv(M)[0,0],M[0,0]-M[0,1:]@np.linalg.solve(M[1:,1:],M[1:,0]))
n=40; qv=rng.normal(size=n); ev=rng.normal(size=n); Sg=rng.normal(size=(n,n)); Sg=Sg@Sg.T+np.eye(n); Si=np.linalg.inv(Sg); Jd=qv@Si@qv; bd=qv@Si@ev/Jd
t=np.linspace(bd-.1,bd+.1,20001); c=[(ev-qv*k)@Si@(ev-qv*k) for k in t[::10]]; assert abs(t[::10][np.argmin(c)]-bd)<2e-5
print('symbolic/linear algebra OK: H_r g=0, relative motion, q, J_delta, b_delta, J_eff and limits, J_delta|n')
# ---- grid
d,G=load(); wS=G['s']; deg=np.rad2deg(d.psi.to_numpy()); dx,dy=d.dx.to_numpy(),d.dy.to_numpy()
def sv(X,Y,a,nx=0,ny=0,na=0): return np.einsum('ik,ik->i',Wper(PG,a,na),profile(wS,X,Y,'not-a-knot',nx,ny))
inside=(abs(dy)<.86)&(dx>-3.5)&(dx<3.7)
hx=sv(dx,dy,deg,1); hy=sv(dx,dy,deg,0,1); hp=sv(dx,dy,deg,0,0,1)*180/np.pi; qc=-dy*hx+dx*hy+hp
def fd(e):
    a=np.deg2rad(e); f=lambda s: sv(dx*np.cos(s)-dy*np.sin(s),np.clip(dx*np.sin(s)+dy*np.cos(s),-.9,.9),deg+np.rad2deg(s)); return (f(a)-f(-a))/(2*a)
ok=(abs(abs(dx)*np.sin(np.deg2rad(2))+abs(dy))<.9); print('poses kept for +-2deg rotation inside grid',ok.sum(),'/',len(d))
F={e:fd(e) for e in (.25,.5,1,2)}; rows=[]
for e in F: rows.append(dict(step=f'{e}deg',rms_vs_chain=np.sqrt(np.mean((F[e]-qc)[ok]**2)),max_vs_chain=abs((F[e]-qc)[ok]).max(),rms_vs_storedHsg=np.sqrt(np.mean((F[e]-d.Hg_LoS)[ok]**2))))
rich=(4*F[.25]-F[.5])/3
for u,v_ in ((1,2),(.5,1),(.25,.5)): print('order',u,'->',v_,np.log2(np.sqrt(np.mean((F[v_]-rich)[ok]**2))/np.sqrt(np.mean((F[u]-rich)[ok]**2))))
for h in (.01,.005,.02):   # position differences in metres
    hxf=(sv(dx+h,dy,deg)-sv(dx-h,dy,deg))/(2*h); hyf=(sv(dx,np.clip(dy+h,-.9,.9),deg)-sv(dx,dy-h,deg))/(2*h); e=.5; hpf=(sv(dx,dy,deg+e)-sv(dx,dy,deg-e))/(2*np.deg2rad(e))
    z_=-dy*hxf+dx*hyf+hpf; rows.append(dict(step=f'{h}m & .5deg partials',rms_vs_chain=np.sqrt(np.mean((z_-qc)[ok]**2)),max_vs_chain=abs((z_-qc)[ok]).max(),rms_vs_storedHsg=np.sqrt(np.mean((z_-d.Hg_LoS)[ok]**2))))
print(pd.DataFrame(rows).to_string()); pd.DataFrame(rows).to_csv(OUT/'v5_fd.csv',index=False)
print('rms q',np.sqrt(np.mean(d.Hg_LoS**2)),'rms partial terms',np.sqrt(np.mean((-dy*hx)**2)),np.sqrt(np.mean((dx*hy)**2)),np.sqrt(np.mean(hp**2)))
# direct check at grid nodes against stored Hs_g/ds_dpsi (interior), s-derived chain rule
XX,YY,_=np.meshgrid(XG,YG,PG,indexing='ij'); gx=np.gradient(wS,.1,axis=0); 
from scipy.interpolate import CubicSpline as CS
ch=-YY*CS(XG,wS,axis=0)(XG,1)+XX*CS(YG,wS,axis=1)(YG,1)+(CS(np.r_[PG,360],np.concatenate([wS,wS[:,:,:1]],2),axis=2,bc_type='periodic')(PG,1))*180/np.pi
in_=(slice(2,-2),slice(2,-2)); print('grid nodes: rms(chain-stored q)',np.sqrt(np.mean((ch-G['Hs_g'])[in_]**2)),'rms q',np.sqrt(np.mean(G['Hs_g'][in_]**2)))
# J_eff limits vs CSV
qf,bf=profile(G['Hs_g'],dx,dy),profile(G['ds_dpsi'],dx,dy); al=pd.read_csv(KIT/'results/all_angles.csv').set_index(['route','tag_deg']); worst=[0,0]; T=[]
for a in np.arange(0,360,2.5):
    Wt=Wper(PG,deg+a); Q=(Wt*qf).sum(1); U=(Wt*bf).sum(1)
    for r in ROUTES:
        i=(d.route==r).to_numpy(); wi=1/d.R[i]; AA,BB,CC=(Q[i]**2*wi).sum(),(Q[i]*U[i]*wi).sum(),(U[i]**2*wi).sum(); N=i.sum()
        Jf=lambda s2:(AA-BB**2/(CC+(1/s2 if s2>0 else np.inf)))/N
        worst[0]=max(worst[0],abs(Jf(0)/al.mean_J[r,a]-1)); worst[1]=max(worst[1],abs((AA-BB**2/CC)/N/al.free_tag_offset_mean_J[r,a]-1))
        if a in (0,22.5,337.5,45,25,335,137.5): T.append(dict(route=r,tag=a,known=Jf(0),free=(AA-BB**2/CC)/N,**{f'sig{k}deg':Jf(np.deg2rad(k)**2) for k in (.1,.25,.5,1,2,5)}))
print('limit check max rel diff known/free over 432 rows',worst); T=pd.DataFrame(T); T.to_csv(OUT/'v5_jeff_sigma.csv',index=False); print(T.round(4).to_string()); assert max(worst)<1e-6
